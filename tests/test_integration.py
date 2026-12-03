from pathlib import Path

from tig_rebasing.integration import saved_options, write_installation_config


def test_permanent_config_never_sources_the_user_config_back(tmp_path: Path) -> None:
    write_installation_config(tmp_path)
    config = (tmp_path / "tigrc").read_text()
    assert "source ~/.tigrc" not in config
    assert "TIGRC_USER" not in config
    assert "color main-other yellow default bold" in config
    assert (tmp_path / "scripts/fixup-main.tig").is_file()


def test_saved_options_restore_refresh_and_display_order(tmp_path: Path) -> None:
    (tmp_path / "options").write_text("set refresh-mode = periodic\nset commit-order = reverse\n")
    assert saved_options(tmp_path)
    assert not (tmp_path / "options").exists()
    assert (tmp_path / "restore-options.tigrc").read_text() == "set refresh-mode = periodic\n"
