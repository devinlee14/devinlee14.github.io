-- Record-level reconciliation (mock 1): values sent in the load file vs values stored in S/4HANA
WITH sent AS (SELECT * FROM read_csv('outputs/mock1/load_files/supplier.csv', all_varchar = true)),
     s4   AS (SELECT * FROM read_csv('outputs/mock1/target_extract_supplier.csv', all_varchar = true))
SELECT s.LEGACY_KEY,
       x.BP_NUMBER,
       s.NAME_ORG1               AS name_sent,
       x.NAME_ORG1               AS name_in_s4,
       length(s.NAME_ORG1)       AS length_sent
FROM sent s
JOIN s4 x USING (LEGACY_KEY)
WHERE s.NAME_ORG1 IS DISTINCT FROM x.NAME_ORG1
ORDER BY length_sent DESC;
