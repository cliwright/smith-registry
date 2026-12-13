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
3. **First real publish** (ran 2026-12-13, partially): the three `v1`
   releases were created on GitHub (docker-compose-image, go-std-tool,
   python-astral-pytest-zensical-tool) and the index built — only the R2
   push failed (workflow read `vars.R2_*` instead of secrets; fixed).
   Re-running `publish.yml` is safe: releases skip on same hash, index
   rebuilds, push retried. Do that after the fix lands on main.
   ALSO: `ci.yml`'s uv commands needed `--extra dev` (fresh checkouts don't
   have the dev extra synced) — fixed in the same pass, root Taskfile too.
4. **Smith-side URL fix** (separate repo, with item 1): `smith init`'s
   seeded index URL and the sync-side docs still say
   `registry.cliwright.dev` — update to `smith.registry.cliwright.dev`.
5. **smith-project-types is retired** (Jesse, 2026-12-13): the old public
   type registry repo is gone; this repo is its replacement. Any lingering
   references in smith's docs/seed config should point here.

## Conventions

- Registry layout and release semantics: `new-registry.md` "Decisions
  2026-12-06". Version content is immutable — a hash conflict on publish is
  a hard error; bump the version.
- Definition of done for tool changes: `task lint` and `task test` green
  (ruff, ty, pytest). `smith smelt --all --validate` green for type changes.
- The seeded python type's duplicate `"setup"` key (known bug from the
  cliwright tree) was fixed here on import — this repo is now the canonical
  source for these three types; the cliwright `types/` copies may drift.
