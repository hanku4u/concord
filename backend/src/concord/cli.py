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
