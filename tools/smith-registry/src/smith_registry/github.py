"""Thin GitHub REST client for release management (stdlib urllib only).

Reads work unauthenticated against a public repo (release listings and
browser_download_url assets); writes need a token from GITHUB_TOKEN or
GH_TOKEN. Rate-limit mindful: one paginated release listing, then one tiny
metadata.json download per release — no per-file API probing.
"""

import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.github.com"


class GitHubError(Exception):
    pass


class GitHubClient:
    def __init__(self, repo: str, token: str | None = None):
        self.repo = repo
        self.token = token

    def _request(
        self,
        method: str,
        url: str,
        data: bytes | None = None,
        content_type: str | None = None,
        raw: bool = False,
    ):
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        if content_type:
            req.add_header("Content-Type", content_type)
        try:
            with urllib.request.urlopen(req) as resp:
                payload = resp.read()
        except urllib.error.HTTPError as exc:
            body = exc.read().decode(errors="replace")[:500]
            raise GitHubError(f"{method} {url}: HTTP {exc.code}: {body}") from exc
        except urllib.error.URLError as exc:
            raise GitHubError(f"{method} {url}: {exc.reason}") from exc
        if raw:
            return payload
        return json.loads(payload) if payload else {}

    def _api(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        return self._request(method, f"{API}/repos/{self.repo}{path}", data, "application/json")

    def require_token(self) -> None:
        if not self.token:
            raise GitHubError("a GitHub token is required — set GITHUB_TOKEN or GH_TOKEN")

    def list_releases(self) -> list[dict]:
        releases: list[dict] = []
        page = 1
        while True:
            batch = self._api("GET", f"/releases?per_page=100&page={page}")
            releases.extend(batch)
            if len(batch) < 100:
                return releases
            page += 1

    def create_release(self, tag: str, name: str) -> dict:
        self.require_token()
        return self._api(
            "POST",
            "/releases",
            {"tag_name": tag, "name": name, "draft": False, "prerelease": False, "generate_release_notes": False},
        )

    def upload_asset(self, release: dict, path: Path) -> dict:
        self.require_token()
        upload_url = release["upload_url"].split("{")[0]
        url = f"{upload_url}?name={urllib.parse.quote(path.name)}"
        return self._request("POST", url, path.read_bytes(), "application/octet-stream")

    def download_text(self, url: str) -> str:
        return self._request("GET", url, raw=True).decode()


def asset_url(release: dict, suffix: str) -> str | None:
    """The browser_download_url of a release's asset ending in `suffix`."""
    for asset in release.get("assets", []):
        if asset.get("name", "").endswith(suffix):
            return asset["browser_download_url"]
    return None


def published_shas(client: GitHubClient, releases: list[dict], tags: set[str]) -> dict[str, str]:
    """tag -> sha256 from each release's metadata capsule (tags absent or
    lacking a capsule are simply not in the map — callers treat a present
    release without a capsule as a hash mismatch)."""
    shas: dict[str, str] = {}
    for release in releases:
        tag = release.get("tag_name", "")
        if tag not in tags:
            continue
        url = asset_url(release, ".metadata.json")
        if url is None:
            continue
        shas[tag] = json.loads(client.download_text(url))["sha256"]
    return shas


def index_entries(client: GitHubClient, releases: list[dict]) -> list[tuple[dict, str]]:
    """(metadata capsule, ingot URL) for every well-formed release.

    A release missing its capsule or ingot asset is skipped with a warning
    on stderr — a half-finished publish must not corrupt the index, and a
    rebuild is always the repair path.
    """
    import sys

    entries = []
    for release in releases:
        tag = release.get("tag_name", "")
        meta_url = asset_url(release, ".metadata.json")
        ingot_url = asset_url(release, ".ingot")
        if meta_url is None or ingot_url is None:
            print(f"warning: release {tag} is incomplete (needs ingot + metadata.json) — skipped", file=sys.stderr)
            continue
        entries.append((json.loads(client.download_text(meta_url)), ingot_url))
    return entries
