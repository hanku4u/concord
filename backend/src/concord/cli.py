"""The ``concord`` operator command line (`06` P52).

Later stages add ``setup``, ``admin``, ``account``, ``restore``, ``ledger``, and ``agents``.
"""

from pathlib import Path

import click

from concord import __version__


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
