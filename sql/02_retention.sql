-- Each buyer belongs to one market, based on their first observed sale.
CREATE VIEW first_purchase AS
SELECT customer, market, substr(day,1,7) AS cohort, day AS first_day
FROM (
    SELECT *, ROW_NUMBER() OVER(PARTITION BY customer ORDER BY day, invoice) AS seq
    FROM invoices WHERE gross_pence>0
) WHERE seq=1;

-- Calendar month activity. A credit alone is never a repeat purchase.
CREATE VIEW monthly AS
SELECT substr(day,1,7) AS month, market,
       COUNT(DISTINCT CASE WHEN gross_pence>0 THEN customer END) AS buyers,
       SUM(gross_pence>0) AS purchases, SUM(gross_pence) AS gross_pence,
       SUM(credits_pence) AS credits_pence, SUM(gross_pence-credits_pence) AS net_pence
FROM invoices GROUP BY 1,2;

-- Include observed months with zero repeat buyers, never impute future months.
CREATE VIEW retention AS
WITH RECURSIVE ages(age) AS (
  VALUES(0) UNION ALL SELECT age+1 FROM ages WHERE age<23
), sizes AS (
  SELECT cohort, market, COUNT(*) AS base FROM first_purchase GROUP BY 1,2
), activity AS (
  SELECT f.cohort, f.market, substr(i.day,1,7) AS month,
         COUNT(DISTINCT i.customer) AS active, SUM(i.gross_pence) AS gross_pence
  FROM invoices i JOIN first_purchase f USING(customer)
  WHERE i.gross_pence>0 GROUP BY 1,2,3
), spine AS (
  SELECT s.*, age, strftime('%Y-%m',cohort||'-01', '+'||age||' months') AS month
  FROM sizes s CROSS JOIN ages
)
SELECT s.cohort,s.market,s.age,s.month,s.base,
       COALESCE(a.active,0) AS active, COALESCE(a.gross_pence,0) AS gross_pence
FROM spine s LEFT JOIN activity a USING(cohort,market,month)
WHERE s.month <= '2011-11';

