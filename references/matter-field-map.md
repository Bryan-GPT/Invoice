# Matter claim field map

Use `assets/matter-reimbursement-template.xlsx` and `matter-cell-map.json`. Each unique invoice creates one matter claim.

## Header and payment fields

- Treat `白冰` as the claimant and default payee identity unless the user explicitly names another claimant. Do not invent bank or account information for him.
- `fill_date_text`: `      填报日期：YYYY年M月D日` using the generation date.
- `department`, `position`: use confirmed claimant information only.
- `attachment_count_text`: normally `附单据 1 张`; PDF/OFD pairs count once.
- `payee`, `bank`, `account`: use confirmed source data only. Leave unavailable values blank and suffix the workbook `-待补信息`.
- Leave reimbursement signature, accounting verification, approval, and budget-control checkboxes unchanged.

## Expense rows

The template supports rows 7-10, but the one-invoice-per-matter rule normally uses row 7 only.

- `expense_category`: derive from the invoice item, using the company's visible category wording when available.
- `description`: source-backed merchant/item/period description.
- VAT special invoice: `reimbursement_amount` is exclusive amount, `input_tax` is printed tax, `gross_total` is total.
- Ordinary invoice: `reimbursement_amount` is gross total, `input_tax` is 0, `gross_total` is gross total.

Do not overwrite formulas in D11, E11, F11, or H13. Do not fill accounting verification amount-in-words fields.
