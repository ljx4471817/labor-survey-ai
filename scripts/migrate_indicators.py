"""
Migrate FAQ indicators when the survey system document changes.

Reads a migration_map.json that defines:
  - renamed: {"F10": "F11", ...}   old -> new indicator codes
  - removed: ["F42", ...]          deleted indicators
  - added: [{"code": "F99", ...}]  new indicators

Workflow:
  1. Update indicators field (one hop per old code)
  2. Atomically replace F-patterns and question numbers in text fields
  3. Flag entries with removed indicators for manual review
  4. Validate all indicator codes against indicator_catalog.json
  5. Generate affected-entries report

Usage:
  python scripts/migrate_indicators.py migration_map.json           # dry-run
  python scripts/migrate_indicators.py migration_map.json --write   # apply
"""

import json
import re
import sys
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent.parent
FAQ_PATH = ROOT / "knowledge-base" / "qa" / "faq.json"
EVAL_PATH = ROOT / "knowledge-base" / "qa" / "eval_set.json"
CATALOG_PATH = ROOT / "knowledge-base" / "indicator_catalog.json"


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _alternation(keys) -> str:
    return "|".join(re.escape(key) for key in sorted(keys, key=len, reverse=True))


def replace_renamed_text(text: str, renamed: dict) -> str:
    """Replace old codes/question numbers once, avoiding rename-chain cascades."""
    if not text or not renamed:
        return text

    code_keys = list(renamed)
    code_pattern = re.compile(r"(?<![A-Za-z0-9])(?:%s)(?![A-Za-z0-9]|\.\d)" % _alternation(code_keys))
    text = code_pattern.sub(lambda match: renamed[match.group(0)], text)

    question_pairs = {}
    for old_code, new_code in renamed.items():
        if not old_code.startswith("F"):
            continue
        new_num = new_code[1:] if new_code.startswith("F") else new_code
        question_pairs[old_code[1:]] = new_num
    if question_pairs:
        question_pattern = re.compile(
            r"(问题\s*)(?:%s)(?!\d|\.\d)" % _alternation(question_pairs)
        )
        text = question_pattern.sub(
            lambda match: match.group(1) + question_pairs[match.group(0)[len(match.group(1)) :]],
            text,
        )
    return text


def migrate_faq(faq: list, mmap: dict, catalog: dict) -> tuple[dict, dict]:
    """Migrate indicators in FAQ entries. Returns stats and affected IDs."""
    renamed = mmap.get("renamed", {})
    removed = set(mmap.get("removed", []))
    all_catalog_codes = set()
    for mod in catalog["modules"].values():
        all_catalog_codes.update(mod.keys())
    valid_indicator_codes = set(all_catalog_codes)
    valid_indicator_codes.update(renamed.values())
    valid_indicator_codes.update(item.get("code") for item in mmap.get("added", []))

    stats = {
        "renamed_entries": 0,
        "removed_flags": 0,
        "body_replaces": 0,
        "errors": [],
    }
    affected_ids = defaultdict(list)

    for entry in faq:
        indicators = entry.get("indicators", [])
        if not indicators:
            continue

        new_indicators = []
        entry_changed = False

        for code in indicators:
            if code in renamed:
                new_code = renamed[code]
                new_indicators.append(new_code)
                entry_changed = True
                affected_ids[f"renamed: {code}→{new_code}"].append(entry["id"])
            elif code in removed:
                entry["_indicators_removed"] = True
                stats["removed_flags"] += 1
                affected_ids[f"removed: {code}"].append(entry["id"])
                new_indicators.append(code)
            else:
                new_indicators.append(code)

        if entry_changed:
            entry["indicators"] = sorted(set(new_indicators))
            stats["renamed_entries"] += 1

        for code in entry.get("indicators", []):
            if code not in valid_indicator_codes:
                stats["errors"].append(f"[{entry['id']}] indicator {code} not in catalog")

    for entry in faq:
        for field in ("source", "question", "answer"):
            if field not in entry:
                continue
            migrated = replace_renamed_text(entry[field], renamed)
            if migrated != entry[field]:
                entry[field] = migrated
                stats["body_replaces"] += 1
        if "keywords" in entry:
            for i, keyword in enumerate(entry["keywords"]):
                migrated = replace_renamed_text(keyword, renamed)
                if migrated != keyword:
                    entry["keywords"][i] = migrated
                    stats["body_replaces"] += 1

    for entry in faq:
        if "_indicators_review" in entry and entry.get("indicators"):
            del entry["_indicators_review"]

    return stats, affected_ids


def migrate_eval(evals: list, mmap: dict) -> dict:
    """Migrate indicator references in eval set."""
    renamed = mmap.get("renamed", {})
    stats = {"eval_body_replaces": 0}

    for item in evals:
        for field in ("question", "expected_source_section"):
            if field not in item:
                continue
            migrated = replace_renamed_text(item[field], renamed)
            if migrated != item[field]:
                item[field] = migrated
                stats["eval_body_replaces"] += 1
    return stats


def validate_migration_map(mmap: dict, catalog: dict) -> list:
    """Check migration map for common mistakes."""
    errors = []
    all_catalog_codes = set()
    for mod in catalog["modules"].values():
        all_catalog_codes.update(mod.keys())

    for old_code in mmap.get("renamed", {}):
        if old_code not in all_catalog_codes:
            errors.append(f"renamed key '{old_code}' not in current catalog (typo or already removed?)")
    code_pattern = re.compile(r"^[FH]\d+(?:\.\d+)?$")
    for new_code in mmap.get("renamed", {}).values():
        # A rename target may be a newly numbered code that does not exist yet.
        if not code_pattern.fullmatch(new_code):
            errors.append(f"renamed target '{new_code}' is not a valid F/H indicator code")
    for code in mmap.get("removed", []):
        if code not in all_catalog_codes:
            errors.append(f"removed '{code}' not in current catalog")

    module_names = set(catalog["modules"])
    for added in mmap.get("added", []):
        code = str(added.get("code", ""))
        if not code_pattern.fullmatch(code):
            errors.append(f"added code '{code}' is not a valid F/H indicator code")
        module_name = added.get("module", "工作情况")
        if module_name not in module_names:
            errors.append(f"added '{code}' module '{module_name}' does not exist")
    return errors


def apply_catalog_changes(catalog: dict, mmap: dict) -> None:
    """Apply removals, rename chains, and additions without intermediate collisions."""
    for code in mmap.get("removed", []):
        for indicators in catalog["modules"].values():
            if code in indicators:
                del indicators[code]
                break

    moves = []
    for mod_name, indicators in catalog["modules"].items():
        for old_code, new_code in mmap.get("renamed", {}).items():
            if old_code in indicators:
                moves.append((mod_name, new_code, indicators.pop(old_code)))
    for mod_name, new_code, value in moves:
        catalog["modules"][mod_name][new_code] = value

    for added in mmap.get("added", []):
        module_name = added.get("module", "工作情况")
        catalog["modules"][module_name][added["code"]] = {
            "description": added.get("description", ""),
            "type": added.get("type", "单选"),
            "_new_in_version": mmap.get("target_version", "unknown"),
        }

    catalog["last_updated"] = mmap.get("date", catalog.get("last_updated", ""))
    catalog["version"] = mmap.get("target_version", catalog["version"])
    catalog["total_indicators"] = sum(len(mod) for mod in catalog["modules"].values())


def migrate(migration_map_path: str, dry_run: bool = True) -> int:
    """Run migration validation/apply and return a process-style status code."""
    mmap = load_json(migration_map_path)
    catalog = load_json(CATALOG_PATH)
    faq = load_json(FAQ_PATH)
    evals = load_json(EVAL_PATH)

    errors = validate_migration_map(mmap, catalog)
    if errors:
        print("=== Migration map validation errors ===")
        for error in errors:
            print(f"  ERROR: {error}")
        if dry_run:
            print("Fix these before running with --write.")
        else:
            print("No files were written. Fix the migration map and retry.")
        return 1

    faq_stats, affected_ids = migrate_faq(faq, mmap, catalog)
    eval_stats = migrate_eval(evals, mmap)
    apply_catalog_changes(catalog, mmap)

    print("=== Migration Report ===")
    print(f"Renamed entries:  {faq_stats['renamed_entries']}")
    print(f"Removed flags:    {faq_stats['removed_flags']}")
    print(f"Body text fixes:  {faq_stats['body_replaces']}")
    print(f"Eval text fixes:  {eval_stats['eval_body_replaces']}")
    print()

    if faq_stats["errors"]:
        print("Validation errors:")
        for error in faq_stats["errors"]:
            print(f"  {error}")
        print()

    for change_type, ids in sorted(affected_ids.items()):
        suffix = f", {', '.join(ids[:10])}{'...' if len(ids) > 10 else ''}"
        print(f"{change_type}: {len(ids)} entries ({suffix})")

    if faq_stats["removed_flags"] > 0:
        print(
            f"\n{faq_stats['removed_flags']} entries tagged with _indicators_removed — "
            "open faq.json and search for this key to review them."
        )

    if faq_stats["errors"]:
        print("\nNo files were written due to validation errors.")
        return 1

    if dry_run:
        print("\n[Dry run — no changes written. Use --write to apply.]")
    else:
        with open(FAQ_PATH, "w", encoding="utf-8") as f:
            json.dump(faq, f, ensure_ascii=False, indent=2)
        with open(EVAL_PATH, "w", encoding="utf-8") as f:
            json.dump(evals, f, ensure_ascii=False, indent=2)
        with open(CATALOG_PATH, "w", encoding="utf-8") as f:
            json.dump(catalog, f, ensure_ascii=False, indent=2)
        print(f"\nWritten: {FAQ_PATH}, {EVAL_PATH}, {CATALOG_PATH}")

    return 0


def main(argv=None) -> int:
    """CLI entry point returning a nonzero status on validation failure."""
    args = sys.argv[1:] if argv is None else list(argv)
    if not args:
        print("Usage: python scripts/migrate_indicators.py <migration_map.json> [--write]")
        return 1
    migration_map_path = args[0]
    dry_run = "--write" not in args
    return migrate(migration_map_path, dry_run=dry_run)


if __name__ == "__main__":
    sys.exit(main())