from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from pypdf import PdfReader


SUPPORTED = {".pdf", ".ofd", ".jpg", ".jpeg", ".png", ".webp", ".xlsx", ".xls", ".csv", ".docx", ".html", ".htm", ".eml"}
EXCLUDED_DIRS = {"skill-build", "tmp", "outputs", "output", "_待匹配", ".git", ".codex", ".agents"}
CLAIM_FOLDER = re.compile(r"^\d{8}-")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def pdf_text(path: Path) -> tuple[str, str | None]:
    try:
        reader = PdfReader(str(path))
        return "\n".join((page.extract_text() or "") for page in reader.pages), None
    except Exception as exc:  # extraction failure is evidence, not a reason to drop the file
        return "", f"{type(exc).__name__}: {exc}"


def normalize_date(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = re.sub(r"[年/.]", "-", value.strip()).replace("月", "-").replace("日", "")
    for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M", "%Y-%m-%d%H:%M"):
        try:
            return datetime.strptime(cleaned, fmt).strftime("%Y-%m-%d")
        except ValueError:
            pass
    return value.strip()


def first(patterns: list[str], text: str, flags: int = 0) -> str | None:
    for pattern in patterns:
        match = re.search(pattern, text, flags)
        if match:
            return re.sub(r"\s+", " ", match.group(1)).strip()
    return None


def classify(name: str, text: str, suffix: str) -> str:
    compact = re.sub(r"\s+", "", text)
    if "出差" in compact and ("审批编号" in compact or "申请人" in compact) and "审批" in compact:
        return "出差审批表"
    if "电子发票" in compact or "发票号码" in compact:
        return "发票"
    if "宾客水单" in compact or "酒店水单" in name or "水单" in name:
        return "酒店水单"
    if "入住凭证" in compact or "入住证明" in compact or "入住证明" in name:
        return "入住证明"
    if suffix in {".xlsx", ".xls", ".csv"}:
        return "报销表或明细表"
    if suffix == ".ofd":
        return "OFD原始凭证"
    return "其他附件"


def extract_fields(document_type: str, text: str) -> dict[str, object]:
    compact = re.sub(r"[ \t]+", "", text)
    fields: dict[str, object] = {}
    if document_type == "出差审批表":
        fields.update(
            approval_number=first([r"审批编号[:：]\s*([0-9A-Za-z_-]+)"], text),
            applicant=first([r"申请人\s+([^\s]+)"], text),
            department=first([r"申请人部门\s+([^\n]+)"], text),
            purpose=first([r"出差事由\s+([^\n]+)"], text),
            destination=first([r"出差地点\s+(.+?)(?:交通工具|\n)"], text),
            transport=first([r"交通工具\s+([^\n]+)"], text),
            start_date=normalize_date(first([r"开始时间\s+(\d{4}[年/-]\d{1,2}[月/-]\d{1,2}日?(?:\s+\d{1,2}:\d{2})?)"], text)),
            end_date=normalize_date(first([r"结束时间\s+(\d{4}[年/-]\d{1,2}[月/-]\d{1,2}日?(?:\s+\d{1,2}:\d{2})?)"], text)),
            approval_status=first([r"当前审批状态\s+([^\n]+)"], text),
        )
    elif document_type == "发票":
        seller_match = re.search(
            r"福建省安芯投资管理有限责任公司\s*\n91350582MA348KUG6J\s*\n([^\n]+)\s*\n[0-9A-Z]{15,20}",
            text,
            re.I,
        )
        if not seller_match:
            seller_match = re.search(r"福建省安芯投资管理有限责任公司[ \t]+([^\n]+)", text)
        amount_pair = re.search(r"([0-9,]+\.\d{2})\s*[¥￥]\s*([0-9,]+\.\d{2})\s*[¥￥]", text)
        if not amount_pair:
            amount_pair = re.search(r"[¥￥]\s*([0-9,]+\.\d{2})\s*[¥￥]\s*([0-9,]+\.\d{2})", text)
        fields.update(
            invoice_number=first([r"发票号码[:：]\s*([0-9]{8,30})", r"\n([0-9]{20})\n"], text),
            issue_date=normalize_date(first([r"开票日期[:：]\s*(\d{4}年\d{1,2}月\d{1,2}日)", r"(\d{4}年\d{1,2}月\d{1,2}日)"], text)),
            buyer_name=first([r"名称[:：]\s*([^\n]+?)\s+(?:销售方|统一社会信用)", r"(福建省安芯投资管理有限责任公司)"], text),
            buyer_tax_id=first([r"(91350582MA348KUG6J)"], compact, re.I),
            seller_name=seller_match.group(1).strip() if seller_match else None,
            amount_excl_tax=amount_pair.group(1) if amount_pair else None,
            tax_amount=amount_pair.group(2) if amount_pair else None,
            total_amount=first([
                r"([0-9,]+\.\d{2})\s*[¥￥]\s*[零壹贰叁肆伍陆柒捌玖拾佰仟万亿]",
                r"(?:小写)[\s\S]{0,200}?[¥￥]?\s*([0-9,]+\.\d{2})",
                r"[¥￥]\s*([0-9,]+\.\d{2})\s*$"
            ], text, re.M),
            order_number=first([r"(?:订单号|订单编号)[:：]?\s*([0-9A-Za-z_-]{6,})"], text),
        )
    else:
        fields.update(
            order_number=first([r"(?:订单号|订单编号)[:：]?\s*([0-9A-Za-z_-]{6,})"], text),
            guest=first([r"(?:住客姓名|入住人姓名)[:：]?\s*([^\n]+)"], text),
            service_start=normalize_date(first([r"(?:入住时间|入离日期)\s*(\d{4}年\d{1,2}月\d{1,2}日)"], text)),
        )
    return {key: value for key, value in fields.items() if value not in (None, "")}


def iter_files(root: Path, recursive: bool):
    iterator = root.rglob("*") if recursive else root.iterdir()
    for path in iterator:
        if not path.is_file() or path.suffix.lower() not in SUPPORTED:
            continue
        relative_parts = path.relative_to(root).parts[:-1]
        if any(part in EXCLUDED_DIRS or CLAIM_FOLDER.match(part) for part in relative_parts):
            continue
        yield path


def build_inventory(root: Path, recursive: bool) -> dict[str, object]:
    documents = []
    for index, path in enumerate(sorted(iter_files(root, recursive), key=lambda item: str(item).casefold()), start=1):
        text, error = ("", None)
        if path.suffix.lower() == ".pdf":
            text, error = pdf_text(path)
        document_type = classify(path.name, text, path.suffix.lower())
        record = {
            "record_id": f"DOC-{index:04d}",
            "source_path": str(path.resolve()),
            "relative_path": str(path.relative_to(root)),
            "original_name": path.name,
            "extension": path.suffix.lower(),
            "size": path.stat().st_size,
            "modified_time": datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds"),
            "sha256": sha256(path),
            "document_type": document_type,
            "fields": extract_fields(document_type, text),
            "extraction_method": "embedded_pdf_text" if path.suffix.lower() == ".pdf" else "inventory_only",
            "extraction_error": error,
            "requires_visual_review": bool(error) or (path.suffix.lower() in {".ofd", ".jpg", ".jpeg", ".png", ".webp"}),
            "text": text[:30000],
        }
        documents.append(record)
    return {"version": 1, "source_root": str(root.resolve()), "documents": documents}


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a read-only inventory of reimbursement evidence.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--recursive", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    root = args.source.resolve()
    if not root.is_dir():
        parser.error(f"source is not a directory: {root}")
    inventory = build_inventory(root, args.recursive)
    payload = json.dumps(inventory, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(payload, encoding="utf-8")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
