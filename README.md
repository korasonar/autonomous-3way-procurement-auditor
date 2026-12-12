# Autonomous 3-Way Procurement Auditor

Enterprise Document AI & Accounts Payable Reconciliation Engine built on Python 3.11+ standard library and Gemini 2.5 Flash (`temperature: 0.0`). Reconciles Purchase Orders (PO), Goods Receipt Notes (GRN), and Supplier Invoices (INV) using 1-to-1 token-normalized entity resolution, self-healing JSON extraction, and four deterministic financial gates.

- Audit Ledger: `data/three_way_audit_ledger.csv`
- Vendor Dispute Notices: `reports/vendor_dispute_notices.md`
- BigQuery SQL Mart: `sql/procurement_3way_mart.sql`