import os
import sys
from argparse import Namespace, RawDescriptionHelpFormatter
from pathlib import Path

from ..r2 import endpoint_for, push_index
from ..registry import RegistryError

cmd_help = "Push registry.json to the Cloudflare R2 bucket"
cmd_description = """
Upload the built index to R2 over the S3-compatible API (BYOT: the aws
CLI does the upload). Credentials come from the environment:
R2_ACCESS_KEY_ID / R2_SECRET_ACCESS_KEY (or the standard AWS_* variables),
R2_BUCKET, and R2_ACCOUNT_ID (or an explicit --endpoint).
"""


def configure_parser(subparser) -> None:
    parser = subparser.add_parser(
        name="push",
        help=cmd_help,
        description=cmd_description,
        formatter_class=RawDescriptionHelpFormatter,
    )
    parser.set_defaults(func=entrypoint)
    parser.add_argument(
        "--file",
        type=Path,
        default=Path("registry.json"),
        help="index file to upload (default: registry.json)",
    )
    parser.add_argument(
        "--bucket",
        default=os.environ.get("R2_BUCKET"),
        help="R2 bucket name (default: $R2_BUCKET)",
    )
    parser.add_argument(
        "--endpoint",
        default=os.environ.get("R2_ENDPOINT"),
        help="S3 endpoint (default: $R2_ENDPOINT or derived from $R2_ACCOUNT_ID)",
    )
    parser.add_argument("--dry-run", action="store_true", help="print the aws command without running it")


def resolve_endpoint(cliargs: Namespace) -> str:
    if cliargs.endpoint:
        return cliargs.endpoint
    account_id = os.environ.get("R2_ACCOUNT_ID")
    if account_id:
        return endpoint_for(account_id)
    raise RegistryError("no R2 endpoint — set --endpoint, $R2_ENDPOINT, or $R2_ACCOUNT_ID")


def run_push(cliargs: Namespace) -> int:
    if not cliargs.bucket:
        raise RegistryError("no R2 bucket — set --bucket or $R2_BUCKET")
    endpoint = resolve_endpoint(cliargs)
    cmd = push_index(cliargs.file, cliargs.bucket, endpoint, dry_run=cliargs.dry_run)
    if cliargs.dry_run:
        print("dry-run:", " ".join(cmd))
    else:
        print(f"pushed {cliargs.file} to s3://{cliargs.bucket}/registry.json")
    return 0


def entrypoint(cliargs: Namespace) -> int:
    try:
        return run_push(cliargs)
    except RegistryError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
