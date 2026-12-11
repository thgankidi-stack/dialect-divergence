# Response to the external technical review (GPT-6.2, 7.8/10)

The review was written against the 15-page journal version (`paper/manuscript.pdf`). The fixes below are applied to the PVLDB version (`pvldb/main.tex`), which is the one being submitted. Several points had already been fixed in the PVLDB version: seven outcomes rather than eight, translation errors named in the text, "fell over the period" instead of "steadily", and "ten of them are integer division".

## Checked against code and data

| # | Point | Finding | Action |
|---|---|---|---|
| 1 | Tolerance hides integer corruption | Confirmed. Exact vs double was compared as doubles, so 2^53+1 vs its rounded double counted as equal. | Added a strict mode to `compare.py` and `recheck.py`. In strict mode, 6/6/11/11/8 type-only pairs become value differences, and the silent counts rise from 37/24/61/61/28 to 43/30/72/72/36. Schema effect unchanged (13 fewer on DuckDB). Of the 25 changes (each engine counted once), 15 involve the bigint column; in 6 of those, PostgreSQL is the side that converts to double. Lenient recomputation reproduces all 3,623 stored outcomes. Reported in Sect. 3.5 and Threats. |
| 2 | Round trip doesn't validate the comparator | Agreed. | `tests/test_compare.py`: 34 controls (16 differences, 6 type-only, 5 agree, 4 precision-only, 3 error outcomes), all as expected in both modes. Described in Sect. 3.5; round-trip claim narrowed in RQ1 and Internal validity. |
| 3 | Novelty vs PARROT and CrackSQL | Partly right. PARROT executes each translation and reports executability (AccEX) and result consistency (AccRES) separately, but only for LLMs. sqlglot appears there only as an annotation tool. (Read from arXiv 2509.23338v1.) | Intro novelty sentence narrowed to a rule-based translator, masked errors, causes, schema, warnings and releases. Related work now describes PARROT's metrics. No comparison table was added, because CrackSQL's evaluation criterion could not be verified for the cited version. |
| 5 | Both-error treats different errors alike | Confirmed, but small. | `errclass.py`. DuckDB 10/10 same class. DuckDB+schema 3/13 differ (division by zero becomes a failed cast of infinity). DataFusion 3/13 differ (optimizer-rule failure that names no class). SQLite 3/3 differ (missing function). In Threats. |
| 6 | Conditional rates | Computed. | Over queries that ran: DuckDB 6.6%, SQLite 13.5%, DataFusion 5.3% (Discussion). |
| 7 | Type-sensitive rate | Computed. | Silent + type-only: DuckDB 113 (19.6%), SQLite 168 (29.2%) (Discussion). |
| RQ4 | Warning precision; why SQLite schema warnings drop | Precision 100% DuckDB, 50% SQLite. The SQLite warning ("DATE() may discard the time…, use annotate_types") disappears once types are known. With types, sqlglot emits DATETIME for timestamps; the six queries still diverge, but only on milliseconds (1 bad row instead of 6). | Added to RQ4 and RQ3. |
| RQ3 | "No semantic rewrite for SQLite" | Wrong at query level: the DATE→DATETIME rewrite exists, and 5 EXTRACT queries went from loud to agree. No query moved between silent and agree. | RQ3 text corrected. |
| p.8 | SQLite CAST('2024-02-30' AS DATE) = 1 March | Imprecise. Raw SQLite CAST gives integer 2024. sqlglot translates the cast to DATE('2024-02-30'), which gives 2024-03-01. | Sentence now names the translated SQL. |
| p.4 | SQLite decimals "stored as text" | Wrong. `typeof(n)` is real, and integer for 0. | Corrected. |
| p.8 | Half-to-even for doubles | Platform-dependent. | Qualified ("on our platform"). |
| p.11 | Timing independence | Checked: no now()/current_* or random functions in the generator. | Kept. |
| p.2 | "Loud failure is cheap" | Agreed. | "can be detected" (abstract and CMT text). |
| p.3 | "Harness applies unchanged to any translator" | Agreed. | "needs only an adapter for its translation call". |
| Concl. | "three years" | | "nine releases over three years"; "helped mainly with integer division". |

## Not done
- New workloads (multi-table, TPC-H, CTEs, timezone/DST, randomized). These are a new study, not a fix; the paper's External validity already states the scope.
- Ablation of qualify vs annotate_types; second rater for cause labels. Labels are published.
- Filing sqlglot issues for the translation defects. That is the author's call, and the issue texts can be drafted on request.
- Semantic-risk detector. Out of scope, and it would overlap the AdaPlace capability gate.
- Venue change. The reviewer suggests DKE; the paper stays targeted at PVLDB.

## Artifacts
The new scripts and results (`recheck.py`, `errclass.py`, `tests/test_compare.py`, `strict_recheck.json`, `error_classes.json`) are not in the Zenodo v1.0 records cited in the paper. They need a v1.1 of both records, after which the DOIs in the Artifacts section should be updated.
