-- Run the allocation screen on original arms, before pooling exact repeats.
CREATE VIEW assignment AS
SELECT split, test_id, MIN(created) AS started, COUNT(*) AS arms,
       SUM(impressions) AS assigned, SUM(clicks) AS clicked,
       MAX(created BETWEEN '2013-06-25' AND '2014-01-10') AS risk,
       MIN(image >= 0 AND headline_id >= 0) AS complete,
       MAX(created) AS last_created,
       MAX(0.0, COUNT(*) * SUM(1.0 * impressions * impressions)
         / SUM(impressions) - SUM(impressions)) AS chi_square
FROM package
GROUP BY split, test_id;

-- Collapse repeated packages that share an image and normalized wording.
-- These pools are used for the effect calculation only.
CREATE VIEW stimulus AS
SELECT test_id, image, headline_id, chars, MIN(arm_id) AS first_id,
       SUM(impressions) AS views, SUM(clicks) AS clicks
FROM package
WHERE image >= 0 AND headline_id >= 0
GROUP BY test_id, image, headline_id, chars;

-- Choose one image and one contrast without consulting clicks, winner flags
-- or traffic. Ties go to the smallest source row ID within each extreme.
CREATE VIEW selected AS
WITH candidates AS (
  SELECT test_id, image, MAX(chars) - MIN(chars) AS gap,
         ROW_NUMBER() OVER (
           PARTITION BY test_id
           ORDER BY MAX(chars) - MIN(chars) DESC, image
         ) AS choice
  FROM stimulus
  GROUP BY test_id, image
  HAVING MAX(chars) > MIN(chars)
), ranked AS (
  SELECT s.*, c.gap,
         ROW_NUMBER() OVER (PARTITION BY s.test_id ORDER BY chars ASC, first_id) AS shortest,
         ROW_NUMBER() OVER (PARTITION BY s.test_id ORDER BY chars DESC, first_id) AS longest
  FROM stimulus s
  JOIN candidates c USING (test_id, image)
  WHERE c.choice = 1
)
SELECT test_id, image, gap,
       MAX(CASE WHEN shortest=1 THEN first_id END) AS short_id,
       MAX(CASE WHEN shortest=1 THEN chars END) AS short_len,
       MAX(CASE WHEN shortest=1 THEN views END) AS short_n,
       MAX(CASE WHEN shortest=1 THEN clicks END) AS short_clicks,
       MAX(CASE WHEN longest=1 THEN first_id END) AS long_id,
       MAX(CASE WHEN longest=1 THEN chars END) AS long_len,
       MAX(CASE WHEN longest=1 THEN views END) AS long_n,
       MAX(CASE WHEN longest=1 THEN clicks END) AS long_clicks
FROM ranked
GROUP BY test_id, image, gap;

CREATE VIEW review AS
SELECT a.*, s.image, s.gap, s.short_id, s.short_len, s.short_n, s.short_clicks,
       s.long_id, s.long_len, s.long_n, s.long_clicks
FROM assignment a
LEFT JOIN selected s USING (test_id);
