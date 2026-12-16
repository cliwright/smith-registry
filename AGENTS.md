# AGENTS.md — smith-registry

Orientation for AI agents (and humans) working in this repo. The design
context lives in the project-smith workspace (`docs/specs/features/new-registry.md`
in the ingot-registry clone — "the PyPI model"); this file records repo state
and next steps. The user commits their own work — do not run `git commit`
unless asked.

## What this repo is

The public project-type registry for smith, served as a static index at
`https://smith.registry.cliwright.dev/registry.json` (Cloudflare R2 in
front of GitHub releases — the aqua/mise zero-infra model, PyPI release
semantics). Remote: `git@github-cliwright:cliwright/smith-registry.git`.

- `types/<language>/<flavor>/<kind>/` — current source per type; the version
  lives in `project-type.json` only. Shelf artifacts (`*.ingot`, `*.sha256`,
  `*.metadata.json`) are gitignored — GitHub releases are the artifact store.
- `tools/smith-registry/` — the Python publish tooling (jig-scaffolded from
  `python/astral-pytest-zensical/tool` v1): `release` (create/skip/conflict
  per PyPI semantics), `index` (rebuild registry.json from release metadata
  capsules — a materialized view, never incremental), `push` (aws CLI → R2),
  `publish` (the full loop; `--dry-run` plans without touching anything).
- Root `Taskfile.yml`: `task publish`, `publish:dry-run`, `smelt`, `test`,
  `lint`. The tool project is also a smith project (`smith sync` installs
  its type off this repo's own shelf via the local path registry).

## Next steps (recorded 2026-12-13)

1. ~~**Publish smith itself**~~ DONE (2026-12-13): cliwright/smith is live
   with release v0.1.0; both workflows `go install
   github.com/cliwright/smith/cmd/smith@latest`.
2. ~~**Configure R2 in GitHub**~~ DONE (2026-12-13): all four values are
   repo SECRETS (repo is public — no variables): `R2_ACCESS_KEY_ID`,
   `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `R2_ACCOUNT_ID`; `publish.yml` reads
   them all from `secrets.*`.
3. ~~**First real publish**~~ DONE (2026-12-13): the three `v1` releases
   are live and `https://smith.registry.cliwright.dev/registry.json` serves
   the index from R2. Release idempotency verified live (2026-12-16):
   dry-run skips all `@1`s on same hash.
4. ~~**Smith-side URL fix**~~ DONE for the init seed (verified 2026-12-16):
   smith v0.1.0's `smith init` seeds
   `https://smith.registry.cliwright.dev/registry.json`. The sync-side docs
   sweep in the smith repo is unconfirmed but out of scope here.
5. **smith-project-types is retired** (Jesse, 2026-12-13): the old public
   type registry repo is gone; this repo is its replacement. Any lingering
   references in smith's docs/seed config should point here.
6. ~~**go/std/tool@2 publish**~~ DONE (2026-12-16): the type gained a
   shipped jig template (`template/{{.PROJECT_NAME}}/` — cobra CLI
   scaffold: cmd/ entrypoint + internal/cli command tree, pinned
   cobra v1.10.2 with go.sum, Taskfile/mise/README, smith.yml pinning
   `go/std/tool@2` + `binary` param); version bumped 1→2 per the
   immutability rule. Dogfooded end to end before shipping (jig render →
   go build/vet/test → `smith new` from the smelted ingot in a fresh repo
   → `smith sync` → `smith widget test/build`). Published via the
   workflow; the live index serves go/std/tool versions 1 and 2. One
   publish-flow bug surfaced and was fixed: R2's S3 API rejects aws's
   default regions — `push` now always sends `--region auto`
   (r2.py + test_r2.py).
7. **Browsing/search lives in SMITH, not here** (Jesse, 2026-12-13): listing
   available types (`smith types --available` / `smith search`, name /
   `--language` / `--flavor` / `--kind` filtering, the `.smith/cache/` TTL
   index cache) is slice 5 of new-registry.md and belongs to the smith CLI
   consuming the index — do NOT add a browse/list command to the registry
   tool. The index contract it consumes: `types.<name>.description` +
   `versions.<N>.{sha256,url}`; filters derive from the 3-part name.

## Conventions

- Registry layout and release semantics: `new-registry.md` "Decisions
  2026-12-06". Version content is immutable — a hash conflict on publish is
  a hard error; bump the version.
- Definition of done for tool changes: `task lint` and `task test` green
  (ruff, ty, pytest). `smith smelt --all --validate` green for type changes.
- The seeded python type's duplicate `"setup"` key (known bug from the
  cliwright tree) was fixed here on import — this repo is now the canonical
  source for these three types; the cliwright `types/` copies may drift.
