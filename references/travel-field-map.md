# Travel claim field map

Use `assets/travel-reimbursement-template.xlsx` and the machine-readable `travel-cell-map.json`.

## Header fields

- Treat `白冰` as the claimant unless the user explicitly names another claimant or allocation. Companion names on approvals, hotel folios, or stay certificates do not split the claim amount.
- `department_text`: write `  经办部门：<部门>        `.
- `fill_date_text`: use the actual generation date and write `      填报日期：YYYY年M月D日`.
- `purpose`: copy the approved travel purpose without rewriting it.
- The bundled template permanently contains the vertical `附单据` and `张` label with a blank numeric position. Do not write or clear cell `S4`; it is a static template label, not an input field.
- Leave reimbursement signature and approval fields blank.

## Detail rows

The template supports rows 7-12 only. Treat itinerary, lodging, meals, miscellaneous expenses, and other-expense columns as independent vertical blocks. More than six entries in any one block blocks automatic filling.

- `month`, `day`: use service/travel date.
- Build transport nodes chronologically from airplane and train evidence. Treat Beijing as the default trip origin and final destination unless the user explicitly states otherwise.
- When train tickets exist, write every evidenced rail segment with its ticket date, origin, destination, and transport type; use the last evidenced arrival city as the departure city for the return flight to Beijing.
- When no train ticket exists, use flight evidence when available. If flight evidence is absent but the approved request confirms airplane travel and dates, write the first row as `北京 -> first approved destination` on the approved start date and the final transport row as `first approved destination -> 北京` on the approved end date.
- Start every populated block at row 7 and list its entries continuously downward. Do not insert blank offsets merely to align lodging, meal, or other expenses with itinerary dates or transport nodes on the same worksheet row.
- Use `month`, `day`, `from`, `to`, and `transport_type` for the itinerary block. List transport nodes continuously from row 7.
- List lodging entries continuously from row 7 in the lodging columns, and list meal entries continuously from row 7 in the meal columns. Entries sharing a worksheet row across different blocks do not imply that their dates or events correspond.
- `transport_amount`: gross reimbursable transport amount; use `/` only when the template convention requires an explicit no-amount marker.
- `lodging_amount_excl_tax`, `lodging_input_tax`: split only for a VAT special invoice.
- `lodging_subtotal`: do not write protected formula cell `I7`; other rows may be used only when the source template requires a static lodging subtotal.
- `meal_actual`, `misc_actual`, and related allowance fields: populate only from confirmed evidence or policy. Do not invent allowances.
- `misc_item`: concise source-backed description.

## Total

Keep all total-row formulas unchanged. Write `amount_words` only in the existing total text cell, using the template's existing wording and the computed numeric total. Do not change its cell style.
