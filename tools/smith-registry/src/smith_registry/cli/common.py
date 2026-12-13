import os
from argparse import ArgumentParser, Namespace

from ..github import GitHubClient

DEFAULT_REPO = "cliwright/smith-registry"


def add_repo_arg(parser: ArgumentParser) -> None:
    parser.add_argument(
        "--repo",
        default=os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPO),
        help=f"GitHub owner/name holding the releases (default: $GITHUB_REPOSITORY or {DEFAULT_REPO})",
    )


def make_client(args: Namespace) -> GitHubClient:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    return GitHubClient(args.repo, token)
