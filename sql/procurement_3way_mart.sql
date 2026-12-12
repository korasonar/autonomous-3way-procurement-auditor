SELECT
  vendor,
  COUNT(*) AS audited_triads,
  COUNTIF(settlement_status = 'AUTO_APPROVE_PAYMENT') AS first_pass_yield_count,
  ROUND(AVG(entity_match_confidence), 3) AS avg_semantic_match_score,
  ROUND(SUM(declared_total), 2) AS gross_invoiced_amount,
  ROUND(SUM(approved_payable_total), 2) AS net_approved_payable,
  ROUND(SUM(disputed_holdback), 2) AS cash_saved_via_holdback
FROM `procurement_ops.three_way_audit_ledger`
GROUP BY vendor
ORDER BY cash_saved_via_holdback DESC;