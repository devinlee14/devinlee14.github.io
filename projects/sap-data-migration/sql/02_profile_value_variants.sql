-- How many different ways the same value was typed: the input for the value-mapping tables
SELECT 'Country' AS field, trim(country) AS legacy_value, COUNT(*) AS records FROM legacy_vendors GROUP BY ALL
UNION ALL SELECT 'Bank name', bank_name, COUNT(*) FROM legacy_vendors GROUP BY ALL
UNION ALL SELECT 'Payment terms', coalesce(nullif(payment_terms, ''), '(blank)'), COUNT(*) FROM legacy_vendors GROUP BY ALL
UNION ALL SELECT 'Gender', gender, COUNT(*) FROM legacy_employees GROUP BY ALL
UNION ALL SELECT 'Tax status (PTKP)', tax_status, COUNT(*) FROM legacy_employees GROUP BY ALL
UNION ALL SELECT 'Currency', currency, COUNT(*) FROM legacy_ap GROUP BY ALL
ORDER BY field, records DESC;
