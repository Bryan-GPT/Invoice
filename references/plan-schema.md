# Approved move-plan schema

Generate the plan in a temporary UTF-8 JSON file. Do not store a global ledger in the reimbursement folder.

```json
{
  "version": 1,
  "approved": false,
  "source_root": "C:/absolute/inbox",
  "destination_root": "C:/absolute/reimbursement-root",
  "claims": [
    {
      "claim_id": "TRAVEL-approval-number",
      "claim_type": "travel",
      "status": "通过",
      "folder": "20260730-申请人-福州-事由",
      "invoice_total": "0.00",
      "issues": []
    }
  ],
  "moves": [
    {
      "claim_id": "TRAVEL-approval-number",
      "source": "C:/absolute/inbox/source.pdf",
      "destination": "C:/absolute/reimbursement-root/folder/00_出差审批表.pdf",
      "sha256": "64 lowercase hex characters",
      "count_amount": false
    }
  ]
}
```

Set `approved` to true only after the user approves the displayed mapping. `validate_plan.py --require-approved` and `move_approved.ps1` must both reject false or missing approval.

All sources must be files inside `source_root`. All destinations must be inside `destination_root`; the destination root cannot be a drive root, profile root, or workspace root selected implicitly. Destinations must be unique and absent before execution.

