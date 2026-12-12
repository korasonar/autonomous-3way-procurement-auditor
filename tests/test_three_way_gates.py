import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from self_healing_extractor import validate_triad_schema
from three_way_engine import reconcile_three_way


class TestThreeWayProcurementGates(unittest.TestCase):
    def test_schema_validator_rejects_missing_invoice_total(self) -> None:
        bad_payload = {
            "po": {"items": [{"description": "Cemento", "quantity": 10, "unit_price": 100.0}]},
            "grn": {"items": [{"description": "Cemento", "quantity": 10}]},
            "invoice": {"items": [{"description": "Cemento", "quantity": 10, "unit_price": 100.0}]},
        }
        errors = validate_triad_schema(bad_payload)
        self.assertTrue(any("declared_total" in e for e in errors))

    def test_clean_triad_auto_approves_zero_holdback(self) -> None:
        triad = {
            "vendor": "Sanitarios Necochea",
            "po": {"doc_ref": "PO-1", "items": [{"description": "Cano 25mm", "quantity": 10, "unit_price": 1000.0}]},
            "grn": {"doc_ref": "GRN-1", "items": [{"description": "Cano 25mm", "quantity": 10}]},
            "invoice": {
                "doc_ref": "INV-1",
                "items": [{"description": "Cano 25mm", "quantity": 10, "unit_price": 1000.0}],
                "declared_subtotal": 10000.0,
                "tax_amount": 2100.0,
                "declared_total": 12100.0,
            },
        }
        res = reconcile_three_way("TEST-CLEAN", triad)
        self.assertEqual(res["settlement_status"], "AUTO_APPROVE_PAYMENT")
        self.assertEqual(res["disputed_holdback"], 0.0)
        self.assertEqual(res["approved_payable_total"], 12100.0)

    def test_disputed_triad_holds_overbilling_and_unapproved_scope(self) -> None:
        triad = {
            "vendor": "Corralon Test",
            "po": {"doc_ref": "PO-2", "items": [{"description": "Cemento 50kg", "quantity": 40, "unit_price": 10000.0}]},
            "grn": {"doc_ref": "GRN-2", "items": [{"description": "Cemento 50kg", "quantity": 35}]},
            "invoice": {
                "doc_ref": "INV-2",
                "items": [
                    {"description": "Cemento 50kg", "quantity": 40, "unit_price": 11000.0},
                    {"description": "Flete No Autorizado", "quantity": 1, "unit_price": 20000.0},
                ],
                "declared_subtotal": 460000.0,
                "tax_amount": 96600.0,
                "declared_total": 556600.0,
            },
        }
        res = reconcile_three_way("TEST-DISP", triad)
        self.assertEqual(res["settlement_status"], "HOLD_PARTIAL_DISPUTE")
        self.assertEqual(res["approved_payable_total"], 423500.0)
        self.assertEqual(res["disputed_holdback"], 133100.0)


if __name__ == "__main__":
    unittest.main()