import json
import os
import threading
import time
import unittest
from unittest import mock

from toolhub import nvidia_translate as nt


class FakeApi:
    def __init__(self, drop_tags=False, fail_first=0, status=429, truncate_over=None, one_line=False,
                 first_only=False, delay=0.0, fail_when=None):
        self.calls, self.drop_tags, self.fail_first, self.status = [], drop_tags, fail_first, status
        self.truncate_over, self.one_line, self.first_only = truncate_over, one_line, first_only
        self.delay, self.fail_when = delay, fail_when
        self.lock, self.inflight, self.max_inflight = threading.Lock(), 0, 0

    def __call__(self, url, headers, payload):
        system, user = payload["messages"][0]["content"], payload["messages"][1]["content"]
        with self.lock:
            self.calls.append((system, user))
            self.inflight += 1
            self.max_inflight = max(self.max_inflight, self.inflight)
            fail = self.fail_first > 0
            self.fail_first -= 1 if fail else 0
        try:
            if self.delay:
                time.sleep(self.delay)
            if fail:
                return self.status, {"Retry-After": "1"}, "{}"
            if self.fail_when and self.fail_when in user:
                return 500, {}, "{}"
            target = system[3:] if system.startswith("en-") else "en"
            finish = "stop"
            if nt.TAG.search(user):
                count = len(nt.TAG.findall(user))
                if self.truncate_over and count > self.truncate_over:
                    text, finish = "<1><%s>cortado</1>" % target, "length"
                elif self.drop_tags and count > 2:
                    text = " ".join(nt.TAG.sub(lambda m: m.group(2), user).split())
                elif self.first_only:
                    text = "<1><%s>%s</1>" % (target, nt.TAG.search(user).group(2))
                else:
                    text = nt.TAG.sub(lambda m: "<%s><%s>%s</%s>" % (m.group(1), target, m.group(2), m.group(1)), user)
                    if self.one_line:
                        text = text.replace("\n", " ")
            else:
                text = "<%s>%s" % (target, user)
            body = {"choices": [{"message": {"content": text}, "finish_reason": finish}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
            return 200, {}, json.dumps(body)
        finally:
            with self.lock:
                self.inflight -= 1


def make(api, src="en", dst="de", **kw):
    clock = {"t": 0.0}
    sleeps = []
    kw.setdefault("api_key", "test-key")
    translator = nt.NvidiaTranslator(src, dst, post=api, sleep=lambda s: (sleeps.append(s), clock.update(t=clock["t"] + s)),
                                     clock=lambda: clock["t"], **kw)
    return translator, sleeps


def make_fast(api, **kw):
    kw.setdefault("api_key", "test-key")
    return nt.NvidiaTranslator("en", "de", post=api, sleep=lambda s: None, rpm=6000, **kw)


class RouteTests(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(nt.route("en", "pt-BR"), [("en", "pt-br")])
        self.assertEqual(nt.route("pt-BR", "de"), [("pt-br", "en"), ("en", "de")])
        self.assertEqual(nt.route("fr", "fr"), [])
        with self.assertRaises(ValueError):
            nt.route("en", "xx")


class ParseTests(unittest.TestCase):
    def test_parses_tags_on_one_line_as_seen_in_live_test(self):
        output = "<1>Olá, mundo</1> <2>Segundo bloco</2> <3>Terceiro bloco</3>"
        self.assertEqual(nt.parse_batch(output, 3), ["Olá, mundo", "Segundo bloco", "Terceiro bloco"])

    def test_rejects_incomplete_or_extra_output(self):
        self.assertIsNone(nt.parse_batch("<1>Olá, mundo</1>", 3))
        self.assertIsNone(nt.parse_batch("<1>a</1> <2>b</2> texto solto", 2))
        self.assertIsNone(nt.parse_batch("<2>a</2> <1>b</1>", 2))


class TranslatorTests(unittest.TestCase):
    def test_page_goes_in_one_request(self):
        api = FakeApi()
        translator, _ = make(api)
        translator.prepare(["Hello world", "Second block", "Third block"])
        self.assertEqual(len(api.calls), 1)
        self.assertEqual(api.calls[0][0], "en-de")
        self.assertEqual(api.calls[0][1].split("\n")[0], "<1>Hello world</1>")
        self.assertEqual(translator("Second block"), "<de>Second block")

    def test_one_line_reply_is_accepted(self):
        api = FakeApi(one_line=True)
        translator, _ = make(api)
        translator.prepare(["Hello world", "Second block", "Third block"])
        self.assertEqual(len(api.calls), 1)

    def test_first_block_only_reply_splits_down_to_singles(self):
        api = FakeApi(first_only=True)
        translator, _ = make(api)
        texts = ["One alpha", "Two beta", "Three gamma"]
        translator.prepare(texts)
        self.assertEqual([translator(t) for t in texts], ["<de>" + t for t in texts])
        self.assertGreater(len(api.calls), 1)

    def test_pivots_through_english(self):
        api = FakeApi()
        translator, _ = make(api, "pt-br", "de")
        translator.prepare(["Ola mundo", "Outro bloco"])
        self.assertEqual([c[0] for c in api.calls], ["pt-br-en", "en-de"])
        self.assertEqual(translator("Ola mundo"), "<de><en>Ola mundo")

    def test_skips_texts_without_letters_and_same_language(self):
        api = FakeApi()
        translator, _ = make(api)
        translator.prepare(["123", "4/5", "---"])
        self.assertEqual(api.calls, [])
        same, _ = make(api, "fr", "fr")
        self.assertEqual(same("Bonjour"), "Bonjour")
        self.assertEqual(api.calls, [])

    def test_falls_back_when_tags_are_lost(self):
        api = FakeApi(drop_tags=True)
        translator, _ = make(api)
        texts = ["One alpha", "Two beta", "Three gamma", "Four delta"]
        translator.prepare(texts)
        self.assertEqual([translator(t) for t in texts], ["<de>" + t for t in texts])
        self.assertGreater(len(api.calls), 1)

    def test_truncated_output_splits_without_parsing(self):
        api = FakeApi(truncate_over=2)
        translator, _ = make(api)
        texts = ["One alpha", "Two beta", "Three gamma", "Four delta"]
        translator.prepare(texts)
        self.assertEqual([translator(t) for t in texts], ["<de>" + t for t in texts])
        self.assertEqual(len(api.calls), 3)
        self.assertEqual(translator.truncated, 0)

    def test_counts_tokens_from_usage(self):
        api = FakeApi()
        translator, _ = make(api)
        translator.prepare(["Hello world", "Second block"])
        self.assertEqual((translator.prompt_tokens, translator.completion_tokens), (10, 5))

    def test_retries_with_backoff_then_succeeds(self):
        api = FakeApi(fail_first=2)
        translator, sleeps = make(api)
        self.assertEqual(translator("Hello"), "<de>Hello")
        self.assertEqual(len(api.calls), 3)
        self.assertGreaterEqual(len(sleeps), 2)

    def test_rate_limit_spaces_requests(self):
        api = FakeApi()
        translator, sleeps = make(api, rpm=30, max_items_request=1)
        translator.prepare(["Alpha", "Beta", "Gamma"])
        self.assertEqual(len(api.calls), 3)
        self.assertGreaterEqual(sum(sleeps), 4.0)

    def test_bad_key_and_limits(self):
        translator, _ = make(FakeApi(fail_first=1, status=401))
        with self.assertRaises(nt.TranslationError):
            translator("Hello")
        limited, _ = make(FakeApi(), max_total_chars=5)
        with self.assertRaises(nt.TranslationLimitError):
            limited.prepare(["Hello world"])
        with mock.patch.dict(os.environ):
            os.environ.pop("NVIDIA_API_KEY", None)
            with self.assertRaises(nt.TranslationError):
                nt.NvidiaTranslator("en", "de", api_key=None, post=FakeApi())("Hello")


class ParallelTests(unittest.TestCase):
    PAGES = [["Header text", "Body one", "Shared line"], ["Header text", "Body two", "Shared line"],
             ["Header text", "Body three"], ["Body four"], ["Body five"]]

    def test_one_request_per_page_in_parallel_without_duplicates(self):
        api = FakeApi(delay=0.1)
        translator = make_fast(api, workers=4)
        progress = []
        translator.prepare_pages(self.PAGES, progress=lambda done, total: progress.append((done, total)))
        self.assertEqual(len(api.calls), 5)
        self.assertGreater(api.max_inflight, 1)
        self.assertLessEqual(api.max_inflight, 4)
        self.assertEqual(sum(user.count("Header text") for _, user in api.calls), 1)
        self.assertEqual(sum(user.count("Shared line") for _, user in api.calls), 1)
        self.assertEqual(progress[-1], (5, 5))
        for page in self.PAGES:
            for text in page:
                self.assertEqual(translator(text), "<de>" + text)
        self.assertEqual(len(api.calls), 5)

    def test_single_worker_runs_sequentially(self):
        api = FakeApi(delay=0.02)
        translator = make_fast(api, workers=1)
        translator.prepare_pages(self.PAGES)
        self.assertEqual(api.max_inflight, 1)

    def test_failure_in_one_page_raises(self):
        api = FakeApi(fail_when="Body three")
        translator = make_fast(api, workers=3, retries=0)
        with self.assertRaises(nt.TranslationError):
            translator.prepare_pages(self.PAGES)

    def test_request_slots_are_shared_between_threads(self):
        api = FakeApi()
        slept = []
        translator = nt.NvidiaTranslator("en", "de", api_key="k", post=api, sleep=slept.append,
                                         clock=lambda: 0.0, rpm=30, workers=4)
        translator.prepare_pages([["A page one"], ["B page two"], ["C page three"]])
        self.assertEqual(sorted(round(s) for s in slept), [2, 4])


class DocumentTests(unittest.TestCase):
    def test_translate_document_prepares_each_page_once(self):
        class Layout:
            @staticmethod
            def read_blocks(path):
                return [{"blocks": [{"text": "Page one text"}, {"text": "More text"}]},
                        {"blocks": [{"text": "Page two text"}]}]

            @staticmethod
            def translate_pdf(src, dst, translate):
                return [translate("Page one text"), translate("Page two text")]
        api = FakeApi()
        translator = make_fast(api)
        done = []
        result = nt.translate_document("a.pdf", "b.pdf", translator, layout=Layout,
                                       progress=lambda d, t: done.append((d, t)))
        self.assertEqual(result, ["<de>Page one text", "<de>Page two text"])
        self.assertEqual(len(api.calls), 2)
        self.assertEqual(done[-1], (2, 2))


if __name__ == "__main__":
    unittest.main()
