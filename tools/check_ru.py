#!/usr/bin/env python3
"""Read Data/Text and Data/Fonts offline. Never print game strings or transfer data."""
import argparse
import json
from pathlib import Path
import re
from fontTools.ttLib import TTFont


def unique(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def audit(data):
    files = sorted((data / "Text").glob("*.json"))
    fonts = sorted((data / "Fonts").glob("*.ttf"))
    errors, warnings, glyphs, count = [], [], set(), 0
    if not files:
        errors.append("No Data/Text/*.json tables")
    if not fonts:
        errors.append("No Data/Fonts/*.ttf fonts")
    for path in files:
        try:
            raw = path.read_bytes()
            if raw.startswith(b"\xef\xbb\xbf"):
                warnings.append(f"{path.name}: UTF-8 BOM")
            table = json.loads(raw.decode("utf-8-sig", "strict"), object_pairs_hook=unique)
            langs = [s.lower().replace("_", "-") for s in table["langs"]]
            if len(langs) != 15:
                warnings.append(f"{path.name}: {len(langs)} languages instead of 15")
            if len(set(langs)) != len(langs) or langs.count("ru") != 1:
                raise ValueError("Missing or repeated language code, expected one ru")
            idx = langs.index("ru")
            if not isinstance(table["rows"], dict) or not table["rows"]:
                raise ValueError("No row dictionary")
            for key, row in table["rows"].items():
                label = f"{path.name}/{key}"
                if not isinstance(row, list) or len(row) != len(langs) or not isinstance(row[idx], str):
                    errors.append(label + ": language count/type mismatch")
                    continue
                count += 1
                value = row[idx]
                value.encode("utf-8", "strict")
                if "\ufffd" in value or "\0" in value:
                    errors.append(label + ": U+FFFD or NUL")
                if not value.strip() and any(row):
                    warnings.append(label + ": empty ru")
                if re.search(r"(?:[ÐÑ][\x80-\xbf]){3,}|(?:[РС][\u0400-\u04ff]){5,}", value):
                    warnings.append(label + ": check encoding")
                glyphs.update(ord(c) for c in value if "\u0400" <= c <= "\u052f" or c in "«»№…")
        except (ValueError, KeyError, TypeError, AttributeError) as err:
            errors.append(f"{path.name}: {err}")
    if not glyphs:
        errors.append("No Cyrillic text to verify")
    missing, coverage = glyphs.copy(), {}
    for path in fonts:
        try:
            with TTFont(path, lazy=True) as f:
                keys = set((f.getBestCmap() or {}).keys())
                coverage[path.name] = len(glyphs & keys)
                missing -= keys
        except Exception as err:
            errors.append(f"{path.name}: {err}")
    if missing:
        errors.append("Uncovered characters: " + " ".join(f"U+{c:04X}" for c in sorted(missing)))
    if coverage and max(coverage.values()) < len(glyphs):
        warnings.append("No single font covers all required glyphs. Verify the fallback chain in the player.")
    return {"tables": len(files), "rows": count, "required_codepoints": len(glyphs), "covered_by_font": coverage,
            "error_count": len(errors), "warning_count": len(warnings), "errors": errors[:40], "warnings": warnings[:40]}


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("data", type=Path, help="Local Data directory inside the imported pack")
    result = audit(cmd.parse_args().data)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    raise SystemExit(1 if result["error_count"] else 0)

