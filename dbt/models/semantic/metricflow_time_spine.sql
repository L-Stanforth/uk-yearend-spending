-- One row per day across the loaded financial years, for MetricFlow (ADR 0014)
{{ config(materialized='view') }}

SELECT CAST(spine.range AS DATE) AS date_day
FROM RANGE(DATE '2016-04-01', DATE '2027-04-01', INTERVAL 1 DAY) AS spine
