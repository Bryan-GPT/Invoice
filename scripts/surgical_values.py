from __future__ import annotations

import argparse
import copy
import json
import posixpath
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
NS = f"{{{MAIN}}}"
ET.register_namespace("", MAIN)
ET.register_namespace("r", REL)

IGNORABLE_NAMESPACES = {
    "x14ac": "http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac",
    "xr": "http://schemas.microsoft.com/office/spreadsheetml/2014/revision",
    "xr2": "http://schemas.microsoft.com/office/spreadsheetml/2015/revision2",
    "xr3": "http://schemas.microsoft.com/office/spreadsheetml/2016/revision3",
}


def bind_ignorable_namespaces(xml: bytes) -> bytes:
    """Bind prefixes named by mc:Ignorable after ElementTree serialization."""
    worksheet_start = xml.find(b"<worksheet")
    if worksheet_start < 0:
        raise ValueError("Worksheet root element not found")
    tag_end = xml.find(b">", worksheet_start)
    if tag_end < 0:
        raise ValueError("Worksheet root start tag is incomplete")
    root_tag = xml[worksheet_start:tag_end]
    additions = []
    for prefix, uri in IGNORABLE_NAMESPACES.items():
        marker = f"xmlns:{prefix}=".encode("ascii")
        if marker not in root_tag:
            additions.append(f' xmlns:{prefix}="{uri}"'.encode("utf-8"))
    if not additions:
        return xml
    return xml[:tag_end] + b"".join(additions) + xml[tag_end:]


def sheet_path(archive: zipfile.ZipFile, sheet_name: str) -> str:
    workbook = ET.fromstring(archive.read("xl/workbook.xml"))
    relation_id = None
    for sheet in workbook.findall(f".//{NS}sheet"):
        if sheet.get("name") == sheet_name:
            relation_id = sheet.get(f"{{{REL}}}id")
            break
    if not relation_id:
        raise ValueError(f"Worksheet not found: {sheet_name}")
    relationships = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
    target = None
    for relationship in relationships.findall(f"{{{PKG_REL}}}Relationship"):
        if relationship.get("Id") == relation_id:
            target = relationship.get("Target")
            break
    if not target:
        raise ValueError(f"Worksheet relationship not found: {relation_id}")
    if target.startswith("/"):
        return target.lstrip("/")
    return posixpath.normpath(posixpath.join("xl", target))


def shared_strings(archive: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in archive.namelist():
        return []
    root = ET.fromstring(archive.read("xl/sharedStrings.xml"))
    return ["".join(node.text or "" for node in item.iter(f"{NS}t")) for item in root.findall(f"{NS}si")]


def cells(root: ET.Element) -> dict[str, ET.Element]:
    return {cell.get("r"): cell for cell in root.findall(f".//{NS}c") if cell.get("r")}


def allowed_cells(config: dict) -> set[str]:
    allowed = set(config.get("fields", {}).values())
    for row in range(int(config["row_start"]), int(config["row_end"]) + 1):
        for column in config.get("row_fields", {}).values():
            allowed.add(f"{column}{row}")
    allowed.update(config.get("sanitizer_only_cells", []))
    return allowed - set(config.get("protected_formula_cells", []))


def clear_content(cell: ET.Element) -> None:
    for tag in (f"{NS}v", f"{NS}is"):
        child = cell.find(tag)
        if child is not None:
            cell.remove(child)
    cell.attrib.pop("t", None)


def copy_value(original: ET.Element, staged: ET.Element | None, strings: list[str]) -> None:
    if original.find(f"{NS}f") is not None:
        raise ValueError(f"Allowed value cell unexpectedly contains a formula: {original.get('r')}")
    clear_content(original)
    if staged is None:
        return
    cell_type = staged.get("t")
    value = staged.find(f"{NS}v")
    inline = staged.find(f"{NS}is")
    if cell_type == "s" and value is not None:
        index = int(value.text or "0")
        text = strings[index]
        original.set("t", "inlineStr")
        is_node = ET.SubElement(original, f"{NS}is")
        text_node = ET.SubElement(is_node, f"{NS}t")
        if text != text.strip():
            text_node.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        text_node.text = text
    elif inline is not None:
        original.set("t", "inlineStr")
        original.append(copy.deepcopy(inline))
    elif value is not None:
        if cell_type:
            original.set("t", cell_type)
        original.append(copy.deepcopy(value))


def copy_formula_cache(original: ET.Element, staged: ET.Element | None) -> None:
    formula = original.find(f"{NS}f")
    staged_formula = staged.find(f"{NS}f") if staged is not None else None
    if formula is None or staged_formula is None or (formula.text or "") != (staged_formula.text or ""):
        raise ValueError(f"Formula changed or missing at {original.get('r')}")
    old_value = original.find(f"{NS}v")
    if old_value is not None:
        original.remove(old_value)
    staged_value = staged.find(f"{NS}v")
    if staged_value is not None:
        original.append(copy.deepcopy(staged_value))


def merge(template: Path, staged: Path, output: Path, config_path: Path) -> None:
    config = json.loads(config_path.read_text(encoding="utf-8"))
    with zipfile.ZipFile(template) as template_zip, zipfile.ZipFile(staged) as staged_zip:
        template_sheet_path = sheet_path(template_zip, config["sheet"])
        staged_sheet_path = sheet_path(staged_zip, config["sheet"])
        original_root = ET.fromstring(template_zip.read(template_sheet_path))
        staged_root = ET.fromstring(staged_zip.read(staged_sheet_path))
        original_cells = cells(original_root)
        staged_cells = cells(staged_root)
        strings = shared_strings(staged_zip)

        for address in sorted(allowed_cells(config)):
            if address not in original_cells:
                raise ValueError(f"Template cell missing; refusing structural edit: {address}")
            copy_value(original_cells[address], staged_cells.get(address), strings)
        for address in config.get("protected_formula_cells", []):
            if address not in original_cells:
                raise ValueError(f"Protected formula cell missing: {address}")
            copy_formula_cache(original_cells[address], staged_cells.get(address))

        patched_sheet = bind_ignorable_namespaces(
            ET.tostring(original_root, encoding="utf-8", xml_declaration=True)
        )
        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output, "w") as output_zip:
            for info in template_zip.infolist():
                data = patched_sheet if info.filename == template_sheet_path else template_zip.read(info.filename)
                output_zip.writestr(info, data)


def main() -> int:
    parser = argparse.ArgumentParser(description="Transplant allowed cell values into an original XLSX package.")
    parser.add_argument("template", type=Path)
    parser.add_argument("staged", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("cell_map", type=Path)
    args = parser.parse_args()
    merge(args.template, args.staged, args.output, args.cell_map)
    print(json.dumps({"status": "completed", "output": str(args.output.resolve())}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
