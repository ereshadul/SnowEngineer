USE DATABASE SNOWENGINEER;

-- Bulk table for performance-tuning practice: clustering keys, pruning,
-- warehouse sizing, and query profiling need real volume to be meaningful.
CREATE TABLE IF NOT EXISTS RAW.SALES_ORDERS_BULK (
  order_id          VARCHAR,
  account_id        VARCHAR,
  product_id        VARCHAR,
  sales_rep         VARCHAR,
  order_date        DATE,
  quantity          NUMBER,
  unit_price_usd    NUMBER(12,2),
  total_amount_usd  NUMBER(14,2),
  order_status      VARCHAR,
  region            VARCHAR,
  loaded_at         TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- Generates N rows purely inside Snowflake using GENERATOR + ROW_NUMBER,
-- no data transfer needed. Call with the target row count, e.g.:
--   CALL RAW.SP_GENERATE_BULK_SALES(10000000);   -- 10M rows
CREATE OR REPLACE PROCEDURE RAW.SP_GENERATE_BULK_SALES(TARGET_ROWS NUMBER)
RETURNS STRING
LANGUAGE SQL
AS
$$
BEGIN
  INSERT INTO RAW.SALES_ORDERS_BULK
  SELECT
    'SOB' || LPAD(seq4(), 10, '0')                                        AS order_id,
    'ACC' || LPAD(UNIFORM(1, 30, RANDOM())::VARCHAR, 4, '0')               AS account_id,
    'PRD' || LPAD(UNIFORM(1, 20, RANDOM())::VARCHAR, 4, '0')               AS product_id,
    ARRAY_CONSTRUCT('Alex Morgan','Emma Schulz','Omar Khalid','Priya Nair')
      [UNIFORM(0, 3, RANDOM())]::VARCHAR                                   AS sales_rep,
    DATEADD(day, -UNIFORM(0, 730, RANDOM()), CURRENT_DATE())               AS order_date,
    UNIFORM(1, 500, RANDOM())                                              AS quantity,
    ROUND(UNIFORM(20, 5000, RANDOM()) + RANDOM()/1e18, 2)                  AS unit_price_usd,
    0                                                                       AS total_amount_usd,  -- backfilled below
    ARRAY_CONSTRUCT('Completed','Shipped','Processing','Cancelled')
      [UNIFORM(0, 3, RANDOM())]::VARCHAR                                   AS order_status,
    ARRAY_CONSTRUCT('North America','EMEA','APAC','LATAM')
      [UNIFORM(0, 3, RANDOM())]::VARCHAR                                   AS region,
    CURRENT_TIMESTAMP()
  FROM TABLE(GENERATOR(ROWCOUNT => :TARGET_ROWS));

  UPDATE RAW.SALES_ORDERS_BULK
  SET total_amount_usd = quantity * unit_price_usd
  WHERE total_amount_usd = 0;

  RETURN 'Generated ' || :TARGET_ROWS || ' rows into RAW.SALES_ORDERS_BULK';
END;
$$;

-- Usage examples for tuning practice:
--   CALL RAW.SP_GENERATE_BULK_SALES(1000000);     -- baseline, 1M rows
--   CALL RAW.SP_GENERATE_BULK_SALES(20000000);    -- 20M rows, force pruning/clustering decisions
--   ALTER TABLE RAW.SALES_ORDERS_BULK CLUSTER BY (order_date, region);
--   SELECT SYSTEM$CLUSTERING_INFORMATION('RAW.SALES_ORDERS_BULK', '(order_date, region)');
