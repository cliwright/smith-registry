import json
import sys

import pytest

from smith_registry.cli import parse_args
from smith_registry.cli.index import run_index
from smith_registry.cli.release import run_release
from smith_registry.registry import tag_for


class FakeClient:
    """Stands in for GitHubClient: serves canned releases, records writes."""

    def __init__(self, releases=None, shas=None):
        self.releases = releases or []
        self.shas = shas or {}
        self.created = []
        self.uploaded = []

    def list_releases(self):
        return self.releases

    def download_text(self, url):
        tag = url.rsplit("/", 1)[-1].removesuffix(".metadata.json")
        return json.dumps({"name": "go/std/tool", "version": 1, "description": "d", "sha256": self.shas[tag]})

    def create_release(self, tag, name):
        release = {"tag_name": tag, "upload_url": "https://uploads/x{?name}"}
        self.created.append((tag, name))
        return release

    def upload_asset(self, release, path):
        self.uploaded.append((release["tag_name"], path.name))


def write_shelf(types_dir, name="go/std/tool", version=1, sha256="abc123"):
    directory = types_dir.joinpath(*name.split("/"))
    directory.mkdir(parents=True)
    base = tag_for(name, version)
    (directory / f"{base}.metadata.json").write_text(
        json.dumps({"name": name, "version": version, "description": "d", "sha256": sha256})
    )
    (directory / f"{base}.ingot").write_bytes(b"bytes")
    (directory / f"{base}.ingot.sha256").write_text(sha256)


def make_release(tag):
    return {
        "tag_name": tag,
        "assets": [
            {"name": f"{tag}.metadata.json", "browser_download_url": f"https://dl/{tag}.metadata.json"},
            {"name": f"{tag}.ingot", "browser_download_url": f"https://dl/{tag}.ingot"},
        ],
    }


def test_release_creates_missing(tmp_path, capsys):
    write_shelf(tmp_path)
    client = FakeClient()

    rc = run_release(client, tmp_path, [], dry_run=False)

    assert rc == 0
    assert client.created == [("go-std-tool@v1", "go/std/tool v1")]
    assert [name for _, name in client.uploaded] == [
        "go-std-tool@v1.ingot",
        "go-std-tool@v1.ingot.sha256",
        "go-std-tool@v1.metadata.json",
    ]
    assert "create: go/std/tool@1" in capsys.readouterr().out


def test_release_skips_same_hash(tmp_path, capsys):
    write_shelf(tmp_path)
    client = FakeClient(releases=[make_release("go-std-tool@v1")], shas={"go-std-tool@v1": "abc123"})

    rc = run_release(client, tmp_path, [], dry_run=False)

    assert rc == 0
    assert client.created == []
    assert "skip: go/std/tool@1" in capsys.readouterr().out


def test_release_conflict_fails_and_writes_nothing(tmp_path, capsys):
    write_shelf(tmp_path)
    client = FakeClient(releases=[make_release("go-std-tool@v1")], shas={"go-std-tool@v1": "different"})

    rc = run_release(client, tmp_path, [], dry_run=False)

    assert rc == 1
    assert client.created == []
    assert "immutable" in capsys.readouterr().err


def test_release_dry_run_writes_nothing(tmp_path):
    write_shelf(tmp_path)
    client = FakeClient()

    assert run_release(client, tmp_path, [], dry_run=True) == 0
    assert client.created == []


def test_release_only_filter_rejects_unknown_type(tmp_path):
    write_shelf(tmp_path)
    with pytest.raises(Exception, match="no smelted shelf item"):
        run_release(FakeClient(), tmp_path, ["docker/compose/image"], dry_run=True)


def test_release_empty_shelf_is_an_error(tmp_path):
    with pytest.raises(Exception, match="nothing smelted"):
        run_release(FakeClient(), tmp_path, [], dry_run=True)


def test_index_writes_smiths_contract(tmp_path):
    client = FakeClient(releases=[make_release("go-std-tool@v1")], shas={"go-std-tool@v1": "abc123"})
    output = tmp_path / "registry.json"

    index = run_index(client, output)

    written = json.loads(output.read_text())
    assert written == index
    assert written["types"]["go/std/tool"]["versions"]["1"] == {
        "sha256": "abc123",
        "url": "https://dl/go-std-tool@v1.ingot",
    }


def test_index_no_releases_is_an_error():
    with pytest.raises(Exception, match="no complete releases"):
        run_index(FakeClient(), "unused")


def test_index_allow_empty_writes_empty_index(tmp_path):
    output = tmp_path / "registry.json"
    index = run_index(FakeClient(), output, allow_empty=True)
    assert index == {"version": 1, "types": {}}
    assert json.loads(output.read_text()) == index


def test_cli_parses_all_commands():
    for argv in (
        ["smith-registry", "release", "--dry-run", "--type", "go/std/tool"],
        ["smith-registry", "index", "--output", "-"],
        ["smith-registry", "push", "--bucket", "b", "--dry-run"],
        ["smith-registry", "publish", "--dry-run", "--skip-smelt"],
    ):
        sys.argv = argv
        args = parse_args()
        assert args.command == argv[1]
        assert callable(args.func)
