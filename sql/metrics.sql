-- 主视图保留未评价订单，不能把未评价视为好评。
CREATE OR REPLACE VIEW eligible AS SELECT *, CASE WHEN score IS NOT NULL THEN (score<=2)::INT END bad FROM orders WHERE valid=1;
CREATE OR REPLACE TABLE regions AS
WITH g AS (SELECT customer_state state_code,count(*) n,sum(late) delayed,avg(late) rate,
quantile_cont(days,0.90) p90, avg(bad) negative FROM eligible GROUP BY 1),
a AS (SELECT *, delayed/sum(delayed) over() AS contribution FROM g)
SELECT *,rank() over(order by delayed desc) AS priority FROM a WHERE n>=100 ORDER BY priority;
CREATE OR REPLACE TABLE monthly AS
WITH m AS (SELECT month,count(*) total,sum(valid) n,sum(late) delayed,1-avg(late) ontime,
sum(price) FILTER (WHERE order_status='delivered')/100 gmv FROM orders GROUP BY 1)
SELECT *,total/lag(total) over(order by month)-1 growth_vs_previous_observed FROM m ORDER BY month;
CREATE OR REPLACE TABLE stages AS SELECT late,count(*) n,avg(approval) approval_days,avg(prep) prep_days,avg(transit) transit_days FROM eligible WHERE stage=1 GROUP BY 1;
CREATE OR REPLACE TABLE experience AS SELECT wait,promise,count(*) n,count(score) rated,avg(bad) negative,avg(score) rating FROM eligible GROUP BY 1,2;
CREATE OR REPLACE TABLE summary AS SELECT count(*) n,sum(late) delayed,1-avg(late) ontime,avg(days) mean_days,quantile_cont(days,.9) p90,avg(score) rating,avg(bad) negative FROM eligible;
