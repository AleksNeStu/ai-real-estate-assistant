-- Thirty made-up sales on one street of a town that does not exist, for the test of a
-- valuation. The register itself is a million rows and is not loaded for a test.
INSERT INTO property_transactions (
  id, external_id, deed_reference, teryt, city, city_norm, street, street_norm, number,
  area_sqm, rooms, price_brutto, currency, transaction_date, market_type, source,
  x_2180, y_2180, created_at
)
SELECT
  'e2e-' || n, 'e2e-' || n, 'Rep. A ' || n || '/2026', '126101_1', 'TESTOWO', 'TESTOWO',
  'DŁUGA', 'DŁUGA', n::text, 50, 2, 500000 + n * 1000, 'PLN', current_date - n * 7,
  'rynekWtorny', 'rcn', 500000 + n * 10, 200000, now()
FROM generate_series(1, 30) AS n
ON CONFLICT DO NOTHING;
