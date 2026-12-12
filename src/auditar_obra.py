import json
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from self_healing_extractor import extract_with_self_healing
from three_way_engine import main as run_full_ledger, reconcile_three_way

def parse_items_local(text: str, with_price: bool) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    # Matches patterns like: "40 bolsas Cemento @ $11500" or "35 bolsas Cemento"
    pattern = re.compile(
        r"(\d+(?:[\.,]\d+)?)\s+([a-zA-Z0-9\s\./\-]+?)(?:\s*[@xX]\s*\$?\s*(\d+(?:[\.,]\d+)?))?(?=[;,\.\n]|$)"
    )
    for m in pattern.finditer(text):
        qty = float(m.group(1).replace(",", "."))
        desc = m.group(2).strip()
        if len(desc) < 3 or any(k in desc.lower() for k in ("iva", "subtotal", "total", "factura", "orden", "remito", "fecha")):
            continue
        entry: dict[str, Any] = {"description": desc, "quantity": qty}
        if with_price:
            price_raw = m.group(3)
            entry["unit_price"] = float(price_raw.replace(",", ".")) if price_raw else 0.0
        items.append(entry)
    return items

def parse_spanish_triad_offline(vendor: str, po_text: str, grn_text: str, inv_text: str) -> dict[str, Any]:
    po_items = parse_items_local(po_text, with_price=True)
    grn_items = parse_items_local(grn_text, with_price=False)
    inv_items = parse_items_local(inv_text, with_price=True)

    sub_m = re.search(r"subtotal[:\s]*\$?\s*(\d+(?:[\.,]\d+)?)", inv_text, re.I)
    iva_m = re.search(r"iva[^:]*[:\s]*\$?\s*(\d+(?:[\.,]\d+)?)", inv_text, re.I)
    tot_m = re.search(r"total(?:\s+facturado)?[:\s]*\$?\s*(\d+(?:[\.,]\d+)?)", inv_text, re.I)

    comp_sub = round(sum(i["quantity"] * i["unit_price"] for i in inv_items), 2)
    declared_sub = float(sub_m.group(1).replace(",", ".")) if sub_m else comp_sub
    tax_amt = float(iva_m.group(1).replace(",", ".")) if iva_m else round(declared_sub * 0.21, 2)
    declared_tot = float(tot_m.group(1).replace(",", ".")) if tot_m else round(declared_sub + tax_amt, 2)

    return {
        "vendor": vendor,
        "po": {"doc_ref": "PO-OBRA", "items": po_items},
        "grn": {"doc_ref": "REMITO-OBRA", "items": grn_items},
        "invoice": {
            "doc_ref": "FACTURA-PROV",
            "items": inv_items,
            "declared_subtotal": declared_sub,
            "tax_amount": tax_amt,
            "declared_total": declared_tot,
        },
    }

def main() -> None:
    base = Path(__file__).resolve().parent.parent
    cases_path = base / "data" / "procurement_cases.jsonl"
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()

    print("\n============================================================")
    print("  AUDITOR DE COMPRAS Y REMITOS DE OBRA (3-WAY MATCH)")
    print("============================================================")
    vendor = input("Nombre del Proveedor / Corralon: ").strip() or "Proveedor Obra"
    print("\nFormato sugerido por item: '40 bolsas Cemento @ $11500; 12 barras Hierro 12mm @ $18500'")
    po_text = input("\n1) Presupuesto / Orden de Compra pactada:\n> ").strip()
    grn_text = input("\n2) Remito fisico (lo que realmente bajo en obra, sin precios):\n> ").strip()
    inv_text = input("\n3) Factura del proveedor (incluir Subtotal, IVA y Total Facturado):\n> ").strip()

    case_id = f"OBRA-{datetime.now().strftime('%Y%m%d-%H%M')}"
    case_record = {"case_id": case_id, "po_text": f"Proveedor: {vendor} | {po_text}", "grn_text": grn_text, "inv_text": inv_text}

    if api_key:
        triad, _ = extract_with_self_healing(case_record, api_key)
    else:
        triad = parse_spanish_triad_offline(vendor, po_text, grn_text, inv_text)

    res = reconcile_three_way(case_id, triad)

    print("\n------------------- DICTAMEN DE AUDITORIA ------------------")
    print(f"Estado          : {res['settlement_status']}")
    print(f"Total Facturado : ${res['declared_total']:,.2f}")
    print(f"A Pagar Limpio  : ${res['approved_payable_total']:,.2f}")
    print(f"A RETENER       : ${res['disputed_holdback']:,.2f}")
    if res["findings"]:
        print("\nAlertas detectadas:")
        for f in res["findings"]:
            print(f"  * {f}")
    else:
        print("\nSin desvíos: cantidades, precios y suma verificados al 100%.")

    save = input("\nGuardar este caso en el historial y actualizar reportes? [s/n]: ").strip().lower()
    if save == "s":
        with cases_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(case_record, ensure_ascii=False) + "\n")
        run_full_ledger()
        print("Historial y nota de reclamo actualizados en 'reports/vendor_dispute_notices.md'.")

if __name__ == "__main__":
    main()