package cli

import (
	"fmt"

	"github.com/spf13/cobra"
)

func greet(name string) string {
	return fmt.Sprintf("hello, %s", name)
}

var greetCmd = &cobra.Command{
	Use:   "greet [name]",
	Short: "Print a greeting",
	Args:  cobra.MaximumNArgs(1),
	Run: func(cmd *cobra.Command, args []string) {
		name := "world"
		if len(args) == 1 {
			name = args[0]
		}
		fmt.Fprintln(cmd.OutOrStdout(), greet(name))
	},
}

func init() {
	rootCmd.AddCommand(greetCmd)
}
