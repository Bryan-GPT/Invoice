import fs from "node:fs/promises";
import path from "node:path";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { FileBlob, SpreadsheetFile } from "@oai/artifact-tool";

const execFileAsync = promisify(execFile);

function parseArgs(argv) {
  const args = {};
  for (let index = 0; index < argv.length; index += 2) {
    const key = argv[index];
    const value = argv[index + 1];
    if (!key?.startsWith("--") || value === undefined) throw new Error(`Invalid argument near ${key ?? "<end>"}`);
    args[key.slice(2)] = value;
  }
  for (const required of ["template", "output", "payload", "cell-map", "preview", "python", "surgical-script"]) {
    if (!args[required]) throw new Error(`Missing --${required}`);
  }
  return args;
}

function parseNdjson(ndjson) {
  return String(ndjson ?? "")
    .split(/\r?\n/)
    .filter(Boolean)
    .map((line) => JSON.parse(line));
}

async function formulaMap(workbook) {
  const inspected = await workbook.inspect({ kind: "formula", maxChars: 30000, options: { maxResults: 500 } });
  return parseNdjson(inspected.ndjson)
    .filter((item) => item.kind === "formula")
    .map(({ sheet, address, formula }) => ({ sheet, address, formula }))
    .sort((a, b) => `${a.sheet}!${a.address}`.localeCompare(`${b.sheet}!${b.address}`));
}

function sameJson(left, right) {
  return JSON.stringify(left) === JSON.stringify(right);
}

const args = parseArgs(process.argv.slice(2));
const config = JSON.parse(await fs.readFile(args["cell-map"], "utf8"));
const payload = JSON.parse(await fs.readFile(args.payload, "utf8"));
const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(args.template));
const sheetOverviewBefore = parseNdjson((await workbook.inspect({ kind: "sheet", include: "id,name", maxChars: 5000 })).ndjson)
  .filter((item) => item.kind === "sheet")
  .map(({ name, index, range }) => ({ name, index, range }));
const formulasBefore = await formulaMap(workbook);
const sheet = workbook.worksheets.getItem(config.sheet);
const protectedCells = new Set(config.protected_formula_cells ?? []);

for (const [field, value] of Object.entries(payload.fields ?? {})) {
  const cell = config.fields[field];
  if (!cell) throw new Error(`Field is not allowed by cell map: ${field}`);
  if (protectedCells.has(cell)) throw new Error(`Protected formula cell cannot be written: ${cell}`);
  if (typeof value === "string" && value.startsWith("=")) throw new Error(`Formula-like value is prohibited for ${field}`);
  sheet.getRange(cell).values = [[value ?? null]];
}

for (const [cell, value] of Object.entries(payload.direct_values ?? {})) {
  if (!(config.sanitizer_only_cells ?? []).includes(cell)) throw new Error(`Direct cell is not sanitizer-allowed: ${cell}`);
  if (typeof value === "string" && value.startsWith("=")) throw new Error(`Formula-like direct value is prohibited for ${cell}`);
  sheet.getRange(cell).values = [[value ?? null]];
}

const rows = payload.rows ?? [];
const capacity = config.row_end - config.row_start + 1;
if (!Array.isArray(rows) || rows.length > capacity) throw new Error(`Detail rows exceed template capacity ${capacity}`);
for (let offset = 0; offset < rows.length; offset += 1) {
  const rowNumber = config.row_start + offset;
  for (const [field, value] of Object.entries(rows[offset])) {
    const column = config.row_fields[field];
    if (!column) throw new Error(`Row field is not allowed by cell map: ${field}`);
    const cell = `${column}${rowNumber}`;
    if (protectedCells.has(cell)) throw new Error(`Protected formula cell cannot be written: ${cell}`);
    if (typeof value === "string" && value.startsWith("=")) throw new Error(`Formula-like value is prohibited for ${field}`);
    sheet.getRange(cell).values = [[value ?? null]];
  }
}

await fs.mkdir(path.dirname(args.output), { recursive: true });
await fs.mkdir(path.dirname(args.preview), { recursive: true });
const stagedOutput = `${args.output}.staged.xlsx`;
const exported = await SpreadsheetFile.exportXlsx(workbook);
await exported.save(stagedOutput);
try {
  await execFileAsync(args.python, [args["surgical-script"], args.template, stagedOutput, args.output, args["cell-map"]], { windowsHide: true });
} finally {
  await fs.unlink(stagedOutput).catch(() => {});
  await fs.unlink(`${stagedOutput}.inspect.ndjson`).catch(() => {});
}

const finalWorkbook = await SpreadsheetFile.importXlsx(await FileBlob.load(args.output));
const sheetOverviewAfter = parseNdjson((await finalWorkbook.inspect({ kind: "sheet", include: "id,name", maxChars: 5000 })).ndjson)
  .filter((item) => item.kind === "sheet")
  .map(({ name, index, range }) => ({ name, index, range }));
const formulasAfter = await formulaMap(finalWorkbook);
if (!sameJson(sheetOverviewBefore, sheetOverviewAfter)) throw new Error("Worksheet structure changed during export");
if (!sameJson(formulasBefore, formulasAfter)) throw new Error("Formula text or locations changed during export");

const errors = await finalWorkbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 300 },
  summary: "final formula error scan",
  maxChars: 5000,
});
const errorRecords = parseNdjson(errors.ndjson).filter((item) => item.kind !== "notice");
if (errorRecords.length) throw new Error(`Formula errors found: ${JSON.stringify(errorRecords)}`);

const preview = await finalWorkbook.render({ sheetName: config.sheet, autoCrop: "all", scale: 2, format: "png" });
await fs.writeFile(args.preview, new Uint8Array(await preview.arrayBuffer()));

console.log(JSON.stringify({
  status: "completed",
  template_type: config.template_type,
  output: path.resolve(args.output),
  preview: path.resolve(args.preview),
  rows_written: rows.length,
  formula_count: formulasAfter.length,
}, null, 2));
