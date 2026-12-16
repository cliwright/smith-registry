# {{.PROJECT_NAME}}

{{.DESCRIPTION}}

## Getting started

1. Install [mise](https://mise.jdx.dev) — it manages the toolchain (go, task).
2. Trust and install the pinned toolchain:

   ```sh
   mise trust && mise install
   ```

3. See the available project targets:

   ```sh
   task --list
   ```

```sh
task test      # run the test suite
task lint      # go vet
task build     # build the binary into bin/
task run -- greet world
```

## Layout

- `cmd/{{.PROJECT_NAME}}/` — the entrypoint; only calls `cli.Execute()`
- `internal/cli/` — the cobra command tree (root command + one file per
  subcommand, registered with `rootCmd.AddCommand`)
- `smith.yml` — smith project manifest (type `go/std/tool`, `binary` param)
- `Taskfile.yml` — project targets (`task --list` to see them)
- `mise.toml` — pinned toolchain (go, task)

## Releasing

The version is a build-time stamp (`dev` by default):

```sh
go build -ldflags "-X {{.GO_MODULE}}/internal/cli.version=v1.2.3" -o bin/{{.PROJECT_NAME}} ./cmd/{{.PROJECT_NAME}}
bin/{{.PROJECT_NAME}} version
```

## Author

{{.AUTHOR}} <{{.EMAIL}}>

## License

Licensed under the {{.LICENSE}} license.
