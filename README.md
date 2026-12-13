# smith-registry

The public project-type registry for [smith](https://github.com/cliwright/smith),
served as a static index at `https://smith.registry.cliwright.dev/registry.json`.

## How it works (the PyPI model)

- `types/<language>/<flavor>/<kind>/` holds the CURRENT source of each type.
  The version lives in `project-type.json` only — bumping it is what makes a
  new release.
- `smith smelt --all` packs each type onto its **artifact shelf** (gitignored):
  `<flat-name>@v<N>.ingot` + `.sha256` sidecar + `.metadata.json` capsule.
- **GitHub releases are the artifact store**: one release per type version
  (tag `<flat-name>@v<N>`, assets: ingot + sidecar + metadata capsule).
  Release semantics are PyPI's — missing → create, same hash → skip,
  different hash → hard error (version content is immutable; bump the version).
- `registry.json` is a **materialized view** rebuilt from ALL releases'
  metadata capsules (never incremental inserts) and pushed to a Cloudflare
  R2 bucket. The index entry plays the sidecar's role in smith's custody
  chain: index hash → lock pin → installed verification.

Consuming repos point at the index in `.smith/repo.yml`:

```yaml
registries:
  - name: cliwright
    types:
      index: https://smith.registry.cliwright.dev/registry.json
```

## Publishing

CI publishes on every merge to main (`.github/workflows/publish.yml`). The
loop is also runnable locally:

```sh
task publish:dry-run   # print the plan, touch nothing
task publish           # smelt --all → release → rebuild index → push to R2
```

Local publishing needs:

- `smith` on PATH (smelt is the packing workhorse)
- `GITHUB_TOKEN` (or `GH_TOKEN`) with `contents: write` on this repo
- R2 credentials: `R2_BUCKET`, `R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`,
  `R2_SECRET_ACCESS_KEY` (the `aws` CLI does the S3-compatible upload)

## The registry tool

`tools/smith-registry` is a Python CLI (`uv run --project tools/smith-registry
smith-registry <cmd>`) with four commands:

| Command | What it does |
|---|---|
| `release` | Reconcile the shelf against GitHub releases (create/skip/conflict) |
| `index` | Rebuild `registry.json` from the releases' metadata capsules |
| `push` | Upload the index to R2 via the aws CLI |
| `publish` | The full loop: smelt → release → index → push |

Develop it with `task test` / `task lint` (root Taskfile), or
`task -t tools/smith-registry/Taskfile.yml --list` for the full target set.

## Layout

- `types/` — the published type sources (registry layout)
- `tools/smith-registry/` — the publish/index tooling (jig-scaffolded Python tool)
- `.github/workflows/` — `ci.yml` (validate + test) and `publish.yml` (the publish loop)
