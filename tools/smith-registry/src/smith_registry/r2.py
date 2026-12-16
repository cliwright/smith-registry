"""Push the built index to Cloudflare R2 via the aws CLI (S3-compatible).

R2 speaks the S3 API at https://<account-id>.r2.cloudflarestorage.com.
Credentials come from the environment: R2_ACCESS_KEY_ID /
R2_SECRET_ACCESS_KEY are mapped onto the standard AWS variables for the
subprocess (AWS_* already set wins). BYOT: the aws CLI must be on PATH.
"""

import os
import shutil
import subprocess
from pathlib import Path

from .registry import RegistryError

INDEX_CACHE_CONTROL = "public, max-age=300"


def endpoint_for(account_id: str) -> str:
    return f"https://{account_id}.r2.cloudflarestorage.com"


def push_command(index_file: Path, bucket: str, endpoint: str) -> list[str]:
    return [
        "aws",
        "s3",
        "cp",
        str(index_file),
        f"s3://{bucket}/registry.json",
        "--endpoint-url",
        endpoint,
        "--region",
        "auto",
        "--content-type",
        "application/json",
        "--cache-control",
        INDEX_CACHE_CONTROL,
    ]


def push_index(index_file: Path, bucket: str, endpoint: str, dry_run: bool = False) -> list[str]:
    if not index_file.is_file():
        raise RegistryError(f"index file {index_file} does not exist — build it first")
    cmd = push_command(index_file, bucket, endpoint)
    if dry_run:
        return cmd
    if shutil.which("aws") is None:
        raise RegistryError("aws CLI not found on PATH — install it or run with --dry-run")
    env = dict(os.environ)
    if "AWS_ACCESS_KEY_ID" not in env and "R2_ACCESS_KEY_ID" in env:
        env["AWS_ACCESS_KEY_ID"] = env["R2_ACCESS_KEY_ID"]
    if "AWS_SECRET_ACCESS_KEY" not in env and "R2_SECRET_ACCESS_KEY" in env:
        env["AWS_SECRET_ACCESS_KEY"] = env["R2_SECRET_ACCESS_KEY"]
    result = subprocess.run(cmd, check=False, env=env)
    if result.returncode != 0:
        raise RegistryError(f"aws s3 cp failed (exit {result.returncode})")
    return cmd
