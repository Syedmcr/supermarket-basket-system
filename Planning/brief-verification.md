# Brief verification: requirement by requirement

This file checks the *Individual Assessment Scenario* (WM9QF-15), section by section, against this project as it stands on 11 Dec 2026, after decisions D-1 to D-83 and with 610 tests passing.

- Each row says what the brief asks for, how many, what the system does, where in the code, and its status.
- Decision numbers (D-n) and exceptions (E-n) refer to `REQUIREMENTS.md`, which keeps the full reasons.
- **Done**: built and tested.
- **Yours**: only you can provide it (screenshots, the report).

## 1. Software design and object-oriented programming

| Asks for | How many | What the system does | Where | Status |
|---|---|---|---|---|
| Modular, readable code in classes and methods | — | 36 modules. 21 system modules, each holding one class with its own test file. 15 dashboard modules: `app.py`, the `Page` parent and 13 page classes. | all `*.py` | Done |
| Responsibilities separated: loading, cleaning, database, SQL, analytics, algorithms, visualisation, export, logging, user interaction | 10 areas | One class for each area: `DataLoader`, `DataCleaner`, `DatabaseManager`, `BasketRepository` and `QueryLibrary`, `BasketAnalytics`, the algorithm classes (`CoOccurrenceGraph`, `RankingHeap`, `BasketDateTree`, `AssociationMiner`), `VisualisationService`, `ReportExporter`, `ActivityLogger`, and the `Page` classes. `BasketSystem` wires them together. | `basket_system.py` | Done |
| OOP thinking, reusable code | — | Inheritance: 13 pages inherit `Page`, and 17 error classes inherit `BasketSystemError`. Composition: `BasketSystem` creates and owns the services. Class diagram generated from the code. | `page.py`, `basket_errors.py`, `evidence/class_diagram.png` | Done |

## 2. Data loading, cleaning and preparation (6 tasks)

| Asks for | What the system does | Where | Status |
|---|---|---|---|
| 1. Load the CSV and check the required columns | Refuses a missing file, or a file without `Member_number`, `Date` and `itemDescription`, with a clear message. | `DataLoader.load()` | Done |
| 2. Check missing values, duplicates, inconsistent names, invalid dates | Sets aside rows with a missing value, a bad member number or an impossible date, each with its reason and raw values. Tidies item names (823 changed). Counts repeats. Profiles every column before cleaning. | `DataCleaner.clean()`, `profile()`, `rejections()` | Done |
| 3. Convert dates | `DD-MM-YYYY` becomes `YYYY-MM-DD`, so dates sort correctly. `31-02-2015` is refused. | `DataCleaner.parse_date()` | Done |
| 4. Basket identifier from member and date | `<member>_<YYYY-MM-DD>`, e.g. `1808_2015-07-21` | `DataCleaner.make_basket_id()` | Done |
| 5. Group a member's items on one date into a basket | 38,006 records in 14,963 baskets | `DataCleaner.group_baskets()`, `transactions` table | Done |
| 6. Explain how duplicate rows are handled | The data cannot tell a duplicate entry from a second purchase. So each of the 759 repeated rows becomes `quantity + 1` rather than being deleted: nothing is lost, and each item appears once per basket. | D-7; `evidence/cleaning_report.md` | Done |

## 3. SQL database, keys, indexes and CRUD

| Asks for | What the system does | Where | Status |
|---|---|---|---|
| Relational database | SQLite, with 4 tables: `members`, `items`, `transactions`, `basket_items` | `DatabaseManager.SCHEMA`, `evidence/schema.sql` | Done |
| Primary and foreign keys | 4 primary keys and 3 foreign keys, enforced with `PRAGMA foreign_keys = ON`. `UNIQUE` constraints on item name, basket code, and item-within-basket. | same | Done |
| Indexes for member, date and item searches | 4 indexes: member, date, item, and a unique index on member + date | same | Done |
| Create tables, insert records | Loading runs in one transaction, so all of it is stored or none of it | `create_tables()`, `load_records()` | Done |
| Retrieve; search by member, item, date and date range | Paged records and baskets; one combined search with SQL `?` parameters | `BasketRepository.search()`, `get_records_page()` | Done |
| Update and delete | Add an item, change a quantity, remove an item; several changes saved as one transaction. A rollback demo shows atomicity. | `apply_basket_changes()`, `rollback_demo()` | Done |
| Summary queries | 10 parameterised library queries in 4 groups, a read-only box for your own SELECTs, and data-integrity checks | `QueryLibrary`; `evidence/example_sql_outputs.md` | Done |

## 4. Analytics: the 7 minimum insights, and filtering

| Asks for | What the system does | Where | Status |
|---|---|---|---|
| 1. Total records, unique members, unique items, baskets | 38,006 records; 3,898 members; 167 items; 14,963 baskets | `BasketAnalytics.summary()` | Done |
| 2. Most and least frequently bought items | Top or bottom k items, for any period | `item_frequency()` | Done |
| 3. Most active members and purchases per member | Ranked members; trips-per-member distribution; member profiles | `member_activity()` | Done |
| 4. Daily or monthly basket activity | Both, plus day of the week, 2014 vs 2015, and unusual days (z-scores) | `daily_activity()`, `monthly_activity()`, `unusual_days()` | Done |
| 5. Basket size analysis | Distribution, average, percentiles | `basket_sizes()`, `spread()` | Done |
| 6. Common item combinations | Pairs by count or lift, and trios with Apriori | `CoOccurrenceGraph.top_pairs()`, `AssociationMiner` | Done |
| 7. "Customers who bought this also bought…" | Partners of any item with support, confidence and lift, plus suggestions for a whole basket | `also_bought_rules()`, `suggest_for()` | Done |
| **Filtering by at least 3 criteria** | **8 criteria, all of the brief's examples, combinable:** member, item, date, date range, month, year, basket size, item frequency | `BasketRepository.search()`, Search and filter page; `evidence/filter_evidence.md` | Done |

**Beyond the minimum (marks for depth):**
- repeat purchases with a habit score (D-65);
- member segments (D-68);
- member lifetime, variety and loyalty (D-74);
- concentration, with Gini and a Lorenz curve (D-76);
- a suggestion test on baskets the model has not seen (D-59).

## 5. Data structure and algorithm (with Big-O)

| Asks for | How many | What the system does | Where | Status |
|---|---|---|---|---|
| Advanced data structure beyond lists and dicts | at least 1 | **3, one for each of the brief's options:** A, a weighted co-occurrence graph (adjacency list); B, a binary min-heap; C, a balanced binary search tree of dates | `co_occurrence_graph.py`, `ranking_heap.py`, `basket_date_tree.py` | Done |
| An algorithm operating on it | at least 1 | Graph: neighbour ranking, breadth-first search over strong links, basket suggestions, lift matrix. Heap: top-k selection (pairs, items, member leaderboards). Tree: insert, balanced build, in-order traversal, range search. Also Apriori with pruning, edit distance by dynamic programming, and a sliding window. | same, plus `association_miner.py`, `name_matcher.py`, `activity_logger.py` | Done |
| Why it fits, how data is represented, output, Big-O | — | Big-O in every method's docstring; measured timings; the Glossary page | `evidence/graph_evidence.md`, `evidence/scale_test.csv`, dashboard panels | Done |

## 6. Presentation layer: the 9 user actions

A Streamlit dashboard with 13 pages: Overview, then 3 menus, Data, Insights and Tools (D-30, D-54).

| User action | Where | Status |
|---|---|---|
| 1. Load or refresh the dataset | Load data: check first, then replace | Done |
| 2. View cleaned records | View records: paged, sortable, records or baskets | Done |
| 3. Run SQL queries | SQL queries: library, your own SELECT, data checks | Done |
| 4. Filter basket data | Search and filter | Done |
| 5. Perform CRUD | Edit baskets | Done |
| 6. Generate statistics | Statistics, Members, Overview | Done |
| 7. Run the algorithm | Data structures (all three side by side, each working on the data, plus the scale test); Item relationships (graph, Apriori) | Done |
| 8. Export outputs | An export button under every results table | Done |
| 9. View visualisations | Charts, plus charts on most pages | Done |

## 7. Visual outputs

| Asks for | How many | What the system does | Where | Status |
|---|---|---|---|---|
| Visual outputs | at least 3 | **14 matplotlib chart types and 12 interactive Streamlit charts.** All six of the brief's examples are included: top items bar, baskets over time line, active members bar, basket-size histogram, monthly trend, co-occurrence graph. On top of those: year comparison, item trends, weekday, related-group network, segments, repeat purchases, Lorenz curve, lift heat map, scale test. | `visualisation_service.py`; `evidence/charts/` (14 PNGs) | Done |

## 8. Extension features

| Asks for | How many | Built | Where | Status |
|---|---|---|---|---|
| Export filtered data to CSV | — | Yes | `ReportExporter.export_records()` | Done |
| Export reports to CSV or Excel | — | Yes, as CSV (Excel not needed, D-32) | `ReportExporter.export_table()` | Done |
| Log user activity | — | Append-only log, with a page showing problems and error bursts | `ActivityLogger`, Activity log page | Done |
| Handle invalid inputs | — | 17 error classes, each with a message the user can act on | `basket_errors.py` and each module | Done |
| Add, update or delete basket records | — | Yes, as transactions | Edit baskets | Done |
| Configuration file | — | `settings.txt`, checked on start | `Settings` | Done |
| Unit tests | — | 610 tests; the system code has 99.3% coverage | `test_*.py`; `evidence/coverage_report.md` | Done |
| README | — | Install, run, pages, code structure | `README.md` | Done |
| **Total** | at least 3 | **8 of 8** | | Done |

## 9. Deliverables

| Deliverable | Where | Status |
|---|---|---|
| 1. Python source code | 36 modules + 2 evidence scripts + 23 test files | Done |
| 2. Database file or SQL schema | `evidence/basket.db`, `evidence/schema.sql` | Done |
| 3. Cleaned dataset or exported records | `evidence/cleaned_records.csv`, `evidence/cleaning_report.md` | Done |
| 4. Screenshots of the system running | — | **Yours** (The AI assistant cannot save browser screenshots to files) |
| 5. Example SQL queries and outputs | `evidence/example_sql_outputs.md`, `evidence/crud_evidence.md` | Done |
| 6. Example charts and analytical summaries | `evidence/charts/`, `evidence/analytics_summary.md`, `evidence/filter_evidence.md` | Done |
| 7. Evidence of the data structure and algorithm | `evidence/graph_evidence.md`, `evidence/suggestion_evaluation.md`, `evidence/scale_test.csv` | Done |
| 8. Reflective report | — | **Yours** to write (10 sections) |
| 9. README with installation and run instructions | `README.md` | Done |

## Evidence for the report: testing and scaling

- **Test coverage** (`evidence/coverage_report.md`, E-13):
  - 610 tests, all passing;
  - system code 99.3%;
  - dashboard pages 15%, because they are input and output only and were checked in the browser;
  - overall 59.6%.
- **Scaling** (`evidence/scale_test.csv`, `ScaleTester`, D-69):
  - the whole pipeline is timed on 1×, 10× and 50× copies of the data (38,765 to 1,938,250 rows): clean, load, indexed queries, top items, graph, date tree and Apriori;
  - indexed member and month queries stay well under 1 ms;
  - the graph and Apriori grow faster than the data at 50×.

## Summary

| Requirement | Asked for | Built |
|---|---|---|
| OOP design | classes, separated responsibilities | 36 modules; 21 single-class system modules with tests; inheritance and composition |
| Cleaning tasks | 6 | 6, plus a column profile and rejected rows with their reasons |
| Database | tables, keys, indexes, CRUD | 4 tables, 4 primary keys, 3 foreign keys, 4 indexes; full CRUD as transactions |
| Analytics insights | 7 | 7, plus 5 deeper analyses |
| Filter criteria | at least 3 | 8, combinable |
| Advanced data structures | at least 1 | 3 (graph, heap, tree: options A, B and C), with 10 or more algorithms, including Apriori |
| User actions | 9 | 9 |
| Visual outputs | at least 3 | 26 (14 chart types and 12 interactive) |
| Extension features | at least 3 | 8 of 8 |
| Deliverables | 9 | 7 done; screenshots and report are yours |
| Tests | — | 610 passing; 99.3% coverage of system code |
