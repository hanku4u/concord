"""The bundled common-password list (ADR 0020 A7b, A7d).

``data/common-passwords.txt`` holds the entries of 12 to 128 printable ASCII characters from SecLists' xato-net
top-1,000,000 list, lowercased (provenance and licence in ``data/COMMON-PASSWORDS-LICENSE.txt``; source delegated,
DOC-2). Shorter entries are already refused by the length rule. The check runs offline and compares case-folded.
"""

from __future__ import annotations

from functools import cache
from importlib.resources import files


@cache
def entries() -> frozenset[str]:
    body = files("concord").joinpath("data/common-passwords.txt").read_text(encoding="ascii")
    return frozenset(line for line in body.splitlines() if line)


def is_common(password: str) -> bool:
    return password.casefold() in entries()
