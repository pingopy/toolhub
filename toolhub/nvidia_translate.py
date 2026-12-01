"""Cliente de traducao da NVIDIA (riva-translate-4b-instruct-v2) em lote, por pagina.

Endpoint compativel com OpenAI: POST https://integrate.api.nvidia.com/v1/chat/completions.
O par de idiomas vai na mensagem de sistema (ex.: "en-de"); a mensagem do usuario e o texto.
Pares sem ingles passam pelo ingles (origem->en->destino). A chave vem de NVIDIA_API_KEY.
Em lote, cada bloco vai numa tag <n>texto</n>: no teste em tempo real foi o unico formato em que
o modelo devolveu todos os blocos (marcadores [[n]], linhas simples e "n." devolveram so o primeiro).
As paginas sao enviadas em paralelo (padrao: 4 chamadas simultaneas), com um limitador de ritmo
compartilhado. No teste em tempo real cada chamada levou de 13 a 18 s, quase todo de latencia;
em outro dia uma chamada minuscula levou 107 s, por isso o tempo limite e configuravel
(NVIDIA_TIMEOUT_SECONDS, padrao 240 s) assim como as tentativas extras (NVIDIA_RETRIES, padrao 4).
Usa a API gratuita da NVIDIA (teste/prototipagem): sujeita a limite de requisicoes e aos termos dela.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE_URL = "https://integrate.api.nvidia.com/v1"
MODEL = "nvidia/riva-translate-4b-instruct-v2"
MAX_OUTPUT_TOKENS = 4096
DEFAULT_WORKERS = 4
DEFAULT_TIMEOUT_SECONDS = 240.0
MAX_TIMEOUT_SECONDS = 900.0
DEFAULT_RETRIES = 4
MAX_RETRIES = 10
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


def _env_number(name, cast):
    """Le um numero do ambiente; devolve None se faltar, for invalido ou negativo."""
    try:
        value = cast(os.environ.get(name, "").strip())
    except ValueError:
        return None
    return value if value >= 0 else None


def request_timeout():
    """Segundos que cada chamada espera pela NVIDIA (NVIDIA_TIMEOUT_SECONDS, de 1 a 900)."""
    value = _env_number("NVIDIA_TIMEOUT_SECONDS", float)
    if not value:
        return DEFAULT_TIMEOUT_SECONDS
    return min(value, MAX_TIMEOUT_SECONDS)


def default_retries():
    """Tentativas extras apos falha (NVIDIA_RETRIES, de 0 a 10)."""
    value = _env_number("NVIDIA_RETRIES", int)
    return DEFAULT_RETRIES if value is None else min(value, MAX_RETRIES)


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
        with urllib.request.urlopen(request, timeout=request_timeout()) as response:
            return response.status, dict(response.headers), response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read().decode("utf-8", "replace")
    except (urllib.error.URLError, TimeoutError, OSError) as error:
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
                 rpm=30, max_chars_request=2000, max_items_request=40, max_total_chars=150000, retries=None,
                 workers=DEFAULT_WORKERS):
        self.hops = route(src, dst)
        self.api_key = api_key
        self.post, self.sleep, self.clock = post, sleep, clock
        self.interval = 60.0 / rpm
        self.max_chars, self.max_items = max_chars_request, max_items_request
        self.max_total, self.workers = max_total_chars, max(1, workers)
        self.retries = default_retries() if retries is None else retries
        self.cache, self._lock, self._next_slot = {}, threading.Lock(), 0.0
        self.requests = self.chars = self.truncated = 0
        self.prompt_tokens = self.completion_tokens = 0

    def __call__(self, text):
        if text not in self.cache:
            self.prepare([text])
        return self.cache.get(text, text)

    def _todo(self, texts, seen):
        todo = []
        for text in texts:
            if text in self.cache or text in seen:
                continue
            if self.hops and any(ch.isalpha() for ch in text):
                todo.append(text)
                seen.add(text)
            else:
                self.cache[text] = text
        return todo

    def _charge(self, todos):
        with self._lock:
            self.chars += sum(len(t) for todo in todos for t in todo)
            if self.chars > self.max_total:
                raise TranslationLimitError("limite de caracteres por documento excedido")

    def _translate_list(self, todo):
        current = todo
        for a, b in self.hops:
            current = self._hop(current, a, b)
        return current

    def prepare(self, texts):
        todo = self._todo(texts, set())
        if todo:
            self._charge([todo])
            self.cache.update(zip(todo, self._translate_list(todo)))

    def prepare_pages(self, pages, progress=None):
        """Traduz uma chamada por pagina, em paralelo. Texto repetido vai so na primeira pagina."""
        seen = set()
        todos = [t for t in (self._todo(page, seen) for page in pages) if t]
        if not todos:
            return
        self._charge(todos)
        done = 0
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            futures = {pool.submit(self._translate_list, todo): todo for todo in todos}
            try:
                for future in as_completed(futures):
                    result = future.result()
                    with self._lock:
                        self.cache.update(zip(futures[future], result))
                    done += 1
                    if progress:
                        progress(done, len(todos))
            except BaseException:
                for future in futures:
                    future.cancel()
                raise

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
                with self._lock:
                    self.truncated += 1
            return [content.strip() or items[0]]
        content, finish = self._chat(a, b, build_batch(items))
        parsed = None if finish == "length" else parse_batch(content, len(items))
        if parsed is not None:
            return parsed
        mid = len(items) // 2
        return self._batch(items[:mid], a, b) + self._batch(items[mid:], a, b)

    def _wait_turn(self):
        with self._lock:
            now = self.clock()
            slot = max(now, self._next_slot)
            self._next_slot = slot + self.interval
            self.requests += 1
        if slot > now:
            self.sleep(slot - now)

    def _chat(self, a, b, user):
        key = self.api_key or os.environ.get("NVIDIA_API_KEY")
        if not key:
            raise TranslationError("NVIDIA_API_KEY nao configurada")
        payload = {"model": MODEL, "stream": False, "temperature": 0,
                   "max_tokens": min(MAX_OUTPUT_TOKENS, 2 * len(user) + 128),
                   "messages": [{"role": "system", "content": "%s-%s" % (a, b)},
                                {"role": "user", "content": user}]}
        headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json", "Accept": "application/json"}
        status = None
        for attempt in range(self.retries + 1):
            self._wait_turn()
            status, response_headers, body = self.post(BASE_URL + "/chat/completions", headers, payload)
            if status == 200:
                try:
                    data = json.loads(body)
                    choice = data["choices"][0]
                    usage = data.get("usage") or {}
                    content, finish = choice["message"]["content"], choice.get("finish_reason")
                except (ValueError, KeyError, IndexError, TypeError):
                    raise TranslationError("resposta invalida da NVIDIA")
                with self._lock:
                    self.prompt_tokens += usage.get("prompt_tokens", 0)
                    self.completion_tokens += usage.get("completion_tokens", 0)
                return content, finish
            if status in (401, 403):
                raise TranslationError("chave da NVIDIA recusada (%d)" % status)
            if status in (0, 429, 500, 502, 503, 504) and attempt < self.retries:
                retry_after = response_headers.get("Retry-After") or response_headers.get("retry-after")
                self.sleep(float(retry_after) if retry_after and retry_after.isdigit() else min(2 ** attempt * 2, 30))
                continue
            break
        if status == 0:
            raise TranslationError("sem resposta da NVIDIA: tempo esgotado ou falha de conexao")
        raise TranslationError("falha na NVIDIA (status %s)" % status)


def translate_document(src, dst, translator, layout=None, progress=None):
    if layout is None:
        from toolhub import pdf_layout as layout
    pages = layout.read_blocks(src)
    translator.prepare_pages([[block["text"] for block in page["blocks"]] for page in pages], progress=progress)
    return layout.translate_pdf(src, dst, translator)
