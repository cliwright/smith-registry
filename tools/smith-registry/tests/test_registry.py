import json

import pytest

from smith_registry.registry import (
    RegistryError,
    build_index,
    find_shelf_items,
    flat_name,
    plan_release,
    tag_for,
)


def test_flat_name():
    assert flat_name("python/astral/lib") == "python-astral-lib"


def test_tag_for():
    assert tag_for("go/std/tool", 1) == "go-std-tool@v1"


def write_shelf(types_dir, name="go/std/tool", version=1, sha256="abc123", with_assets=True):
    directory = types_dir.joinpath(*name.split("/"))
    directory.mkdir(parents=True)
    base = tag_for(name, version)
    capsule = {"name": name, "version": version, "description": f"the {name} type", "sha256": sha256}
    (directory / f"{base}.metadata.json").write_text(json.dumps(capsule))
    if with_assets:
        (directory / f"{base}.ingot").write_bytes(b"ingot-bytes")
        (directory / f"{base}.ingot.sha256").write_text(f"{sha256}  {base}.ingot\n")
    return directory


def test_find_shelf_items(tmp_path):
    types_dir = tmp_path / "types"
    directory = write_shelf(types_dir)
    (items,) = find_shelf_items(types_dir)
    assert items.name == "go/std/tool"
    assert items.version == 1
    assert items.sha256 == "abc123"
    assert items.directory == directory
    assert items.tag == "go-std-tool@v1"
    assert items.title == "go/std/tool v1"
    assert [p.name for p in items.assets()] == [
        "go-std-tool@v1.ingot",
        "go-std-tool@v1.ingot.sha256",
        "go-std-tool@v1.metadata.json",
    ]


def test_find_shelf_items_missing_types_dir(tmp_path):
    with pytest.raises(RegistryError, match="does not exist"):
        find_shelf_items(tmp_path / "nope")


def test_find_shelf_items_missing_ingot(tmp_path):
    types_dir = tmp_path / "types"
    write_shelf(types_dir, with_assets=False)
    with pytest.raises(RegistryError, match="shelf is missing"):
        find_shelf_items(types_dir)


def test_find_shelf_items_malformed_capsule(tmp_path):
    types_dir = tmp_path / "types"
    directory = types_dir / "go/std/tool"
    directory.mkdir(parents=True)
    (directory / "go-std-tool@v1.metadata.json").write_text('{"name": "go/std/tool"}')
    with pytest.raises(RegistryError, match="malformed metadata capsule"):
        find_shelf_items(types_dir)


def test_find_shelf_items_name_mismatch(tmp_path):
    types_dir = tmp_path / "types"
    directory = write_shelf(types_dir)
    capsule = directory / "go-std-tool@v1.metadata.json"
    data = json.loads(capsule.read_text())
    data["version"] = 2
    capsule.write_text(json.dumps(data))
    with pytest.raises(RegistryError, match="expected filename go-std-tool@v2.metadata.json"):
        find_shelf_items(types_dir)


def test_plan_release_create():
    item = make_item()
    plan = plan_release(item, {})
    assert plan.action == "create"


def test_plan_release_skip_same_hash():
    item = make_item()
    plan = plan_release(item, {"go-std-tool@v1": "abc123"})
    assert plan.action == "skip"


def test_plan_release_conflict_is_a_hard_error():
    item = make_item()
    with pytest.raises(RegistryError, match="immutable"):
        plan_release(item, {"go-std-tool@v1": "different"})


def make_item(sha256="abc123"):
    from pathlib import Path

    from smith_registry.registry import ShelfItem

    return ShelfItem(name="go/std/tool", version=1, description="d", sha256=sha256, directory=Path("."))


def test_build_index_matches_smiths_contract():
    entries = [
        ({"name": "go/std/tool", "version": 1, "description": "old", "sha256": "aaa"}, "https://x/v1.ingot"),
        ({"name": "go/std/tool", "version": 2, "description": "new", "sha256": "bbb"}, "https://x/v2.ingot"),
        ({"name": "docker/compose/image", "version": 1, "description": "img", "sha256": "ccc"}, "https://y/v1.ingot"),
    ]
    index = build_index(entries)
    assert index == {
        "version": 1,
        "types": {
            "docker/compose/image": {
                "description": "img",
                "versions": {"1": {"sha256": "ccc", "url": "https://y/v1.ingot"}},
            },
            "go/std/tool": {
                "description": "new",
                "versions": {
                    "1": {"sha256": "aaa", "url": "https://x/v1.ingot"},
                    "2": {"sha256": "bbb", "url": "https://x/v2.ingot"},
                },
            },
        },
    }
