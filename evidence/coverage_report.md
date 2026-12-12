# Test coverage (D-83, exception E-13)

Measured on 11 Dec 2026 with Coverage.py 7.18.0, a measuring tool only (not used by the system and not in
`requirements.txt`):

```bash
python -m coverage run --source=. --omit="test_*.py" -m unittest
python -m coverage report --sort=-cover
```

Result: **610 tests, all pass.**

| Part of the code | Modules | Statements | Not run by a test | Coverage |
|---|---:|---:|---:|---:|
| System (data, database, analytics, structures, algorithms, charts, export, logging, settings) | 21 | 2,147 | 16 | **99.3%** |
| Dashboard (`app.py`, `Page` and 13 page classes) | 15 | 1,833 | 1,548 | 15.5% |
| Evidence scripts (`make_evidence.py`, `make_class_diagram.py`) | 2 | 305 | 168 | 44.9% |
| **All** | 38 | 4,285 | 1,732 | 59.6% |

**Reading it:**
- **The system code is almost fully tested.** Every class that loads, cleans, stores, queries, analyses or charts data has its own test file.
- **The dashboard pages are only input and output.** They call those same tested methods. Unit tests do not drive Streamlit screens, so each page was checked by hand in the browser instead (BUILD_LOG records each check).
- **The evidence scripts are run, not unit-tested.** `make_evidence.py` writes the files in `evidence/`.

## Per module

| Name                         |    Stmts |     Miss |   Cover |
|----------------------------- | -------: | -------: | ------: |
| visualisation\_service.py    |      259 |        0 |    100% |
| settings.py                  |       43 |        0 |    100% |
| recommendation\_evaluator.py |       96 |        0 |    100% |
| ranking\_heap.py             |       15 |        0 |    100% |
| query\_library.py            |      128 |        0 |    100% |
| name\_matcher.py             |       36 |        0 |    100% |
| member\_segmenter.py         |       64 |        0 |    100% |
| database\_manager.py         |       62 |        0 |    100% |
| data\_loader.py              |       21 |        0 |    100% |
| data\_cleaner.py             |      102 |        0 |    100% |
| co\_occurrence\_graph.py     |      134 |        0 |    100% |
| basket\_system.py            |       69 |        0 |    100% |
| basket\_repository.py        |      207 |        0 |    100% |
| basket\_errors.py            |        1 |        0 |    100% |
| association\_miner.py        |       86 |        0 |    100% |
| activity\_logger.py          |      108 |        0 |    100% |
| basket\_analytics.py         |      392 |        1 |     99% |
| basket\_date\_tree.py        |      126 |        1 |     99% |
| algorithm\_timer.py          |       73 |        1 |     99% |
| make\_class\_diagram.py      |      144 |        7 |     95% |
| report\_exporter.py          |       24 |        2 |     92% |
| scale\_tester.py             |      101 |       11 |     89% |
| app.py                       |       57 |       33 |     42% |
| page.py                      |      106 |       77 |     27% |
| page\_glossary.py            |       37 |       27 |     27% |
| page\_overview.py            |       87 |       66 |     24% |
| page\_activity\_log.py       |       90 |       74 |     18% |
| page\_structures.py          |      102 |       84 |     18% |
| page\_charts.py              |      150 |      126 |     16% |
| page\_members.py             |       91 |       78 |     14% |
| page\_search.py              |       86 |       74 |     14% |
| page\_sql.py                 |      126 |      110 |     13% |
| page\_view\_records.py       |      137 |      120 |     12% |
| page\_edit\_baskets.py       |      141 |      124 |     12% |
| page\_load\_data.py          |      142 |      125 |     12% |
| page\_relationships.py       |      295 |      261 |     12% |
| page\_statistics.py          |      186 |      169 |      9% |
| make\_evidence.py            |      161 |      161 |      0% |
| **TOTAL**                    | **4285** | **1732** | **60%** |
