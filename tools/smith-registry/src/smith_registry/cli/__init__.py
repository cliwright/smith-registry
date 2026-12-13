from argparse import ArgumentParser, Namespace
from importlib import metadata
from types import ModuleType

from . import index, publish, push, release

COMMANDS = [index, publish, push, release]


def commands() -> list[ModuleType]:
    return sorted(COMMANDS, key=lambda x: x.__name__)


def parse_args() -> Namespace:
    parser = ArgumentParser(prog="smith-registry")
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"smith_registry - v{metadata.version('smith_registry')}",
    )

    subparsers = parser.add_subparsers(dest="command")
    subparsers.required = True

    for command in commands():
        command.configure_parser(subparsers)

    return parser.parse_args()
