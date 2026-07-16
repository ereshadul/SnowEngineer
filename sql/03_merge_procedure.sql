USE DATABASE SNOWENGINEER;

-- This is the piece that makes the "same filename every drop" pattern safe.
-- Since the source file always overwrites daily_sales_extract.csv, we never
-- trust the load as append-only -- we MERGE on order_id so re-processing a
-- retried or duplicated load can't create duplicate rows, and an order that
-- changed status between drops gets updated rather than duplicated.

CREATE OR REPLACE PROCEDURE RAW.SP_MERGE_SALES_ORDERS_FROM_STAGING()
RETURNS STRING
LANGUAGE SQL
AS
$$
DECLARE
  rows_affected NUMBER;
BEGIN
  MERGE INTO RAW.SALES_ORDERS AS tgt
  USING STAGING.SALES_ORDERS_STAGING AS src
    ON tgt.order_id = src.order_id
  WHEN MATCHED AND tgt.order_status != src.order_status THEN UPDATE SET
    tgt.order_status       = src.order_status,
    tgt.quantity            = src.quantity,
    tgt.total_amount_usd   = src.total_amount_usd,
    tgt._last_updated_at   = CURRENT_TIMESTAMP()
  WHEN NOT MATCHED THEN INSERT (
    order_id, account_id, product_id, sales_rep, order_date, quantity,
    unit_price_usd, total_amount_usd, order_status, channel,
    extract_batch_ts, _first_loaded_at, _last_updated_at
  ) VALUES (
    src.order_id, src.account_id, src.product_id, src.sales_rep, src.order_date,
    src.quantity, src.unit_price_usd, src.total_amount_usd, src.order_status,
    src.channel, src.extract_batch_ts, CURRENT_TIMESTAMP(), CURRENT_TIMESTAMP()
  );

  rows_affected := SQLROWCOUNT;

  INSERT INTO OPS.PIPELINE_RUN_LOG (pipeline_name, run_status, rows_merged, run_ts)
  VALUES ('SP_MERGE_SALES_ORDERS_FROM_STAGING', 'SUCCESS', :rows_affected, CURRENT_TIMESTAMP());

  RETURN 'Merged ' || rows_affected || ' rows into RAW.SALES_ORDERS';
EXCEPTION
  WHEN OTHER THEN
    INSERT INTO OPS.PIPELINE_RUN_LOG (pipeline_name, run_status, rows_merged, run_ts)
    VALUES ('SP_MERGE_SALES_ORDERS_FROM_STAGING', 'FAILED: ' || SQLERRM, 0, CURRENT_TIMESTAMP());
    RAISE;
END;
$$;

-- LOADER_ROLE (created in 01_setup_azure_integration_and_stage.sql) needs
-- this to CALL the procedure from the ADF pipeline.
GRANT USAGE ON PROCEDURE RAW.SP_MERGE_SALES_ORDERS_FROM_STAGING() TO ROLE LOADER_ROLE;
