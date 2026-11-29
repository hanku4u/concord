"""Request models and the decided input rules (`05` P5 to P7; ADR 0020 Q2a, Q2b, Q3b, A7a, Q5a, Q9a, M6g).

Every request model forbids unknown fields, so an authority-bearing field (author, instance, role, timestamps,
stream sequence, deletion state) is refused rather than trusted (P5, P6). Each rule raises an error whose type is
the confirmed domain identifier, which the envelope reports without echoing the input.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict
from pydantic_core import PydanticCustomError

# ADR 0020 Q2b. Agent identifiers (AGT-9) and deleted accounts' usernames (Q15c) are reserved too; those come from
# the database at registration.
RESERVED_USERNAMES = frozenset(
    {"admin", "administrator", "root", "system", "concord", "support", "operator", "everyone", "here", "channel",
     "deleted"}
)
_USERNAME = re.compile(r"^[a-z0-9][a-z0-9._-]{1,30}[a-z0-9_]$")
_CHANNEL = re.compile(r"^[a-z0-9_-]{1,80}$")

PASSWORD_MIN, PASSWORD_MAX = 12, 128
MESSAGE_MAX = 4000


class RequestModel(BaseModel):
    """Base for every request body: unknown fields are refused (`05` P6)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)


def _fail(identifier: str, message: str) -> PydanticCustomError:
    return PydanticCustomError(identifier, message)


def _has_control_or_format(text: str) -> bool:
    return any(unicodedata.category(ch) in ("Cc", "Cf") for ch in text)


def fold(value: str) -> str:
    """Q2a's case folding, ASCII only: the one rule every username comparison uses."""
    return value.lower() if value.isascii() else value


def username(value: str) -> str:
    """Fold to lowercase (Q2a); 3–32 of a–z 0–9 . _ -, starting with a letter or digit, not ending in . or - (Q2b)."""
    folded = fold(value)
    if not _USERNAME.fullmatch(folded):
        raise _fail("UsernameInvalid", "A username is 3–32 characters from a–z, 0–9, '.', '_', and '-'.")
    if folded in RESERVED_USERNAMES:
        raise _fail("UsernameReserved", "That username is reserved.")
    return folded


def display_name_value(value: str) -> str:
    """``display_name`` for a value checked outside a request model: raises ``DomainError`` instead."""
    from concord.errors import DomainError

    try:
        return display_name(value)
    except PydanticCustomError as exc:
        raise DomainError.named(exc.type) from None


def display_name(value: str) -> str:
    """NFC, trimmed, 1–64 code points, no control or format characters (Q3b)."""
    normalized = unicodedata.normalize("NFC", value).strip()
    if not 1 <= len(normalized) <= 64 or _has_control_or_format(normalized):
        raise _fail("DisplayNameInvalid", "A display name is 1–64 characters with no control characters.")
    return normalized


def password(value: str) -> str:
    """NFC, then 12–128 code points (A7a). The common-password check is `02`'s, at registration and change."""
    normalized = unicodedata.normalize("NFC", value)
    if len(normalized) < PASSWORD_MIN:
        raise _fail("PasswordTooShort", "A password is at least 12 characters.")
    if len(normalized) > PASSWORD_MAX:
        raise _fail("PasswordTooLong", "A password is at most 128 characters.")
    return normalized


def new_password(value: str) -> str:
    """A password being set (registration, change, setup): the length rule, then the common-password list (A7b, A7d).
    Sign-in never checks policy."""
    normalized = password(value)
    from concord.commonpasswords import is_common

    if is_common(normalized):
        raise _fail("PasswordTooCommon", "That password is too common.")
    return normalized


def server_name(value: str) -> str:
    """NFC, trimmed, 1–100 code points, no control or format characters (Q5a; normalization delegated, DOC-2)."""
    normalized = unicodedata.normalize("NFC", value).strip()
    if not 1 <= len(normalized) <= 100 or _has_control_or_format(normalized):
        raise _fail("ServerNameInvalid", "A server name is 1–100 characters with no control characters.")
    return normalized


def channel_name(value: str) -> str:
    """1–80 of a–z, 0–9, '-', '_' (Q9a). Case-insensitive uniqueness is checked against the server's channels."""
    folded = value.lower() if value.isascii() else value
    if not _CHANNEL.fullmatch(folded):
        raise _fail("ChannelNameInvalid", "A channel name is 1–80 characters from a–z, 0–9, '-', and '_'.")
    return folded


def message_body(value: str) -> str:
    """Markdown source text, stored as sent, at most 4,000 code points (M6f, M6g)."""
    if len(value) > MESSAGE_MAX:
        raise _fail("MessageTooLong", "A message is at most 4,000 characters.")
    return value


Username = Annotated[str, AfterValidator(username)]
DisplayName = Annotated[str, AfterValidator(display_name)]
Password = Annotated[str, AfterValidator(password)]
ServerName = Annotated[str, AfterValidator(server_name)]
ChannelName = Annotated[str, AfterValidator(channel_name)]
MessageBody = Annotated[str, AfterValidator(message_body)]
