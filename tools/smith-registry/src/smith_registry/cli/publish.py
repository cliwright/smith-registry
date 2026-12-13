import os
import sys
from argparse import Namespace, RawDescriptionHelpFormatter
from pathlib import Path

from ..r2 import push_index
from ..registry import RegistryError, run_smelt
from .common import add_repo_arg, make_client
from .index import run_index
from .push import resolve_endpoint
from .release import run_release

cmd_help = "Full publish: smelt, release, rebuild the index, push to R2"
cmd_description = """
The registry publish loop, run on every merge to main:

  1. smith smelt --all        re-pack every type onto the artifact shelf
  2. release                  create/skip/verify GitHub releases (PyPI
                              semantics — the existence check decides what
                              to publish, no tree diffing)
  3. index                    rebuild registry.json from ALL releases'
                              metadata capsules
  4. push                     upload the index to R2

--dry-run runs smelt (local, idempotent) and prints the release/push plan;
the index is still built from the currently published releases.
"""


def configure_parser(subparser) -> None:
    parser = subparser.add_parser(
        name="publish",
        help=cmd_help,
        description=cmd_description,
        formatter_class=RawDescriptionHelpFormatter,
    )
    parser.set_defaults(func=entrypoint)
    parser.add_argument("--types-dir", type=Path, default=Path("types"), help="registry tree (default: types)")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("registry.json"),
        help="where to write the index (default: registry.json)",
    )
    parser.add_argument("--dry-run", action="store_true", help="plan only — no releases, no push")
    parser.add_argument("--skip-smelt", action="store_true", help="trust the shelf as-is (do not re-smelt)")
    parser.add_argument("--skip-push", action="store_true", help="stop after writing the index")
    parser.add_argument("--bucket", default=os.environ.get("R2_BUCKET"), help="R2 bucket name (default: $R2_BUCKET)")
    parser.add_argument(
        "--endpoint",
        default=os.environ.get("R2_ENDPOINT"),
        help="S3 endpoint (default: $R2_ENDPOINT or derived from $R2_ACCOUNT_ID)",
    )
    add_repo_arg(parser)


def run_publish(cliargs: Namespace) -> int:
    if not cliargs.skip_smelt:
        print("==> smith smelt --all")
        run_smelt(Path.cwd())

    client = make_client(cliargs)

    print("==> release")
    rc = run_release(client, cliargs.types_dir, [], cliargs.dry_run)
    if rc != 0:
        return rc

    print("==> index")
    if cliargs.dry_run:
        print("note: the index reflects the currently published releases only")
    run_index(client, cliargs.output, allow_empty=cliargs.dry_run)

    if cliargs.skip_push:
        return 0
    print("==> push")
    bucket = cliargs.bucket or None
    if not bucket:
        if cliargs.dry_run:
            print("note: no R2 bucket configured — set --bucket or $R2_BUCKET")
            return 0
        raise RegistryError("no R2 bucket — set --bucket or $R2_BUCKET")
    try:
        endpoint = resolve_endpoint(cliargs)
    except RegistryError:
        if cliargs.dry_run:
            print("note: no R2 endpoint configured — set --endpoint, $R2_ENDPOINT, or $R2_ACCOUNT_ID")
            return 0
        raise
    cmd = push_index(cliargs.output, bucket, endpoint, dry_run=cliargs.dry_run)
    if cliargs.dry_run:
        print("dry-run:", " ".join(cmd))
    else:
        print(f"pushed {cliargs.output} to s3://{bucket}/registry.json")
    return 0


def entrypoint(cliargs: Namespace) -> int:
    try:
        return run_publish(cliargs)
    except RegistryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
