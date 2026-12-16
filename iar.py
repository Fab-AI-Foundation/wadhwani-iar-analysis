"""Run a processed batch from the repository root."""

import typer

from wadhwani_iar_analysis.cmd import run

if __name__ == "__main__":
    typer.run(run)
