from pathlib import Path

import pytest

from scripts.bump_version import next_version, prepare_bump


@pytest.mark.parametrize("kind,expected", [("patch", "1.0.3"), ("minor", "1.1.0"), ("major", "2.0.0")])
def test_next_version(kind, expected):
    assert next_version("1.0.2", kind) == expected


@pytest.mark.parametrize("version", ["1.0", "v1.0.2", "01.0.2", "1.0.2-dev", "1.0.1000000"])
def test_invalid_version(version):
    with pytest.raises(ValueError):
        next_version(version, "patch")


def fixture(root):
    (root / "core").mkdir()
    version = root / "core/VERSION"
    log = root / "CHANGELOG.md"
    version.write_text("1.0.2\n")
    log.write_text("# Changelog\n\n## Unreleased\n- Useful change.\n\n## 1.0.2\n- Old change.\n")
    return version, log


def test_preview_then_apply(tmp_path):
    version, log = fixture(tmp_path)
    before = version.read_bytes(), log.read_bytes()
    assert prepare_bump(tmp_path, "patch") == ("1.0.2", "1.0.3")
    assert (version.read_bytes(), log.read_bytes()) == before
    assert prepare_bump(tmp_path, "patch", apply=True) == ("1.0.2", "1.0.3")
    assert version.read_text() == "1.0.3\n"
    assert log.read_text() == "# Changelog\n\n## 1.0.3\n- Useful change.\n\n## 1.0.2\n- Old change.\n"
    with pytest.raises(ValueError):
        prepare_bump(tmp_path, "patch", apply=True)


@pytest.mark.parametrize("replacement", ["## 1.0.3\n- Useful change.", "## Unreleased\n", "## Unreleased\n- \n", "## Unreleased\n- Good.\n\n## 1.0.3\n- Duplicate."])
def test_invalid_notes_no_writes(tmp_path, replacement):
    version, log = fixture(tmp_path)
    log.write_text(log.read_text().replace("## Unreleased\n- Useful change.", replacement))
    before = version.read_bytes(), log.read_bytes()
    with pytest.raises(ValueError):
        prepare_bump(tmp_path, "patch", apply=True)
    assert (version.read_bytes(), log.read_bytes()) == before


def test_mismatched_current_version(tmp_path):
    version, log = fixture(tmp_path)
    version.write_text("1.0.1\n")
    with pytest.raises(ValueError):
        prepare_bump(tmp_path, "minor", apply=True)
    assert version.read_text() == "1.0.1\n"
    assert "## Unreleased" in log.read_text()
