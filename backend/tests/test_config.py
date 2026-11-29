"""`06` stage 2: configuration and startup validation (T4, T5, T6, T9, T45; configuration parts of T33, T52)."""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from concord.cli import main
from concord.config import ConfigurationError, inspect, load
from concord.origins import OriginPolicy

SECRET = "concord-test-secret-csrf-0123456789abcdef0123456789abcdef"


def write_config(tmp_path: Path, body: str = "", *, origins: str = '["https://chat.example.test"]',
                 proxies: str = '["10.0.0.1"]', extra_http: str = "") -> Path:
    secret = tmp_path / "csrf"
    secret.write_text(SECRET + "\n")
    path = tmp_path / "concord.toml"
    path.write_text(
        f"""
[http]
origins = {origins}
trusted_proxies = {proxies}
{extra_http}

[database]
url = "postgresql://concord@db.example.test/concord"

[secrets]
csrf_secret = {{ file = "{secret}" }}

[ledger]
variant = "file"
path = "{tmp_path / 'ledger'}"
{body}
"""
    )
    return path


def problems(path: Path) -> tuple[str, list[str]]:
    with pytest.raises(ConfigurationError) as info:
        load(path)
    return info.value.code, info.value.problems


def test_minimal_valid_configuration_loads(tmp_path: Path) -> None:
    loaded = load(write_config(tmp_path))
    assert loaded.origins.approved == {"https://chat.example.test"}
    assert loaded.warnings == ()


# T4 — a missing origin configuration refuses every handshake (WS-4). The handshake itself is `02` stage 6; this
# checks the policy the handshake consults.
def test_t4_no_origin_configured_approves_nothing(tmp_path: Path) -> None:
    loaded = load(write_config(tmp_path, origins="[]"))
    assert not loaded.origins.approves("https://chat.example.test")
    assert not loaded.origins.approves(None)
    assert any("WS-4" in w for w in loaded.warnings)


# T5 — a wildcard or malformed origin entry stops the process with ConfigurationInvalid.
@pytest.mark.parametrize(
    "entry",
    ["*", "https://*.example.test", "http://example.test", "https://example.test/path", "https://example.test/",
     "https://user@example.test", "https://a.test,https://b.test", "null"],
)
def test_t5_wildcard_or_malformed_origin_stops_startup(tmp_path: Path, entry: str) -> None:
    code, found = problems(write_config(tmp_path, origins=f'["{entry}"]'))
    assert code == "ConfigurationInvalid"
    assert any(p.startswith("http.origins[0]") for p in found)


def test_t5_process_exits_nonzero(tmp_path: Path) -> None:
    result = CliRunner().invoke(main, ["config", "check", "--config", str(write_config(tmp_path, origins='["*"]'))])
    assert result.exit_code == 2
    assert "ConfigurationInvalid" in result.output


# T6 — a listed origin approves only itself after normalization (WS-6; ADR 0020 A22b).
def test_t6_entry_approves_only_itself_after_normalization(tmp_path: Path) -> None:
    loaded = load(write_config(tmp_path, origins='["https://Example.test:443"]'))
    assert loaded.origins.approves("https://example.test")
    assert loaded.origins.approves("https://EXAMPLE.test:443")
    assert not loaded.origins.approves("https://app.example.test")
    assert not loaded.origins.approves("http://example.test")
    assert not loaded.origins.approves("https://example.test.evil.test")
    assert not loaded.origins.approves("null")
    assert not loaded.origins.approves("https://example.test, https://other.test")


def test_t6_non_default_port_is_kept() -> None:
    policy = OriginPolicy(frozenset({"https://example.test:8443"}))
    assert policy.approves("https://example.test:8443")
    assert not policy.approves("https://example.test")


# T9 — validation reports unknown and invalid keys, uses no access-widening default, and never echoes a secret.
def test_t9_unknown_invalid_and_missing_values_are_all_reported(tmp_path: Path) -> None:
    path = tmp_path / "concord.toml"
    path.write_text(
        f"""
[http]
trusted_proxies = ["10.0.0.1"]
surprise = true

[rate_limits]
sign_in_per_source = 0

[secrets]
csrf_secret = "{SECRET}"

[ledger]
variant = "file"
path = "{tmp_path}"
"""
    )
    code, found = problems(path)
    report = "\n".join(found)
    assert code == "ConfigurationInvalid"
    assert "http.surprise: unknown key" in report
    assert "rate_limits.sign_in_per_source" in report
    assert "database: required value is missing" in report
    assert "secrets.csrf_secret: inline secret" in report
    assert SECRET not in report


def test_t9_inline_database_password_is_rejected_without_echo(tmp_path: Path) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text().replace(
        "postgresql://concord@db", "postgresql://concord:hunter2-concord-test-secret@db"))
    code, found = problems(path)
    assert code == "ConfigurationInvalid"
    assert any("database.url: inline secret" in p for p in found)
    assert "hunter2" not in "\n".join(found)


def test_t9_missing_secret_source_is_reported(tmp_path: Path) -> None:
    path = write_config(tmp_path)
    (tmp_path / "csrf").unlink()
    code, found = problems(path)
    assert code == "ConfigurationInvalid"
    assert any("secrets.csrf_secret: secret file not found" in p for p in found)


def test_t9_inspection_marks_defaults_and_never_prints_a_secret(tmp_path: Path) -> None:
    loaded = load(write_config(tmp_path))
    shown = "\n".join(inspect(loaded))
    assert SECRET not in shown
    assert "secrets.csrf_secret = <secret from file" in shown
    assert "rate_limits.sign_in_per_source = 20  # default" in shown
    assert "http.origins = ['https://chat.example.test']\n" in shown + "\n"
    assert "retention.ledger_days = 97  # derived" in shown


def test_rate_limits_are_never_unlimited(tmp_path: Path) -> None:
    # T33's configuration part: every domain has a finite default, and zero or negative is refused.
    loaded = load(write_config(tmp_path))
    limits = loaded.settings.rate_limits
    assert limits.conversation_start_per_account == 30
    assert limits.invitation_issuance_per_account == 20
    assert all(value >= 1 for value in limits.model_dump().values())
    code, _ = problems(write_config(tmp_path, "[rate_limits]\nregistration_per_source = -1"))
    assert code == "ConfigurationInvalid"


# T45 — development mode and trusted-proxy startup gates (ADR 0020 A8d, O3d).
def test_t45_no_trusted_proxy_outside_development_mode(tmp_path: Path) -> None:
    code, _ = problems(write_config(tmp_path, proxies="[]"))
    assert code == "TrustedProxyRequired"


def test_t45_development_mode_refuses_a_non_loopback_bind(tmp_path: Path) -> None:
    path = write_config(tmp_path, "[development]\nenabled = true", extra_http='bind_host = "0.0.0.0"')
    code, _ = problems(path)
    assert code == "DevelopmentModeNotLoopback"


def test_t45_development_mode_on_loopback_starts_with_a_warning(tmp_path: Path) -> None:
    path = write_config(tmp_path, "[development]\nenabled = true", origins='["http://127.0.0.1:5173"]', proxies="[]")
    loaded = load(path)
    assert loaded.origins.approves("http://127.0.0.1:5173")
    assert any("development mode is on" in w for w in loaded.warnings)


def test_http_loopback_origin_refused_outside_development_mode(tmp_path: Path) -> None:
    code, _ = problems(write_config(tmp_path, origins='["http://127.0.0.1:5173"]'))
    assert code == "ConfigurationInvalid"


# T52 (configuration part) — agent defaults, location marks, and timeout ordering (AGT-11, AGT-17, AGT-19, AGT-20).
def test_t52_agent_defaults(tmp_path: Path) -> None:
    agents = load(write_config(tmp_path)).settings.agents
    assert (agents.context_size, agents.run_record_retention_days, agents.concurrency) == (20, 90, 4)
    assert (agents.run_timeout_seconds, agents.service_call_timeout_seconds) == (120, 30)


def test_t52_unmarked_provider_or_destination_is_refused(tmp_path: Path) -> None:
    for table in ('[agents.providers.p]\nkind = "openai"\nmodel = "m"',
                  '[agents.destinations.d]\nendpoint = "https://svc.example.test"'):
        code, found = problems(write_config(tmp_path, table))
        assert code == "ConfigurationInvalid"
        assert any(p.endswith("location: required value is missing") for p in found)


def test_t52_service_call_timeout_above_run_timeout_is_refused(tmp_path: Path) -> None:
    code, _ = problems(write_config(tmp_path, "[agents]\nrun_timeout_seconds = 10\nservice_call_timeout_seconds = 11"))
    assert code == "ConfigurationInvalid"


def test_argon2_parameters_are_bounded(tmp_path: Path) -> None:
    for line in ("argon2_memory_kib = 1024", "argon2_iterations = 11", "argon2_parallelism = 5"):
        code, _ = problems(write_config(tmp_path, f"[passwords]\n{line}"))
        assert code == "ConfigurationInvalid"


def test_missing_ledger_location_refuses_startup(tmp_path: Path) -> None:
    path = write_config(tmp_path)
    text = path.read_text()
    path.write_text(text[: text.index("[ledger]")])
    code, found = problems(path)
    assert code == "ConfigurationInvalid"
    assert "ledger: required value is missing" in found


def test_config_show_command_redacts(tmp_path: Path) -> None:
    result = CliRunner().invoke(main, ["config", "show", "--config", str(write_config(tmp_path))])
    assert result.exit_code == 0
    assert SECRET not in result.output
    assert "secrets.csrf_secret = <secret from file" in result.output


# Review fixes: secrets hidden in URLs, environment sources, fixed values, IDNA 2008, strict host parsing.
@pytest.mark.parametrize("query", ["password=QUERYSECRET", "PASSWORD=QUERYSECRET", "sslpassword=QUERYSECRET",
                                   "passfile=/tmp/x"])
def test_database_url_query_secret_is_rejected_without_echo(tmp_path: Path, query: str) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text().replace("/concord\"", f"/concord?{query}\"", 1))
    code, found = problems(path)
    assert code == "ConfigurationInvalid"
    assert any("database.url: inline secret" in p for p in found)
    assert "QUERYSECRET" not in "\n".join(found)


def test_destination_endpoint_with_embedded_credentials_is_rejected(tmp_path: Path) -> None:
    for endpoint in ("https://apiuser:DESTSECRET@svc.example.test/", "https://svc.example.test/?api_key=KEYSECRET",
                     "ftp://svc.example.test/"):
        body = f'[agents.destinations.d]\nendpoint = "{endpoint}"\nlocation = "external"'
        code, found = problems(write_config(tmp_path, body))
        assert code == "ConfigurationInvalid"
        assert "SECRET" not in "\n".join(found)


def test_environment_secret_source_present_and_missing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text().replace(f'{{ file = "{tmp_path / "csrf"}" }}', '{ env = "CONCORD_TEST_CSRF" }'))
    monkeypatch.delenv("CONCORD_TEST_CSRF", raising=False)
    code, found = problems(path)
    assert code == "ConfigurationInvalid"
    assert any("secret environment variable is not set: CONCORD_TEST_CSRF" in p for p in found)
    monkeypatch.setenv("CONCORD_TEST_CSRF", SECRET)
    loaded = load(path)
    assert loaded.settings.secrets.csrf_secret.read() == SECRET
    assert SECRET not in "\n".join(inspect(loaded))


@pytest.mark.parametrize("table", ["[sessions]\nmax_per_account = 5", "[sessions]\nlifetime_days = 60",
                                   "[websocket]\nrevalidation_seconds = 300"])
def test_fixed_values_are_not_configurable(tmp_path: Path, table: str) -> None:
    # Session cap, lifetime, and revalidation interval are fixed (AUTH-6, AUTH-16; ADR 0020 A6a; WS-8).
    code, found = problems(write_config(tmp_path, table))
    assert code == "ConfigurationInvalid"
    assert any("unknown key" in p for p in found)


def test_idna_2008_mapping_is_used(tmp_path: Path) -> None:
    loaded = load(write_config(tmp_path, origins='["https://faß.de"]'))
    assert loaded.origins.approved == {"https://xn--fa-hia.de"}
    assert not loaded.origins.approves("https://fass.de")


@pytest.mark.parametrize("entry", ["https://exa%6dple.test", "https://example.test;x", "https://0x7f000001",
                                   "https://127.1", "https://example.test.", "https://example.test:0",
                                   "https://a_b.test"])
def test_malformed_hosts_and_ports_stop_startup(tmp_path: Path, entry: str) -> None:
    code, _ = problems(write_config(tmp_path, origins=f'["{entry}"]'))
    assert code == "ConfigurationInvalid"


def test_unreadable_configuration_is_reported_not_raised(tmp_path: Path) -> None:
    path = tmp_path / "concord.toml"
    path.write_bytes(b"\xff\xfe not utf-8")
    code, found = problems(path)
    assert code == "ConfigurationInvalid" and "cannot be read as UTF-8" in found[0]


def test_development_loopback_name_is_case_insensitive(tmp_path: Path) -> None:
    path = write_config(tmp_path, "[development]\nenabled = true", extra_http='bind_host = "LOCALHOST"', proxies="[]")
    assert load(path).settings.development.enabled


@pytest.mark.parametrize("days", [6, 366])
def test_t15_backup_retention_outside_bounds_is_rejected(tmp_path: Path, days: int) -> None:
    code, found = problems(write_config(tmp_path, f"\n[retention]\nbackup_days = {days}\n"))
    assert code == "ConfigurationInvalid" and any("backup_days" in p for p in found)


def test_object_ledger_variant_is_refused_until_it_has_a_binding(tmp_path: Path) -> None:
    path = write_config(tmp_path)
    path.write_text(path.read_text().replace('variant = "file"', 'variant = "object"'))
    code, found = problems(path)
    assert code == "ConfigurationInvalid" and any("ledger.variant" in p for p in found)


@pytest.mark.parametrize(("length", "refused"), [(31, True), (32, False)])
def test_t36_a_csrf_secret_under_32_bytes_stops_startup(tmp_path: Path, length: int, refused: bool) -> None:
    path = write_config(tmp_path)
    (tmp_path / "csrf").write_text("s" * length)
    if refused:
        code, found = problems(path)
        assert code == "ConfigurationInvalid" and any("csrf_secret" in p and "32 bytes" in p for p in found)
        assert not any("s" * length in p for p in found)
    else:
        load(path)
