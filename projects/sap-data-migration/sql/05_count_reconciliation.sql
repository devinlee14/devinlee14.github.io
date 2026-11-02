-- Count reconciliation: every extracted record ends in exactly one outcome, per mock and object
SELECT mock, object,
       COUNT(*)                                                                 AS extracted,
       COUNT(*) FILTER (WHERE outcome = 'Out of scope')                         AS out_of_scope,
       COUNT(*) FILTER (WHERE outcome IN ('Merged duplicate', 'Removed duplicate line')) AS duplicates,
       COUNT(*) FILTER (WHERE outcome = 'Stopped by pre-load validation')       AS stopped_before_load,
       COUNT(*) FILTER (WHERE outcome = 'Rejected by target')                   AS rejected_by_target,
       COUNT(*) FILTER (WHERE outcome = 'Loaded')                               AS loaded,
       ROUND(100.0 * COUNT(*) FILTER (WHERE outcome = 'Loaded')
             / NULLIF(COUNT(*) FILTER (WHERE outcome NOT IN ('Out of scope', 'Merged duplicate', 'Removed duplicate line')), 0), 1) AS migrated_pct_of_in_scope
FROM record_fate
GROUP BY ALL
ORDER BY object, mock;
