import pytest

from smith_registry.r2 import endpoint_for, push_command, push_index
from smith_registry.registry import RegistryError


def test_endpoint_for():
    assert endpoint_for("abc123") == "https://abc123.r2.cloudflarestorage.com"


def test_push_command_targets_r2(tmp_path):
    index = tmp_path / "registry.json"
    index.write_text("{}")
    cmd = push_command(index, "bucket", "https://abc123.r2.cloudflarestorage.com")
    assert cmd[:4] == ["aws", "s3", "cp", str(index)]
    assert "s3://bucket/registry.json" in cmd
    # R2's S3 API rejects aws's default regions; auto is the only sane value.
    assert cmd[cmd.index("--region") + 1] == "auto"
    assert cmd[cmd.index("--endpoint-url") + 1] == "https://abc123.r2.cloudflarestorage.com"
    assert cmd[cmd.index("--content-type") + 1] == "application/json"


def test_push_index_requires_the_file(tmp_path):
    with pytest.raises(RegistryError, match="does not exist"):
        push_index(tmp_path / "nope.json", "bucket", "endpoint", dry_run=True)


def test_push_index_dry_run_returns_the_command(tmp_path):
    index = tmp_path / "registry.json"
    index.write_text("{}")
    cmd = push_index(index, "bucket", "endpoint", dry_run=True)
    assert cmd[0] == "aws"
