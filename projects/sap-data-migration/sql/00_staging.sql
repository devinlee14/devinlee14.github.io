-- Staging views over the legacy extract and the mock outputs (all columns read as text, as delivered)
CREATE OR REPLACE VIEW legacy_vendors   AS SELECT * FROM read_csv('data/legacy/vendors.csv', all_varchar = true);
CREATE OR REPLACE VIEW legacy_ap        AS SELECT * FROM read_csv('data/legacy/ap_open_items.csv', all_varchar = true);
CREATE OR REPLACE VIEW legacy_employees AS SELECT * FROM read_csv('data/legacy/employees.csv', all_varchar = true);
CREATE OR REPLACE VIEW record_fate AS
    SELECT 'Mock 1' AS mock, * FROM read_csv('outputs/mock1/record_fate.csv', all_varchar = true)
    UNION ALL
    SELECT 'Mock 2', * FROM read_csv('outputs/mock2/record_fate.csv', all_varchar = true);
