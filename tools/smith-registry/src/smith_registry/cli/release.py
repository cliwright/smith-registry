import sys
from argparse import Namespace, RawDescriptionHelpFormatter
from collections.abc import Callable
from pathlib import Path

from ..github import GitHubClient, published_shas
from ..registry import RegistryError, ReleasePlan, find_shelf_items, plan_release
from .common import add_repo_arg, make_client

cmd_help = "Create GitHub releases for smelted types (PyPI semantics)"
cmd_description = """
Reconcile the artifact shelf (types/**/<flat>@v<N>.metadata.json) against
the GitHub releases of the registry repo:

  release missing            -> create it (tag <flat-name>@v<N>, assets:
                                ingot + .sha256 sidecar + metadata capsule)
  release exists, same hash  -> skip (idempotent re-run of a failed publish)
  release exists, other hash -> hard error: version content is immutable,
                                bump the version in project-type.json
"""


def configure_parser(subparser) -> None:
    parser = subparser.add_parser(
        name="release",
        help=cmd_help,
        description=cmd_description,
        formatter_class=RawDescriptionHelpFormatter,
    )
    parser.set_defaults(func=entrypoint)
    parser.add_argument(
        "--types-dir",
        type=Path,
        default=Path("types"),
        help="registry tree to walk for metadata capsules (default: types)",
    )
    parser.add_argument(
        "--type",
        dest="only",
        action="append",
        default=[],
        metavar="NAME",
        help="limit to this type (e.g. go/std/tool; repeatable)",
    )
    parser.add_argument("--dry-run", action="store_true", help="print the plan without touching GitHub")
    add_repo_arg(parser)


def plan_releases(items: list, published: dict[str, str]) -> tuple[list[ReleasePlan], list[RegistryError]]:
    plans: list[ReleasePlan] = []
    conflicts: list[RegistryError] = []
    for item in items:
        try:
            plans.append(plan_release(item, published))
        except RegistryError as exc:
            conflicts.append(exc)
    return plans, conflicts


def run_release(
    client: GitHubClient,
    types_dir: Path,
    only: list[str],
    dry_run: bool,
    out: Callable[[str], None] = print,
) -> int:
    items = find_shelf_items(types_dir)
    if only:
        items = [item for item in items if item.name in only]
        unknown = set(only) - {item.name for item in items}
        if unknown:
            raise RegistryError(f"no smelted shelf item for: {', '.join(sorted(unknown))}")
    if not items:
        raise RegistryError(f"nothing smelted under {types_dir} — run smith smelt --all first")

    releases = client.list_releases()
    tags = {release.get("tag_name", "") for release in releases}
    present = {item.tag for item in items} & tags
    shas = published_shas(client, releases, present)
    # A present release with a missing/unreadable capsule counts as a
    # different hash: the release is malformed, not absent.
    published = {tag: shas.get(tag, "<no metadata capsule>") for tag in present}

    plans, conflicts = plan_releases(items, published)
    for plan in plans:
        out(f"{plan.action}: {plan.item.name}@{plan.item.version} — {plan.reason}")
    for conflict in conflicts:
        print(f"error: {conflict}", file=sys.stderr)
    if conflicts:
        return 1
    if dry_run:
        return 0

    for plan in plans:
        if plan.action != "create":
            continue
        release = client.create_release(plan.item.tag, plan.item.title)
        for asset in plan.item.assets():
            client.upload_asset(release, asset)
        out(f"released {plan.item.tag} ({len(plan.item.assets())} assets)")
    return 0


def entrypoint(cliargs: Namespace) -> int:
    try:
        return run_release(make_client(cliargs), cliargs.types_dir, cliargs.only, cliargs.dry_run)
    except RegistryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
