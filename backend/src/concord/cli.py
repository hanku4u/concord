"""The ``concord`` operator command line (`06` P52).

Later stages add ``setup``, ``admin``, ``account``, ``restore``, ``ledger``, and ``agents``.
"""

import sys
from pathlib import Path

import click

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
