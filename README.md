# Supermarket Basket Data Management and AI-Ready Analytics System

WM9QF-15 Programming for Artificial Intelligence — individual assignment.

A Python application that loads the supermarket basket dataset (`Member_number`, `Date`, `itemDescription`),
cleans and validates it, stores it in a SQLite database, lets staff search, filter and edit basket records,
produces basket statistics and charts, and builds an **item co-occurrence graph** whose algorithms answer
"customers who bought this also bought…". Everything is reached through a Streamlit dashboard.

## Requirements

- Python **3.12** (the code uses `list[str] | None` type hints, which Python 3.9 cannot run)
- The packages in `requirements.txt`: streamlit, matplotlib, networkx (everything else is in Python's standard library)

## Installation

From this folder:

```bash
python3.12 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

## Running the dashboard

```bash
streamlit run app.py
```

Then open http://localhost:8501 (the settings in `.streamlit/config.toml` keep it on this computer only).

The system's own settings are in `settings.txt`: the database path, output folder, the dataset offered on Load data, the fewest shared baskets for a link to count (20) and the first rows-per-page choice (25). Change a value and restart the dashboard; a mistake in the file is reported with its line number. Load data → *Settings in use* shows the values in use.
On first use the dashboard shows only **Load data**: click **Load / refresh data** to read
`data/Supermarket_dataset_PAI.csv`, clean it and store it in `output/basket.db`. All pages then appear:

| Page | What it does | Brief |
|---|---|---|
| Load data | Which file is loaded and when, with the edits made since; check a CSV (path or upload) without touching the database: a profile of each column (missing, failing, range), cleaning pipeline, rows before and after cleaning, item names tidied, rows set aside with their raw values, why and how many for each reason; then replace the database, with a warning and tick-box if edits would be undone; headline figures and date coverage | §2, §6 |
| View records | Browse every basket (one row per shopping trip) or every item, sorted newest/oldest first, by member, by item or by largest basket, with First / Previous / Next / Last paging and a jump to any page, date or member (the row is marked ▶); bars show each basket's size; click a row to see the whole basket, step to the member's previous or next trip, see their trip timeline, items often bought with this basket (by lift) and the member's profile, with a shortcut to edit it; export the page or everything | §3, §6 |
| Search and filter | Any combination of member, item (partial match, with "Did you mean" suggestions for misspelt names by edit distance), date / month / year / date range, basket size and item popularity; results as records, baskets or a summary; shows the exact SQL and parameters used; export to CSV | §3, §4 filters |
| Edit baskets | Pick a member, then one of their own shopping trips (or a new date); edit the whole basket in one table (change quantities, remove items, add rows from the known items); review the changes, then save them all in one database transaction; see the basket before and after, undo the save, and the basket's edit history | §3 CRUD |
| Statistics | Key figures with the change since the previous month or year, plain-English insights, and tabs for items (most/least bought, look up any item), members (most active, profiles, how often members shop), activity (per month or day, busiest and quietest, day of the week), basket sizes with percentiles, how concentrated shopping is (top shares, Gini, Lorenz curve) and repeat purchases (how often each item is bought again, compared with chance, and the days in between) — each table beside its chart, for all data, a year, a month or a date range | §4 |
| Members | Every member placed in one segment — Regulars, Big-basket, Occasional, Lapsed or One-visit — by trips, days since the last trip and items per trip, with thresholds you can change; each segment's size, profile and share of trips with a chart; the items most typical of a segment (or most bought) and its members, each with the reason for their segment; click a member for their profile; each member's lifetime, variety and loyalty, with leaderboards picked by the heap; CSV exports | §4 |
| Charts | A dashboard: choose any of eight interactive charts to show side by side for the same period (hover for values, zoom on time charts, click legends): top items, baskets over time, 2014 compared with 2015, item trends for up to five items, basket sizes, most active members, day of the week, and the also-bought network; each with a one-line takeaway and PNG / CSV downloads | §6 |
| Item relationships | The co-occurrence graph with association-rule measures (support, confidence, lift) that correct for popular items: explore one item's partners, compare up to four items' networks side by side (by count or by lift), rank and compare pairs and export every pair with eight features for machine learning, a lift heat map of the most bought items, find item trios with Apriori (rules {A, B} → C, the candidates pruned at each level, and how much each rule adds to the pairs), find related groups by breadth-first search over strong links (with a network chart), see the most connected items; a Suggestion test checks, on baskets the graph has not seen, how often each way of suggesting items predicts a hidden item, against popularity and random guessing; a panel explains the data structure, algorithms and Big-O | §4, §5 |
| SQL queries | Table row counts and the schema explained; a library of ten parameterised queries in four groups (Items, Members, Baskets, Time) with adjustable values, the SQL and its `?` values, time taken, a chart and CSV export; a read-only box for your own SELECT queries; a Transactions tab showing a rollback on a real basket (data never changed); a Data checks tab that runs nine integrity checks (empty baskets, missing members, broken links, bad quantities, duplicates, date format, unused items and members) and shows each one's SQL and offending rows | §3, §6 |
| Data structures | The three data structures side by side (graph, heap, date tree: the brief's options A, B and C), each with what it stores, its algorithms and Big-O; a tab for each: one item's neighbours in the graph with a network chart, the heap picking the top-k pairs against a full sort (same answer, both timed), the date tree finding baskets between two dates against SQLite's index and a plain scan, and the saved scale test at 1×, 10× and 50× the data | §5 |
| Activity log | Key figures; entries per day and per part of the dashboard; every entry filtered by level, area, dates and text, page by page, with CSV export; an audit trail of data changes; the problems users met, grouped by how often they happened, and error bursts (several errors within minutes: where someone got stuck) | §7 |
| Glossary | Fifteen terms (support, confidence, lift, Jaccard, Apriori, habit score, z-score, percentiles, Gini, edit distance, heap, transactions, Big-O and more), each with its formula, a worked example from the loaded data and a button to the page that uses it; a search box | §5, §6 |

Generated files (database, exports in `output/exports/`, log in `output/logs/activity.log`) go in `output/`.

## Running the tests

```bash
python -m unittest test_data_loader test_data_cleaner test_database_manager test_basket_repository \
    test_co_occurrence_graph test_basket_analytics test_visualisation_service test_report_exporter \
    test_activity_logger test_basket_system test_query_library test_basket_errors test_ranking_heap \
    test_algorithm_timer test_recommendation_evaluator test_page -v
```

610 `unittest` tests, one test file per class, including boundary values. Run them from this folder
(the tests use relative paths to `data/` and `test_data/`).

Test coverage (optional; needs `pip install coverage`, exception E-13) is in `evidence/coverage_report.md`:

```bash
python -m coverage run --source=. --omit="test_*.py" -m unittest
python -m coverage report
```

`Planning/brief-verification.md` checks every requirement of the brief against the code.

## Regenerating the evidence

```bash
python make_evidence.py
```

Rebuilds everything in `evidence/` from the CSV: `schema.sql`, `basket.db`, `cleaned_records.csv`,
`cleaning_report.md`, `crud_evidence.md` (create, read, update, delete), `filter_evidence.md` (four filters
combined), `example_sql_outputs.md`, `analytics_summary.md`, `graph_evidence.md`, `suggestion_evaluation.md` (how well the suggestions
predict real purchases) and `charts/*.png` (ten charts).

```bash
python scale_tester.py
```

Writes `evidence/scale_test.csv`: the dataset copied 10 and 50 times (new member numbers, same dates and items) and every stage of the pipeline timed at each size (under a minute). SQL queries → Scale test shows it.

```bash
python make_class_diagram.py
```

Writes `evidence/class_diagram.mmd` (Mermaid) and `evidence/class_diagram.png`: every class, its parent, its methods and the classes it creates or is given, read from the code itself.

## Code structure

| File | Class | Responsibility |
|---|---|---|
| `data_loader.py` | `DataLoader` | Read the CSV with `csv.DictReader`; check the three required columns |
| `data_cleaner.py` | `DataCleaner` | Missing values, member numbers, dates (`DD-MM-YYYY` → `YYYY-MM-DD`), item-name tidying, repeated rows kept as `quantity`, basket IDs, grouping into baskets, cleaning report |
| `database_manager.py` | `DatabaseManager` | SQLite connection, four-table schema with primary/foreign keys and indexes, transactional bulk load |
| `basket_repository.py` | `BasketRepository` | SQL retrieval and searches; add / update / delete one item in a basket |
| `co_occurrence_graph.py` | `CoOccurrenceGraph` | Weighted adjacency-list graph; neighbour ranking, top pairs, degree, BFS over strong links |
| `association_miner.py` | `AssociationMiner` | Apriori to three items: frequent items, pairs and trios with pruning; rules {A, B} → C with support, confidence, lift and gain over the pairs |
| `member_segmenter.py` | `MemberSegmenter` | Rule-based member segments from trips, recency and items per trip; segment profiles and a reason for each member |
| `scale_tester.py` | `ScaleTester` | Copies the data 10 and 50 times and times cleaning, loading, queries, the graph, the date tree and Apriori at each size |
| `basket_date_tree.py` | `BasketDateTree` | Binary search tree of basket dates: insert, balanced build, in-order walk and range search (with a stack, no recursion) |
| `ranking_heap.py` | `RankingHeap` | Binary-heap priority queue (`heapq`) that picks the top k of any ranking in O(n + k log n) |
| `basket_analytics.py` | `BasketAnalytics` | Statistics with optional period filters; builds the graph for a period; the AI-ready basket × item table |
| `visualisation_service.py` | `VisualisationService` | matplotlib / networkx charts |
| `report_exporter.py` | `ReportExporter` | CSV exports of records and tables |
| `activity_logger.py` | `ActivityLogger` | Append-only timestamped activity and error log; reads entries back, sorts them into dashboard areas, filters and summarises them |
| `query_library.py` | `QueryLibrary` | Parameterised SQL query library; nine data-integrity checks; read-only typed SELECT queries (`PRAGMA query_only`); each query's plan in plain English (`EXPLAIN QUERY PLAN`) |
| `algorithm_timer.py` | `AlgorithmTimer` | Times the graph and heap algorithms on a month, a year and all data, and checks the growth against their Big-O |
| `recommendation_evaluator.py` | `RecommendationEvaluator` | Hold-out test of the suggestions: learns from baskets before a date, hides each item of later baskets in turn and measures how often each method finds it |
| `name_matcher.py` | `NameMatcher` | Edit distance (dynamic programming) to suggest the item a misspelt search meant |
| `settings.py` | `Settings` | Reads and checks `settings.txt`; defaults when there is no file |
| `basket_errors.py` | `BasketSystemError` | Parent of every error shown to users; each module's own error class inherits from it |
| `basket_system.py` | `BasketSystem` | Brings every service together (composition); load/refresh |
| `app.py` | `Dashboard` | Builds one object per page, groups them in the navigation bar across the top and calls `draw()` on the chosen page |
| `page.py` | `Page` | Parent of every page: keeps the system, defines `draw()` and the helpers pages share |
| `page_overview.py` | `OverviewPage` | The home page: headline figures, trend, strongest item link, top items, insights, unusual days (z-scores) and shortcuts |
| `page_load_data.py`, `page_view_records.py`, `page_search.py`, `page_edit_baskets.py`, `page_statistics.py`, `page_members.py`, `page_charts.py`, `page_relationships.py`, `page_structures.py`, `page_sql.py`, `page_activity_log.py`, `page_glossary.py` | `LoadDataPage` … `GlossaryPage` | One Streamlit page each (input and output only); each overrides `draw()` |
| `make_evidence.py` | — | Writes the evidence files |
| `make_class_diagram.py` | — | Draws the class diagram from the code (`inspect`, E-11) |

Database schema (see `evidence/schema.sql`): `members(member_number)`, `items(item_id, item_name)`,
`transactions(transaction_id, basket_code, member_number → members, transaction_date)`,
`basket_items(basket_item_id, transaction_id → transactions, item_id → items, quantity, UNIQUE(transaction_id, item_id))`,
with indexes on member number, date and item, and a unique index on (member_number, transaction_date) so a member has at most one basket per date (D-63).

## Key decisions

The full list of decisions with reasons is in `REQUIREMENTS.md`; the build history is in `BUILD_LOG.md`.

- Repeated member-date-item rows (759) are kept as a `quantity`, not deleted, because the data cannot tell a duplicate entry from a second purchase.
- Item names are tidied (spaces, capitals) — 4 names, 823 rows — with no merging of different products.
- The co-occurrence graph is our own class rather than networkx (networkx is used only to draw it).
- Features used beyond the module materials are listed as exceptions E-1 to E-13 in `REQUIREMENTS.md`.

