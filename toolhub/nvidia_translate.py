"""Cliente de traducao da NVIDIA (riva-translate-4b-instruct-v2) em lote, por pagina.

Endpoint compativel com OpenAI: POST https://integrate.api.nvidia.com/v1/chat/completions.
O par de idiomas vai na mensagem de sistema (ex.: "en-de"); a mensagem do usuario e o texto.
Pares sem ingles passam pelo ingles (origem->en->destino). A chave vem de NVIDIA_API_KEY.
Em lote, cada bloco vai numa tag <n>texto</n>: no teste em tempo real foi o unico formato em que
o modelo devolveu todos os blocos (marcadores [[n]], linhas simples e "n." devolveram so o primeiro).
Usa a API gratuita da NVIDIA (teste/prototipagem): sujeita a limite de requisicoes e aos termos dela.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

BASE_URL = "https://integrate.api.nvidia.com/v1"
MODEL = "nvidia/riva-translate-4b-instruct-v2"
MAX_OUTPUT_TOKENS = 4096
LANGUAGES = {
    "en": "English", "cs": "Czech", "da": "Danish", "de": "German", "el": "Greek",
    "es-es": "Spanish (Spain)", "es-us": "Spanish (Latin America)", "fi": "Finnish", "fr": "French",
    "hu": "Hungarian", "it": "Italian", "lt": "Lithuanian", "lv": "Latvian", "nl": "Dutch",
    "no": "Norwegian", "pl": "Polish", "pt-pt": "Portuguese (Portugal)", "pt-br": "Portuguese (Brazil)",
    "ro": "Romanian", "ru": "Russian", "sk": "Slovak", "sv": "Swedish", "zh-cn": "Chinese (Simplified)",
    "zh-tw": "Chinese (Traditional)", "ja": "Japanese", "hi": "Hindi", "ko": "Korean", "et": "Estonian",
    "sl": "Slovenian", "bg": "Bulgarian", "uk": "Ukrainian", "hr": "Croatian", "ar": "Arabic",
    "vi": "Vietnamese", "tr": "Turkish", "id": "Indonesian", "th": "Thai",
}
TAG = re.compile(r"<(\d+)>(.*?)</\1>", re.S)


class TranslationError(Exception):
    pass


class TranslationLimitError(TranslationError):
    pass


def normalize(code):
    code = code.strip().lower().replace("_", "-")
    if code not in LANGUAGES:
        raise ValueError("idioma nao suportado: %s" % code)
    return code


def route(src, dst):
    src, dst = normalize(src), normalize(dst)
    if src == dst:
        return []
    if src == "en" or dst == "en":
        return [(src, dst)]
    return [(src, "en"), ("en", dst)]


def _urllib_post(url, headers, payload):
    request = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return response.status, dict(response.headers), response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read().decode("utf-8", "replace")
    except urllib.error.URLError as error:
        return 0, {}, str(error)


def build_batch(items):
    return "\n".join("<%d>%s</%d>" % (i + 1, t, i + 1) for i, t in enumerate(items))


def parse_batch(output, count):
    matches = list(TAG.finditer(output))
    if len(matches) != count or [int(m.group(1)) for m in matches] != list(range(1, count + 1)):
        return None
    if TAG.sub("", output).strip():
        return None
    texts = [" ".join(m.group(2).split()) for m in matches]
    return texts if all(texts) else None


class NvidiaTranslator:
    def __init__(self, src, dst, api_key=None, *, post=_urllib_post, sleep=time.sleep, clock=time.monotonic,
                 rpm=30, max_chars_request=2000, max_items_request=40, max_total_chars=150000, retries=4):
        self.hops = route(src, dst)
        self.api_key = api_key
        self.post, self.sleep, self.clock = post, sleep, clock
        self.interval = 60.0 / rpm
        self.max_chars, self.max_items = max_chars_request, max_items_request
        self.max_total, self.retries = max_total_chars, retries
        self.cache, self._last = {}, None
        self.requests = self.chars = self.truncated = 0
        self.prompt_tokens = self.completion_tokens = 0

    def __call__(self, text):
        if text not in self.cache:
            self.prepare([text])
        return self.cache.get(text, text)

    def prepare(self, texts):
        todo = []
        for text in texts:
            if text not in self.cache and text not in todo:
                if self.hops and any(ch.isalpha() for ch in text):
                    todo.append(text)
                else:
                    self.cache[text] = text
        if not todo:
            return
        self.chars += sum(len(t) for t in todo)
        if self.chars > self.max_total:
            raise TranslationLimitError("limite de caracteres por documento excedido")
        current = todo
        for a, b in self.hops:
            current = self._hop(current, a, b)
        self.cache.update(zip(todo, current))

    def _hop(self, texts, a, b):
        out, chunk, size = [], [], 0
        for text in texts:
            if chunk and (size + len(text) > self.max_chars or len(chunk) >= self.max_items):
                out += self._batch(chunk, a, b)
                chunk, size = [], 0
            chunk.append(text)
            size += len(text)
        if chunk:
            out += self._batch(chunk, a, b)
        return out

    def _batch(self, items, a, b):
        if len(items) == 1:
            content, finish = self._chat(a, b, items[0])
            if finish == "length":
                self.truncated += 1
            return [content.strip() or items[0]]
        content, finish = self._chat(a, b, build_batch(items))
        parsed = None if finish == "length" else parse_batch(content, len(items))
        if parsed is not None:
            return parsed
        mid = len(items) // 2
        return self._batch(items[:mid], a, b) + self._batch(items[mid:], a, b)

    def _chat(self, a, b, user):
        key = self.api_key or os.environ.get("NVIDIA_API_KEY")
        if not key:
            raise TranslationError("NVIDIA_API_KEY nao configurada")
        payload = {"model": MODEL, "stream": False, "temperature": 0,
                   "max_tokens": min(MAX_OUTPUT_TOKENS, 2 * len(user) + 128),
                   "messages": [{"role": "system", "content": "%s-%s" % (a, b)},
                                {"role": "user", "content": user}]}
        headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json", "Accept": "application/json"}
        for attempt in range(self.retries + 1):
            if self._last is not None:
                wait = self.interval - (self.clock() - self._last)
                if wait > 0:
                    self.sleep(wait)
            self._last = self.clock()
            self.requests += 1
            status, response_headers, body = self.post(BASE_URL + "/chat/completions", headers, payload)
            if status == 200:
                try:
                    data = json.loads(body)
                    choice = data["choices"][0]
                    usage = data.get("usage") or {}
                    self.prompt_tokens += usage.get("prompt_tokens", 0)
                    self.completion_tokens += usage.get("completion_tokens", 0)
                    return choice["message"]["content"], choice.get("finish_reason")
                except (ValueError, KeyError, IndexError, TypeError):
                    raise TranslationError("resposta invalida da NVIDIA")
            if status in (401, 403):
                raise TranslationError("chave da NVIDIA recusada (%d)" % status)
            if status in (0, 429, 500, 502, 503, 504) and attempt < self.retries:
                retry_after = response_headers.get("Retry-After") or response_headers.get("retry-after")
                self.sleep(float(retry_after) if retry_after and retry_after.isdigit() else min(2 ** attempt * 2, 30))
                continue
            raise TranslationError("falha na NVIDIA (status %s)" % status)
        raise TranslationError("falha na NVIDIA")


def translate_document(src, dst, translator, layout=None):
    if layout is None:
        from toolhub import pdf_layout as layout
    for page in layout.read_blocks(src):
        translator.prepare([block["text"] for block in page["blocks"]])
    return layout.translate_pdf(src, dst, translator)
