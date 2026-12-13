import json

import pytest

from smith_registry import github
from smith_registry.github import GitHubClient, GitHubError, asset_url, index_entries, published_shas


class FakeResponse:
    def __init__(self, payload: bytes):
        self.payload = payload

    def read(self):
        return self.payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def close(self):
        pass


class FakeTransport:
    """Records requests and replays queued JSON (or raw bytes) responses."""

    def __init__(self, responses: list[bytes]):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, req):
        self.requests.append(req)
        assert self.responses, f"unexpected request: {req.full_url}"
        return FakeResponse(self.responses.pop(0))


def json_bytes(payload) -> bytes:
    return json.dumps(payload).encode()


def test_list_releases_paginates(monkeypatch):
    page1 = [{"tag_name": f"t{i}"} for i in range(100)]
    page2 = [{"tag_name": "t100"}]
    transport = FakeTransport([json_bytes(page1), json_bytes(page2)])
    monkeypatch.setattr(github.urllib.request, "urlopen", transport)

    client = GitHubClient("cliwright/smith-registry", token="tok")
    releases = client.list_releases()

    assert len(releases) == 101
    assert "per_page=100&page=1" in transport.requests[0].full_url
    assert "per_page=100&page=2" in transport.requests[1].full_url
    assert transport.requests[0].get_header("Authorization") == "Bearer tok"


def test_create_release_posts_tag_and_name(monkeypatch):
    transport = FakeTransport([json_bytes({"id": 7, "upload_url": "https://uploads/x{?name,label}"})])
    monkeypatch.setattr(github.urllib.request, "urlopen", transport)

    client = GitHubClient("cliwright/smith-registry", token="tok")
    release = client.create_release("go-std-tool@v1", "go/std/tool v1")

    assert release["id"] == 7
    req = transport.requests[0]
    assert req.full_url == "https://api.github.com/repos/cliwright/smith-registry/releases"
    assert json.loads(req.data) == {
        "tag_name": "go-std-tool@v1",
        "name": "go/std/tool v1",
        "draft": False,
        "prerelease": False,
        "generate_release_notes": False,
    }


def test_create_release_requires_token():
    with pytest.raises(GitHubError, match="token"):
        GitHubClient("o/r").create_release("t", "n")


def test_upload_asset_uses_upload_url_and_octet_stream(monkeypatch, tmp_path):
    transport = FakeTransport([json_bytes({"name": "a.ingot"})])
    monkeypatch.setattr(github.urllib.request, "urlopen", transport)

    artifact = tmp_path / "a ingot.ingot"
    artifact.write_bytes(b"bytes!")
    release = {"upload_url": "https://uploads.github.com/repos/o/r/releases/7/assets{?name,label}"}

    client = GitHubClient("o/r", token="tok")
    client.upload_asset(release, artifact)

    req = transport.requests[0]
    assert req.full_url == "https://uploads.github.com/repos/o/r/releases/7/assets?name=a%20ingot.ingot"
    assert req.data == b"bytes!"
    assert req.get_header("Content-type") == "application/octet-stream"


def test_http_error_is_wrapped(monkeypatch):
    import urllib.error

    def boom(req):
        raise urllib.error.HTTPError(req.full_url, 404, "not found", {}, FakeResponse(b'{"message":"nope"}'))

    monkeypatch.setattr(github.urllib.request, "urlopen", boom)
    with pytest.raises(GitHubError, match="HTTP 404"):
        GitHubClient("o/r").list_releases()


def test_asset_url_matches_suffix_not_substring():
    release = {
        "assets": [
            {"name": "a@v1.ingot.sha256", "browser_download_url": "https://dl/sidecar"},
            {"name": "a@v1.ingot", "browser_download_url": "https://dl/ingot"},
        ]
    }
    assert asset_url(release, ".ingot") == "https://dl/ingot"
    assert asset_url(release, ".metadata.json") is None


def make_release(tag, sha):
    capsule = json_bytes({"name": "go/std/tool", "version": 1, "description": "d", "sha256": sha})
    return (
        {
            "tag_name": tag,
            "assets": [
                {"name": f"{tag}.metadata.json", "browser_download_url": f"https://dl/{tag}.metadata.json"},
                {"name": f"{tag}.ingot", "browser_download_url": f"https://dl/{tag}.ingot"},
            ],
        },
        capsule,
    )


def test_published_shas_reads_capsules(monkeypatch):
    release, capsule = make_release("go-std-tool@v1", "abc123")
    transport = FakeTransport([capsule])
    monkeypatch.setattr(github.urllib.request, "urlopen", transport)

    shas = published_shas(GitHubClient("o/r"), [release], {"go-std-tool@v1"})
    assert shas == {"go-std-tool@v1": "abc123"}


def test_published_shas_ignores_other_tags(monkeypatch):
    release, _ = make_release("go-std-tool@v1", "abc123")
    transport = FakeTransport([])
    monkeypatch.setattr(github.urllib.request, "urlopen", transport)

    assert published_shas(GitHubClient("o/r"), [release], {"other@v9"}) == {}


def test_index_entries_pairs_capsule_with_ingot_url(monkeypatch):
    release, capsule = make_release("go-std-tool@v1", "abc123")
    transport = FakeTransport([capsule])
    monkeypatch.setattr(github.urllib.request, "urlopen", transport)

    [(meta, url)] = index_entries(GitHubClient("o/r"), [release])
    assert meta["sha256"] == "abc123"
    assert url == "https://dl/go-std-tool@v1.ingot"


def test_index_entries_skips_incomplete_releases(monkeypatch, capsys):
    release, _ = make_release("go-std-tool@v1", "abc123")
    release["assets"] = release["assets"][:1]  # capsule only, no ingot
    transport = FakeTransport([])
    monkeypatch.setattr(github.urllib.request, "urlopen", transport)

    assert index_entries(GitHubClient("o/r"), [release]) == []
    assert "incomplete" in capsys.readouterr().err
