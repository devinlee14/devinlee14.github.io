-- Format patterns in amounts and dates: each pattern needs its own parsing rule
SELECT 'Amount' AS field,
       CASE WHEN regexp_full_match(amount, '\(?\d{1,3}(,\d{3})*\.\d{2}\)?')       THEN '1,250,000.00 (English)'
            WHEN regexp_full_match(amount, '\(?\d{1,3}(\.\d{3})*,\d{2}\)?')        THEN '1.250.000,00 (Indonesian)'
            WHEN regexp_full_match(amount, 'Rp \d{1,3}(\.\d{3})*')                 THEN 'Rp 1.250.000'
            WHEN regexp_full_match(amount, '\(?\d+\)?')                            THEN '1250000 (no separators)'
            ELSE 'other' END AS pattern,
       COUNT(*) AS records
FROM legacy_ap GROUP BY ALL
UNION ALL
SELECT 'Document date',
       CASE WHEN regexp_full_match(doc_date, '\d{2}/\d{2}/\d{4}')     THEN 'dd/mm/yyyy'
            WHEN regexp_full_match(doc_date, '\d{4}-\d{2}-\d{2}')     THEN 'yyyy-mm-dd'
            WHEN regexp_full_match(doc_date, '\d{2}-[A-Za-z]{3}-\d{4}') THEN 'dd-Mon-yyyy'
            WHEN regexp_full_match(doc_date, '\d{4}\.\d{2}\.\d{2}')   THEN 'yyyy.mm.dd'
            ELSE 'other' END,
       COUNT(*)
FROM legacy_ap GROUP BY ALL
ORDER BY field, records DESC;
