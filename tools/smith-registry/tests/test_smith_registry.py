import sys

from smith_registry.cli import parse_args


def test_example_command_parses():
    sys.argv = ["smith-registry", "example", "--flag", "x"]
    args = parse_args()
    assert args.flag == "x"
