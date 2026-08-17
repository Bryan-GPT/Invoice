from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


SHA256 = re.compile(r"^[0-9a-f]{64}$")


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def inside(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        return False


def validate(plan: dict, require_approved: bool) -> list[str]:
    errors: list[str] = []
    if plan.get("version") != 1:
        errors.append("version must be 1")
    if require_approved and plan.get("approved") is not True:
        errors.append("plan is not explicitly approved")

    source_root = Path(plan.get("source_root", "")).resolve()
    destination_root = Path(plan.get("destination_root", "")).resolve()
    if not source_root.is_dir():
        errors.append(f"source_root is not a directory: {source_root}")
    if destination_root.parent == destination_root or destination_root == Path(destination_root.anchor):
        errors.append("destination_root cannot be a drive/filesystem root")

    moves = plan.get("moves")
    if not isinstance(moves, list):
        return errors + ["moves must be an array"]

    sources: set[str] = set()
    destinations: set[str] = set()
    for index, move in enumerate(moves):
        prefix = f"moves[{index}]"
        if not isinstance(move, dict):
            errors.append(f"{prefix} must be an object")
            continue
        source = Path(move.get("source", "")).resolve()
        destination = Path(move.get("destination", "")).resolve()
        expected = str(move.get("sha256", "")).lower()
        if not inside(source, source_root):
            errors.append(f"{prefix}.source is outside source_root: {source}")
        if not inside(destination, destination_root) or destination == destination_root:
            errors.append(f"{prefix}.destination is outside destination_root: {destination}")
        if not source.is_file():
            errors.append(f"{prefix}.source is not a file: {source}")
        if destination.exists():
            errors.append(f"{prefix}.destination already exists: {destination}")
        if str(source).casefold() in sources:
            errors.append(f"duplicate source: {source}")
        if str(destination).casefold() in destinations:
            errors.append(f"duplicate destination: {destination}")
        sources.add(str(source).casefold())
        destinations.add(str(destination).casefold())
        if not SHA256.fullmatch(expected):
            errors.append(f"{prefix}.sha256 must be 64 lowercase hex characters")
        elif source.is_file() and file_hash(source) != expected:
            errors.append(f"{prefix}.sha256 does not match source: {source}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate an approved reimbursement move plan.")
    parser.add_argument("plan", type=Path)
    parser.add_argument("--require-approved", action="store_true")
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    errors = validate(plan, args.require_approved)
    result = {"valid": not errors, "errors": errors, "move_count": len(plan.get("moves", []))}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())

