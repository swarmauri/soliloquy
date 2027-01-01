"""Regression tests for release phase remote_ops scoping (issue #4)."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from soliloquy.phases.release import run_release


def _write_pyproject(pkg_dir: Path, name: str) -> Path:
    pkg_dir.mkdir(parents=True, exist_ok=True)
    path = pkg_dir / "pyproject.toml"
    path.write_text(
        f'[tool.poetry]\nname = "{name}"\nversion = "0.1.0"\n\n'
        "[tool.poetry.dependencies]\npython = \"^3.10\"\n",
        encoding="utf-8",
    )
    return path


def test_release_each_mode_runs_remote_ops_only_on_detected_packages(tmp_path: Path) -> None:
    """remote_ops should only run on packages detected from the monorepo toml, not the entire tmp repo."""
    mono_dir = tmp_path / "mono"
    mono_dir.mkdir()
    mono_pyproject = mono_dir / "pyproject.toml"
    mono_pyproject.write_text(
        '[tool.poetry]\nname = "mono"\nversion = "0.1.0"\npackage-mode = false\n',
        encoding="utf-8",
    )

    git_temp_dir = tmp_path / "mono_test_tmp"
    declared_pkg = git_temp_dir / "main_clone" / "pkgs" / "declared_pkg"
    undeclared_pkg = git_temp_dir / "main_clone" / "pkgs" / "undeclared_pkg"
    declared_toml = _write_pyproject(declared_pkg, "declared-pkg")
    undeclared_toml = _write_pyproject(undeclared_pkg, "undeclared-pkg")

    args = SimpleNamespace(
        file=str(mono_pyproject),
        directory=None,
        recursive=False,
        test_mode="each",
        publish_password="dummy",
    )

    fake_validate_result = {
        "success": True,
        "details": [
            {"directory": str(declared_pkg), "success": True, "exit_code": 0},
        ],
        "git_temp_dir": str(git_temp_dir),
    }

    updated_files: list[str] = []

    def fake_update(file_path: str) -> dict:
        updated_files.append(str(Path(file_path).resolve()))
        return {"success": True, "error": None}

    with (
        patch("soliloquy.phases.release.run_validate", return_value=fake_validate_result),
        patch("soliloquy.ops.remote_ops.update_pyproject_with_versions", side_effect=fake_update),
        patch("soliloquy.phases.release.run_command", return_value=0),
    ):
        run_release(args)

    assert str(declared_toml.resolve()) in updated_files
    assert str(undeclared_toml.resolve()) not in updated_files
    assert len(updated_files) == 1


def test_release_each_mode_skips_local_packages_outside_git_temp_dir(tmp_path: Path) -> None:
    """Local packages outside git_temp_dir should not be modified by remote_ops."""
    mono_dir = tmp_path / "mono"
    mono_dir.mkdir()
    mono_pyproject = mono_dir / "pyproject.toml"
    mono_pyproject.write_text(
        '[tool.poetry]\nname = "mono"\nversion = "0.1.0"\npackage-mode = false\n',
        encoding="utf-8",
    )

    local_pkg = mono_dir / "local_pkg"
    local_toml = _write_pyproject(local_pkg, "local-pkg")

    git_temp_dir = tmp_path / "mono_test_tmp"
    declared_pkg = git_temp_dir / "main_clone" / "pkgs" / "declared_pkg"
    declared_toml = _write_pyproject(declared_pkg, "declared-pkg")

    args = SimpleNamespace(
        file=str(mono_pyproject),
        directory=None,
        recursive=False,
        test_mode="each",
        publish_password="dummy",
    )

    fake_validate_result = {
        "success": True,
        "details": [
            {"directory": str(local_pkg), "success": True, "exit_code": 0},
            {"directory": str(declared_pkg), "success": True, "exit_code": 0},
        ],
        "git_temp_dir": str(git_temp_dir),
    }

    updated_files: list[str] = []

    def fake_update(file_path: str) -> dict:
        updated_files.append(str(Path(file_path).resolve()))
        return {"success": True, "error": None}

    with (
        patch("soliloquy.phases.release.run_validate", return_value=fake_validate_result),
        patch("soliloquy.ops.remote_ops.update_pyproject_with_versions", side_effect=fake_update),
        patch("soliloquy.phases.release.run_command", return_value=0),
    ):
        run_release(args)

    assert updated_files == [str(declared_toml.resolve())]
    assert str(local_toml.resolve()) not in updated_files
