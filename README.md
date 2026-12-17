# 3-Way Procurement Auditor (lab)

Lab público con datos de ejemplo, no un sistema de un cliente. Cruza orden de compra, remito y factura de compras de obra y separa lo que se puede pagar de lo que hay que reclamar al proveedor.

- **Controles:** cuatro compuertas de aritmética (cuentas de la factura, cantidades recibidas, precios pactados y renglones fuera de la orden).
- **Modelo:** Gemini 2.5 Flash (`temperature: 0.0`) solo lee texto sucio, y solo si hay `GEMINI_API_KEY`. Si la API falla, el proceso sigue con los casos de referencia y lo marca como `FALLBACK`.
- **Cómo correrlo:** `python -m unittest discover -s tests` y después `python src/three_way_engine.py` (Python 3.11, sin dependencias externas).
- **Demo sin modelo:** [korasonar.github.io/auditor.html](https://korasonar.github.io/auditor.html)

- Audit Ledger: `data/three_way_audit_ledger.csv`
- Vendor Dispute Notices: `reports/vendor_dispute_notices.md`
- BigQuery SQL Mart: `sql/procurement_3way_mart.sql`
---

## Trade-offs & Known Limitations

- **Noisy OCR / Unstructured Scans:** Current extraction assumes machine-readable text or clean digital PDFs/JSON payloads; low-DPI mobile photos of handwritten delivery notes (*remitos*) require an upstream OCR preprocessing stage before hitting the LLM parser.
- **Token-Normalized Matching vs. Catalog SKU Master:** 1-to-1 entity resolution relies on unit-aware token similarity rather than an ERP SKU master table, which handles naming drift (e.g., `Cemento Loma Negra 50kg` vs. `Cemento Portland x 50 kg`) but requires human review when similarity drops below threshold.
- **API Rate Limits & Latency:** Running on Gemini 2.5 Flash free/standard tiers prioritizes zero infrastructure cost and deterministic JSON self-healing over high-concurrency batch throughput.