---
name: cn-reimbursement-organizer
description: Organize Chinese reimbursement materials into approval-led travel claims or one-invoice-per-matter claims, defaulting the claimant to 白冰 unless the user explicitly says otherwise. Includes reading approved travel requests, VAT invoices in PDF/OFD, hotel folios and stay certificates, previewing collision-safe file moves, and filling the supplied Excel claim templates without changing their formatting or structure. Use when Codex needs to sort Chinese travel or matter reimbursement files, match invoices to approvals, create one folder per claim, or populate the matching reimbursement form.
---

# Chinese Reimbursement Organizer

Build each reimbursement folder from source evidence, never from filename guesses alone. Work in two phases: read-only analysis and mapping approval first; file moves and workbook creation only after the user approves the exact mapping.

## Required resources

- Read [references/workflow-rules.md](references/workflow-rules.md) for classification, matching, naming, duplicate, and exception rules.
- Read [references/travel-field-map.md](references/travel-field-map.md) and [references/travel-cell-map.json](references/travel-cell-map.json) for travel claims.
- Read [references/matter-field-map.md](references/matter-field-map.md) and [references/matter-cell-map.json](references/matter-cell-map.json) for matter claims.
- Read [references/plan-schema.md](references/plan-schema.md) before proposing or executing file moves.
- Use the installed PDF and Spreadsheets skills for source reading, workbook authoring, rendering, and verification.

## Non-negotiable safety rules

- Do not upload invoice, tax, identity, account, or approval data to external services.
- Do not move, rename, or create claim folders before the user approves a source-to-destination preview.
- The user has chosen moves rather than copies. Resolve and validate every absolute source and destination first, prevent overwrites, hash before and after, and rollback completed moves if any move fails.
- Keep native OFD files. A PDF/OFD pair for one invoice is retained as two files but counted once.
- Default every submitted invoice and supporting document to claimant `白冰` unless the user explicitly names another claimant or requests an allocation. Multiple guest, traveler, diner, or attendee names do not change this default and do not by themselves block processing.
- Do not split or duplicate an amount across approvals. Evidence that could belong to multiple approval matters still goes to `_待匹配` until the matter is resolved.
- Do not infer reimbursement eligibility, deductible tax, company policy, bank data, or approval authority without evidence or a confirmed template rule.

## Workflow

1. Run `scripts/inventory.py` against the user-specified inbox. Exclude existing claim folders, `skill-build`, `tmp`, `outputs`, and `_待匹配`.
2. Read embedded PDF text first and render uncertain pages. Treat extraction as evidence, not authenticity verification.
3. Identify approved travel requests before invoices. Extract approval number, applicant, department, purpose, destination, start/end date, transport, and approval status. Build form itinerary nodes from airplane and train evidence using the Beijing-origin rules in `travel-field-map.md`, then compact each expense section independently from the first detail row without horizontal date alignment.
4. Route documents using the precedence in `workflow-rules.md`:
   - approved travel request -> travel claim;
   - explicit matter instruction or clearly non-travel invoice -> matter claim;
   - missing approval or ambiguous route -> `_待匹配`.
5. Match evidence using invoice/order numbers and corroborating person, merchant, location, service date, and amount. Date proximity alone is insufficient.
6. Produce an approved-plan JSON following `plan-schema.md`. Show the full folder tree, every move, normalized amount, duplicate handling, confidence, and unresolved issue.
7. Validate the plan with `scripts/validate_plan.py`. Execute only an explicitly approved plan with `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/move_approved.ps1 -PlanPath <approved-plan.json>` so the checked-in script can run even when the host's default policy blocks local scripts.
8. Fill the applicable workbook from the bundled, sanitized final-format asset using `scripts/fill_claim.mjs`. Always generate a new claim from `assets/travel-reimbursement-template.xlsx` or `assets/matter-reimbursement-template.xlsx`; never reuse a previously filled claim as the base. Never fill an unapproved or unresolved group.
9. Verify formulas, structure fingerprint, formula errors, and a rendered preview. On Windows with Microsoft Excel installed, run `scripts/excel_open_check.ps1` against every completed workbook; a failed native Excel open blocks delivery. If text overflows or the row capacity is exceeded, do not alter formatting; mark the claim for manual handling.

## Excel invariants

- Use the bundled `assets/travel-reimbursement-template.xlsx` or `assets/matter-reimbursement-template.xlsx` as the sole base. These assets are the approved claim formats stored inside the Skill.
- Change only values in cells listed by the applicable cell-map JSON.
- Do not change fonts, fills, borders, alignment, number formats, row heights, column widths, merged ranges, print settings, page settings, data validation, named ranges, worksheets, or formulas.
- Do not insert/delete rows or columns or add worksheets.
- Never write a string beginning with `=` and never overwrite a protected formula cell.
- Preserve the existing formula layout. Formula results may change; formula text may not.
- Signatures, approvals, accounting verification, and budget-control checkboxes remain blank or unchanged. Preserve the vertical `附单据` / `张` label while leaving its numeric count blank.
- Use `scripts/xlsx_fingerprint.py compare` after export. Any structural or formatting mismatch blocks delivery.

## Output rules

- Travel folder: `YYYYMMDD-申请人-目的地-事由简称`, using the approved trip start date.
- Matter folder: `YYYYMMDD-事项报销-费用类别-销售方简称-金额`, using the event date or invoice date.
- Put approval/main evidence first, then invoices by service date, with supporting documents adjacent to their invoice group.
- Keep the final claim folder minimal: approval/main evidence, organized invoices/support, and the completed claim workbook. Do not create a global ledger.
- If required claimant, department, position, payee, bank, or account information is unavailable, leave the cells blank and suffix the workbook name with `-待补信息`.

## Completion checks

- Every input is assigned, explicitly excluded, or visible in `_待匹配`.
- Invoice totals reconcile to normalized numeric fields within CNY 0.01.
- Duplicate hashes and invoice numbers are reported and not double-counted.
- Moved-file hashes equal source hashes and no destination was overwritten.
- The claim workbook passes formula scan, cell-map validation, fingerprint comparison, visual render review, and native Microsoft Excel open validation when Excel is available.
