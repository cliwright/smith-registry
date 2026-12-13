"""Core domain logic for the smith registry tooling.

The registry follows the PyPI model: the version lives in each type's
project-type.json only, `smith smelt` writes ingot + .sha256 sidecar +
.metadata.json capsule onto the type's artifact shelf, and GitHub releases
(one per type version, tag `<flat-name>@v<N>`) are the artifact store.
registry.json is a materialized view rebuilt from the releases' metadata
capsules — never incremental state.
"""

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

INDEX_VERSION = 1

ASSET_SUFFIXES = (".ingot", ".ingot.sha256", ".metadata.json")


class RegistryError(Exception):
    """A publish-time invariant was violated (conflict, corrupt shelf, …)."""


def flat_name(name: str) -> str:
    """python/astral/lib -> python-astral-lib (mirrors smith's flattened naming)."""
    return name.replace("/", "-")


def tag_for(name: str, version: int) -> str:
    return f"{flat_name(name)}@v{version}"


@dataclass
class ShelfItem:
    """One smelted type version on a registry tree's artifact shelf."""

    name: str
    version: int
    description: str
    sha256: str
    directory: Path

    @property
    def base(self) -> str:
        return tag_for(self.name, self.version)

    @property
    def tag(self) -> str:
        return self.base

    @property
    def title(self) -> str:
        return f"{self.name} v{self.version}"

    def asset(self, suffix: str) -> Path:
        return self.directory / f"{self.base}{suffix}"

    def assets(self) -> list[Path]:
        return [self.asset(suffix) for suffix in ASSET_SUFFIXES]


def find_shelf_items(types_dir: Path) -> list[ShelfItem]:
    """Walk a registry tree for smelted types (metadata capsules).

    Every capsule must sit next to its ingot and sidecar, and the capsule
    filename must agree with the name/version inside — anything else means
    the shelf is stale or hand-edited, so re-smelt.
    """
    if not types_dir.is_dir():
        raise RegistryError(f"types directory {types_dir} does not exist")
    items = []
    for capsule in sorted(types_dir.rglob("*.metadata.json")):
        try:
            data = json.loads(capsule.read_text())
            item = ShelfItem(
                name=data["name"],
                version=int(data["version"]),
                description=data.get("description", ""),
                sha256=data["sha256"],
                directory=capsule.parent,
            )
        except (KeyError, ValueError, TypeError) as exc:
            raise RegistryError(f"malformed metadata capsule {capsule}: {exc}") from exc
        if capsule.name != f"{item.base}.metadata.json":
            raise RegistryError(
                f"metadata capsule {capsule} holds {item.name}@{item.version} — "
                f"expected filename {item.base}.metadata.json; re-run smith smelt"
            )
        missing = [p.name for p in item.assets() if not p.exists()]
        if missing:
            raise RegistryError(
                f"{item.name}@{item.version}: shelf is missing {', '.join(missing)} — run smith smelt --all"
            )
        items.append(item)
    return items


@dataclass
class ReleasePlan:
    item: ShelfItem
    action: str  # "create" | "skip"
    reason: str


def plan_release(item: ShelfItem, published: dict[str, str]) -> ReleasePlan:
    """Reconcile one shelf item against the published releases.

    `published` maps release tag -> sha256 recorded in that release's
    metadata capsule. Semantics are PyPI's: missing -> create, same hash
    -> skip, different hash -> hard error (version content is immutable).
    """
    remote_sha = published.get(item.tag)
    if remote_sha is None:
        return ReleasePlan(item, "create", "no release yet")
    if remote_sha == item.sha256:
        return ReleasePlan(item, "skip", "release exists with the same hash")
    raise RegistryError(
        f"{item.name}@{item.version}: release {item.tag} already exists with a DIFFERENT hash "
        f"(published {remote_sha}, shelf {item.sha256}) — version content is immutable; bump the version"
    )


def build_index(entries: list[tuple[dict, str]]) -> dict:
    """Assemble registry.json from (metadata capsule, artifact URL) pairs.

    The output matches smith's sync.RegistryIndex: versions keyed by the
    decimal version number, the hash covering exactly the artifact at url.
    A type's description comes from its highest published version.
    """
    types: dict[str, dict] = {}
    for meta, url in sorted(entries, key=lambda e: (e[0]["name"], int(e[0]["version"]))):
        entry = types.setdefault(meta["name"], {"description": "", "versions": {}})
        entry["versions"][str(meta["version"])] = {"sha256": meta["sha256"], "url": url}
        if meta.get("description"):
            entry["description"] = meta["description"]
    return {"version": INDEX_VERSION, "types": types}


def run_smelt(repo_root: Path) -> None:
    """Re-pack every type onto the shelf; smelt owns the custody invariants."""
    result = subprocess.run(["smith", "smelt", "--all"], cwd=repo_root, check=False)
    if result.returncode != 0:
        raise RegistryError(f"smith smelt --all failed (exit {result.returncode})")
