-- as_of is midnight. All features are in [as_of - 180 days, as_of).
-- Use a buyer's latest purchase market in the history window, never a future one.
CREATE TABLE features AS
WITH history AS (
    SELECT c.as_of, i.*, CAST(julianday(c.as_of)-julianday(i.day) AS INTEGER) AS days_ago,
           ROW_NUMBER() OVER (PARTITION BY c.as_of, customer
                              ORDER BY (gross_pence>0) DESC, day DESC, invoice DESC) AS seq
    FROM cutoffs c JOIN invoices i ON i.day >= date(c.as_of,'-180 days') AND i.day<c.as_of
), rfm AS (
    SELECT as_of, customer,
           MAX(CASE WHEN seq=1 THEN market END) AS market,
           MIN(CASE WHEN gross_pence>0 THEN days_ago END) AS recency,
           SUM(gross_pence>0) AS orders, SUM(gross_pence) AS spend,
           SUM(credits_pence) AS credits,
           COUNT(DISTINCT CASE WHEN gross_pence>0 THEN substr(day,1,7) END) AS months_active,
           SUM(CASE WHEN days_ago<=30 AND gross_pence>0 THEN 1 ELSE 0 END) AS orders_30,
           SUM(CASE WHEN days_ago<=90 THEN gross_pence ELSE 0 END) AS spend_90,
           MAX(CASE WHEN gross_pence>0 THEN days_ago END) AS oldest
    FROM history GROUP BY as_of,customer HAVING SUM(gross_pence)>0
)
SELECT *, CASE
  WHEN orders=1 AND recency<=60 THEN 'Recent single'
  WHEN orders=1 THEN 'Lapsed single'
  WHEN recency>60 THEN 'Lapsed repeat'
  WHEN orders>=4 AND spend>=100000 THEN 'Core'
  ELSE 'Active repeat' END AS segment
FROM rfm;
CREATE UNIQUE INDEX single_snapshot ON features(as_of,customer);

-- Hold labels separately. Every label has a complete 90-day observation window.
CREATE TABLE outcomes AS
SELECT f.as_of, f.customer,
       CASE WHEN COUNT(i.invoice)=0 THEN 1 ELSE 0 END AS inactive,
       COALESCE(SUM(i.gross_pence),0) AS next_spend
FROM features f LEFT JOIN invoices i
  ON i.customer=f.customer AND i.day>=f.as_of AND i.day<date(f.as_of,'+90 days')
  AND i.gross_pence>0
WHERE date(f.as_of,'+90 days')<='2011-12-01'
GROUP BY f.as_of,f.customer;
CREATE UNIQUE INDEX single_outcome ON outcomes(as_of,customer);

