import csv
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from entity_resolver import resolve_best_match
from self_healing_extractor import extract_with_self_healing, validate_triad_schema

def deterministic_fixture(case_id: str) -> dict[str, Any]:
    fixtures: dict[str, dict[str, Any]] = {
        "PROC-2026-101": {
            "vendor": "Corralon del Sur S.A.",
            "po": {"doc_ref": "PO-881", "items": [{"description": "Cemento Loma Negra 50kg", "quantity": 40.0, "unit_price": 11500.0}, {"description": "Hierro Construccion 12mm", "quantity": 12.0, "unit_price": 18500.0}]},
            "grn": {"doc_ref": "GRN-402", "items": [{"description": "Cemento Loma Negra 50kg", "quantity": 35.0}, {"description": "Hierro 12mm", "quantity": 12.0}]},
            "invoice": {"doc_ref": "0004-001955", "items": [{"description": "Cemento Portland x 50 kg", "quantity": 40.0, "unit_price": 12200.0}, {"description": "Hierro 12 mm", "quantity": 12.0, "unit_price": 18500.0}, {"description": "Flete Descarga Obra", "quantity": 1.0, "unit_price": 35000.0}], "declared_subtotal": 745000.0, "tax_amount": 156450.0, "declared_total": 901450.0},
        },
        "PROC-2026-102": {
            "vendor": "Sanitarios Costa Atlantica",
            "po": {"doc_ref": "PO-889", "items": [{"description": "Canos termofusion agua 25mm", "quantity": 10.0, "unit_price": 9200.0}, {"description": "Valvulas esfericas bronce 3/4", "quantity": 4.0, "unit_price": 24800.0}]},
            "grn": {"doc_ref": "GRN-415", "items": [{"description": "Canos termofusion 25mm", "quantity": 10.0}, {"description": "Valvulas esfericas bronce 3/4", "quantity": 4.0}]},
            "invoice": {"doc_ref": "0002-0009941", "items": [{"description": "Cano termofusion 25 mm", "quantity": 10.0, "unit_price": 9200.0}, {"description": "Valvula esferica bronce 3/4", "quantity": 4.0, "unit_price": 24800.0}], "declared_subtotal": 191200.0, "tax_amount": 40152.0, "declared_total": 231352.0},
        },
        "PROC-2026-103": {
            "vendor": "ElectroRedes Necochea",
            "po": {"doc_ref": "PO-904", "items": [{"description": "Cable Unipolar 2.5mm 100m", "quantity": 2.0, "unit_price": 48000.0}, {"description": "Termomagneticas bipolares 20A", "quantity": 6.0, "unit_price": 14500.0}]},
            "grn": {"doc_ref": "GRN-429", "items": [{"description": "Cable Unipolar 2.5mm 100m", "quantity": 2.0}, {"description": "Termomagneticas bipolares 20A", "quantity": 4.0}]},
            "invoice": {"doc_ref": "0001-0003312", "items": [{"description": "Cable Unipolar 2.5 mm 100m", "quantity": 2.0, "unit_price": 48000.0}, {"description": "Termomagnetica bipolar 20A", "quantity": 6.0, "unit_price": 14500.0}], "declared_subtotal": 183000.0, "tax_amount": 38430.0, "declared_total": 228000.0},
        },
    }
    data = fixtures[case_id]
    errs = validate_triad_schema(data)
    if errs:
        raise ValueError(errs)
    return data

def reconcile_three_way(case_id: str, triad: dict[str, Any]) -> dict[str, Any]:
    po_items = triad["po"]["items"]
    grn_items = triad["grn"]["items"]
    inv = triad["invoice"]
    inv_items = inv["items"]

    computed_inv_subtotal = round(sum(float(i["quantity"]) * float(i["unit_price"]) for i in inv_items), 2)
    declared_subtotal = round(float(inv["declared_subtotal"]), 2)
    tax_amount = round(float(inv["tax_amount"]), 2)
    declared_total = round(float(inv["declared_total"]), 2)
    effective_tax_rate = round(tax_amount / computed_inv_subtotal, 4) if computed_inv_subtotal > 0 else 0.0

    math_delta = round(declared_total - (computed_inv_subtotal + tax_amount), 2)
    gate1_math_ok = abs(math_delta) <= 0.05 and abs(declared_subtotal - computed_inv_subtotal) <= 0.05

    approved_net = 0.0
    findings: list[str] = []
    match_scores: list[float] = []
    used_po: set[int] = set()
    used_grn: set[int] = set()
    gate2_qty_ok = True
    gate3_price_ok = True
    gate4_scope_ok = True

    if not gate1_math_ok:
        findings.append(f"[MATH_MISMATCH] Declared total ${declared_total:,.2f} deviates by ${math_delta:,.2f} from computed line sum + tax.")

    for line in inv_items:
        desc = line["description"]
        inv_qty = float(line["quantity"])
        inv_price = float(line["unit_price"])

        po_match, _, po_score = resolve_best_match(desc, po_items, used_po)
        grn_match, _, _ = resolve_best_match(desc, grn_items, used_grn)

        if po_match is None:
            gate4_scope_ok = False
            unapproved_val = round(inv_qty * inv_price * (1.0 + effective_tax_rate), 2)
            findings.append(f"[UNAPPROVED_ITEM] '{desc}' (${unapproved_val:,.2f} incl. tax) not authorized in PO {triad['po']['doc_ref']}.")
            continue

        match_scores.append(po_score)
        po_price = float(po_match["unit_price"])
        grn_qty = float(grn_match["quantity"]) if grn_match else 0.0

        approved_net += min(inv_qty, grn_qty) * min(inv_price, po_price)

        if inv_qty > grn_qty:
            gate2_qty_ok = False
            findings.append(f"[OVER_BILLED_QTY] '{desc}': billed {inv_qty} units vs {grn_qty} verified in GRN {triad['grn']['doc_ref']}.")
        if inv_price > po_price + 0.01:
            gate3_price_ok = False
            findings.append(f"[PRICE_VARIANCE] '{desc}': billed @ ${inv_price:,.2f} vs PO contracted @ ${po_price:,.2f}.")

    approved_payable_total = round(approved_net * (1.0 + effective_tax_rate), 2)
    disputed_holdback = round(max(0.0, declared_total - approved_payable_total), 2)
    avg_match_conf = round(sum(match_scores) / max(len(match_scores), 1), 3)

    all_clean = gate1_math_ok and gate2_qty_ok and gate3_price_ok and gate4_scope_ok and disputed_holdback <= 0.05
    status = "AUTO_APPROVE_PAYMENT" if all_clean else "HOLD_PARTIAL_DISPUTE"

    return {
        "case_id": case_id,
        "vendor": triad["vendor"],
        "po_ref": triad["po"]["doc_ref"],
        "grn_ref": triad["grn"]["doc_ref"],
        "invoice_ref": inv["doc_ref"],
        "entity_match_confidence": avg_match_conf,
        "gate1_math_ok": gate1_math_ok,
        "gate2_qty_ok": gate2_qty_ok,
        "gate3_price_ok": gate3_price_ok,
        "gate4_scope_ok": gate4_scope_ok,
        "declared_total": declared_total,
        "approved_payable_total": approved_payable_total,
        "disputed_holdback": disputed_holdback,
        "settlement_status": status,
        "findings": findings,
    }

def main() -> None:
    base_dir = Path(__file__).resolve().parent.parent
    in_path = base_dir / "data" / "procurement_cases.jsonl"
    out_csv = base_dir / "data" / "three_way_audit_ledger.csv"
    out_md = base_dir / "reports" / "vendor_dispute_notices.md"

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    run_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    engine = "LIVE_SELF_HEALING:gemini-2.5-flash" if api_key else "DETERMINISTIC_FIXTURE"

    ledger_rows: list[dict[str, Any]] = []
    dispute_sections: list[str] = [
        "# Automated 3-Way Procurement Audit & Vendor Dispute Notices\n",
        f"- **Audit Timestamp (UTC):** `{run_ts}`\n",
        f"- **Extraction Engine:** `{engine}`\n\n",
    ]

    for line in in_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        case = json.loads(line)
        case_engine = engine
        if api_key:
            try:
                triad, heal_retries = extract_with_self_healing(case, api_key)
            except Exception as e:  # cuota, red o JSON inválido tras los reintentos
                print(f"[aviso] {case['case_id']}: Gemini falló ({type(e).__name__}); uso el caso de referencia.")
                triad, heal_retries = deterministic_fixture(case["case_id"]), 0
                case_engine = "DETERMINISTIC_FIXTURE(FALLBACK)"
        else:
            triad, heal_retries = deterministic_fixture(case["case_id"]), 0
        res = reconcile_three_way(case["case_id"], triad)
        ledger_rows.append({
            "run_timestamp_utc": run_ts,
            "engine_mode": case_engine,
            "healing_retries": heal_retries,
            "case_id": res["case_id"],
            "vendor": res["vendor"],
            "po_ref": res["po_ref"],
            "grn_ref": res["grn_ref"],
            "invoice_ref": res["invoice_ref"],
            "entity_match_confidence": res["entity_match_confidence"],
            "gate1_math_ok": res["gate1_math_ok"],
            "gate2_qty_ok": res["gate2_qty_ok"],
            "gate3_price_ok": res["gate3_price_ok"],
            "gate4_scope_ok": res["gate4_scope_ok"],
            "declared_total": res["declared_total"],
            "approved_payable_total": res["approved_payable_total"],
            "disputed_holdback": res["disputed_holdback"],
            "settlement_status": res["settlement_status"],
        })
        if res["disputed_holdback"] > 0:
            bullets = "\n".join(f"  - {f}" for f in res["findings"])
            dispute_sections.append(
                f"## {res['case_id']} — {res['vendor']} (Invoice `{res['invoice_ref']}`)\n"
                f"- **Settlement Action:** `{res['settlement_status']}`\n"
                f"- **Invoice Declared Total:** `${res['declared_total']:,.2f}`\n"
                f"- **Verified Payable Amount:** `${res['approved_payable_total']:,.2f}`\n"
                f"- **Withheld Holdback (Credit Note Required):** **`${res['disputed_holdback']:,.2f}`**\n"
                f"- **Audit Findings:**\n{bullets}\n\n"
            )

    fallbacks = sum(1 for r in ledger_rows if r["engine_mode"].endswith("(FALLBACK)"))
    if fallbacks == len(ledger_rows) and api_key:
        engine = "DETERMINISTIC_FIXTURE(FALLBACK)"
    elif fallbacks:
        engine = f"{engine} + {fallbacks} caso(s) en FALLBACK"
    dispute_sections[2] = f"- **Extraction Engine:** `{engine}`\n\n"

    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(ledger_rows[0].keys()))
        writer.writeheader()
        writer.writerows(ledger_rows)

    out_md.write_text("".join(dispute_sections), encoding="utf-8")
    total_saved = sum(r["disputed_holdback"] for r in ledger_rows)
    print(f"3-Way Reconciliation complete ({engine}): {len(ledger_rows)} cases | Cash Holdback Saved: ${total_saved:,.2f}")

if __name__ == "__main__":
    main()