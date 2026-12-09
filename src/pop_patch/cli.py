from importlib.metadata import version as package_version

import typer

app = typer.Typer(help="pop-patch command line.", no_args_is_help=True)


@app.callback()
def main() -> None:
    pass


@app.command()
def version() -> None:
    typer.echo(package_version("pop-patch"))
