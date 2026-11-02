-- First-pass duplicate check in SQL: suppliers sharing the same NPWP once punctuation is removed
WITH n AS (
    SELECT vendor_code, vendor_name, city, created_on,
           right(regexp_replace(npwp, '\D', '', 'g'), 15) AS npwp15
    FROM legacy_vendors
    WHERE length(regexp_replace(npwp, '\D', '', 'g')) >= 15
)
SELECT npwp15,
       COUNT(*)                                        AS records,
       string_agg(vendor_code, ', ' ORDER BY created_on) AS vendor_codes,
       string_agg(DISTINCT trim(vendor_name), ' | ')   AS spellings
FROM n
GROUP BY npwp15
HAVING COUNT(*) > 1
ORDER BY records DESC, npwp15;
