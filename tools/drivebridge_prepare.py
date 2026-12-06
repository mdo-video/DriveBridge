#!/usr/bin/env python3
"""Apply a minimal, isolated DriveBridge identity to the pinned receiver."""
import argparse
import re
from pathlib import Path
OLD_ID = "com.andrerinas.headunitrevived"
NEW_ID = "it.mdovideo.drivebridge"

def replace_one(text, pattern, replacement):
    result, count = re.subn(pattern, replacement, text, count=1, flags=re.M)
    if count != 1:
        raise ValueError(f"Expected setting not found: {pattern}")
    return result

def prepare(root):
    gradle = root / "app/build.gradle.kts"
    source = gradle.read_text(encoding="utf-8")
    source = replace_one(source, r'^([ \t]*applicationId\s*=\s*)"(?:com\.andrerinas\.headunitrevived|it\.mdovideo\.drivebridge)"', rf'\g<1>"{NEW_ID}"')
    source = replace_one(source, r'^([ \t]*minSdk\s*=\s*)\d+', r'\g<1>26')
    source = re.sub(r'^([ \t]*minSdk\s*=\s*)(?:16|21)\b', r'\g<1>26', source, flags=re.M)
    source = replace_one(source, r'^([ \t]*versionName\s*=\s*)"[^"\n]+"', r'\g<1>"0.1.0-alpha01"')
    source = replace_one(source, r'^([ \t]*versionCode\s*=\s*)\d+', r'\g<1>1')
    gradle.write_text(source, encoding="utf-8")
    for path in (root / "app/src/main/res").glob("values*/strings.xml"):
        original = path.read_text(encoding="utf-8")
        updated = re.sub(r'(<string\s+name="(?:title|app_name)"[^>]*>)[^<]*(</string>)', r'\g<1>DriveBridge\2', original)
        if updated != original:
            path.write_text(updated, encoding="utf-8")
    for path in (root / "app/src").rglob("*"):
        if path.is_file() and path.suffix in {".xml", ".kt", ".java"}:
            original = path.read_text(encoding="utf-8")
            updated = original.replace(OLD_ID + ".permission.", NEW_ID + ".permission.")
            if updated != original:
                path.write_text(updated, encoding="utf-8")
    assert NEW_ID in gradle.read_text(encoding="utf-8")
    print("DriveBridge identity applied; original receiver protocol preserved.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    prepare(parser.parse_args().checkout)
