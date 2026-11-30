"""The ``concord`` operator command line (`06` P52).

Later stages add ``restore`` and ``agents``.
"""

import sys
from pathlib import Path

import click
import sqlalchemy.exc

from concord import __version__

config_option = click.option(
    "--config",
    "config_path",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Configuration file (default: $CONCORD_CONFIG).",
)


def _load_or_exit(config_path: Path | None):  # noqa: ANN202 - returns LoadedConfig
    from concord.config import ConfigurationError, load

    try:
        loaded = load(config_path)
    except ConfigurationError as exc:
        click.echo(f"{exc.code}:", err=True)
        for problem in exc.problems:
            click.echo(f"  - {problem}", err=True)
        sys.exit(2)
    for warning in loaded.warnings:
        click.echo(f"warning: {warning}", err=True)
    return loaded


@click.group()
@click.version_option(__version__, prog_name="concord")
def main() -> None:
    """Operate a Concord deployment."""


@main.group()
def schema() -> None:
    """Work with the OpenAPI schema artifact."""


@schema.command("export")
@click.option(
    "--output",
    "-o",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Write the schema to this file instead of standard output.",
)
@click.option(
    "--check",
    "check_path",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Exit with status 1, naming the file, if it differs from the generated schema.",
)
def schema_export(output: Path | None, check_path: Path | None) -> None:
    """Print the deterministic OpenAPI schema, write it, or check a committed copy."""
    from concord.schema import build_schema, render_schema

    text = render_schema(build_schema())
    if check_path is not None:
        committed = check_path.read_text(encoding="utf-8") if check_path.exists() else None
        if committed != text:
            raise click.ClickException(
                f"OpenAPI schema artifact is out of date: {check_path}. "
                "Run `concord schema export -o` and commit the result."
            )
        click.echo(f"{check_path} is up to date.")
    elif output is None:
        click.echo(text, nl=False)
    else:
        output.write_text(text, encoding="utf-8")


@main.group()
def frontend() -> None:
    """Work with the bundled frontend."""


@frontend.command("export")
@click.argument("directory", type=click.Path(path_type=Path))  # export() reports a non-directory by name
@click.option("--replace", is_flag=True, help="Replace a non-empty directory whole (never mixing two releases).")
def frontend_export(directory: Path, replace: bool) -> None:
    """Write the bundled frontend into DIRECTORY for the proxy to serve (`06` P62)."""
    from concord.frontend_export import FrontendExportError, export

    try:
        written, warning = export(directory, replace=replace)
    except FrontendExportError as exc:
        click.echo(f"{exc.code}: {exc}", err=True)
        sys.exit(1)
    click.echo(f"Exported the {__version__} frontend to {written}.")
    if warning:
        click.echo(f"warning: {warning}", err=True)


@main.group()
def config() -> None:
    """Validate and inspect the configuration."""


@config.command("check")
@config_option
def config_check(config_path: Path | None) -> None:
    """Validate the configuration and exit non-zero on any problem."""
    loaded = _load_or_exit(config_path)
    click.echo(f"{loaded.source}: configuration is valid.")


@config.command("show")
@config_option
def config_show(config_path: Path | None) -> None:
    """Show the values in effect, with defaults marked and secrets shown only by their source."""
    from concord.config import inspect

    for line in inspect(_load_or_exit(config_path)):
        click.echo(line)


@main.command()
@config_option
def serve(config_path: Path | None) -> None:
    """Validate the configuration, then serve HTTP and WebSocket traffic."""
    import uvicorn

    from concord.app import create_app

    loaded = _load_or_exit(config_path)
    http = loaded.settings.http
    uvicorn.run(
        create_app(loaded),
        host=http.bind_host,
        port=http.bind_port,
        # The backend establishes the client source itself from the trusted-proxy list (ADR 0020 A8c), so uvicorn
        # must not rewrite the peer address from forwarded headers.
        proxy_headers=False,
        server_header=False,
        access_log=False,
    )


_REFUSED_PASSWORD_ENV = ("CONCORD_PASSWORD", "CONCORD_SETUP_PASSWORD", "CONCORD_ADMIN_PASSWORD")


def _read_password(from_stdin: bool) -> str:
    """A non-echoing, confirmed prompt, or one line of standard input with ``--password-stdin`` (ADR 0020 A10b)."""
    import os

    for name in _REFUSED_PASSWORD_ENV:
        if name in os.environ:
            click.echo(f"PasswordSourceRefused: a password is never read from ${name}; supply it on standard input",
                       err=True)
            sys.exit(2)
    if from_stdin:
        line = sys.stdin.readline()
        return line[:-1] if line.endswith("\n") else line
    if not sys.stdin.isatty():
        click.echo("PasswordSourceRefused: no terminal for the password prompt; pass --password-stdin", err=True)
        sys.exit(2)
    return click.prompt("Password", hide_input=True, confirmation_prompt=True)


def _refuse_password_flag(ctx: click.Context, param: click.Parameter, value: str | None) -> None:
    if value is not None:
        click.echo("PasswordSourceRefused: a password is never accepted as a flag; supply it on standard input",
                   err=True)
        ctx.exit(2)


@main.command()
@config_option
@click.option("--username", required=True, help="The bootstrap instance administrator's username.")
@click.option("--instance-identity", "identity", required=True, help="A lowercase DNS name; it never changes.")
@click.option("--password-stdin", "password_stdin", is_flag=True,
              help="Read the password from one line of standard input instead of prompting.")
@click.option("--password", hidden=True, expose_value=False, callback=_refuse_password_flag, is_eager=True)
def setup(config_path: Path | None, username: str, identity: str, password_stdin: bool) -> None:
    """Set the instance identity and create the bootstrap instance administrator (once)."""
    from concord.clock import SystemClock
    from concord.db.engine import make_engine
    from concord.errors import DomainError, OperatorRefusal
    from concord.ledger import make_writer
    from concord.ledger.writer import LedgerWriterStopped
    from concord.passwords import PasswordHashing
    from concord.setup import precheck, run_setup

    loaded = _load_or_exit(config_path)
    try:
        precheck(username=username, identity=identity)  # refuse a bad name before asking for the password
    except OperatorRefusal as exc:
        click.echo(f"{exc.code}: setup refused; nothing was created", err=True)
        sys.exit(1)
    password = _read_password(password_stdin)
    clock = SystemClock()
    engine = make_engine(loaded.settings.database, "migration")  # `06` P15
    hashing = PasswordHashing(loaded.settings.passwords)
    try:
        result = run_setup(engine, make_writer(loaded.settings.ledger, clock), loaded.settings.ledger.path, hashing,
                           clock, username=username, identity=identity, password=password)
    except OperatorRefusal as exc:
        click.echo(f"{exc.code}: setup refused; nothing was created", err=True)
        sys.exit(1)
    except DomainError as exc:
        click.echo(f"{exc.domain_error}: setup failed; nothing was created", err=True)
        sys.exit(1)
    except LedgerWriterStopped:
        click.echo("DeletionLedgerUnavailable: the setup commit outcome is unknown; the next start resolves it",
                   err=True)
        sys.exit(1)
    except sqlalchemy.exc.SQLAlchemyError:
        click.echo("DatabaseUnavailable: setup failed; nothing was created", err=True)
        sys.exit(1)
    finally:
        hashing.close()
        engine.dispose()
    note = " (cancelled the entry an interrupted setup left)" if result.cancelled_interrupted else ""
    click.echo(f"setup complete: instance {result.identity}, instance administrator {result.username}{note}")


@main.group()
def admin() -> None:
    """Grant or revoke instance-administrator authority (ADM-8)."""


def _set_authority(config_path: Path | None, username: str, *, grant: bool) -> None:
    from concord.clock import SystemClock
    from concord.db.engine import make_engine
    from concord.errors import DomainError, OperatorRefusal
    from concord.ledger import make_writer
    from concord.ledger.writer import LedgerWriterStopped
    from concord.operator import set_instance_administrator

    loaded = _load_or_exit(config_path)
    clock = SystemClock()
    engine = make_engine(loaded.settings.database, "runtime")
    verb = "grant" if grant else "revoke"
    try:
        outcome = set_instance_administrator(engine, make_writer(loaded.settings.ledger, clock), clock, username,
                                             grant=grant)
    except OperatorRefusal as exc:
        click.echo(f"{exc.code}: {verb} refused; nothing changed", err=True)
        sys.exit(1)
    except DomainError as exc:
        click.echo(f"{exc.domain_error}: {verb} failed; nothing changed", err=True)
        sys.exit(1)
    except LedgerWriterStopped:
        click.echo(f"DeletionLedgerUnavailable: the {verb} commit outcome is unknown; the next start resolves it",
                   err=True)
        sys.exit(1)
    except sqlalchemy.exc.SQLAlchemyError:
        click.echo(f"DatabaseUnavailable: {verb} failed; nothing changed", err=True)
        sys.exit(1)
    finally:
        engine.dispose()
    if outcome.changed:
        click.echo(f"instance administrator authority {verb}ed for {username}")
    else:
        state = "already holds" if grant else "does not hold"
        click.echo(f"{username} {state} instance administrator authority; nothing changed")


@admin.command("grant")
@config_option
@click.option("--username", required=True)
def admin_grant(config_path: Path | None, username: str) -> None:
    """Make an account an instance administrator."""
    _set_authority(config_path, username, grant=True)


@admin.command("revoke")
@config_option
@click.option("--username", required=True)
def admin_revoke(config_path: Path | None, username: str) -> None:
    """Remove an account's instance-administrator authority (refused under ADM-9)."""
    _set_authority(config_path, username, grant=False)


@main.group()
def account() -> None:
    """Operator recovery for an account (ADR 0020 A9a)."""


@account.command("reset-password")
@config_option
@click.option("--username", required=True)
def account_reset_password(config_path: Path | None, username: str) -> None:
    """Issue a one-time password, shown only here, and end every session of the account."""
    from concord.clock import SystemClock
    from concord.db.engine import make_engine
    from concord.errors import DomainError, OperatorRefusal
    from concord.ledger import make_writer
    from concord.ledger.writer import LedgerWriterStopped
    from concord.operator import reset_password
    from concord.passwords import PasswordHashing

    loaded = _load_or_exit(config_path)
    clock = SystemClock()
    engine = make_engine(loaded.settings.database, "runtime")
    hashing = PasswordHashing(loaded.settings.passwords)
    try:
        one_time = reset_password(engine, make_writer(loaded.settings.ledger, clock), hashing, clock, username)
    except OperatorRefusal as exc:
        click.echo(f"{exc.code}: reset refused; nothing changed", err=True)
        sys.exit(1)
    except DomainError as exc:
        click.echo(f"{exc.domain_error}: reset failed; nothing changed", err=True)
        sys.exit(1)
    except LedgerWriterStopped:
        click.echo("DeletionLedgerUnavailable: the reset commit outcome is unknown; the next start resolves it",
                   err=True)
        sys.exit(1)
    except sqlalchemy.exc.SQLAlchemyError:
        click.echo("DatabaseUnavailable: reset failed; nothing changed", err=True)
        sys.exit(1)
    finally:
        hashing.close()
        engine.dispose()
    click.echo(f"one-time password for {username} (valid for 24 hours, one sign-in, then a password change):")
    click.echo(one_time)


def _set_state(config_path: Path | None, username: str, *, deactivate: bool) -> None:
    from concord.clock import SystemClock
    from concord.db.engine import make_engine
    from concord.errors import DomainError, OperatorRefusal
    from concord.ledger import make_writer
    from concord.ledger.writer import LedgerWriterStopped
    from concord.operator import set_deactivated

    loaded = _load_or_exit(config_path)
    clock = SystemClock()
    engine = make_engine(loaded.settings.database, "runtime")
    verb = "deactivate" if deactivate else "reactivate"
    try:
        outcome = set_deactivated(engine, make_writer(loaded.settings.ledger, clock), clock, username,
                                  deactivate=deactivate)
    except OperatorRefusal as exc:
        click.echo(f"{exc.code}: {verb} refused; nothing changed", err=True)
        sys.exit(1)
    except DomainError as exc:
        click.echo(f"{exc.domain_error}: {verb} failed; nothing changed", err=True)
        sys.exit(1)
    except LedgerWriterStopped:
        click.echo(f"DeletionLedgerUnavailable: the {verb} commit outcome is unknown; the next start resolves it",
                   err=True)
        sys.exit(1)
    except sqlalchemy.exc.SQLAlchemyError:
        click.echo(f"DatabaseUnavailable: {verb} failed; nothing changed", err=True)
        sys.exit(1)
    finally:
        engine.dispose()
    if outcome.changed:
        click.echo(f"{username} {verb}d")
    else:
        click.echo(f"{username} is already {'deactivated' if deactivate else 'active'}; nothing changed")


@account.command("deactivate")
@config_option
@click.option("--username", required=True)
def account_deactivate(config_path: Path | None, username: str) -> None:
    """Block sign-in and end every session; memberships stay."""
    _set_state(config_path, username, deactivate=True)


@account.command("reactivate")
@config_option
@click.option("--username", required=True)
def account_reactivate(config_path: Path | None, username: str) -> None:
    """Allow a deactivated account to sign in again."""
    _set_state(config_path, username, deactivate=False)


@main.group()
def ledger() -> None:
    """Operate the deletion ledger."""


@ledger.command("prune")
@config_option
def ledger_prune(config_path: Path | None) -> None:
    """Remove whole segments older than the ledger retention, keeping every anchor a retained backup could carry."""
    from datetime import timedelta

    from sqlalchemy import text as sql

    import sqlalchemy.exc

    from concord.clock import SystemClock
    from concord.db.engine import make_engine
    from concord.errors import DomainError
    from concord.ledger import make_writer
    from concord.ledger.prune import prune
    from concord.ledger.storage import LedgerCorrupt

    loaded = _load_or_exit(config_path)
    clock = SystemClock()
    writer = make_writer(loaded.settings.ledger, clock)
    engine = make_engine(loaded.settings.database, "runtime")

    def read_anchor() -> int | None:
        with engine.connect() as connection:
            return connection.execute(sql("SELECT sequence FROM ledger_anchor WHERE id = 1")).scalar_one()

    cutoff = clock.now() - timedelta(days=loaded.settings.retention.ledger_days)
    try:
        removed = prune(writer, cutoff, read_anchor)
    except DomainError as exc:
        click.echo(f"{exc.domain_error}: the ledger lock or location is unavailable", err=True)
        sys.exit(1)
    except LedgerCorrupt:
        click.echo("DeletionLedgerUnavailable: a ledger entry cannot be decoded; nothing was removed", err=True)
        sys.exit(1)
    except sqlalchemy.exc.SQLAlchemyError:
        click.echo("DatabaseUnavailable: cannot read the database's ledger anchor", err=True)
        sys.exit(1)
    finally:
        engine.dispose()
    click.echo(f"removed {len(removed)} segment(s)" + (": " + ", ".join(removed) if removed else ""))


@main.group()
def migrate() -> None:
    """Apply and inspect the forward-only migration chain (an explicit operator step; `06` P26)."""


@migrate.command("up")
@config_option
def migrate_up(config_path: Path | None) -> None:
    """Apply pending migrations with the migration credential."""
    from sqlalchemy.engine import make_url

    from concord.db.engine import MigrationCredentialMissing, make_engine
    from concord.db.migrate import MigrationIncomplete
    from concord.db.migrate import migrate as run

    loaded = _load_or_exit(config_path)
    db = loaded.settings.database
    runtime_role = make_url(db.url).username
    if not runtime_role:
        raise click.ClickException("database.url must name the runtime role")
    try:
        engine = make_engine(db, "migration")
    except MigrationCredentialMissing as exc:
        raise click.ClickException(str(exc)) from None
    try:
        with engine.connect() as connection:
            version = run(connection, runtime_role)
    except MigrationIncomplete as exc:
        click.echo(str(exc), err=True)
        sys.exit(1)
    finally:
        engine.dispose()
    click.echo(f"schema is at {version}")


@migrate.command("status")
@config_option
def migrate_status(config_path: Path | None) -> None:
    """Report the recorded schema version against this release's chain (exit 1 unless current)."""
    from concord.db.engine import make_engine
    from concord.db.migrate import schema_status

    loaded = _load_or_exit(config_path)
    engine = make_engine(loaded.settings.database, "runtime")
    try:
        with engine.connect() as connection:
            status = schema_status(connection)
    finally:
        engine.dispose()
    click.echo(f"{status.status}: recorded {status.recorded or 'none'}, expected {status.expected}")
    if not status.servable:
        sys.exit(1)


@migrate.command("lint")
def migrate_lint() -> None:
    """Check that destructive migrations follow expand-and-contract (ADR 0020 O4c)."""
    from concord.db.migrate import lint

    problems = lint(__version__)
    for problem in problems:
        click.echo(problem, err=True)
    if problems:
        sys.exit(1)
    click.echo("migrations follow expand-and-contract")
