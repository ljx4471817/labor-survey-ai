"""rebuild_all 源选择逻辑单测。

只验证 markdown 源选择与 chunks.jsonl 生成的源过滤，
不启动服务、不写 Chroma/BM25 索引、不做任何提交。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest


def load_rebuild_all():
    path = Path(__file__).resolve().parents[2] / "scripts" / "rebuild_all.py"
    spec = importlib.util.spec_from_file_location("rebuild_all_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def make_tree(root: Path, relative_paths: list[str]) -> None:
    for rel in relative_paths:
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {path.stem}\n\n正文段落。\n", encoding="utf-8")


def test_newer_regulation_replaces_old_and_keeps_other_sources(tmp_path):
    module = load_rebuild_all()
    old_regulation = "劳动力调查制度（2026年定期报表）-定稿.md"
    new_regulation = "2027/劳动力调查制度（2027年定期报表）-修订转换.md"
    other_sources = [
        "劳动力调查及指标讲解.md",
        "四川劳动力调查技能测试题题库2026.md",
    ]
    make_tree(tmp_path, [old_regulation, new_regulation, *other_sources])

    selected = module.select_markdown_sources(tmp_path)

    expected = {tmp_path / new_regulation}
    expected |= {tmp_path / name for name in other_sources}
    assert set(selected) == expected
    # 历史文件保留在磁盘上，只是不参与索引
    assert (tmp_path / old_regulation).exists()


def test_old_regulation_used_when_no_newer_one_exists(tmp_path):
    module = load_rebuild_all()
    files = [
        "劳动力调查制度（2026年定期报表）-定稿.md",
        "劳动力调查及指标讲解.md",
        "四川劳动力调查技能测试题题库2026.md",
    ]
    make_tree(tmp_path, files)

    selected = module.select_markdown_sources(tmp_path)

    assert selected == sorted((tmp_path / name for name in files), key=str)


def test_regenerate_chunks_jsonl_filters_old_regulation(tmp_path):
    module = load_rebuild_all()
    md_root = tmp_path / "markdown"
    make_tree(
        md_root,
        [
            "劳动力调查制度（2026年定期报表）-定稿.md",
            "2027/劳动力调查制度（2027年定期报表）-修订转换.md",
            "劳动力调查及指标讲解.md",
        ],
    )
    chunks_path = tmp_path / "chunks.jsonl"

    chunks = module.regenerate_chunks_jsonl(md_root, chunks_path)

    sources = {chunk["source"] for chunk in chunks}
    assert "劳动力调查制度（2026年定期报表）-定稿.md" not in sources
    assert "劳动力调查制度（2027年定期报表）-修订转换.md" in sources
    assert "劳动力调查及指标讲解.md" in sources
    assert chunks_path.exists()

def test_regenerate_chunks_jsonl_propagates_source_error(tmp_path, monkeypatch):
    module = load_rebuild_all()
    md_root = tmp_path / "markdown"
    make_tree(md_root, ["劳动力调查制度（2027年定期报表）-修订转换.md"])
    chunks_path = tmp_path / "chunks.jsonl"
    chunks_path.write_text("existing\n", encoding="utf-8")

    def fail(_path):
        raise RuntimeError("parse failed")

    monkeypatch.setattr(module, "make_chunks_for_md", fail)

    with pytest.raises(RuntimeError, match="parse failed"):
        module.regenerate_chunks_jsonl(md_root, chunks_path)

    assert chunks_path.read_text(encoding="utf-8") == "existing\n"


def test_same_year_regulation_prefers_final_file(tmp_path):
    module = load_rebuild_all()
    final_file = "2027/劳动力调查制度（2027年定期报表）-定稿.md"
    converted_file = "2027/劳动力调查制度（2027年定期报表）-修订转换.md"
    other_source = "劳动力调查及指标讲解.md"
    make_tree(tmp_path, [final_file, converted_file, other_source])

    selected = module.select_markdown_sources(tmp_path)

    assert tmp_path / final_file in selected
    assert tmp_path / converted_file not in selected
    assert tmp_path / other_source in selected
