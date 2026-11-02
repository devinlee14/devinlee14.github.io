-- Data profiling of the legacy supplier master: completeness and conformity to the S/4HANA format
WITH v AS (SELECT * FROM legacy_vendors WHERE status = 'Active'),
checks AS (
    SELECT 'Country'        AS field, COUNT(*) AS records,
           SUM(CASE WHEN coalesce(trim(country), '') = '' THEN 1 ELSE 0 END)                       AS blank,
           SUM(CASE WHEN country IN ('ID','SG','CN','JP','DE') THEN 1 ELSE 0 END)                  AS conforms
    FROM v
    UNION ALL
    SELECT 'Postal code', COUNT(*),
           SUM(CASE WHEN coalesce(postal_code, '') = '' THEN 1 ELSE 0 END),
           SUM(CASE WHEN regexp_full_match(postal_code, '\d{5}') THEN 1 ELSE 0 END)
    FROM v
    UNION ALL
    SELECT 'Tax number (NPWP)', COUNT(*) FILTER (WHERE country NOT IN ('SG','CN','JP','DE')),
           SUM(CASE WHEN coalesce(npwp, '') = '' AND country NOT IN ('SG','CN','JP','DE') THEN 1 ELSE 0 END),
           SUM(CASE WHEN regexp_full_match(npwp, '\d{16}') THEN 1 ELSE 0 END)
    FROM v
    UNION ALL
    SELECT 'Bank account', COUNT(*),
           SUM(CASE WHEN coalesce(bank_account, '') = '' THEN 1 ELSE 0 END),
           SUM(CASE WHEN regexp_full_match(bank_account, '\d+') THEN 1 ELSE 0 END)
    FROM v
    UNION ALL
    SELECT 'Payment terms', COUNT(*),
           SUM(CASE WHEN coalesce(payment_terms, '') = '' THEN 1 ELSE 0 END),
           SUM(CASE WHEN payment_terms IN ('Z000','Z014','Z030','Z045','Z060','Z090') THEN 1 ELSE 0 END)
    FROM v
    UNION ALL
    SELECT 'E-mail', COUNT(*),
           SUM(CASE WHEN coalesce(email, '') = '' THEN 1 ELSE 0 END),
           SUM(CASE WHEN regexp_full_match(email, '[\w.+-]+@[\w-]+(\.[\w-]+)+') THEN 1 ELSE 0 END)
    FROM v
    UNION ALL
    SELECT 'Phone', COUNT(*),
           SUM(CASE WHEN coalesce(phone, '') = '' THEN 1 ELSE 0 END),
           SUM(CASE WHEN regexp_full_match(phone, '\+62\d{8,12}') THEN 1 ELSE 0 END)
    FROM v
)
SELECT field, records, blank,
       ROUND(100.0 * (records - blank) / records, 1) AS complete_pct,
       ROUND(100.0 * conforms / records, 1)          AS conforms_to_target_pct
FROM checks
ORDER BY conforms_to_target_pct;
