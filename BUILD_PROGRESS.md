# Build Progress

Status key: ☐ not started · ◐ design agreed / building · ☑ built, tested, committed.
Build order: steps 0–5 agreed as each was approved; steps 5 and 6 were swapped on 1 Dec 2026 (D-24) so the analytics can use the graph. Later steps remain proposed.

| Step | Piece | Requirements covered | Status |
|---|---|---|---|
| 0 | Project setup: folder layout, Python version, virtual environment, Git repo | R-1.1, R-8 | ☑ 1 Dec 2026 |
| 1 | `DataLoader`: read the CSV, check required columns | R-2.1, R-2.2 | ☑ 1 Dec 2026 (15 tests) |
| 2 | `DataCleaner`: missing values, duplicates, item-name standardising, date checks and conversion, basket ID, grouping into baskets | R-2.3 – R-2.10 | ☑ 1 Dec 2026 (25 tests) |
| 3 | `DatabaseManager`: connection, schema (tables, keys, indexes), bulk insert of cleaned data | R-3.1 – R-3.4, R-3.10, R-3.11 | ☑ 1 Dec 2026 (13 tests) |
| 4 | `BasketRepository`: retrieve, search (member, item, date, date range), add, update, delete | R-3.5 – R-3.8, R-7 (CRUD) | ☑ 1 Dec 2026 (32 tests) |
| 5 | `CoOccurrenceGraph`: item co-occurrence graph, neighbour ranking, strong-link BFS (D-20–D-22, D-24) | R-5.1 – R-5.3, R-4.6, R-4.7 | ☑ 1 Dec 2026 (25 tests, +1 repository test) |
| 6 | `BasketAnalytics`: summary counts, item/member frequency, daily/monthly activity, basket sizes, filters; uses the graph for pairs and "also bought" | R-3.9, R-4.1 – R-4.8 | ☑ 1 Dec 2026 (26 tests) |
| 7 | `VisualisationService`: five charts (D-31) | R-6.3 | ☑ 1 Dec 2026 (11 tests) |
| 8 | `ReportExporter`: export filtered data and reports to CSV (D-32) | R-7 (export) | ☑ 1 Dec 2026 (7 tests) |
| 9 | `ActivityLogger`: log user actions and errors to a file (D-33) | R-7 (logging) | ☑ 1 Dec 2026 (8 tests) |
| 10 | Streamlit dashboard (D-30, D-34) tying every feature together, invalid-input handling | R-6.1, R-6.2, R-7 (invalid input) | ☑ 1 Dec 2026 (BasketSystem 7 tests + 1 repository test; every page checked in the browser) |
| 11 | README, example SQL outputs, screenshots, DS/algorithm evidence (D-36) | R-7 (README), R-8 | ◐ 1 Dec 2026 — README and `evidence/` done; **screenshots still to be taken by you** |
| 12 | Report support: final check of all three records against the brief | R-8 | ☐ |
| 12a | Dashboard made usable as a real tool: upload, paging, see-the-basket editing, quieter log (D-37) | R-2.1, R-3.5, R-3.7, R-3.8, R-6.2, R-7 | ☑ 1 Dec 2026 (9 new tests; every control driven headlessly and in the browser) |
| 12b | Combined Search and filter: all eight filter criteria, records/baskets/summary/SQL tabs (D-38) | R-3.6, R-4.8 | ☑ 1 Dec 2026 (repository tests 41 → 49, analytics 26 → 30; 192 in total) |
| 12c | Visual restyle: "Fresh grocer" theme for the dashboard and charts (D-39) | R-6.1, R-6.3 | ☑ 5 Dec 2026 (no logic changed; 192 tests still pass; pages and charts checked by eye) |
| 12d | View records redesigned: baskets/items views, sorting, page buttons, readable dates, row details with member profile and edit shortcut (D-40) | R-3.5, R-6.2 | ☑ 5 Dec 2026 (13 new tests; 205 in total; checked headlessly and in the browser) |
| 12e | Statistics redesigned: key figures with previous-period changes, insights, item lookup, member profiles, busiest/quietest, day-of-week pattern (D-41) | R-4.1–R-4.5, R-4.8, R-6.3 | ☑ 5 Dec 2026 (16 new tests; 221 in total; checked headlessly and in the browser) |
| 12f | Charts redesigned: eight interactive charts with controls, takeaways, PNG and CSV downloads, 2014 vs 2015, item trends (D-42) | R-6.3 | ☑ 5 Dec 2026 (9 new tests; 230 in total; every chart checked headlessly, key charts in the browser) |
| 12g | Charts page as a multi-chart dashboard: choose charts, two per row, shared period, per-card options (D-43) | R-6.3 | ☑ 5 Dec 2026 (layout only; 230 tests still pass; all eight charts checked headlessly, grid checked in the browser) |
| 12h | Item relationships redesigned: support, confidence and lift; explorer, strongest pairs with compare, related groups with network, most connected; How it works panel (D-44) | R-5.1–R-5.3, R-4.6, R-4.7 | ☑ 5 Dec 2026 (15 new tests; 245 in total; checked headlessly and in the browser; evidence regenerated) |
| 12i | Compare items tab: up to four items' networks side by side, by count or lift (D-45) | R-4.7, R-5.2 | ☑ 5 Dec 2026 (3 new tests; 248 in total; checked headlessly and in the browser) |
| 12j | SQL queries page redesigned: `QueryLibrary` with ten parameterised queries in four groups, database overview and schema, results with time, chart and export, read-only SELECT box (D-46, E-8) | R-3.9, R-6.2, R-8 | ☑ 5 Dec 2026 (28 new tests, 2 old example-query tests replaced; 275 in total; checked headlessly and in the browser; evidence regenerated) |
| 12k | Activity log page redesigned: key figures, per-day and per-area charts, filtered and paged entries, data-changes audit trail, grouped problems (D-47) | R-7, R-6.2 | ☑ 5 Dec 2026 (logger tests 8 → 28; 295 in total; checked headlessly and in the browser) |
| 12l | Load data page redesigned: check before loading, cleaning pipeline with before/after rows, tidied names and set-aside rows, edits-undone warning with confirmation, current-dataset card, date coverage (D-48) | R-2, R-6.2, R-4.1 | ☑ 5 Dec 2026 (10 new tests; 305 in total; checked headlessly on a copy of the project and in the browser) |
| 12m | Edit baskets redesigned: member's own trips, whole-basket editable table, review, all-or-nothing save in one transaction, undo, edit history (D-49) | R-3.7, R-3.8, R-7 | ☑ 5 Dec 2026 (12 new tests; 317 in total; checked headlessly and in the browser on a test copy; typing a quantity and adding a known item confirmed by you on 5 Dec 2026) |
| 12n | View records improved: jump to a page, date or member with the row marked, basket-size bars, Repeat column, Previous/Next trip, trip timeline, "Often bought with this basket" suggestions (D-50) | R-3.5, R-5.1–R-5.3, R-6.2 | ☑ 5 Dec 2026 (19 new tests; 336 in total; checked headlessly on a copy and in the browser) |
| 13a | Evidence refreshed against the brief: CRUD before/after, a four-criteria filter, basket suggestions, the four missing chart types (D-51) | R-8 | ☑ 5 Dec 2026 (evidence regenerated; 336 tests pass) |
| 13b | One parent class, `BasketSystemError`, for the nine user-facing error classes; dashboard catches it once (D-52) | R-1.3, R-7 | ☑ 5 Dec 2026 (4 new tests; 340 in total; every page opened headlessly; an invalid member still shows its message) |
| 13c | `RankingHeap` binary-heap priority queue for every top-k ranking; heap vs sort timings in the evidence (D-53) | R-5.1–R-5.3 | ☑ 5 Dec 2026 (9 new tests; 349 in total; 8 deliberate breaks, all caught after one new test; every page opened headlessly) |
| 13d | Dashboard split into a `Page` parent class and nine page classes, one module each; `app.py` draws the chosen page polymorphically (D-54) | R-1.1–R-1.3, R-6 | ☑ 5 Dec 2026 (5 new tests; 354 in total; old and new dashboards drew identical output in 13 states; checked in the browser) |
| 13e | New look: navigation bar across the top in sections with icons, an Overview home page of tiles, a segmented period picker and save notices (D-55) | R-4, R-6 | ☑ 9 Dec 2026 (6 new tests; 360 in total; every page opens headlessly through the bar; checked in the browser) |
| 13f | Basket builder tab on Item relationships; a tooltip on every input control and a "How to use this page" guide on every page (D-56) | R-5, R-6 | ☑ 9 Dec 2026 (8 new tests; 368 in total; every page checked headlessly for a guide and tooltips; checked in the browser) |
| 13g | Query plans on the SQL page (E-9), measured algorithm costs on Item relationships (`AlgorithmTimer`), AI-ready basket × item export on Load data (D-58) | R-3.11, R-5.3, R-7 | ☑ 9 Dec 2026 (29 new tests; 397 in total; checked headlessly on a copy and in the browser) |
| 13h | Suggestion test: `RecommendationEvaluator` checks on later baskets how often each suggestion method predicts a hidden item, against popularity and random guessing; new tab on Item relationships and `evidence/suggestion_evaluation.md` (D-61) | R-4.7, R-5.3 | ☑ 9 Dec 2026 (27 new tests; 424 in total; 6 deliberate breaks, all caught after one new test; checked headlessly on a copy and in the browser) |
| 13i | New look: "Midnight produce" dark bento theme, bento-grid Overview and charts on the dark board (D-62, E-10) | R-6.1, R-6.3 | ☑ 9 Dec 2026 (434 tests pass; Overview for all data and 2015, Statistics and the item network checked in the browser; exported PNGs light, checked by eye) |
| 14a | Real month ends (leap years included) and a unique index for one basket per member per date (D-63) | R-3.10, R-4.8 | ☑ 9 Dec 2026 (5 new tests; 439 pass; the index was added to a copy of the real database without errors, and query plans checked) |
| 14b | Configuration file `settings.txt` and `Settings` class, shown on Load data (D-64) | R-1.1, extension | ☑ 9 Dec 2026 (18 new tests; 457 pass; in the browser the settings table shows each value's source, and a deliberate mistake in the file gave the message for line 12) |
| 14c | Repeat purchases tab on Statistics with expected-by-chance rate and habit score (D-65) | R-4, scenario | ☑ 9 Dec 2026 (18 new tests; 475 pass; checked in the browser) |
| 14d | Date search tree `BasketDateTree` with a tree / SQLite index / scan comparison on SQL queries (D-66) | R-5 | ☑ 9 Dec 2026 (20 new tests; 495 pass; checked in the browser) |
| 14e | Apriori item trios `AssociationMiner`, Item trios tab on Item relationships (D-67) | R-4.6, R-5, extension | ☑ 9 Dec 2026 (16 new tests; 511 pass; checked in the browser) |
| 14f | Member segments `MemberSegmenter` and the Members page (D-68) | R-4, scenario | ☑ 9 Dec 2026 (19 new tests; 530 pass; checked in the browser) |
| 14g | Scale test `ScaleTester` at 1×, 10× and 50×, saved to `evidence/scale_test.csv` and shown on SQL queries (D-69) | R-5.3, NFR | ☑ 9 Dec 2026 (12 new tests; 542 pass; full run 1.9 million records; checked in the browser) |
| 14h | Data-integrity checks `QueryLibrary.run_checks()` and the Data checks tab on SQL queries (D-70) | R-3, R-3.9 | ☑ 9 Dec 2026 (5 new tests; 547 pass; checked in the browser) |
| 14i | Class diagram generated from the code: `make_class_diagram.py` → `evidence/class_diagram.mmd` and `.png` (D-71, E-11) | R-1.1, R-8 | ☑ 9 Dec 2026 (11 new tests; 558 pass; dashboard checked after the `__main__` guard) |
| 15a | "Did you mean" suggestions on Search and filter by edit distance, `NameMatcher` (D-72, E-12) | R-3.6, R-5 | ☑ 9 Dec 2026 (9 new tests; 567 pass; checked in the browser) |
| 15b | Error bursts (sliding window over a deque) on the Activity log (D-73) | R-7, R-5 | ☑ 9 Dec 2026 (7 new tests; 574 pass; checked in the browser) |
| 15c | Member lifetime, variety, loyalty and heap leaderboards on Members (D-74) | R-4, R-5.1 | ☑ 9 Dec 2026 (4 new tests; 578 pass; checked in the browser) |
| 15d | Unusual days (z-scores) tile on the Overview (D-75) | R-4.4 | ☑ 9 Dec 2026 (4 new tests; 582 pass; checked in the browser) |
| 15e | Percentiles (basket size, trips) and concentration (top shares, Gini, Lorenz curve) on Statistics (D-76) | R-4, R-4.5 | ☑ 9 Dec 2026 (8 new tests; 590 pass; checked in the browser) |
| 15f | Column profile (filled, missing, different, failing values, valid range) on Load data (D-77) | R-2, R-6.2 | ☑ 9 Dec 2026 (4 new tests; 594 pass; checked in the browser) |
| 15g | Rows set aside with their raw values and counts by reason on Load data (D-78) | R-2, R-6.2 | ☑ 9 Dec 2026 (2 new tests; 596 pass; checked in the browser) |
| 15h | Transaction rollback demo (atomicity, foreign-key failure or cancel) on SQL queries (D-79) | R-3, R-6 | ☑ 9 Dec 2026 (3 new tests; 599 pass; checked in the browser) |
| 15i | Pair-feature table (8 features per item pair) for machine learning on Item relationships (D-80) | R-5, R-6.3 | ☑ 9 Dec 2026 (2 new tests; 601 pass; checked in the browser) |
| 15j | Lift heat map of the most bought items on Item relationships (D-81) | R-4.6, R-5 | ☑ 9 Dec 2026 (4 new tests; 605 pass; checked in the browser) |
| 15k | Glossary page: 15 terms with formulas and worked examples from the data (D-82) | R-6.1, R-6.2 | ☑ 9 Dec 2026 (2 new tests; 607 pass; checked in the browser) |
| 15l | Brief verification checklist, coverage evidence (E-13), refreshed evidence and a saved-chart legend fix (D-83) | R-8 | ☑ 11 Dec 2026 (1 new test; 608 pass) |
| 15m | Data structures page (graph, heap, date tree side by side; tree and scale tabs moved from SQL queries) and the Deploy button hidden (D-84) | R-5, R-6.2 | ☑ 11 Dec 2026 (2 new tests; 610 pass; checked in the browser) |

## Project setup (step 0)
- Project folder and Git repository: `Assignment/Individual/` (branch `main`).
- Dataset: `data/Supermarket_dataset_PAI.csv`, byte-identical copy of the provided file.
- Generated files go in `output/`, which Git ignores (with `__pycache__/` and `.DS_Store`).
- Virtual environment: `~/.venvs/pai-basket` (Python 3.12.16, SQLite 3.54.1), outside Google Drive. Packages (installed 1 Dec 2026 for steps 7 and 10): `requirements.txt` — streamlit 1.67.0, matplotlib 3.11.2, networkx 3.7.
- Run code with `~/.venvs/pai-basket/bin/python`.
- Tests must be run from inside `Assignment/Individual/` (the terminal usually starts in the Masters folder, so `cd` there first). Run all tests from the project folder: `~/.venvs/pai-basket/bin/python -m unittest test_data_loader test_data_cleaner test_database_manager test_basket_repository test_co_occurrence_graph test_basket_analytics test_visualisation_service test_report_exporter test_activity_logger test_basket_system test_query_library test_basket_errors test_ranking_heap test_algorithm_timer test_recommendation_evaluator test_page -v` (one `test_<module>.py` per class; 424 tests after D-61).
- Run the dashboard from the project folder: `~/.venvs/pai-basket/bin/streamlit run app.py`, then open http://localhost:8501.

Each step ends with: tests written (including boundary values) → all tests pass → Git commit → review summary to you.

## Still to do (yours)
- **Screenshots of the system running** (R-8). Suggested set, with `streamlit run app.py` open: (1) Load data — the current-dataset card, a checked file's pipeline with the before/after rows and item names tidied, and the edits-undone warning (make one edit first); (2) Search and filter with several filters combined, showing the Baskets and SQL used tabs; (3) Edit baskets — a basket with a changed quantity, a removed item and an added row in the review, then the before/after view with Undo; (4) Statistics for March 2015 (key figures with changes vs February, insights, an item lookup); (5) Charts dashboard with four charts, plus the 2014 vs 2015 chart and item trends with a hover tooltip showing; (6) Item relationships: whole milk in the Item explorer (with the 'less often than chance' warning), a clicked pair in Strongest pairs, the Compare items tab drawn by lift, and a Related group network; (7) SQL queries page — a library query with its `?` values and chart, the schema panel open, and the SELECT box refusing an UPDATE; (8) Activity log — key figures and charts, the Data changes tab and the Problems tab; (9) the test run showing all tests OK. Also worth capturing: an upload with a set-aside row, and View records after jumping to a date (row marked ▶, basket-size bars) with a row clicked open (trip x of n, timeline, "Often bought with this basket" and member profile).
- **Reflective report** (2,800 words, 10 sections). Material: `BUILD_LOG.md` (decisions, bugs, measurements), `REQUIREMENTS.md` (decisions D-1–D-62, exceptions E-1–E-10), `evidence/`.
- **Ask the module tutor** how to submit the code and database, since Tabula takes only PDF/DOC/DOCX (Q-1).
