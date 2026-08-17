from __future__ import annotations

import argparse
import copy
import hashlib
import json
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_sheet(data: bytes) -> bytes:
    root = ET.fromstring(data)
    sheet_data = root.find(f"{NS}sheetData")
    if sheet_data is not None:
        for cell in sheet_data.iter(f"{NS}c"):
            cell.attrib.pop("t", None)
            for child_name in (f"{NS}v", f"{NS}is"):
                child = cell.find(child_name)
                if child is not None:
                    cell.remove(child)
        for row in sheet_data.iter(f"{NS}row"):
            for attribute in list(row.attrib):
                if attribute not in {"r", "s", "customFormat", "ht", "customHeight", "hidden", "outlineLevel", "collapsed"}:
                    row.attrib.pop(attribute, None)
    return ET.tostring(root, encoding="utf-8")


def fingerprint(path: Path) -> dict[str, object]:
    result: dict[str, object] = {"path": str(path.resolve()), "entries": {}}
    with zipfile.ZipFile(path) as archive:
        names = sorted(archive.namelist())
        entries: dict[str, str] = {}
        for name in names:
            if name in {"xl/sharedStrings.xml", "xl/calcChain.xml", "docProps/core.xml"}:
                continue
            data = archive.read(name)
            if name.startswith("xl/worksheets/") and name.endswith(".xml"):
                data = normalize_sheet(data)
            entries[name] = digest(data)
        result["entries"] = entries
    return result


def compare(before: Path, after: Path) -> dict[str, object]:
    left = fingerprint(before)["entries"]
    right = fingerprint(after)["entries"]
    all_names = sorted(set(left) | set(right))
    differences = [name for name in all_names if left.get(name) != right.get(name)]
    return {"match": not differences, "differences": differences, "before": str(before.resolve()), "after": str(after.resolve())}


def main() -> int:
    parser = argparse.ArgumentParser(description="Fingerprint XLSX structure/format while ignoring cell values.")
    subparsers = parser.add_subparsers(dest="command", required=True)
    fingerprint_parser = subparsers.add_parser("fingerprint")
    fingerprint_parser.add_argument("xlsx", type=Path)
    compare_parser = subparsers.add_parser("compare")
    compare_parser.add_argument("before", type=Path)
    compare_parser.add_argument("after", type=Path)
    args = parser.parse_args()
    result = fingerprint(args.xlsx) if args.command == "fingerprint" else compare(args.before, args.after)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("match", True) else 1


if __name__ == "__main__":
    raise SystemExit(main())

