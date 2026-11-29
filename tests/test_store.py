from shotlog_mcp.store import Store, slugify


def test_slugify():
    assert slugify("act 1/ssh?") == "act_1_ssh_"
    assert slugify("") == "shot"


def test_numbering_never_reuses_after_delete(tmp_path):
    s = Store(tmp_path)
    for name in ("a", "b", "c"):
        p = s.next_path(name)
        p.write_bytes(b"x")
        s.register(p, "test")
    (tmp_path / "002_b.png").unlink()
    assert s.next_path("d").name == "004_d.png"


def test_corrupt_manifest_is_backed_up(tmp_path):
    s = Store(tmp_path)
    s.manifest.write_text("{not json")
    assert s.load() == []
    assert list(tmp_path.glob("manifest.corrupt-*.json"))


def test_update_and_export(tmp_path):
    s = Store(tmp_path)
    p = s.next_path("x")
    p.write_bytes(b"x")
    s.register(p, "test")
    e = s.update(p.name, activity="Install", command="ssh -V", result="")
    assert e["activity"] == "Install" and e["result"] == ""
    assert s.update("missing.png", activity="z") is None
    md = s.export_markdown("Lab").read_text()
    assert "## Install" in md and "ssh -V" in md and f"]({p.name})" in md


def _shot(s, name, **caption):
    p = s.next_path(name)
    p.write_bytes(b"x")
    s.register(p, "test", **caption)
    return p


def test_numbering_is_sequential_and_zero_padded(tmp_path):
    s = Store(tmp_path)
    names = [_shot(s, "s").name for _ in range(3)]
    assert names == ["001_s.png", "002_s.png", "003_s.png"]


def test_numbering_continues_from_manifest_even_if_file_missing(tmp_path):
    s = Store(tmp_path)
    _shot(s, "a")
    (tmp_path / "001_a.png").unlink()
    assert s.next_path("b").name == "002_b.png"


def test_numbering_ignores_non_numbered_pngs(tmp_path):
    (tmp_path / "random.png").write_bytes(b"x")
    assert Store(tmp_path).next_path("a").name == "001_a.png"


def test_load_survives_non_list_manifest(tmp_path):
    s = Store(tmp_path)
    s.manifest.write_text('{"a": 1}')
    assert s.load() == []


def test_update_empty_values_do_not_erase(tmp_path):
    s = Store(tmp_path)
    p = _shot(s, "a", activity="keep")
    s.update(p.name, activity="", result="r")
    e = s.load()[0]
    assert e["activity"] == "keep" and e["result"] == "r"


def test_register_extra_fields(tmp_path):
    s = Store(tmp_path)
    p = s.next_path("a")
    e = s.register(p, "remote:h", original="x.png", original_size="5")
    assert e["original"] == "x.png" and s.load()[0]["original_size"] == "5"


def test_export_order_and_skips_missing_files(tmp_path):
    s = Store(tmp_path)
    a = _shot(s, "a", activity="Alpha")
    _shot(s, "b", activity="Beta")
    c = _shot(s, "c", activity="Gamma")
    a.unlink()
    md = s.export_markdown().read_text()
    assert "Alpha" not in md and md.index("Beta") < md.index("Gamma")
    assert c.name in md


def test_export_falls_back_to_filename_heading(tmp_path):
    s = Store(tmp_path)
    p = _shot(s, "plain")
    assert f"## {p.name.replace('_', chr(92) + '_')}" in s.export_markdown().read_text()


def test_export_escapes_special_characters(tmp_path):
    s = Store(tmp_path)
    _shot(s, "a", activity="Use *bold* [x](y) <b>", result="a_b #1 | c")
    md = s.export_markdown("T_1 <x>").read_text()
    assert "# T\\_1 \\<x\\>" in md
    assert "## Use \\*bold\\* \\[x\\](y) \\<b\\>" in md
    assert "a\\_b \\#1 \\| c" in md


def test_export_command_with_backticks_gets_longer_fence(tmp_path):
    s = Store(tmp_path)
    _shot(s, "a", command="echo ```hi```")
    md = s.export_markdown().read_text()
    assert "````\necho ```hi```\n````" in md


def test_export_empty(tmp_path):
    assert Store(tmp_path).export_markdown("Empty").read_text().startswith("# Empty")


def test_env_dir(tmp_path, monkeypatch):
    from shotlog_mcp.store import default_dir
    monkeypatch.setenv("SHOTLOG_DIR", str(tmp_path / "x"))
    assert default_dir() == tmp_path / "x"
