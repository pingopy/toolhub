"""Resultados reutilizáveis. Instanciar com pasta exclusiva, fora de downloads/uploads.

Base ainda não integrada às rotas. Tokens são credenciais de posse: quem tem
o token pode usar o arquivo. Não substituem autenticação por usuário.
"""
from contextlib import contextmanager
from pathlib import Path
import secrets
import shutil
import tempfile
import threading
import time


class ArtifactUnavailable(ValueError):
    pass


class ArtifactStore:
    def __init__(self, root, ttl=7200, clock=time.time):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl
        self.clock = clock
        self._records = {}
        self._lock = threading.RLock()

    def register(self, source, name, job_id):
        source = Path(source)
        suffix = source.suffix.lower()
        token = secrets.token_urlsafe(32)
        public = {"id": token, "name": Path(name.replace('\\', '/')).name,
                  "extension": suffix.lstrip('.'), "job_id": job_id}
        with self._lock:
            target = self.root / token
            try:
                shutil.copyfile(source, target)
                public.update(size=target.stat().st_size, expires_at=self.clock() + self.ttl)
                self._records[token] = {"public": public, "path": target, "users": 0}
            except Exception:
                target.unlink(missing_ok=True)
                raise
        return dict(public)

    def _lookup(self, token):
        if not isinstance(token, str) or len(token) > 128:
            raise ArtifactUnavailable('O arquivo expirou ou não está disponível.')
        record = self._records.get(token)
        if record is None or self.clock() >= record['public']['expires_at'] or not record['path'].is_file():
            raise ArtifactUnavailable('O arquivo expirou ou não está disponível.')
        return record

    def describe(self, token):
        with self._lock:
            return dict(self._lookup(token)['public'])

    @contextmanager
    def lease(self, token):
        """Protege a origem contra cleanup enquanto ela está em uso."""
        with self._lock:
            record = self._lookup(token)
            record['users'] += 1
        try:
            yield record['path'], dict(record['public'])
        finally:
            with self._lock:
                record['users'] -= 1

    @contextmanager
    def working_copy(self, token, allowed_extensions):
        """Entrega entrada descartável sem modificar o resultado original."""
        allowed = {value.lower().lstrip('.') for value in allowed_extensions}
        with self.lease(token) as (source, metadata):
            if metadata['extension'] not in allowed:
                raise ValueError('Este formato não é aceito pela ferramenta.')
            with tempfile.TemporaryDirectory(prefix='toolhub-work-') as folder:
                path = Path(folder) / ('input.' + metadata['extension'])
                shutil.copyfile(source, path)
                yield path, metadata

    def cleanup(self):
        with self._lock:
            expired = [token for token, record in self._records.items()
                       if record['users'] == 0 and self.clock() >= record['public']['expires_at']]
            for token in expired:
                try:
                    self._records[token]['path'].unlink(missing_ok=True)
                except OSError:
                    continue
                del self._records[token]
