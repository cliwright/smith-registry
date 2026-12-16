// Package cli wires the {{.PROJECT_NAME}} command tree.
package cli

import (
	"os"

	"github.com/spf13/cobra"
)

// version is overridden at release time:
//
//	go build -ldflags "-X {{.GO_MODULE}}/internal/cli.version=v1.2.3" ./cmd/{{.PROJECT_NAME}}
var version = "dev"

var rootCmd = &cobra.Command{
	Use:   "{{.PROJECT_NAME}}",
	Short: "{{.DESCRIPTION}}",
	Long: `{{.DESCRIPTION}}

Built with cobra. Subcommands live in internal/cli — add one per file and
register it with rootCmd.AddCommand in init.`,
	SilenceUsage: true,
}

// Execute runs the root command and exits non-zero on error.
func Execute() {
	if err := rootCmd.Execute(); err != nil {
		os.Exit(1)
	}
}
