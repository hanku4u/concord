"""The validated configuration surface (`06` P8 to P14; "Configuration").

Non-secret settings come from one TOML file. A secret is never written in that file: it is referenced as
``{ file = "/path" }`` or ``{ env = "VARIABLE" }`` (ADR 0020 O2c; `06` P14). The file is the only source of
non-secret settings, so precedence is total (`06` P11, `O2a`, delegated). Unknown keys stop the process (`06` P10,
`O2b`, delegated, DOC-2). Every problem is reported at once, and no report ever contains an input value (`06` P13).
"""

from __future__ import annotations

import ipaddress
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import parse_qsl, urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from concord.origins import OriginError, OriginPolicy, is_loopback_host, normalize_origin

CONFIG_ENV = "CONCORD_CONFIG"

# libpq connection parameters that carry or point at a secret; none may appear inline in a database URL (`06` P14).
SECRET_QUERY_KEYS = frozenset({"password", "passfile", "sslpassword", "sslkey", "sslcert"})


class ConfigurationError(Exception):
    """Startup must stop. ``code`` is the operational error identifier (`06` "Errors")."""

    def __init__(self, code: str, problems: list[str]) -> None:
        self.code = code
        self.problems = problems
        super().__init__(f"{code}: " + "; ".join(problems))


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SecretRef(_Strict):
    """Where a secret comes from: exactly one of a mounted file or an environment variable."""

    file: Path | None = None
    env: str | None = None

    @model_validator(mode="after")
    def _exactly_one(self) -> SecretRef:
        if (self.file is None) == (self.env is None):
            raise ValueError("give exactly one of `file` or `env`")
        return self

    def describe(self) -> str:
        return f"<secret from file {self.file}>" if self.file is not None else f"<secret from environment {self.env}>"

    def read(self) -> str:
        if self.file is not None:
            return self.file.read_text(encoding="utf-8").rstrip("\n")
        value = os.environ.get(self.env or "")
        if value is None:
            raise KeyError(self.env)
        return value


def _secret_field(*, required: bool) -> Any:
    return Field(default=... if required else None, json_schema_extra={"secret": True})


class InstanceConfig(_Strict):
    display_name: Annotated[str, Field(min_length=1, max_length=100)] | None = None


class HttpConfig(_Strict):
    bind_host: str = "127.0.0.1"
    bind_port: Annotated[int, Field(ge=1, le=65535)] = 8000
    origins: list[str] = []
    trusted_proxies: list[str] = []

    @field_validator("trusted_proxies")
    @classmethod
    def _networks(cls, value: list[str]) -> list[str]:
        for entry in value:
            try:
                ipaddress.ip_network(entry, strict=False)
            except ValueError as exc:
                raise ValueError("each trusted proxy is an IP address or CIDR range") from exc
        return value


class DevelopmentConfig(_Strict):
    enabled: bool = False


class DatabaseConfig(_Strict):
    url: str
    password: SecretRef | None = _secret_field(required=False)
    migration_url: str | None = None
    migration_password: SecretRef | None = _secret_field(required=False)
    pool_size: Annotated[int, Field(ge=1, le=100)] = 10

    @model_validator(mode="after")
    def _separate_roles(self) -> DatabaseConfig:
        # The serving process is never given the migration credential (ADR 0020 O9c; `06` P15).
        if self.migration_url is not None and urlsplit(self.migration_url).username == urlsplit(self.url).username:
            raise ValueError("database.url and database.migration_url must use different roles")
        return self

    @field_validator("url", "migration_url")
    @classmethod
    def _no_inline_password(cls, value: str | None) -> str | None:
        if value is None:
            return value
        parts = urlsplit(value)
        if parts.scheme not in ("postgresql", "postgres", "postgresql+psycopg"):
            raise ValueError("a database URL uses the postgresql scheme")
        query_keys = {key.lower() for key, _ in parse_qsl(parts.query, keep_blank_values=True)}
        if parts.password is not None or query_keys & SECRET_QUERY_KEYS:
            raise ValueError("inline secret: a database password goes in `password` as a file or env reference")
        return value


class SecretsConfig(_Strict):
    csrf_secret: SecretRef = _secret_field(required=True)


class LedgerConfig(_Strict):
    variant: Literal["file", "object"]
    path: Path


class RateLimitsConfig(_Strict):
    # Safe defaults chosen under AUTH-14 (delegated, DOC-2); windows are fixed by ADR 0020 A8b.
    registration_per_source: Annotated[int, Field(ge=1)] = 10
    sign_in_per_source: Annotated[int, Field(ge=1)] = 20
    sign_in_per_username: Annotated[int, Field(ge=1)] = 10
    invitation_acceptance_per_source: Annotated[int, Field(ge=1)] = 20
    invitation_acceptance_per_account: Annotated[int, Field(ge=1)] = 10
    invitation_issuance_per_account: Annotated[int, Field(ge=1)] = 20
    conversation_start_per_account: Annotated[int, Field(ge=1)] = 30


class PasswordsConfig(_Strict):
    # ADR 0020 A7c defaults and floors; ceilings delegated (DOC-2, `02`).
    argon2_memory_kib: Annotated[int, Field(ge=19 * 1024, le=1024 * 1024)] = 64 * 1024
    argon2_iterations: Annotated[int, Field(ge=2, le=10)] = 3
    argon2_parallelism: Annotated[int, Field(ge=1, le=4)] = 1


class RetentionConfig(_Strict):
    edit_history_days: Annotated[int, Field(ge=1, le=3650)] = 90
    backup_days: Annotated[int, Field(ge=7, le=365)] = 90
    event_log_days: Annotated[int, Field(ge=1)] = 7
    log_days: Annotated[int, Field(ge=1)] = 30
    audit_days: Annotated[int, Field(ge=90)] = 365

    @property
    def ledger_days(self) -> int:
        """Derived, not configurable: backup retention plus 7 days (ADR 0020 M4b)."""
        return self.backup_days + 7


class WebSocketConfig(_Strict):
    queue_bound: Annotated[int, Field(ge=1)] = 1000  # delegated (DOC-2; `04` M2d)


class ListsConfig(_Strict):
    page_size: Annotated[int, Field(ge=1)] = 50  # delegated (S3a)
    page_size_max: Annotated[int, Field(ge=1, le=500)] = 200

    @model_validator(mode="after")
    def _bounded(self) -> ListsConfig:
        if self.page_size > self.page_size_max:
            raise ValueError("page_size must not exceed page_size_max")
        return self


class ProviderConfig(_Strict):
    kind: Annotated[str, Field(min_length=1)]
    model: Annotated[str, Field(min_length=1)]
    location: Literal["inside", "external"]
    credential: SecretRef | None = _secret_field(required=False)


class DestinationConfig(_Strict):
    endpoint: Annotated[str, Field(min_length=1)]
    location: Literal["inside", "external"]
    credential: SecretRef | None = _secret_field(required=False)

    @field_validator("endpoint")
    @classmethod
    def _plain_url(cls, value: str) -> str:
        # Credentials come only from `credential` (AGT-20; `06` P14), so an endpoint carries no userinfo, query, or
        # fragment, where a key could hide.
        parts = urlsplit(value)
        if parts.scheme not in ("https", "http") or not parts.hostname:
            raise ValueError("an endpoint is an http or https URL with a host")
        if "@" in parts.netloc or parts.query or parts.fragment:
            raise ValueError("inline secret risk: an endpoint carries no userinfo, query, or fragment; use `credential`")
        return value


class AgentsConfig(_Strict):
    context_size: Annotated[int, Field(ge=0)] = 20
    run_record_retention_days: Annotated[int, Field(ge=1)] = 90
    concurrency: Annotated[int, Field(ge=1)] = 4
    run_timeout_seconds: Annotated[int, Field(ge=1)] = 120
    service_call_timeout_seconds: Annotated[int, Field(ge=1)] = 30
    providers: dict[str, ProviderConfig] = {}
    destinations: dict[str, DestinationConfig] = {}

    @model_validator(mode="after")
    def _timeouts(self) -> AgentsConfig:
        if self.service_call_timeout_seconds > self.run_timeout_seconds:
            raise ValueError("service_call_timeout_seconds must not exceed run_timeout_seconds")
        return self


class Settings(_Strict):
    instance: InstanceConfig = InstanceConfig()
    http: HttpConfig = HttpConfig()
    development: DevelopmentConfig = DevelopmentConfig()
    database: DatabaseConfig
    secrets: SecretsConfig
    ledger: LedgerConfig
    rate_limits: RateLimitsConfig = RateLimitsConfig()
    passwords: PasswordsConfig = PasswordsConfig()
    retention: RetentionConfig = RetentionConfig()
    websocket: WebSocketConfig = WebSocketConfig()
    lists: ListsConfig = ListsConfig()
    agents: AgentsConfig = AgentsConfig()


@dataclass(frozen=True)
class LoadedConfig:
    """Validated settings plus what the startup checks derived from them."""

    settings: Settings
    origins: OriginPolicy
    source: Path
    explicit: frozenset[str] = field(default_factory=frozenset)
    warnings: tuple[str, ...] = ()


def _location(loc: tuple[Any, ...]) -> str:
    return ".".join(str(part) for part in loc if not isinstance(part, int)) or "(file)"


def _describe(error: dict[str, Any]) -> str:
    # Never include error["input"]: it may be a secret pasted inline (`06` P13, P14).
    where = _location(error["loc"])
    kind = error["type"]
    if kind == "extra_forbidden":
        return f"{where}: unknown key"
    if kind == "missing":
        return f"{where}: required value is missing"
    if where.endswith(("password", "csrf_secret", "credential")) and kind in ("model_type", "model_attributes_type"):
        return f"{where}: inline secret; give {{ file = ... }} or {{ env = ... }}"
    message = error.get("msg", "invalid value").removeprefix("Value error, ")
    return f"{where}: {message}"


def _explicit_keys(data: dict[str, Any], prefix: str = "") -> set[str]:
    keys: set[str] = set()
    for key, value in data.items():
        dotted = f"{prefix}{key}"
        keys.add(dotted)
        if isinstance(value, dict):
            keys |= _explicit_keys(value, dotted + ".")
    return keys


def load(path: Path | None = None) -> LoadedConfig:
    """Load and validate the configuration, raising ConfigurationError with every problem found."""
    if path is None:
        env_path = os.environ.get(CONFIG_ENV)
        if not env_path:
            raise ConfigurationError("ConfigurationInvalid", [f"no configuration file: pass --config or set {CONFIG_ENV}"])
        path = Path(env_path)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigurationError("ConfigurationInvalid", [f"configuration file not found: {path}"]) from None
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigurationError(
            "ConfigurationInvalid", [f"configuration file cannot be read as UTF-8 text: {path} ({type(exc).__name__})"]
        ) from None
    except tomllib.TOMLDecodeError as exc:
        raise ConfigurationError("ConfigurationInvalid", [f"configuration file is not valid TOML: {exc}"]) from None

    try:
        settings = Settings.model_validate(data)
    except ValidationError as exc:
        raise ConfigurationError("ConfigurationInvalid", [_describe(e) for e in exc.errors()]) from None

    return _startup_checks(settings, path, frozenset(_explicit_keys(data)))


def _startup_checks(settings: Settings, path: Path, explicit: frozenset[str]) -> LoadedConfig:
    dev = settings.development.enabled
    warnings: list[str] = []

    if dev and not is_loopback_host(settings.http.bind_host):
        raise ConfigurationError("DevelopmentModeNotLoopback", ["development mode binds only to a loopback address"])
    if not dev and not settings.http.trusted_proxies:
        raise ConfigurationError(
            "TrustedProxyRequired", ["http.trusted_proxies: required outside development mode (ADR 0020 A8d)"]
        )

    problems: list[str] = []
    approved: set[str] = set()
    for index, entry in enumerate(settings.http.origins):
        try:
            approved.add(normalize_origin(entry, allow_loopback_http=dev))
        except OriginError as exc:
            problems.append(f"http.origins[{index}]: {exc}")
    for name, ref in _secret_refs(settings):
        if ref.file is not None and not ref.file.is_file():
            problems.append(f"{name}: secret file not found: {ref.file}")
        if ref.env is not None and ref.env not in os.environ:
            problems.append(f"{name}: secret environment variable is not set: {ref.env}")
    csrf = settings.secrets.csrf_secret
    if (csrf.file is not None and csrf.file.is_file()) or (csrf.env is not None and csrf.env in os.environ):
        try:
            if len(csrf.read().encode("utf-8")) < 32:
                problems.append("secrets.csrf_secret: the secret must hold at least 32 bytes (`02` P48)")
        except (OSError, UnicodeDecodeError):
            problems.append("secrets.csrf_secret: the secret cannot be read")
    if settings.ledger.variant == "object":
        problems.append(
            "ledger.variant: the object-storage ledger has no client binding yet (`06` stage 6); use `file`")
    if problems:
        raise ConfigurationError("ConfigurationInvalid", problems)

    if dev:
        warnings.append("development mode is on: loopback only, never a supported deployment (ADR 0020 O3d)")
    if not approved:
        warnings.append("no approved origin: every WebSocket handshake will be refused (WS-4)")
    return LoadedConfig(
        settings=settings,
        origins=OriginPolicy(frozenset(approved), allow_loopback_http=dev),
        source=path,
        explicit=explicit,
        warnings=tuple(warnings),
    )


def _secret_refs(settings: Settings) -> list[tuple[str, SecretRef]]:
    refs: list[tuple[str, SecretRef]] = [("secrets.csrf_secret", settings.secrets.csrf_secret)]
    if settings.database.password is not None:
        refs.append(("database.password", settings.database.password))
    if settings.database.migration_password is not None:
        refs.append(("database.migration_password", settings.database.migration_password))
    for name, provider in settings.agents.providers.items():
        if provider.credential is not None:
            refs.append((f"agents.providers.{name}.credential", provider.credential))
    for name, dest in settings.agents.destinations.items():
        if dest.credential is not None:
            refs.append((f"agents.destinations.{name}.credential", dest.credential))
    return refs


def _redact(value: Any) -> Any:
    """Defence in depth: strip userinfo and query from any URL-shaped string before printing it."""
    if isinstance(value, str) and "://" in value:
        parts = urlsplit(value)
        host = parts.hostname or ""
        host = f"[{host}]" if ":" in host else host
        netloc = host + (f":{parts.port}" if parts.port else "")
        if parts.username:
            netloc = f"{parts.username}@{netloc}"
        return urlunsplit((parts.scheme, netloc, parts.path, "", ""))
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def inspect(loaded: LoadedConfig) -> list[str]:
    """The values in effect, marking defaults, with every secret shown only by its source (`06` P13)."""
    lines: list[str] = [f"# from {loaded.source}"]

    def walk(model: BaseModel, prefix: str) -> None:
        for name, info in type(model).model_fields.items():
            value = getattr(model, name)
            dotted = f"{prefix}{name}"
            if isinstance(value, SecretRef):
                lines.append(f"{dotted} = {value.describe()}")
            elif isinstance(value, BaseModel):
                walk(value, dotted + ".")
            elif isinstance(value, dict) and value and all(isinstance(v, BaseModel) for v in value.values()):
                for key, sub in value.items():
                    walk(sub, f"{dotted}.{key}.")
            else:
                marker = "" if dotted in loaded.explicit else "  # default"
                lines.append(f"{dotted} = {_redact(value)!r}{marker}")

    walk(loaded.settings, "")
    lines.append(f"retention.ledger_days = {loaded.settings.retention.ledger_days!r}  # derived")
    return lines
