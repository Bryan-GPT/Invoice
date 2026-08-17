# Workflow rules

## Routing precedence

1. An explicit user classification wins.
2. Unless the user explicitly names another claimant or allocation, assign every submitted invoice and supporting document to claimant `白冰`.
3. An approved travel request creates one travel claim keyed by approval number.
4. Strong travel evidence without a request, including hotel stay material or transport evidence, goes to `_待匹配/缺出差审批`.
5. A clearly non-travel invoice becomes one matter claim per unique invoice.
6. Meals, accommodation, transport, or mixed evidence that could be either category remains pending unless linked by approval, order, person, or explicit user direction.

Only requests whose source status is `已通过` may create a travel claim. Pending, rejected, unreadable, or missing status blocks the claim.

## Matching evidence

Use one strong identifier or at least two corroborating weak identifiers.

- Strong: invoice number, order number, approval number, ticket/order reference.
- Weak: applicant/guest, merchant, location, service date, route, amount.

Issue dates may be later than service dates. For hotel and transport evidence, prefer the service/stay/travel date. Never group solely because dates or amounts are close.

Hotel invoice, folio, booking confirmation, and stay certificate belong together when the order number matches. Multiple guest names, including `白冰` with companions, do not change the default claimant and do not by themselves require manual review. A true hotel, order, date, or amount conflict still requires review.

## Duplicate and multi-person evidence

- Same SHA-256: exact duplicate; retain every source in the preview, count the amount once, and place extra files next to the primary file with a collision suffix.
- Same invoice number with PDF/OFD: retain both formats, count once, and keep adjacent filenames.
- Same merchant/date/amount but different invoice numbers: possible duplicate; do not suppress automatically.
- Multiple travelers, guests, diners, or attendees: retain all printed names as source evidence but assign the full submitted amount to `白冰` by default. Do not split or duplicate the amount unless the user explicitly instructs an allocation.
- Evidence that could belong to multiple approval matters: do not choose solely by claimant or date. Keep it pending until the correct approval matter is resolved.

## Amount rules

- Require `amount_excl_tax + tax = total` within CNY 0.01 when fields exist.
- For the supplied templates, VAT special invoices place the exclusive amount and printed tax in their respective columns.
- Ordinary invoices place the gross total in the reimbursement amount and use deductible input tax of zero.
- Do not infer partial reimbursement, limits, subsidies, allowances, or tax eligibility beyond these confirmed template examples.

## Travel itinerary nodes

- Default the overall trip origin and final destination to `北京` unless the user explicitly provides another home base.
- Order airplane and train segments by service date and follow the evidenced route. Train tickets define intermediate nodes; do not skip or replace them with approval-city guesses.
- If there is no train ticket, use the airplane route when available. If only an approved airplane request is available, use the approval start/end dates and the first approved destination for the Beijing outbound and return nodes.
- Treat each form section as an independent vertical block. Start itinerary nodes, lodging, meals, miscellaneous expenses, and other expenses at the first available detail row and list each block continuously downward.
- Do not leave blank rows inside a block or shift an expense downward merely to align it horizontally with an itinerary date. Values appearing on the same worksheet row in different blocks need not describe the same event or date.

## Naming and order

Sanitize Windows-invalid characters and trim whitespace. Never overwrite; append `_2`, `_3`, and so on.

Travel folder:
`YYYYMMDD-申请人-目的地-事由简称`

Matter folder:
`YYYYMMDD-事项报销-费用类别-销售方简称-金额`

Travel order:
`00_出差审批表.ext`, then chronological evidence beginning at `01_`.

Invoice name:
`NN_YYYYMMDD_费用类别_销售方简称_含税金额_发票号.ext`

Supporting name:
`NN_YYYYMMDD_费用类别_商户简称_单据类型_订单尾号.ext`

Keep documents in the same evidence group adjacent. Sort groups by service date, then invoice date, then original filename.

## Status values

- `通过`: readable, reconciled, uniquely linked.
- `需人工核对`: ambiguous approval link, conflict, possible duplicate, or unreadable field. Multiple printed person names alone are not an ambiguity.
- `缺少材料`: a required approval, invoice, itinerary, folio, or source field is absent.
