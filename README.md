# Autonomous 3-Way Procurement Auditor

Enterprise Document AI & Accounts Payable Reconciliation Engine built on Python 3.11+ standard library and Gemini 2.5 Flash (`temperature: 0.0`). Reconciles Purchase Orders (PO), Goods Receipt Notes (GRN), and Supplier Invoices (INV) using 1-to-1 token-normalized entity resolution, self-healing JSON extraction, and four deterministic financial gates.

- Audit Ledger: `data/three_way_audit_ledger.csv`
- Vendor Dispute Notices: `reports/vendor_dispute_notices.md`
- BigQuery SQL Mart: `sql/procurement_3way_mart.sql`
---

## Trade-offs & Known Limitations

- **Noisy OCR / Unstructured Scans:** Current extraction assumes machine-readable text or clean digital PDFs/JSON payloads; low-DPI mobile photos of handwritten delivery notes (*remitos*) require an upstream OCR preprocessing stage before hitting the LLM parser.
- **Token-Normalized Matching vs. Catalog SKU Master:** 1-to-1 entity resolution relies on unit-aware token similarity rather than an ERP SKU master table, which handles naming drift (e.g., `Cemento Loma Negra 50kg` vs. `Cemento Portland x 50 kg`) but requires human review when similarity drops below threshold.
- **API Rate Limits & Latency:** Running on Gemini 2.5 Flash free/standard tiers prioritizes zero infrastructure cost and deterministic JSON self-healing over high-concurrency batch throughput.