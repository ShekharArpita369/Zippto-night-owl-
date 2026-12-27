-- STEP 1: DATA CLEANING
-- Load (created_at stays text so UTC rows ending in 'Z' can be detected)
CREATE OR REPLACE TABLE raw AS
SELECT * FROM read_csv_auto('data/orders.csv', types={'created_at':'VARCHAR'});

-- Fix city spellings and convert UTC to IST (+5:30)
CREATE OR REPLACE TABLE fixed AS
SELECT * REPLACE (
         CASE WHEN lower(trim(city)) IN ('mumbai','bombay') THEN 'Mumbai'
              WHEN lower(trim(city)) IN ('bengaluru','bangalore','blr') THEN 'Bengaluru'
              WHEN lower(trim(city)) IN ('gurugram','gurgaon') THEN 'Gurugram'
              WHEN lower(trim(city)) IN ('hyderabad','hyd') THEN 'Hyderabad' END AS city),
       CAST(replace(rtrim(created_at, 'Z'), 'T', ' ') AS TIMESTAMP)
         + CASE WHEN created_at LIKE '%Z' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ts
FROM raw;

-- Remove duplicates: one row per order_id
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM fixed
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system) = 1;

-- Keep delivered, non-test orders and attach their refunds
CREATE OR REPLACE TABLE orders AS
WITH refunds AS (
  SELECT regexp_replace(order_id, '-R$', '') AS order_id, -SUM(gmv) AS refund
  FROM dedup WHERE status = 'REFUNDED' AND NOT is_test GROUP BY 1)
SELECT d.*, COALESCE(r.refund, 0) AS refund,
       hour(d.ts) < 4 AS night, d.ts >= TIMESTAMP '2026-09-28' AS post
FROM dedup d LEFT JOIN refunds r USING (order_id)
WHERE d.status = 'DELIVERED' AND NOT d.is_test;

-- Data quality log (copy into REPORT.md)
SELECT * FROM (VALUES
  (1, 'Raw rows',                 (SELECT COUNT(*) FROM raw)),
  (2, 'City spellings fixed',     (SELECT COUNT(*) FROM raw WHERE city NOT IN ('Mumbai','Bengaluru','Gurugram','Hyderabad'))),
  (3, 'UTC rows converted',       (SELECT COUNT(*) FROM raw WHERE created_at LIKE '%Z')),
  (4, 'Duplicate rows removed',   (SELECT COUNT(*) FROM fixed) - (SELECT COUNT(*) FROM dedup)),
  (5, 'Test rows removed',        (SELECT COUNT(*) FROM dedup WHERE is_test)),
  (6, 'Refund rows netted',       (SELECT COUNT(*) FROM dedup WHERE status = 'REFUNDED' AND NOT is_test)),
  (7, 'Cancelled rows removed',   (SELECT COUNT(*) FROM dedup WHERE status = 'CANCELLED' AND NOT is_test)),
  (8, 'Clean delivered orders',   (SELECT COUNT(*) FROM orders))
) AS t(step, check_name, row_count) ORDER BY step;

-- Safety checks (all three must be 0)
SELECT
  (SELECT COUNT(*) FROM fixed WHERE city IS NULL) AS unknown_cities,
  (SELECT COUNT(*) FROM (SELECT order_id FROM fixed GROUP BY order_id
     HAVING COUNT(DISTINCT (city, ts, gmv, status)) > 1)) AS conflicting_duplicates,
  (SELECT COUNT(*) FROM dedup r WHERE r.status = 'REFUNDED' AND NOT r.is_test AND NOT EXISTS
     (SELECT 1 FROM orders o WHERE o.order_id = regexp_replace(r.order_id, '-R$', ''))) AS unmatched_refunds;

-- STEP 2: MARGIN TABLE AND THE 12 QUESTIONS
CREATE OR REPLACE TABLE rider AS SELECT * FROM read_csv_auto('data/cost_rider_by_hour.csv');

-- Night store cost per city: stores x Rs 2300 x nights since launch
CREATE OR REPLACE TABLE store_cost AS
SELECT city, COUNT(*) * 2300.0 *
  (SELECT date_diff('day', DATE '2026-09-28', MAX(ts)::DATE) + 1 FROM orders) AS cost
FROM read_csv_auto('data/stores.csv') WHERE night_enabled GROUP BY city;

-- p = orders since launch, with margin per order
CREATE OR REPLACE TABLE p AS
WITH v AS (
  SELECT o.*, 0.22 * (gmv - discount) + delivery_fee - rider_cost_per_order - 7 AS var_margin
  FROM orders o JOIN rider r ON r.hour = hour(o.ts) WHERE post),
n AS (SELECT city, COUNT(*) AS night_orders FROM v WHERE night GROUP BY city)
SELECT v.*, var_margin - CASE WHEN night THEN s.cost / n.night_orders ELSE 0 END AS margin
FROM v JOIN store_cost s USING (city) JOIN n USING (city);

-- Q1
SELECT COUNT(*) AS q1_delivered_orders FROM orders;
-- Q2
SELECT city, ROUND(SUM(gmv) - SUM(refund), 2) AS q2_net_gmv FROM p GROUP BY city ORDER BY q2_net_gmv DESC;
-- Q3
SELECT ROUND(100 * AVG(night::INT), 2) AS q3_night_share_pct FROM p;
-- Q4
SELECT night, ROUND(AVG(gmv), 2) AS q4_aov FROM p GROUP BY night ORDER BY night;
-- Q5
SELECT night, ROUND(100 * AVG(COALESCE(delivered_minutes <= promised_minutes, false)::INT), 2) AS q5_on_time_pct FROM p GROUP BY night ORDER BY night;
-- Q6
SELECT night, ROUND(AVG(margin), 2) AS q6_margin_per_order FROM p GROUP BY night ORDER BY night;
-- Q7
SELECT city, ROUND(AVG(margin), 2) AS q7_night_margin FROM p WHERE night GROUP BY city ORDER BY q7_night_margin LIMIT 1;
-- Q8
SELECT ROUND(100 * AVG((c >= 2)::INT), 2) AS q8_repeat_pct
FROM (SELECT customer_id, COUNT(*) AS c FROM p WHERE night GROUP BY customer_id);
-- Q9
SELECT night, ROUND(100 * SUM(refund) / SUM(gmv), 2) AS q9_refund_rate_pct FROM p GROUP BY night ORDER BY night;
-- Q10
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS q10_duplicates FROM raw;
-- Q11
SELECT COUNT(*) AS q11_utc_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12
WITH e AS (SELECT * FROM read_csv_auto('data/experiment_assignment.csv')),
n AS (SELECT customer_id, COUNT(*) AS c FROM p WHERE night GROUP BY customer_id),
g AS (SELECT experiment_group, AVG(COALESCE(c, 0)) AS per_user
      FROM e LEFT JOIN n USING (customer_id) GROUP BY experiment_group)
SELECT ROUND(f.per_user, 4) AS q12_free, ROUND(c.per_user, 4) AS q12_control,
       ROUND(100 * (f.per_user / c.per_user - 1), 2) AS q12_lift_pct
FROM g f, g c WHERE f.experiment_group = 'free_delivery' AND c.experiment_group = 'control';

-- STEP 3: MARGIN BY HOUR BAND AND CITY
SELECT city,
       CASE WHEN hour(ts) < 4  THEN '00-04' WHEN hour(ts) < 8  THEN '04-08'
            WHEN hour(ts) < 12 THEN '08-12' WHEN hour(ts) < 16 THEN '12-16'
            WHEN hour(ts) < 20 THEN '16-20' ELSE '20-24' END AS hour_band,
       COUNT(*) AS order_count, ROUND(AVG(margin), 2) AS margin_per_order
FROM p GROUP BY city, hour_band ORDER BY city, hour_band;

-- STEP 4: EXPERIMENT
CREATE OR REPLACE TABLE e AS SELECT * FROM read_csv_auto('data/experiment_assignment.csv');

-- Orders by period, with margin before store cost
CREATE OR REPLACE TABLE x AS
SELECT o.customer_id, o.gmv, o.night, o.post,
       0.22 * (gmv - discount) + delivery_fee - rider_cost_per_order - 7 AS m
FROM orders o JOIN rider r ON r.hour = hour(o.ts);

CREATE OR REPLACE TABLE slices AS
SELECT '1 pre-launch' AS period, * FROM x WHERE NOT post
UNION ALL SELECT '2 night', * FROM x WHERE post AND night
UNION ALL SELECT '3 all hours', * FROM x WHERE post;

-- One row per assigned user per period (zeros included)
CREATE OR REPLACE TABLE u AS
WITH a AS (SELECT period, customer_id, COUNT(*) AS n, AVG(gmv) AS aov, SUM(m) AS m
           FROM slices GROUP BY ALL),
k AS (SELECT DISTINCT period FROM slices)
SELECT k.period, e.customer_id, e.experiment_group AS grp,
       (a.n IS NOT NULL)::INT AS conversion, COALESCE(a.n, 0) AS frequency,
       a.aov, COALESCE(a.m, 0) AS margin
FROM k CROSS JOIN e LEFT JOIN a ON a.period = k.period AND a.customer_id = e.customer_id;

-- 4a. Randomisation: group sizes (chi-square below 3.84 is fine)
SELECT COUNT(*) FILTER (WHERE experiment_group = 'free_delivery') AS free_users,
       COUNT(*) FILTER (WHERE experiment_group = 'control') AS control_users,
       ROUND(POWER(COUNT(*) FILTER (WHERE experiment_group = 'free_delivery')
                 - COUNT(*) FILTER (WHERE experiment_group = 'control'), 2) / COUNT(*), 3) AS chi_square
FROM e;

-- 4b. Effects with 95% confidence intervals (|z| above 1.96 = significant)
WITH l AS (
  SELECT period, grp, 'conversion' AS metric, conversion::DOUBLE AS val FROM u
  UNION ALL SELECT period, grp, 'frequency', frequency FROM u
  UNION ALL SELECT period, grp, 'aov', aov FROM u
  UNION ALL SELECT period, grp, 'margin', margin FROM u),
s AS (SELECT period, metric, grp, AVG(val) AS mu, VAR_SAMP(val) / COUNT(val) AS v FROM l GROUP BY ALL),
d AS (SELECT f.period, f.metric, f.mu AS free, c.mu AS control,
             f.mu - c.mu AS diff, SQRT(f.v + c.v) AS se
      FROM s f JOIN s c USING (period, metric)
      WHERE f.grp = 'free_delivery' AND c.grp = 'control')
SELECT period, metric, ROUND(free, 4) AS free, ROUND(control, 4) AS control,
       ROUND(diff, 4) AS diff, ROUND(diff - 1.96 * se, 4) AS ci_low,
       ROUND(diff + 1.96 * se, 4) AS ci_high, ROUND(diff / se, 2) AS z
FROM d ORDER BY period, metric;

-- 4c. Novelty: night order lift by week since launch
WITH w AS (
  SELECT date_diff('day', DATE '2026-08-03', p.ts::DATE) // 7 + 1 AS week_no,
         e.experiment_group AS grp, COUNT(*) AS n
  FROM p JOIN e USING (customer_id) WHERE p.night GROUP BY ALL),
size AS (SELECT experiment_group AS grp, COUNT(*) AS users FROM e GROUP BY 1)
SELECT week_no,
       ROUND(100 * (MAX(n / users) FILTER (WHERE grp = 'free_delivery')
                  / MAX(n / users) FILTER (WHERE grp = 'control') - 1), 1) AS lift_pct
FROM w JOIN size USING (grp) GROUP BY week_no ORDER BY week_no;

-- STEP 5: EXPORT FOR POWER BI
COPY (
  SELECT o.order_id, o.ts, o.city, o.store_id, o.customer_id, e.experiment_group,
         hour(o.ts) AS "hour",
         date_diff('day', DATE '2026-08-03', o.ts::DATE) // 7 + 1 AS "week",
         CASE WHEN o.night THEN 'Night' ELSE 'Day' END AS hour_band,
         o.gmv,
         COALESCE(o.delivered_minutes <= o.promised_minutes, false)::INT AS on_time,
         ROUND(COALESCE(p.margin,
               0.22 * (o.gmv - o.discount) + o.delivery_fee - r.rider_cost_per_order - 7), 4) AS margin
  FROM orders o
  JOIN rider r ON r.hour = hour(o.ts)
  LEFT JOIN e ON e.customer_id = o.customer_id
  LEFT JOIN p ON p.order_id = o.order_id
) TO 'orders_clean.csv' (HEADER, DELIMITER ',');
SELECT COUNT(*) AS exported_rows,
       ROUND(AVG(margin) FILTER (WHERE hour < 4 AND week >= 9), 2) AS night_margin,
       ROUND(AVG(on_time) FILTER (WHERE hour < 4 AND week >= 9) * 100, 2) AS night_on_time
FROM read_csv_auto('orders_clean.csv');
