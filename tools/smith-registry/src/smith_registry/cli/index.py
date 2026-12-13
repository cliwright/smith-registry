import json
import sys
from argparse import Namespace, RawDescriptionHelpFormatter
from collections.abc import Callable
from pathlib import Path

from ..github import GitHubClient, index_entries
from ..registry import RegistryError, build_index
from .common import add_repo_arg, make_client

cmd_help = "Rebuild registry.json from the GitHub releases"
cmd_description = """
Rebuild the registry index from scratch: list every release, read each
release's metadata capsule, and assemble registry.json (the materialized
view smith's index transport consumes — never incremental state, so a
rebuild is always the repair path).
"""


def configure_parser(subparser) -> None:
    parser = subparser.add_parser(
        name="index",
        help=cmd_help,
        description=cmd_description,
        formatter_class=RawDescriptionHelpFormatter,
    )
    parser.set_defaults(func=entrypoint)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("registry.json"),
        help="where to write the index, or - for stdout (default: registry.json)",
    )
    add_repo_arg(parser)


def run_index(
    client: GitHubClient, output: Path, out: Callable[[str], None] = print, allow_empty: bool = False
) -> dict:
    entries = index_entries(client, client.list_releases())
    if not entries:
        if not allow_empty:
            raise RegistryError("no complete releases found — publish at least one type first")
        out("note: no published releases yet — writing an empty index")
    index = build_index(entries)
    text = json.dumps(index, indent=2) + "\n"
    if str(output) == "-":
        out(text)
    else:
        output.write_text(text)
        versions = sum(len(t["versions"]) for t in index["types"].values())
        out(f"wrote {output} ({len(index['types'])} types, {versions} versions)")
    return index


def entrypoint(cliargs: Namespace) -> int:
    try:
        run_index(make_client(cliargs), cliargs.output)
        return 0
    except RegistryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
