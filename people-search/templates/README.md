# Reusable English CRM

[Download the full CRM workbook](crm-template.xlsx). This actual XLSX file is the source of truth, including its layout, live formulas, dropdowns, chart and styling—not a runtime-generated replacement.

Open a copy in modern Excel (with `MAXIFS` support). For Google Drive / Google Sheets, use the save helper: Drive conversion drops formula-based validation, so the helper restores dropdowns and date/ID rules directly from this XLSX. A manual import needs the same validation check.

- Six tabs, in order: **CRM Overview**, **Clients**, **Unverified leads**, **Interactions**, **Instructions**, and hidden **Options**.
- Each data tab has **3,000 prepared rows (5:3004)**, with headers in row 4. Clients and Unverified leads retain CRM fields A:T and append professional profile, evidence and provenance fields in U:Z. The overview has a 3,000-record due list.
- Choose `general` (default), `sales`, `recruiting` or `partnership` in **CRM Overview!H4**. Stage dropdowns and summaries update without rebuilding the design; existing stage inputs are not rewritten.
- All record inputs are empty. No real people, account or history data, demonstration records, or invented dates/amounts are included. Blue text marks inputs; green fill marks calculated cells. Sheets are not protected.
- Follow-up plans and do-not-contact flags are independent of stage. Unverified leads and Sample records are excluded from formal metrics and the due list. CNY summaries are sales-only, include known values only, and never infer a win or an active stage.

[`crm-empty.csv`](crm-empty.csv) is a quoted, header-only UTF-8 BOM starter matching workbook columns A:Z. CSV does not retain formulas, multiple tabs, dropdowns, chart or styling; it is not the full workbook.

Runtime adapters must import/copy the committed XLSX, preserve calculated columns and prepared ranges, restore the workbook's validation rules after Drive conversion, and set the scenario only through `CRM Overview!H4`. No workbook-design builder belongs in the runtime path. See the workbook's Instructions tab for entry rules and limits.
