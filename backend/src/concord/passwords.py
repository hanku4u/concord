"""Password hashing: NFC, Argon2id, behind a bounded worker pool (`02` P2, P45; ADR 0020 A7a, A7c).

Hashing and verification run on a fixed pool of worker threads (argon2-cffi releases the GIL while hashing). A
caller that cannot get a slot within the wait is refused with ``PasswordHashingBusy``. The pool size, the wait, and
that identifier are delegated choices (DOC-2): the CPU count capped at 4, 10 seconds.
"""

from __future__ import annotations

import os
import threading
import unicodedata
from concurrent.futures import ThreadPoolExecutor

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from concord.config import PasswordsConfig
from concord.errors import DomainError

SALT_BYTES = 16
HASH_BYTES = 32
POOL_WAIT_SECONDS = 10.0
# The most UTF-8 bytes 128 code points can occupy; a longer sign-in password cannot match (P45).
MAX_VERIFY_BYTES = 512


def default_pool_size() -> int:
    return max(1, min(os.cpu_count() or 1, 4))


class PasswordHashing:
    def __init__(self, config: PasswordsConfig, *, pool_size: int | None = None,
                 wait_seconds: float = POOL_WAIT_SECONDS) -> None:
        self._hasher = PasswordHasher(
            time_cost=config.argon2_iterations, memory_cost=config.argon2_memory_kib,
            parallelism=config.argon2_parallelism, hash_len=HASH_BYTES, salt_len=SALT_BYTES, type=Type.ID)
        size = pool_size or default_pool_size()
        self._slots = threading.BoundedSemaphore(size)
        self._pool = ThreadPoolExecutor(max_workers=size, thread_name_prefix="argon2")
        self._wait = wait_seconds

    def _run(self, fn, *args):  # noqa: ANN001, ANN202
        if not self._slots.acquire(timeout=self._wait):
            raise DomainError.named("PasswordHashingBusy")
        try:
            return self._pool.submit(fn, *args).result()
        finally:
            self._slots.release()

    def hash(self, password: str) -> str:
        """Hash an already-validated password (``inputs.password`` normalizes it to NFC)."""
        return self._run(self._hasher.hash, unicodedata.normalize("NFC", password))

    def verify(self, stored: str, password: str) -> bool:
        normalized = unicodedata.normalize("NFC", password)
        if len(normalized.encode("utf-8")) > MAX_VERIFY_BYTES:
            return False

        def check() -> bool:
            try:
                return self._hasher.verify(stored, normalized)
            except (VerifyMismatchError, VerificationError, InvalidHashError):
                return False

        return self._run(check)

    def needs_rehash(self, stored: str) -> bool:
        return self._hasher.check_needs_rehash(stored)

    def close(self) -> None:
        self._pool.shutdown(wait=True)
