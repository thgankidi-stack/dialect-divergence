# Labelling instructions

Each row of `sheet.csv` is a case where a SQL query returns one answer on PostgreSQL and a different
answer on another engine, with no error. Decide **why**. Pick one primary cause per row and write it
in the `cause` column, spelled exactly as below. Use `note` if you were unsure or saw a second cause.

| cause | meaning |
|---|---|
| numeric_semantics | integer division, decimal precision and exactness, rounding, cast rounding |
| text_rendering | a value converted to text is spelled differently |
| string_semantics | LIKE case and escape rules, Unicode case mapping, substring bounds |
| temporal_semantics | century boundaries, fractional seconds, date and interval types, SQLite's text dates |
| operator_semantics | an operator or subscript means something else on the target |
| translation_defect | the generated SQL evidently performs a different operation from the source, for example it drops an argument |

For DuckDB and SQLite the query was translated by the sqlglot library. For DataFusion the PostgreSQL
text was run unchanged. SQLite has no date, timestamp, decimal or boolean types: dates and timestamps
are stored as text and booleans as 0 and 1.

Each row shows up to three example queries for the same case, and `divergent_queries` says how many
there are. `first_difference` shows the first value that differs.

Please work alone. Do not look at the study's paper or repository until you have finished, and do not
discuss cases with the author before you send the file back. You may use the engines' documentation.
Save the file as CSV.

## The table `t` that all queries read

Types: id INTEGER, i INTEGER, j INTEGER, b BIGINT, n NUMERIC(12,4), f DOUBLE PRECISION, s TEXT, s2 TEXT, d DATE, ts TIMESTAMP, bo BOOLEAN.

| id | i | j | b | n | f | s | s2 | d | ts | bo |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 7 | 2 | 10 | 2.5000 | 2.5 | 'abc' | 'b' | 2024-01-31 | 2024-01-31 10:30:00 | True |
| 2 | -7 | -3 | -10 | -2.5000 | -2.5 | 'ABC' | 'B' | 2024-02-29 | 2024-02-29 23:59:59 | False |
| 3 | 0 | 4 | 0 | 0.0000 | 0.0 | '' | '' | 2001-05-01 | 2001-01-01 00:00:00 | True |
| 4 | NULL | NULL | NULL | NULL | NULL | NULL | NULL | NULL | NULL | NULL |
| 5 | 1 | 1 | 9007199254740993 | 0.0050 | 1e-09 | 'héllo' | 'l' | 1999-12-31 | 1999-12-31 23:59:59.999 | True |
| 6 | 15 | 7 | -1 | 3.4550 | 3.455 | ' a b ' | 'a' | 2023-03-31 | 2023-03-31 12:00:00 | False |
| 7 | 100 | 8 | 123456789012 | -0.5000 | -0.5 | 'Zebra' | 'z' | 2000-02-29 | 2000-02-29 06:00:00 | True |
| 8 | -1 | 5 | 2 | 1.5000 | 1.5 | 'a%b_c' | '%' | 2024-12-31 | 2024-12-31 00:00:00 | False |
| 9 | 3 | -2 | 5 | 0.1000 | 0.1 | 'abc ' | 'c' | 2020-01-05 | 2020-01-05 00:00:01 | True |
