"""Command line stub. The commands arrive in later sessions."""

import typer

from pasteproof import __version__

app = typer.Typer(add_completion=False, help="Build and check PowerPoint decks.")


def _version(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(False, "--version", callback=_version, is_eager=True, help="Print the version."),
) -> None:
    """Build and check PowerPoint decks."""


if __name__ == "__main__":
    app()
