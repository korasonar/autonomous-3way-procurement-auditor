# Automated 3-Way Procurement Audit & Vendor Dispute Notices
- **Audit Timestamp (UTC):** `2026-12-24T07:08:43Z`
- **Extraction Engine:** `LIVE_SELF_HEALING:gemini-2.5-flash`

## PROC-2026-101 — Corralon del Sur S.A. (Invoice `0004-001955`)
- **Settlement Action:** `HOLD_PARTIAL_DISPUTE`
- **Invoice Declared Total:** `$901,450.00`
- **Verified Payable Amount:** `$755,645.00`
- **Withheld Holdback (Credit Note Required):** **`$145,805.00`**
- **Audit Findings:**
  - [OVER_BILLED_QTY] 'bolsas Cemento Portland x 50 kg': billed 40.0 units vs 35.0 verified in GRN GRN-402.
  - [PRICE_VARIANCE] 'bolsas Cemento Portland x 50 kg': billed @ $12,200.00 vs PO contracted @ $11,500.00.
  - [UNAPPROVED_ITEM] 'servicio Flete Descarga Obra' ($42,350.00 incl. tax) not authorized in PO PO-881.

## PROC-2026-103 — ElectroRedes Necochea (Invoice `#0001-0003312`)
- **Settlement Action:** `HOLD_PARTIAL_DISPUTE`
- **Invoice Declared Total:** `$228,000.00`
- **Verified Payable Amount:** `$186,340.00`
- **Withheld Holdback (Credit Note Required):** **`$41,660.00`**
- **Audit Findings:**
  - [MATH_MISMATCH] Declared total $228,000.00 deviates by $6,570.00 from computed line sum + tax.
  - [OVER_BILLED_QTY] 'termomagnetica bipolar 20A': billed 6.0 units vs 4.0 verified in GRN #GRN-429.

