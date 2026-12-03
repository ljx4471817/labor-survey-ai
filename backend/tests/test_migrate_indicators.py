import importlib.util
import json
import subprocess
import sys
from pathlib import Path


def load_module():
    path = Path(__file__).resolve().parents[2] / "scripts" / "migrate_indicators.py"
    spec = importlib.util.spec_from_file_location("migrate_indicators_under_test", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def test_body_text_replacement_is_atomic_for_rename_chain():
    module = load_module()
    faq = [
        {
            "id": "001",
            "source": "system F31 / 问题31",
            "question": "F31?",
            "answer": "answer F31",
            "keywords": ["F31"],
            "indicators": ["F31"],
        },
        {
            "id": "002",
            "source": "system F30 / 问题30",
            "question": "F30?",
            "answer": "answer F30",
            "keywords": ["F30"],
            "indicators": ["F30"],
        },
    ]
    catalog = {
        "modules": {
            "no_work": {"F28": {}, "F29": {}, "F30": {}, "F31": {}},
        }
    }
    mmap = {
        "renamed": {"F31": "F30", "F30": "F29", "F29": "F28"},
        "removed": [],
        "added": [],
    }

    stats, _ = module.migrate_faq(faq, mmap, catalog)

    assert faq[0]["indicators"] == ["F30"]
    assert faq[0]["source"] == "system F30 / 问题30"
    assert faq[0]["question"] == "F30?"
    assert faq[0]["answer"] == "answer F30"
    assert faq[0]["keywords"] == ["F30"]
    assert faq[1]["indicators"] == ["F29"]
    assert faq[1]["source"] == "system F29 / 问题29"
    assert stats["errors"] == []


def test_catalog_rename_chain_is_atomic(tmp_path, monkeypatch):
    module = load_module()
    faq_path = tmp_path / "faq.json"
    eval_path = tmp_path / "eval.json"
    catalog_path = tmp_path / "catalog.json"
    map_path = tmp_path / "map.json"

    write_json(faq_path, [])
    write_json(eval_path, [])
    write_json(
        catalog_path,
        {
            "version": "2026",
            "last_updated": "2026-01-01",
            "modules": {
                "no_work": {
                    "F28": {"description": "old28"},
                    "F29": {"description": "old29"},
                    "F30": {"description": "old30"},
                    "F31": {"description": "old31"},
                }
            },
        },
    )
    write_json(
        map_path,
        {
            "target_version": "2027",
            "date": "2026-11-04",
            "renamed": {"F31": "F30", "F30": "F29", "F29": "F28"},
            "removed": [],
            "added": [],
        },
    )

    monkeypatch.setattr(module, "FAQ_PATH", faq_path)
    monkeypatch.setattr(module, "EVAL_PATH", eval_path)
    monkeypatch.setattr(module, "CATALOG_PATH", catalog_path)
    module.migrate(str(map_path), dry_run=False)

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    indicators = catalog["modules"]["no_work"]
    assert indicators["F30"]["description"] == "old31"
    assert indicators["F29"]["description"] == "old30"
    assert indicators["F28"]["description"] == "old29"
    assert "F31" not in indicators


def test_removed_then_renamed_then_added_catalog_order(tmp_path, monkeypatch):
    module = load_module()
    faq_path = tmp_path / "faq.json"
    eval_path = tmp_path / "eval.json"
    catalog_path = tmp_path / "catalog.json"
    map_path = tmp_path / "map.json"

    write_json(
        faq_path,
        [
            {
                "id": "001",
                "indicators": ["F25"],
                "source": "old",
                "question": "old",
                "answer": "old",
                "keywords": ["old"],
            }
        ],
    )
    write_json(eval_path, [])
    write_json(
        catalog_path,
        {
            "version": "2026",
            "last_updated": "2026-01-01",
            "modules": {
                "工作情况": {
                    "F25": {"description": "old_middleman"},
                    "F27": {"description": "old_income"},
                }
            },
        },
    )
    write_json(
        map_path,
        {
            "target_version": "2027",
            "date": "2026-11-04",
            "renamed": {"F27": "F25"},
            "removed": ["F25"],
            "added": [{"code": "F27", "description": "new_task_rule", "type": "单选"}],
        },
    )

    monkeypatch.setattr(module, "FAQ_PATH", faq_path)
    monkeypatch.setattr(module, "EVAL_PATH", eval_path)
    monkeypatch.setattr(module, "CATALOG_PATH", catalog_path)
    module.migrate(str(map_path), dry_run=False)

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    indicators = catalog["modules"]["工作情况"]
    assert indicators["F25"]["description"] == "old_income"
    assert indicators["F27"]["description"] == "new_task_rule"
    assert indicators["F27"].get("_new_in_version") == "2027"

def test_validate_accepts_new_renumber_target():
    module = load_module()
    catalog = {"modules": {"无工作情况": {"F31.1": {}}}}
    mmap = {"renamed": {"F31.1": "F30.1"}}

    assert module.validate_migration_map(mmap, catalog) == []

def test_migrate_faq_accepts_new_renumber_target():
    module = load_module()
    faq = [
        {
            "id": "001",
            "indicators": ["F31.1"],
            "source": "old",
            "question": "old",
            "answer": "old",
            "keywords": ["old"],
        }
    ]
    catalog = {"modules": {"无工作情况": {"F31.1": {}}}}
    mmap = {"renamed": {"F31.1": "F30.1"}}

    stats, _ = module.migrate_faq(faq, mmap, catalog)

    assert stats["errors"] == []
    assert faq[0]["indicators"] == ["F30.1"]

def test_text_replacement_handles_chinese_adjacency():
    module = load_module()
    faq = [
        {
            "id": "001",
            "source": "F31经营收入；问题31您；F31.1状态；问题31.1之后",
            "question": "F31相关问题？",
            "answer": "答案引用F31和F31.1。",
            "keywords": ["F31", "F31.1"],
            "indicators": ["F31", "F31.1"],
        }
    ]
    catalog = {
        "modules": {
            "无工作情况": {
                "F29": {},
                "F30": {},
                "F30.1": {},
                "F31": {},
                "F31.1": {},
            }
        }
    }
    mmap = {
        "renamed": {
            "F31": "F30",
            "F30": "F29",
            "F31.1": "F30.1",
        }
    }

    stats, _ = module.migrate_faq(faq, mmap, catalog)

    assert stats["errors"] == []
    assert faq[0]["source"] == "F30经营收入；问题30您；F30.1状态；问题30.1之后"
    assert faq[0]["question"] == "F30相关问题？"
    assert faq[0]["answer"] == "答案引用F30和F30.1。"
    assert faq[0]["keywords"] == ["F30", "F30.1"]
    assert faq[0]["indicators"] == ["F30", "F30.1"]

def test_validation_error_exits_nonzero_for_dry_run_and_write(tmp_path):
    module = load_module()
    map_path = tmp_path / "invalid-map.json"
    write_json(
        map_path,
        {
            "target_version": "2027",
            "date": "2026-11-04",
            "renamed": {},
            "removed": ["F999999"],
            "added": [],
        },
    )

    script_path = Path(module.__file__)
    for extra_args in ([], ["--write"]):
        result = subprocess.run(
            [sys.executable, str(script_path), str(map_path), *extra_args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

        assert result.returncode == 1
        assert "Migration map validation errors" in result.stdout
        assert "removed 'F999999' not in current catalog" in result.stdout


def test_migrate_eval_replaces_nonempty_question_and_source_section():
    module = load_module()
    evals = [
        {
            "id": "001",
            "question": "F31相关问题怎么填？",
            "expected_source_section": "F31指标讲解 / 问题31",
        }
    ]
    mmap = {"renamed": {"F31": "F30"}}

    stats = module.migrate_eval(evals, mmap)

    assert stats == {"eval_body_replaces": 2}
    assert evals[0]["question"] == "F30相关问题怎么填？"
    assert evals[0]["expected_source_section"] == "F30指标讲解 / 问题30"

def test_faq_validation_error_returns_nonzero_and_does_not_write(tmp_path, monkeypatch):
    module = load_module()
    faq_path = tmp_path / "faq.json"
    eval_path = tmp_path / "eval.json"
    catalog_path = tmp_path / "catalog.json"
    map_path = tmp_path / "map.json"

    original_faq = [
        {
            "id": "001",
            "source": "old",
            "question": "old?",
            "answer": "old answer",
            "keywords": ["old"],
            "indicators": ["F999"],
        }
    ]
    write_json(faq_path, original_faq)
    write_json(eval_path, [])
    write_json(
        catalog_path,
        {
            "version": "2026",
            "last_updated": "2026-01-01",
            "modules": {"work": {"F10": {"description": "ok"}}},
        },
    )
    write_json(
        map_path,
        {
            "target_version": "2027",
            "date": "2026-11-04",
            "renamed": {},
            "removed": [],
            "added": [],
        },
    )

    monkeypatch.setattr(module, "FAQ_PATH", faq_path)
    monkeypatch.setattr(module, "EVAL_PATH", eval_path)
    monkeypatch.setattr(module, "CATALOG_PATH", catalog_path)

    status = module.migrate(str(map_path), dry_run=False)

    assert status == 1
    assert json.loads(faq_path.read_text(encoding="utf-8")) == original_faq


def test_added_indicator_uses_optional_module(tmp_path, monkeypatch):
    module = load_module()
    faq_path = tmp_path / "faq.json"
    eval_path = tmp_path / "eval.json"
    catalog_path = tmp_path / "catalog.json"
    map_path = tmp_path / "map.json"

    write_json(faq_path, [])
    write_json(eval_path, [])
    write_json(
        catalog_path,
        {
            "version": "2026",
            "last_updated": "2026-01-01",
            "modules": {
                "住户信息": {"H1": {"description": "existing"}},
                "工作情况": {"F10": {"description": "existing"}},
            },
        },
    )
    write_json(
        map_path,
        {
            "target_version": "2027",
            "date": "2026-11-04",
            "renamed": {},
            "removed": [],
            "added": [
                {
                    "code": "H9",
                    "description": "new household indicator",
                    "type": "数值",
                    "module": "住户信息",
                }
            ],
        },
    )

    monkeypatch.setattr(module, "FAQ_PATH", faq_path)
    monkeypatch.setattr(module, "EVAL_PATH", eval_path)
    monkeypatch.setattr(module, "CATALOG_PATH", catalog_path)

    status = module.migrate(str(map_path), dry_run=False)

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    assert status == 0
    assert "H9" in catalog["modules"]["住户信息"]
    assert "H9" not in catalog["modules"]["工作情况"]


def test_added_indicator_rejects_unknown_module():
    module = load_module()
    catalog = {"modules": {"工作情况": {"F10": {"description": "existing"}}}}
    mmap = {
        "renamed": {},
        "removed": [],
        "added": [
            {
                "code": "H9",
                "description": "new",
                "type": "数值",
                "module": "不存在的模块",
            }
        ],
    }

    errors = module.validate_migration_map(mmap, catalog)

    assert any("module '不存在的模块' does not exist" in error for error in errors)
