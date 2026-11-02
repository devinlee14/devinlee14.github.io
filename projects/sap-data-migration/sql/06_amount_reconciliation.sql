-- AP amount reconciliation for mock 2: legacy aging report vs load file vs what the system holds
WITH ctrl AS (
    SELECT company_code, currency, open_items, total_amount
    FROM read_csv('data/legacy_delta/ap_aging_report.csv')
),
lf AS (
    SELECT BUKRS AS company_code, WAERS AS currency, COUNT(*) AS items, SUM(WRBTR * SIGN) AS amount
    FROM read_csv('outputs/mock2/load_files/ap_open_items.csv') GROUP BY ALL
),
s4 AS (
    SELECT BUKRS AS company_code, WAERS AS currency, COUNT(*) AS items, SUM(WRBTR * SIGN) AS amount
    FROM read_csv('outputs/mock2/target_extract_ap.csv') GROUP BY ALL
)
SELECT c.company_code, c.currency,
       c.open_items                          AS legacy_items,
       ROUND(c.total_amount, 2)              AS legacy_amount,
       lf.items                              AS load_file_items,
       ROUND(lf.amount, 2)                   AS load_file_amount,
       s4.items                              AS s4_items,
       ROUND(s4.amount, 2)                   AS s4_amount,
       ROUND(lf.amount - s4.amount, 2)       AS load_file_vs_s4
FROM ctrl c
LEFT JOIN lf USING (company_code, currency)
LEFT JOIN s4 USING (company_code, currency)
ORDER BY 1, 2;
