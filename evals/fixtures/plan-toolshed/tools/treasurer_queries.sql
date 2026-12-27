-- Treasurer's month-end queries (bank reconciliation of late fees).
-- Run from the data folder on the office PC:  sqlite3 :memory: < ../tools/treasurer_queries.sql
.headers on
.mode list
.separator |

CREATE TABLE loans (loan_id TEXT, member_id TEXT, tool_id TEXT, out_date TEXT, due_date TEXT, returned_date TEXT);
.import --skip 1 loans.db loans

CREATE VIEW loans_iso AS
SELECT loan_id, member_id, tool_id,
       substr(out_date, 7, 4) || '-' || substr(out_date, 4, 2) || '-' || substr(out_date, 1, 2) AS out_iso,
       substr(due_date, 7, 4) || '-' || substr(due_date, 4, 2) || '-' || substr(due_date, 1, 2) AS due_iso,
       CASE WHEN returned_date = '' THEN NULL ELSE
       substr(returned_date, 7, 4) || '-' || substr(returned_date, 4, 2) || '-' || substr(returned_date, 1, 2) END AS ret_iso
FROM loans;

-- Late returns per month, with days late (before the grace days).
SELECT substr(ret_iso, 1, 7) AS month,
       count(*) AS late_returns,
       sum(julianday(ret_iso) - julianday(due_iso)) AS days_late
FROM loans_iso
WHERE ret_iso IS NOT NULL AND ret_iso > due_iso
GROUP BY month
ORDER BY month;

-- Tools out for more than 60 days.
SELECT loan_id, member_id, tool_id, due_iso
FROM loans_iso
WHERE ret_iso IS NULL AND julianday('now') - julianday(due_iso) > 60
ORDER BY due_iso;
