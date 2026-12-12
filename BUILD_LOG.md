# Build Log (for the reflective report)

## 1 December 2026 — Requirements analysis
- Read the individual coursework brief (70%), the individual scenario and the 100-point marking rubric; checked that the duplicate copies of the rubric and dataset are identical.
- Noted the deadline (14 Dec 2026, 12:00) and that Tabula accepts only PDF/DOC/DOCX, so how to submit code is an open question for the tutor.
- Profiled the dataset with a short script: 38,765 rows, no missing values, all dates valid (DD-MM-YYYY, 2014–2015), 3,898 members, 167 item names, 14,963 baskets, 759 repeated member-date-item rows, and item names with trailing spaces or capitals.
- Built an inventory of what the lecture slides and labs teach (libraries, SQL features, data structures, testing style) so every design choice can be checked against it.
- Finding: the materials never parse text into dates (`strptime` / `to_datetime` are absent), never create SQL indexes, and never use config files — any of these will need an approved exception.
- Finding: the machine's default `python3` is 3.9, which cannot run the `list[str] | None` type-hint style the labs use; Python 3.12 is also installed. Neither has pandas, matplotlib or networkx installed yet.
- Wrote the requirements checklist (`REQUIREMENTS.md`) and proposed a 13-step build order (`BUILD_PROGRESS.md`).

## 1 December 2026 — Design decision D-1
- Chose Python's built-in `csv` module over pandas for loading and cleaning. Reason: it is used in the labs, and the pandas cleaning functions needed (`duplicated`, `str.strip`, `to_datetime`, `groupby`) are not in the course materials. Grouping and counting will be done in SQL instead. Trade-off to discuss in the report: more hand-written code, and pandas as the industry alternative.

## 1 December 2026 — Design decision D-2
- Chose Python 3.12 in a virtual environment over the Mac's default Python 3.9, because 3.12 supports the `list[str] | None` type-hint style used in the labs and a virtual environment gives a repeatable setup for the marker. (I said either was acceptable; the recommended option was adopted.)

## 1 December 2026 — Step 0: project setup
- Made `Assignment/Individual/` the project folder, following the testing lecture's advice to keep each module and its `test_<module>.py` file as separate files.
- Copied the provided dataset into `data/` unchanged and confirmed with `cmp` that it is byte-identical to the original.
- Created the virtual environment with Python 3.12.16 at `~/.venvs/pai-basket`, outside Google Drive so Drive does not try to sync its thousands of files. It includes SQLite 3.54.1 through Python's `sqlite3` module. No packages installed yet; matplotlib waits until the charts step (YAGNI).
- Initialised a Git repository (branch `main`) with a `.gitignore` for `output/`, `__pycache__/` and `.DS_Store`; `output/` holds files the program regenerates (database, exports, charts, logs).
- Known risk: the repository lives inside Google Drive, which can occasionally damage a Git repository if it syncs mid-commit.
- No unit tests for this step because it creates no classes; checked instead that the environment reports Python 3.12, the dataset copy matches, and Git is clean after the first commit.

## 1 December 2026 — Step 1: DataLoader
- Built `data_loader.py` with `DataLoader` (reads the CSV with `csv.DictReader`, as in the lab's `factory_graph_explorer.py`) and a custom `DataLoadError`.
- `load()` returns one dictionary per row with only `Member_number`, `Date` and `itemDescription`, as raw text. It does no cleaning, so the class has one job (Single Responsibility).
- `validate_columns()` stops with a plain-English error for an empty file or missing columns, naming exactly which are missing and which headers were found. A missing file gives a "could not be found" message.
- Change from the agreed design, found while writing it: a row with fewer values than the header gives `None` for the missing value (that is how `csv.DictReader` behaves), so the return type is `list[dict[str, str | None]]`, not `list[dict[str, str]]`. The cleaner will treat `None` as a missing value. Added a `short_row.csv` test for it.
- Removed the `pass` the lab example puts after an exception's docstring, because the docstring alone is enough (no redundant code).
- Wrote 15 `unittest` tests using 11 small fixture files in `test_data/`: real dataset (38,765 rows, exact columns, first row unchanged), boundaries (header only → 0 rows, one row → 1 row, short row → `None`), reordered and extra columns, and every error case (missing file, empty file, each missing column, all missing, stray space in a header).
- Bug found in my own tests before running them: I first used `assertIn`, `assertIsNone` and `assertRaises(...) as context`, which are not in the course materials. Rewrote them with the taught `assertEqual`/`assertTrue` and a `try/except`.
- Checked the error-checking helper really fails when no error is raised, so the error tests cannot pass by accident.
- Result: 15/15 tests pass on Python 3.12.16.
- Known limits: other read problems (a folder instead of a file, a non-UTF-8 file, no permission) are not turned into `DataLoadError`; they would show Python's own error. Tests must be run from the project folder because the fixture paths are relative.

## 1 December 2026 — Design decision D-7
- Decided to keep the 759 repeated member-date-item rows as a `quantity` instead of deleting them. Each combination is stored once with a count of how many times it appeared. Basket and item-pair analysis will use presence (is the item in the basket?); purchase totals will add up quantities. Reason: the data cannot tell a duplicate entry from a genuine second purchase, so keeping the count loses nothing and lets the report discuss both interpretations.

## 1 December 2026 — Design decision D-8
- Checked all 167 item names: only 4 have formatting problems (trailing spaces or capitals, 823 rows in total), and trimming, collapsing spaces and lowercasing merges no two names, so there are still 167 distinct items. Near-matches such as `chicken` / `frozen chicken` are genuinely different products.
- Decided to tidy formatting only, with no hand-written merge list, because the list would be empty for this data (no unused code). The cleaner will report which names changed and how many rows each affected, as evidence for the report.

## 1 December 2026 — Design decision D-9 and exception E-1
- Rule-4 check found that the course materials only format dates (`datetime.now().strftime`) and never parse text into dates, so date checking needs an exception whichever way it is done.
- Approved exception E-1: `datetime.strptime(text, "%d-%m-%Y")`. Chosen over hand-written `split`/`int` checks because it already handles month lengths and leap years (e.g. rejects 29-02-2015) and avoids about 15 lines of re-implemented logic.
- Dates will be stored as `YYYY-MM-DD` text so they sort in date order and the taught SQL `BETWEEN`/`ORDER BY` work for date-range searches. Unreadable dates will be set aside and counted, not silently dropped.

## 1 December 2026 — Step 2: DataCleaner
- Built `data_cleaner.py` with `DataCleaner`. `clean()` checks every raw row in order: missing or blank values, member number (whole number above zero, checked with `int()` and `except ValueError`), date (read with `strptime`, exception E-1, and written back as `YYYY-MM-DD` with the taught `strftime`), then tidies the item name (D-8) and counts repeats into a `quantity` (D-7) using a dictionary keyed by (member, date, item).
- Problem rows are set aside with their file row number and a plain-English reason, so nothing disappears silently. The provided data has none.
- `make_basket_id()` builds `<member>_<YYYY-MM-DD>` (e.g. `1808_2015-07-21`); `group_baskets()` maps each basket ID to its items.
- The cleaning report on the real data: 38,765 rows read, 0 set aside, 38,006 clean records whose quantities add back up to 38,765, 759 repeated rows across 732 combinations, 4 names changed (`cream cheese ` 358 rows, `UHT-milk` 323, `Instant food products` 60, `roll products ` 82), 167 items, 14,963 baskets — all matching the profile measured before building.
- Wrote 25 tests: the real-data figures above, plus boundaries — empty input, one row, `None`/empty/spaces-only values, member numbers `abc`, `0`, `-5`, `12.5` (rejected) and `1` (accepted), dates `31-02-2015`, `29-02-2015`, `00-01-2015`, `32-01-2015`, `01-13-2015`, `2015-07-21`, `21/07/2015` (rejected) and `29-02-2016`, `31-12-2015`, `01-01-2014` (accepted), a row repeated three times (quantity 3), the same item on two dates, two spellings of one name counted together, and basket grouping.
- Rule-4 fixes in my own test code before running: I first used `setUpClass`/`setUp` and a set comprehension, which are not in the materials. Replaced them with a module-level cleaner for the real data, a new `DataCleaner()` inside each test, and `set([...])`.
- Checked the tests can fail: breaking `tidy_item` and `parse_member_number` on purpose made 4 tests fail.
- Result: 40/40 tests pass (15 loader + 25 cleaner).
- Known limits: only the `DD-MM-YYYY` date layout is accepted; leading/trailing spaces around member numbers and dates are tolerated (`int()` and the cleaner's `strip()` ignore them); the basket ID is text, and a numeric database key can be added in step 3.

## 1 December 2026 — Design decision D-11
- Chose a four-table schema (`members`, `items`, `transactions`, `basket_items`) over one flat table. It matches the brief, stores each member and item once, and uses primary/foreign keys and joins (LO3). Trade-off to discuss: create/update/delete must keep the tables consistent.

## 1 December 2026 — Design decision D-12 and exception E-2
- Found that SQLite ignores `FOREIGN KEY` constraints unless `PRAGMA foreign_keys = ON;` is run on each connection, which the labs do not show.
- Approved exception E-2 to switch enforcement on, so the database itself refuses broken links (raising `sqlite3.IntegrityError`) instead of relying only on application code. Report point: a declared constraint is not the same as an enforced one.

## 1 December 2026 — Design decision D-13 and exception E-3
- Approved exception E-3 (`CREATE INDEX`) for three indexes matching the brief's named searches: member number and date on `transactions`, item on `basket_items`.
- Planned evidence: time a member search with and without the indexes. Expectation recorded in advance: the gain may be small at 38,006 rows, which supports a "matters at scale" argument rather than a big speed-up.

## 1 December 2026 — Design decision D-14 and exception E-4
- Rule-4 check found the labs teach `UNIQUE` on one column only. Approved exception E-4: a two-column `UNIQUE(transaction_id, item_id)` on `basket_items`, so the database guarantees one row per item per basket (matching D-7). Chosen for consistency with D-12: important rules are enforced by the database, not only by application code.

## 1 December 2026 — Step 3: DatabaseManager
- Built `database_manager.py` with `DatabaseManager` and a custom `DatabaseError`. The schema has four tables (D-11): `members` (key `member_number`), `items` (auto-numbered `item_id`, unique `item_name`), `transactions` (auto-numbered `transaction_id`, unique text `basket_code` such as `1808_2015-07-21`, foreign key to `members`) and `basket_items` (foreign keys to `transactions` and `items`, `quantity`, `UNIQUE(transaction_id, item_id)` — E-4), plus three indexes (E-3).
- The connection switches on foreign-key enforcement (E-2). `create_tables()` uses `CREATE ... IF NOT EXISTS`, so it is safe to run twice.
- `load_records()` clears old rows (child tables first), inserts members, items and transactions with `executemany`, reads the new IDs back with `SELECT`, then inserts `basket_items` — all in one `with connection:` transaction. A refresh replaces the data instead of doubling it, and a failed load rolls back completely and raises a plain-English `DatabaseError`.
- Real data loaded as predicted: 3,898 members, 167 items, 14,963 transactions, 38,006 basket items, quantities summing to 38,765. A basket rebuilt with two `JOIN`s matches the cleaner's grouping.
- Wrote 13 tests: the real-data counts and join, plus boundaries — empty tables, `create_tables()` twice, empty records, one record, quantity stored, loading twice, a failed load (quantity `None`) keeping the previous data, a basket item pointing at transaction 999 refused (proves E-2), the same item twice in one basket refused (proves E-4), and the three indexes present (reads `sqlite_master`, counted under E-3).
- Rule-4 fix before running: first draft built dictionaries with `dict(pairs)`, which the materials do not use; replaced with dict comprehensions, which the graph labs use.
- Checked the tests can fail: separately switching foreign keys off, removing the two-column UNIQUE, skipping the clear-out, and removing the single transaction each made a test fail.
- Index evidence (D-13), measured on a file database with all 3,898 members searched three times, best run kept: with indexes 45 ms in total (about 11 µs per search); without them 15,707 ms (about 4,030 µs per search) — roughly 350× faster. SQLite's query plan confirms why: with the index it SEARCHes `transactions` by member; without it, it SCANs all of `basket_items`.
- My prediction was wrong: before building I recorded that the gain might be small at 38,006 rows. It was large, because without the member index every search has to read the whole basket table. Good material for the report's efficiency and scalability discussion.
- Measurement note: my first timing run printed an unchanged query plan after the indexes were dropped, because the plan came from a cached statement on the same connection. Re-measured with fresh connections; the figures above are from that run. `EXPLAIN QUERY PLAN` was only used for this one-off evidence, not in the program.
- Side finding: SQLite automatically builds an index for the two-column UNIQUE rule (E-4), which the search uses to find a basket's items — so E-4 also helps performance.
- Result: 53/53 tests pass (15 loader + 25 cleaner + 13 database).
- Known limits: the real database file is not created yet (the menu does that in step 10); auto-numbered IDs keep counting up after a refresh rather than restarting at 1.

## 1 December 2026 — Design decision D-16
- Chose item-level create/update/delete (one item in one basket) over whole-basket editing, because it matches the one-row-per-item storage and lets staff correct a single wrong item. Deleting a basket's last item also removes the empty basket so no empty transactions are left behind.

## 1 December 2026 — Design decision D-17
- Adding an item will only accept names already in the `items` table (after the same tidying as the cleaner), so typos cannot create fake products and distort item counts. Trade-off for the report: staff cannot record a genuinely new product without refreshing the dataset.

## 1 December 2026 — Design decision D-18
- Decided against a separate whole-basket delete: item-level delete meets the brief's "delete records" and already removes empty baskets, so the extra method would be unrequired code (YAGNI).

## 1 December 2026 — Step 4: BasketRepository
- Built `basket_repository.py` with `BasketRepository` and a custom `RepositoryError`. It uses the `DatabaseManager`'s connection (composition) and a `DataCleaner` to check user input with exactly the same rules as the CSV (DRY): member numbers, `DD-MM-YYYY` dates, and tidied item names.
- Searches (R-3.5, R-3.6): `get_records(limit)`, `search_by_member`, `search_by_item` (partial `LIKE` match, so "milk" finds butter milk, condensed milk, uht-milk and whole milk), `search_by_date`, and `search_by_date_range` (inclusive `BETWEEN`; a start after the end is refused). All share one `SELECT` with two `JOIN`s; only a fixed `WHERE` clause changes, and values always go in as `?` parameters.
- Changes (R-3.7, R-3.8): `add_item` (creates a new member/basket when needed, refuses unknown items (D-17), duplicates (E-4, "update its quantity instead") and quantities below 1), `update_quantity` (refuses 0 with a hint to delete instead, and items not in the basket, using `rowcount`), and `delete_item` (removes an emptied basket, keeps the member). Each runs in one transaction.
- Rule-4 fix before running: replaced `SELECT 1` existence checks (not in the materials) with selects of real columns.
- Bug in my own tests: the first run had 3 failures because the small test database only knew 3 item names, so "butter" was refused as unknown before the code reached the case being tested. Fixed the fixture (added a basket containing butter) rather than the code.
- Gap found by deliberately breaking the code: removing the transaction from `add_item` made no test fail. On one in-memory connection an uncommitted change still looks saved. Added a test that writes to a database file and closes and reopens it after each of add, update and delete; now removing any of the three transactions fails a test. A second attempt at this test still missed it, because a later commit also saved the earlier change — so each change is now checked straight after it is made.
- Other deliberate breaks also caught: not removing empty baskets, allowing start > end, exact instead of partial item match, allowing quantity 0, ignoring a missing item on update.
- Search results checked against independent Python counts over the cleaned records (member 1808, items containing "milk", 21-07-2015, March 2015, the whole date range = 38,006 with first date 2014-01-01 and last 2015-12-30).
- Result: 85/85 tests pass (15 + 25 + 13 + 32).
- Known limits: only the first N records can be viewed (no paging); `%` or `_` typed into an item search act as SQL wildcards; a test that fails part-way can leave `test_data/test_repository.db` behind (Git ignores it and the next run deletes it).

## 1 December 2026 — Design decision D-20
- Chose the item co-occurrence graph (option A) for R-5. Reasons: it fits basket data naturally, it produces two required analytics (item combinations and "also bought") itself, every part is in the materials, and it links to recommendation systems for the AI-relevance section. Rejected the heap (overlaps SQL ORDER BY/LIMIT) and the binary search tree (duplicates the indexed SQL date-range search).

## 1 December 2026 — Design decision D-21
- Chose to write our own `CoOccurrenceGraph` (weighted adjacency list as a dictionary of dictionaries) instead of using `networkx`, so the data structure and algorithm being assessed are our own code. `networkx` stays an option for drawing only.

## 1 December 2026 — Graph measurements and design decision D-22
- Built the co-occurrence graph from the real data in a throwaway script (not project code) to inform the algorithm choice: 167 items, 6,260 links, density 0.45; 14,758 of 14,963 baskets have two or more items. Most connected: whole milk (155 neighbours), other vegetables (153), rolls/buns (152). Strongest pair: other vegetables + whole milk (222 baskets). 2,249 links have weight 1.
- Chose neighbour ranking plus a BFS restricted to strong links (minimum weight). A plain BFS would be uninformative on a graph this dense, which is itself a point for the report.

## 1 December 2026 — Design decision D-23
- Chose a command-line menu for the presentation layer (R-6.1). It uses only taught tools (`input()` and `while` loops), covers all required actions, and is the simplest to test. Rejected a notebook (awkward for create/update/delete) and Streamlit (exception plus install and testing risk 13 days before the deadline). Before this, demonstrated the built pieces (loader, cleaner, database, repository) working together from a script, since no frontend exists yet.

## 1 December 2026 — Step 5: CoOccurrenceGraph (moved before analytics)
- Swapped the build order so the graph (now step 5) comes before the analytics (now step 6), which will reuse it for item pairs and "also bought" instead of repeating that logic in SQL.
- Built `co_occurrence_graph.py` with our own `CoOccurrenceGraph` (D-21) and a custom `GraphError`. Data is a weighted adjacency list (dictionary of dictionaries) stored in both directions; weight = number of baskets containing both items. `add_basket()` builds pairs with nested loops (O(k²) per basket); `add_records()` reuses the cleaner's `group_baskets()`.
- Algorithms (D-22): `also_bought()` (top-k neighbours, O(d log d)), `top_pairs()` (each edge once, O(E log E)), `most_connected()` (by degree, O(V log V)) and `related_items()` — a breadth-first search with `collections.deque` that follows only links of at least `min_weight` (O(V + E)). Ties are broken alphabetically so results are reproducible.
- Added `BasketRepository.get_all_records()` (one line plus a test) so the graph can be built from the database, including any add/update/delete changes.
- Real-data results match the earlier throwaway measurement: 167 items, 6,260 links; whole milk has 155 neighbours, its top five being other vegetables 222, rolls/buns 209, soda 174, yogurt 167, sausage 134; top pair other vegetables + whole milk (222); most connected whole milk 155, other vegetables 153, rolls/buns 152.
- Timing evidence: building the whole graph takes about 22 ms (best of 5) for 14,963 baskets (largest 10 items) needing 37,686 pair updates (Σk(k−1)/2) — the build cost depends on pairs per basket, not on the number of rows. One BFS over the whole graph (min_weight 1, reaching all 166 other items) takes about 2.7 ms.
- Finding for the report: BFS from yogurt reaches 10 items at min_weight 100, 28 at 50 and 63 at 20. Very popular "hub" items (whole milk, other vegetables) link to almost everything, so raw co-occurrence counts favour popular products; a measure that adjusts for popularity (e.g. lift in association-rule mining) would be a future improvement. Corrected my earlier suggestion that 50 is a good default; the menu's default will be chosen in step 10.
- Wrote 25 tests: exact adjacency for hand-made baskets, symmetric weights on the real graph, single-item baskets, repeated items counted once, empty graph, grouping by basket; `also_bought` with k = 1 and k above the neighbour count, alphabetical tie-breaks, isolated items; `top_pairs` listing each pair once; `most_connected`; BFS following strong links only, `min_weight` equal to a link's weight, `min_weight` 1, above every link, isolated start, and breadth-first order; errors for unknown items, k = 0 and min_weight = 0; real-data figures.
- Gap found by breaking the code on purpose: replacing the queue with a stack (turning BFS into depth-first) passed all tests, because my order test used a graph where both give the same answer. Rewrote it with a graph where breadth-first gives x, y, z, w and depth-first gives x, y, w, z; the stack version now fails. Five other deliberate breaks (`>` instead of `>=`, one-way links, pairs listed twice, weakest-first sort, repeated items counted twice) were each caught.
- Result: 111/111 tests pass (15 + 25 + 13 + 33 + 25).
- Known limits: the graph is rebuilt from scratch when needed rather than updated incrementally; weights are raw counts that favour popular items; item names given to the graph must already be tidied (the menu will tidy user input).

## 1 December 2026 — Design decision D-25
- Decided that every statistic can be limited to a date range, month or year, applied as a SQL `WHERE` condition, instead of only filtering record lists. Reason: comparing periods is what makes the analytics useful for decisions, and it makes R-4.8 visible in the outputs. Month/year use the stored `YYYY-MM-DD` text, so no untaught SQLite date functions are needed.

## 1 December 2026 — Who writes step 6

## 1 December 2026 — Design decision D-26
- Member activity will show both trips (baskets) and items bought (sum of quantities), ranked by trips and then items. Measured beforehand: the two rankings share only 2 of their top-10 members, and five members tie on 11 trips, so one measure alone would hide part of the picture.

## 1 December 2026 — Design decision D-27
- Basket activity will be available daily (SQL `GROUP BY` on the date) and monthly (totalled in Python from the daily rows, since SQL month grouping needs untaught date functions). Monthly gives a readable two-year trend; daily makes a single filtered month meaningful.

## 1 December 2026 — Rule 4 restated
- Restated the rule for the course materials: only go outside the slides and labs when a feature is close to what was taught and earns extra marks. Applying it to the step 6 specification removed `COUNT(DISTINCT …)` (not in the materials, no mark benefit) in favour of taught `SELECT DISTINCT` / `GROUP BY` with Python counting.

## 1 December 2026 — Step 6 specification agreed (D-28)
- Agreed the specification for `BasketAnalytics`, which I am writing myself. Key choices: one period filter as a `BETWEEN` date range (months end on "-31", which works because dates are compared as text), so date range, month and year share one SQL form; `graph_for(period)` reuses the step 5 graph for filtered pairs and "also bought"; only taught SQL (no `COUNT(DISTINCT)`).
- Expected values for my tests were computed independently from the cleaned data, e.g. whole milk is the most bought item (2,502), the average basket has 2.54 different items, March 2015 has 573 baskets, and in 2014 no basket had more than 6 items while 2015 had baskets of up to 10.

- Checked what the brief says about Streamlit: it is one of four example interfaces (command-line menu, notebook, simple GUI, Streamlit) and appears in the list of tools to discuss in report section 8; it is not required and the rubric gives no specific marks for it.
- Installed streamlit 1.67.0, matplotlib 3.11.2 and networkx 3.7 into the virtual environment and pinned them in `requirements.txt`.

- Built `basket_analytics.py` exactly to the agreed specification (D-28): `summary`, `item_frequency` (most/least by summed quantity), `member_activity` (trips then items, D-26), `daily_activity` (SQL `GROUP BY` date) and `monthly_activity` (Python totals from the daily rows, D-27), `basket_sizes` and `average_basket_size` (different items per basket), `graph_for(period)` (reuses the step 5 graph and the repository's shared query), and `month_period`/`year_period` (ranges ending on "-31", compared as text).
- Every statistic takes an optional period, applied as one fixed `WHERE ... BETWEEN ? AND ?` clause; a period starting after it ends is refused. Only taught SQL: distinct members/items are counted with `SELECT DISTINCT` + `len()`, and member activity merges two `GROUP BY` queries in Python (no `COUNT(DISTINCT)`).
- Wrote 26 tests using the independently computed expected values: all-data figures, March 2015 and the year 2014, `k` = 1 / above the row count / 0, month 0 and 13, year 0, an empty period (all zeros and empty lists), a single-day period, the February "-31" text comparison, and `graph_for` matching the step 5 graph (167 items, 6,260 links) and March 2015 (138 items).
- All 26 passed on the first run. Deliberately breaking the code 7 ways (least-bought using DESC, no items tie-break, monthly totals not added up, no zero-basket guard, no start-after-end check, wrong BETWEEN end, wrong month limits) made tests fail each time.
- Result: 137/137 tests pass.
- Known limits: members with no remaining baskets are not counted in `summary()`; months and years are passed as numbers, so the interface must turn user input into numbers first.
- Process slip (recorded honestly): the step 6 commit (`492adca`) was made in the same command as a full-suite run that reported 1 error, because the commit followed `tail`, whose exit status is always 0. Investigation showed the "error" was not a failing test: zsh does not split `$T` into separate words, so unittest received one invalid module name and no tests ran. Re-running the full suite three times gave 137/137 passing each time, so the committed code is correct, but it was committed before being verified. From now on the full suite is run by a script that stops on any failure before a commit is attempted.

- Built `visualisation_service.py`: five charts that each take data from the analytics or the graph and return a matplotlib figure — top items and most active members (horizontal bars, `ax.barh` as in the materials), baskets over time (line chart, monthly or daily; E-6), basket sizes (bar chart; E-6), and the "customers who bought X also bought…" network drawn with networkx (taught in the graphs tutorial). `save()` writes a PNG; empty data raises a plain-English `VisualisationError`.
- Checked the charts by eye on the real data, not only by tests. The monthly chart shows basket counts falling from about 650–710 a month in 2014 to about 540–640 in 2015 (a point for the analytics discussion). The first network chart had item names spilling outside small circles ("whole milk" cut off) and line widths that hardly differed; fixed by larger, lighter nodes, widths scaled between the weakest and strongest link shown, and the shared-basket count printed on each line.
- That fix made 2 of my tests fail because they counted all text on the chart, which now included the new line labels; updated the tests to expect node names plus counts.
- Wrote 11 tests: one bar/point per data row, largest bar at the top, label thinning for a 728-day series, network shows the item and its top-k neighbours with counts, one-row data, empty data refused for every chart, and saving writes a real PNG file. Four deliberate breaks (bar order, k + 1 neighbours, no empty check, no label thinning) were each caught.
- Result: 148/148 tests pass.
- Known limits: chart layout was checked by eye on the real data only; a very long item name could still crowd its circle.

- Built `report_exporter.py`: `export_records()` writes any list of basket records (for example a filtered search) and `export_table()` writes any statistics table (header + rows) to CSV in an export folder, which is created when needed with the taught `os.makedirs(..., exist_ok=True)`.
- Rule-4 check: the materials read CSV files but never write them. Used `csv.writer` from the same module (exception E-7, for my review) because hand-written commas would break any value that contains a comma. Excel export was left out because it needs an extra package (openpyxl) not in the materials (D-32).
- Safety: file names must be plain names ending in `.csv`, so an export cannot be written outside its folder; write problems become a plain-English `ExportError`.
- Wrote 7 tests that write a file and read it back with `csv.reader`: records round trip, no records (header only), table round trip, a value containing a comma stays one column, exporting twice replaces the file, a missing folder is created, and bad names (`.txt`, `../`) are refused. Four deliberate breaks were each caught. Test files are deleted afterwards.
- Result: 155/155 tests pass.

- Built `activity_logger.py`: `log_action()` and `log_error()` append one timestamped line (`YYYY-MM-DD HH:MM:SS | INFO/ERROR | message`) to a log file using the taught `open(..., "a")` and `datetime.now().strftime`; `recent_entries(n)` returns the latest entries newest first for the dashboard. Line breaks inside a message are collapsed so each entry stays on one line.
- Chose this over the taught `logging.basicConfig` (D-33): basicConfig can only be configured once per program, but Streamlit reruns the whole app script on every click, and a self-contained class is easier to test. The `logging` module is the alternative to compare in the report.
- Rule-4 fix before committing: my first version used `os.path.dirname` (not in the materials); changed the logger to take the folder and file name separately and join them with the taught `os.path.join`.
- Wrote 8 tests: line format (timestamp parsed back with `strptime`, level, message), ERROR level, appending order and newest-first reading, limit of 1, multi-line message kept on one line, no log yet gives an empty list, count 0 refused, folder created when missing. Five deliberate breaks were each caught. Test log files are deleted afterwards.
- Result: 163/163 tests pass.

- Built `basket_system.py` (`BasketSystem`): one object that owns the database and every service (composition) and does loading/refreshing (loader → cleaner → database, with the cleaning report) and five fixed example SQL queries (GROUP BY, HAVING, BETWEEN, LIKE, JOIN), each stored with its column headings. Added `BasketRepository.item_names()` so the dashboard offers known items as a list.
- Built `app.py`: a `Dashboard` class with one method per page — Load data, View records, Search and filter, Edit baskets, Statistics (period filter), Charts, Item relationships (graph algorithms), SQL queries, Activity log. Every table can be exported to CSV; every expected error is shown in plain English and written to the activity log.
- Wrote 7 `BasketSystem` tests (empty system, full load and report, refresh undoes edits, bad path keeps existing data, every example query runs with matching headings, example results, queries on an empty database) and 1 `item_names` test. Rule-4 fix: replaced `shutil.rmtree` (only `shutil.copy` is in the materials) with `os.remove`/`os.rmdir` in the test clean-up.
- Ran the dashboard and checked every page in the in-app browser:
  - Security: the first run listened on all network interfaces (Streamlit printed a "Network" and an "External" URL). Stopped it and added `.streamlit/config.toml` so it only listens on `localhost`.
  - Bug: after the first load the sidebar still said "No data yet" and showed no pages, because it was drawn before the load in the same run. Fixed by redrawing once (`st.rerun`) after the first load. That made the "loaded" message vanish; fixed by keeping it until the user leaves the Load page.
  - Bug: the "Most common pairs" table had two columns both named "item", so one disappeared when rows were turned into dictionaries. Renamed the second "bought with"; confirmed all three columns show.
  - Verified in the browser: wrong file path error; load (38,765 rows read, 0 set aside, 759 repeats, 4 names tidied, 3,898 members, 14,963 baskets); view 50 records and export (CSV of 50 rows + header written to output/exports); add an item, duplicate refused, blank member refused, quantity 0 refused with the delete hint, quantity changed to 5, item deleted, second delete refused; statistics for all data, January 2014 (665 baskets) and March 2015 (1,671 / 1,722 / 531 / 138 / 573, average 2.92, daily view); four charts drawn with no errors; item relationships (167 items, 6,260 links; whole milk's neighbours; BFS reaches 10 items at 100); SQL page result (whole milk 2,502); member search back to 10 records after the add/delete; activity log listing every action and error.
- Result: 171/171 tests pass.
- Known limits: Streamlit reruns the page on every click, so "viewed statistics/charts" entries are logged each time a page is redrawn, which makes the log repetitive; the "start date after end date" error was tested in unit tests but not clicked through in the browser; the dashboard itself has no automated tests (Streamlit's own test tool is not in the materials), so it was checked by hand.

- Wrote `make_evidence.py`, which rebuilds a fresh `evidence/basket.db` from the CSV and writes `schema.sql`, `cleaned_records.csv` (38,006 records + header), `cleaning_report.md`, `example_sql_outputs.md` (five queries with their SQL and results), `analytics_summary.md`, `graph_evidence.md` (size, density 0.45, algorithm outputs with Big-O, timings: build ≈78 ms including fetching records from the database, one full BFS ≈2.75 ms) and six charts. Simplified my first draft: a separate `ReportExporter` for the evidence folder instead of changing the system's exporter, and the schema written exactly as `DatabaseManager` stores it.
- New finding from the evidence: 2015 had fewer baskets than 2014 (6,982 vs 7,981) but larger ones (average 2.86 vs 2.26 different items; 2014 baskets never exceeded 6 items) — worth discussing in the analytics section.
- Wrote `README.md`: purpose, Python 3.12 requirement, installation, running the dashboard and the tests, regenerating evidence, code structure, schema, key decisions and an AI-use statement.
- Not done: screenshots of the running system (cannot be saved as files from here — listed for me in BUILD_PROGRESS) and the reflective report (mine to write).
- Result: 171/171 tests pass; the README's test command was run as written.
- Process slip (recorded honestly): the step 11 commit (`19d42be`) included this log entry but not the matching updates to REQUIREMENTS.md and BUILD_PROGRESS.md, because my update script stopped on a text match it could not find; the records briefly disagreed. Corrected in the next commit.
- Found while checking the records: the R-7 extension list still showed "handle invalid inputs", "add/update/delete" and "unit tests" as not done, because a step-10 text replacement used different wording and silently matched nothing. Corrected; R-7 now shows 7 of the 8 extension features done (no separate configuration file). Note for regenerating evidence: `graph_evidence.md`'s timing line changes on every run, as timings vary.

## 1 December 2026 — Making the dashboard work like a real tool (D-37)
- I asked for everything to be functional and interactable "as if it's an actual thing", still using only the module resources.
- Audit first: drove every page and control headlessly (every period type on Statistics, Charts and Item relationships; every item in January 2014 on the graph page; every example SQL query; every search mode; 40,000 records; exports; start-after-end dates, blank and invalid input). No crashes; every expected error appeared in plain English. (The audit used Streamlit's own testing tool from a scratch folder; it is not part of the project, because that tool is not in the materials.)
- Gaps a real user would hit, now closed: (1) uploading a CSV, not just typing a path — `BasketSystem.save_upload()`; (2) browsing all records page by page — `BasketRepository.get_records_page()` with `LIMIT` plus list slicing, because `OFFSET` is not taught; (3) editing blind — the Edit page now shows the member's basket for the chosen date and only offers items already in it for change/delete; (4) the activity log repeating "viewed…" on every redraw — views and searches are now logged only when they change, and the example-SQL log entry moved from `BasketSystem` to the page; (5) a search with no matches now says so.
- Added 9 tests: record count; pages that follow on from each other; last partial page (6 records on page 761 of 50) and the empty page after it; page size 1; page/size below 1 refused; `get_basket` (member 1808 on 21-07-2015 = candy, rolls/buns, tropical fruit; no basket on 22-07-2015); `get_basket` input checks; upload saved and loaded; non-CSV upload refused.
- Checked the new behaviour headlessly: last page shows records 38,001–38,006; add butter ×2 → change to 4 → delete, with the basket table updating each time; a date with no basket explains why nothing can be changed; three extra redraws of Statistics added no extra log lines.
- Checked the upload in a real browser on a separate copy of the app (port 8502, its own database) so the dashboard I was using was not wiped: a 4-row CSV with a repeat, a badly spaced "Yogurt " and the impossible date 31-02-2015 gave rows read 4, set aside 1 (row 5, invalid date, shown in a table), repeats 1, name tidied, 2 records stored.
- Result: 180/180 tests pass.
- Known limits: paging reads more rows the further you go (no `OFFSET`); the activity log can still show the same view twice if you switch away and back.

## 1 December 2026 — Combined Search and filter (D-38)
- Rule-4 check before building: `WHERE … AND …`, `LIKE`, `BETWEEN`, `GROUP BY`, `HAVING` are taught; subqueries (`IN (SELECT …)`) are not, so basket size and item popularity are applied in Python after the SQL query.
- Built `BasketRepository.search()` (all filters optional, combined with AND, WHERE built from fixed clauses with `?` values, returns the records plus the SQL and parameters), `basket_sizes()`, `popular_items()` (GROUP BY … HAVING) and `baskets_from()`; `BasketAnalytics.summarise_records()` for the Summary tab. Removed the four step-4 single-criterion searches and moved their tests to `search()`.
- Rule-4 fixes while writing: replaced dictionary unpacking (`{**basket}`) and `list +=` with a plain loop and `.append`, which the materials use.
- Rebuilt the page: one filter panel (member, item, period, basket-size slider, popularity threshold); a heading stating the active filters in words; headline counts; tabs for Records, Baskets (full basket size and the items that matched), Summary (top items and members within the results) and SQL used (the exact parameterised query and its values, with a note on SQL injection); CSV export from each tab.
- Tests: 17 new repository tests (each filter alone, all together, member+item, whole-basket size boundaries 1–1 = 205 baskets and 10–10 = 1, popularity at an exact item total and within a period, blank text = no filter, invalid sizes and totals, a SQL-injection string never reaching the SQL text, baskets view) and 4 analytics tests (summary of all records equals the SQL statistics; March 2015 agrees; no records; k = 0). Expected values come from independent Python counts. Six deliberate breaks (size `>` instead of `>=`, HAVING `>`, OR instead of AND, popularity ignoring the period, no min > max check, untidied item text) were each caught.
- Checked the page headlessly: no filters = 38,006 records; member 1808 + "fruit" = 2 baskets with their full sizes; March 2015 + size 8–10 = 8 baskets, + popularity 60 = 6 items; invalid member, backwards range and no-match messages; basket export written. Checked the layout in the browser ("milk" = 3,044 records in 2,958 baskets).
- Result: 192/192 tests pass (corrected: I first recorded 201 by adding the 17 new search tests without subtracting the 9 old search tests they replaced; repository tests went from 41 to 49, analytics from 26 to 30).
- Known limits: the backwards-date message shows dates as YYYY-MM-DD rather than DD-MM-YYYY; basket size and popularity filters read all matching rows before filtering in Python, which would be slower on a much larger dataset (a subquery would push this into SQL).

## 5 December 2026 — Visual restyle (D-39)
- Added a `[theme]` and `[theme.sidebar]` section to `.streamlit/config.toml` (light base, #3B6D11 primary green, pale green inputs, sidebar and table headers, medium corner radius, widget borders) and changed the chart colour constants in `VisualisationService` to matching greens (bars dark green, lines mid green, network centre node light green with pale green neighbours). No program logic changed.
- Checked by eye in the browser: Load data, Charts and Search and filter pages (buttons, sidebar, metrics, tabs, table headers) and rendered the network and monthly line charts to confirm labels and lines stay readable. Regenerated `evidence/charts` so the evidence matches the new colours.
- Result: 192/192 tests pass (the chart tests check content, not colours, so they were unaffected).

## 5 December 2026 — View records redesigned for a client (D-40)
- Repository: sortable records (`RECORD_SORTS`, fixed `ORDER BY` text chosen by name, so user input never reaches the SQL), basket pages and basket sorts (newest, oldest, member, largest basket — grouped and sorted in Python), `basket_count()`, `date_range()` (MIN/MAX), `get_basket_by_code()`. Paging still `LIMIT` + slicing (no `OFFSET`).
- `DataCleaner.display_date()` turns `2015-07-21` into `Tue 21 Jul 2015`; `BasketAnalytics.member_profile()` gives trips, items bought, first/last visit and top three items.
- Page: summary strip, Baskets/Items view, sort, rows per page, First/Previous/Next/Last with "Page x of y" (back to page 1 when the view, sort or size changes), readable column names with the ID hidden, click-a-row detail panel (whole basket + member profile) and an "Edit this basket" button that opens the Edit page already filled in, plus export of the page or everything in the chosen order.
- Fixes before running: the page first referred to a `cleaner` that `BasketSystem` does not have (it lives on the repository); export file names did not match the button names; a centred page label used HTML (not in the materials) — replaced with plain bold text; dropped a possibly deprecated button option.
- Bug in my own test: I expected member 1808 to have 5 trips, a number carried over from the mock-up's illustrative figures; the real data has 4 (29 Nov 2014, 15 Dec 2014, 4 Feb 2015, 21 Jul 2015). Corrected the test, not the code.
- Tests: 13 new — each record sort against Python sorting, sorted pages following on, unknown sort refused, basket count and date range (and an empty database), all baskets against independent grouping, basket sorts, basket pages including the last partial page (13 baskets on page 599 of 25) and the empty page after it, basket lookup by code, readable dates (including 29 Feb 2016), and the member profile against Python counts and for a member with no baskets.
- Checked headlessly (paging buttons, sorts, view switch, 100 rows = 381 pages, export) and in the browser (clicked a row: basket and member 1769's profile appeared; "Edit this basket" opened the Edit page with member 1769 and 30/12/2015 filled in). Found in the browser and fixed: the "Covering" figure was cut off, now "Jan 2014 – Dec 2015" with the full dates on hover; the Edit page's basket heading now uses the same readable date.
- Result: 205/205 tests pass.
- Known limits: the baskets view groups all 38,006 records in Python each time a page is drawn (fast here, but a scalability point); exporting "all" items writes 38,006 rows.

## 5 December 2026 — Statistics page redesigned for a client (D-41)
- New `BasketAnalytics` methods: `previous_period()` (month → previous month, January → previous December, year → previous year, using whole-number arithmetic; returns None for all data and date ranges because "the same length of time before" needs `timedelta`, which is not in the materials), `key_figures()`, `baskets_per_item()`, `item_detail()`, `trips_distribution()`, `weekday_activity()` (weekday from `strptime`/`strftime("%a")`), `busiest_and_quietest()` and `insights()`. New charts: `weekday_chart()`, and `activity_chart()` gained a y-axis label so it can draw an item's monthly units.
- Page: key figures with ▲/▼ changes vs the previous period, a box of three insight sentences, and Items / Members / Activity / Basket sizes tabs, each with its table beside its chart. The member-profile block is now shared with View records instead of being written twice.
- Findings: March 2015 had 27 more baskets than February (573 vs 546) and larger baskets (2.92 vs 2.78 items); whole milk was in 15.8% of all baskets (19.5% in March 2015); the day-of-week pattern is almost flat (2,067–2,188 baskets per weekday), which suggests the dataset does not reflect real weekly shopping rhythms — a limitation to mention in the report.
- Tests: 14 analytics tests (previous month and year, January → December, no comparison for all data or ranges, the first month in the data having an empty previous period, key figures incl. an empty period, item detail against Python counts, the top item's monthly units adding to 2,502, an item not bought in the period, trips distribution adding up to members and baskets, weekdays Mon–Sun adding to 14,963 and a single Tuesday, busiest/quietest days and months, a single month having no busiest month, empty periods, exact insight sentences) and 2 chart tests. Five deliberate breaks were each caught. A test line I first wrote used a pointless `21 if False else …` expression; rewritten plainly.
- Checked headlessly (all data, March 2015 with changes vs Feb 2015, item lookups, an item not bought, least bought, January 2014 and 2014 with no earlier data, date range) and in the browser. Fixed after looking: "No preservation products was bought" reworded; a share of 1 in 7,981 baskets showed as "0.0%", now "under 0.1%"; busiest/quietest figures showed an "↑" arrow that wrongly suggested an increase — arrows turned off; months shown as "May 2014" instead of "2014-05". Clicking member 3737 opened their profile.
- Result: 221/221 tests pass.
- Known limits: no comparison for date ranges (see above); several statistics are recalculated each time the page redraws, which is quick at this size.

## 5 December 2026 — Charts page redesigned and made interactive (D-42)
- New analytics: `compare_years()` (baskets per calendar month for two years) and `item_trends()` (monthly units for one to five items, 0 where an item was not bought). New matplotlib charts for the PNG downloads: `year_comparison_chart()` and `item_trend_chart()` (these use `ax.legend`, added to E-6 for my review).
- Page: chart picker (top items, baskets over time, 2014 compared with 2015, item trends, basket sizes, most active members, day of the week, also-bought network); per-chart controls; on-screen built-in charts with hover values, zoom and legends; a one-line takeaway under each; PNG (matplotlib, drawn only when asked for) and CSV downloads. The network stays a networkx picture because Streamlit has no network chart, and its caption says it is not interactive.
- Findings for the report: 2015 had 999 fewer baskets than 2014 (−12.5%) and was lower in all 12 months; whole milk leads every item trend (2,502 units over the two years).
- Tests: 7 analytics tests (comparison totals 7,981 and 6,982, March 2015 = 573, comparing with a year that has no data, item trends against Python counts, an item bought only once showing 23 zero months, a single month, one-to-five items enforced, an empty period) and 2 chart tests (two labelled lines; one line per item), plus the empty-data checks for both new charts.
- Checked every chart headlessly (no errors; empty item selection explained; March 2015 top and least items; PNG saved) and in the browser: bars largest-first, hover tooltip shows the exact value (rolls/buns 1,716), months in calendar order, days Monday–Sunday. Fixed after looking: "1 units" → "1 unit"; peaks shown as "May 2014" / "Thu 28 Aug 2014" instead of "2014-05" / "2014-08-28"; the two years' greens were too similar, so 2014 now uses a lighter green on screen and in the PNG.
- Process slip, corrected: I first recorded 231 tests; the suite has 230 (221 + 7 + 2).
- Result: 230/230 tests pass.
- Known limits: the network chart is not interactive; the 2014 vs 2015 comparison is fixed to those two years (the only years in the data).

## 5 December 2026 — Charts as a multi-chart dashboard (D-43)
- Built it as a layout change only: `charts_page()` now draws the chosen charts in a grid (`draw_row()` pairs half-width charts; an odd one sits alone); each chart method moved its controls into an Options drop-down; the 2014 vs 2015 chart now takes the shared period argument and says it always covers both whole years.
- Found in the browser and fixed: each card's Options appeared above its title. The title is now reserved first (`st.empty()`) and filled once the options decide it, in the four cards that have options; the three cards without options write their title directly, so no unused placeholder is left (rule 5). Card titles use a smaller heading.
- Checked headlessly: default four, all eight, all eight for March 2015, three (odd number), none chosen (explained), no items in the trend chart (explained), options inside a card; and in the browser: two rows of two cards with titles, options, takeaways and downloads.
- Result: 230/230 tests pass (no logic changed).

## 5 December 2026 — Item relationships with association-rule measures (D-44)
- `CoOccurrenceGraph` now also counts baskets per item and in total (empty baskets are not counted) and gives `association()` (support, confidence, lift; O(1)), `also_bought_rules()` (sorted by count or lift, with a minimum number of shared baskets), `strongest_pairs()` (each pair once, by count or lift) and `density()`. New `VisualisationService.group_chart()` draws a BFS group with only its strong links.
- Key finding for the report: whole milk's most frequent partners are bought with it *less* often than chance (other vegetables 222 baskets but lift 0.77; rolls/buns 0.80; soda 0.76) — the raw counts only reflect that both items are popular. Its strongest genuine link is semi-finished bread (lift 1.11). The strongest pairs overall by lift (min 20 baskets) are citrus fruit + specialty chocolate (1.65), beverages + sausage (1.54), napkins + pastry (1.52), curd + sausage (1.45). Without a minimum, lift rewards accidents (preservation products + soups: 1 basket, lift 312), so lift lists require at least 20 shared baskets for large periods (3 for small ones).
- Page: summary strip (baskets, items, links, density 45%), "What do together, confidence and lift mean?" panel, tabs for Item explorer, Strongest pairs (click a pair: baskets with each, both, lift, support, confidence both ways), Related groups (BFS slider that scales to the period, "how the group grows" line: 2 at 200, 10 at 100, 28 at 50, 63 at 20 for whole milk, and the group network) and Most connected (interactive bar chart), and a "How it works" panel with the data structure, algorithms and Big-O.
- Tests: 13 graph tests against a hand-worked 5-basket example (support 2/5, confidence 2/3, lift 10/9; a→c lift 5/3 both ways; a pair never together = lift 0; an item in every basket = lift 1; sorting by count vs lift; minimum filters for partners and pairs; density; invalid sort/minimum/item) plus a real-data check that whole milk + other vegetables has lift below 1; 2 chart tests (group with only strong links; empty group refused). Deliberately breaking the code 5 ways: 4 caught at first; removing the pairs' minimum filter was not, so I added a test for it and it is now caught.
- Found in the browser and fixed: item names in the key figures were cut off ("other vegetab…") — names moved into the labels; in a single month the group slider started at its maximum and found nothing — it now starts at about a third of the strongest link for small periods; the group network filled the whole width — now two-thirds width. Evidence (`graph_evidence.md`) now includes the measures for whole milk and the strongest pairs by lift; I reworded one sentence there because bottled beer's lift is 1.00, not below 1.
- Result: 245/245 tests pass.

## 5 December 2026 — Compare items side by side (D-45)
- `VisualisationService.co_occurrence_chart()` gained `by_lift` and `min_together`: it now takes the item's partners from `also_bought_rules()` and can weight and label the lines by lift (two decimals) instead of baskets together. Its default output is unchanged, so the existing callers and tests still pass.
- New "Compare items" tab: choose up to four items; one shared set of options (draw by count or lift, partners per item, minimum shared baskets); one card per item, two per row, with baskets, number of partners, the network, and a line on how many partners have lift above 1 and the strongest one.
- Findings: with lift and at least 20 shared baskets, whole milk's strongest genuine link is semi-finished bread (1.11), yogurt's chewing gum (1.36), soda's oil (1.25), sausage's beverages (1.54); sausage has the most genuine links of the four (8 partners above 1).
- Tests: 3 new chart tests — the lift network's labels match lifts worked out by hand (10/9 → 1.11, 5/3 → 1.67) and its title; the minimum filter drops weaker partners; no partner above the minimum is refused with the "nothing to chart" message.
- Checked headlessly (default four by count and by lift, three items, a rare item with no partner above 20 baskets, none chosen, March 2015 by lift) and in the browser (four cards drawn by lift). Noted limits: at half width the network labels are small (each chart's expand button shows it full size); in a single month the minimum drops to 3 baskets, so some lifts there rest on only 3–4 baskets — the card shows the basket count so this is visible.
- Result: 248/248 tests pass.

## 5 December 2026 — SQL queries page: query library and read-only SELECT box (D-46)
- New class `QueryLibrary` (`query_library.py`): ten queries in four groups (Items, Members, Baskets, Time), each with its business question and the SQL skills it shows (JOINs, LEFT JOIN … IS NULL, LIKE, BETWEEN, GROUP BY, HAVING, SUM/COUNT, ORDER BY, LIMIT). `run()` checks the values (whole numbers of 1 or more, nothing blank, start date not after end date), sends them as `?` parameters and times the query. `run_typed()` accepts one statement starting with SELECT, switches `query_only` on, reads at most 1,001 rows (to tell whether there were more than 1,000), takes the column names from `cursor.description`, and switches `query_only` off in `finally`, so writing works again even after an error. `BasketSystem`'s five fixed queries were removed and the evidence script now writes all ten library queries with their question, values, row count and time.
- Page: table row counts, a "Database design" panel (CREATE TABLE/INDEX statements, keys and indexes explained), then two tabs — Query library (group, query, its inputs, the SQL beside the values sent for each ?, rows, time, an automatic bar chart when the result is a label and a number, table, CSV) and Write your own SELECT. Errors appear inside their own tab, so a mistake in one tab does not hide the other.
- Tests: 28 for `QueryLibrary` — every library query against counts worked out independently in Python, boundary values (1 row, values below 1, blank text, reversed and equal dates, wrong number of values, unknown query), and for the box: a SELECT works, lower-case input, the 1,000-row cap, empty box, DELETE/DROP/UPDATE/INSERT refused, two statements refused, an unknown table explained, `query_only` really on while the query runs, and writing working again after a success and after an error. Deliberately breaking the safety code 5 ways (no `query_only` ON, no OFF, no SELECT check, no single-statement check, no row cap) — all 5 caught.
- Checked headlessly (all ten queries with their defaults, reversed dates, seven typed queries including UPDATE/DELETE, two statements, an unknown table, the 1,000-row warning) and in the browser (layout, the bar chart in the SQL's order, an UPDATE refused). A mangled query typed in the browser was also refused, with SQLite's syntax error.
- Known limits for the report: the text check only lets through statements starting with SELECT, so a `WITH … SELECT` query is refused; a typed query that names two columns the same shows only one of them in the table; the time shown includes fetching the rows.
- Result: 275/275 tests pass.

## 5 December 2026 — Activity log page (D-47)
- `ActivityLogger` now reads the log back: `read_entries()` (time, date, level, area, message; unreadable lines skipped and counted), `area_of()` through one `AREAS` table, `filter_entries()`, `summary()`, `per_day()`, `per_area()` and `problems()`. `recent_entries()` was replaced. The record pages' First/Previous/Next/Last buttons now take a key, so the log reuses them.
- Page: entries, actions, errors shown (with the rate), data changes and last activity; entries per day (actions and errors stacked) and per area; tabs All activity (level, areas, date range, text, order; 50 a page; CSV export), Data changes (audit trail of loads, uploads, adds, changes, deletes) and Problems (identical errors grouped, most frequent first). No "clear log" button, so the log stays a trustworthy audit trail.
- Tests: 28 logger tests (was 8) on a hand-written log with two broken lines — skipped lines counted, a message containing " | " kept whole, every area rule matched by a real message, unknown messages → Other, each filter alone and combined, date ranges including both end days, a day with no entries, case-insensitive text, invalid level and reversed dates refused, the figures, per-day, per-area tie order and grouped problems with their tie order. Deliberately breaking the code 9 ways: 8 caught at first; making the text search case-sensitive was not (the matching sample messages were already lower case), so I added a search for "loaded" and it is now caught.
- Checked headlessly (default, errors only, text with no match, one area, no areas, a date range, reversed dates, oldest first, paging to the next and last pages, the page resetting to 1 when a filter changes, View records paging still working) and in the browser. Found in the browser and fixed: the "Last activity" figure was cut off — the date moved into the label and the time is the value.
- Findings for the report: the most frequent problem users met was a start date after the end date (8 times), then a non-SELECT typed into the SQL box (5) — both now explained in plain English; frequent problems point to where the interface could guide users better (e.g. date pickers that cannot be reversed).
- Known limits: the area depends on each message's opening words, so a new message wording must be added to `AREAS` (otherwise it shows as Other, which a test makes visible); the whole file is read on every redraw, fine for thousands of lines but a database table would scale better; my headless checks also write to the real log.
- Result: 295/295 tests pass.

## 5 December 2026 — Load data page: check before loading (D-48)
- New `BasketSystem.check_dataset()` reads and cleans a file without storing it (report, first 10 rows before and after cleaning, what would be stored). `DataCleaner.clean_row()` now holds the one-row rule that `clean()` and the preview share. `BasketSystem.load_history()` reads the last load and the edits since then from the activity log. Checking a file is logged under a new "Data checks" area.
- Page: a current-dataset card (file, when, counts, edits since); 1. choose and check a file; 2. the cleaning pipeline (38,765 rows read → 0 set aside → 759 repeats merged into quantity → 38,006 clean records), the seven cleaning rules in order, and tabs for before/after rows, the four item names tidied and rows set aside; 3. replace the database — what will be stored, the edits it would undo with a required tick-box, and a refusal when no row passed; then headline figures, date coverage (baskets on 728 of the 729 days) and the database design panel.
- Tests: 10 new — check leaves the database unchanged; a mixed fixture (`test_data/check_mixed.csv`: a bad member, an impossible date, a blank item, a repeat with messy spacing, an upper-case name) gives the exact report, sample and would-store figures; checking the real dataset gives exactly what loading stores; the sample size; a file where every row is bad; missing file, missing column and empty file refused; load history before any load, edits counted since the last load, an error never counted as a load, and edits reset by a reload; `clean_row()` good and bad rows. Deliberately breaking the code 6 ways: 4 caught at first; an error counted as a load and baskets counted as members were not (my fixture had 3 of each, and its error line never looked like a load), so I strengthened those tests and both are now caught.
- Checked headlessly on a copy of the project, so the real database and log were not touched: the mixed fixture, all rows bad, a missing file, the real dataset with one edit (warning, button disabled until the tick-box, then load and the card updating), and a first run with an empty database and log. Found and fixed: set-aside rows put a blank text value in a number column, which Streamlit's table conversion rejected (now an empty value); a failed check left the previous file's results on screen (now cleared). Browser: checked the provided dataset (not loaded).
- Known limits: the current-dataset card depends on the activity log, so if the log were deleted it would say no load is recorded even though data is present (it says so plainly); checking reads the whole file, then loading reads it again (about a second for this dataset).
- Result: 305/305 tests pass.

## 5 December 2026 — Edit baskets: whole-basket editing in one transaction (D-49)
- `BasketRepository.apply_basket_changes()` checks a list of changes first and then writes them in one `with connection:` transaction. The three one-item methods now call it with a single change, so the rules and messages exist once; their existing tests pass unchanged. `basket_difference()` gives the changes between two baskets and is used both to save and (swapped) to undo. Removed: the unused `sqlite3` import and the old `show_basket` page helper.
- Page: member number plus the member's own trips (newest first, with item counts) or a new date; a member card; an editable basket table (known items only, whole-number quantities, Remove tick, new rows); a review listing each change; Save changes; then before/after tables with Undo this save and the basket's edit history.
- Tests: 12 new — a mixed batch; six different bad batches each storing nothing; a write failing halfway through (a test wrapper makes the INSERT fail after the UPDATE ran) rolling everything back; removing every item deletes the trip but keeps the member; a new member with two items; update on a missing basket; no changes; bad member/date; the difference for each kind of change and for identical baskets; save-then-undo restoring the exact basket, including a deleted basket. Deliberately breaking the code 8 ways (writes outside one transaction, no duplicate check, empty basket kept, empty list allowed, difference missing updates or adds, unknown action allowed, new member not created) — all 8 caught.
- Checked headlessly on a copy of the project: invalid member, a new member, switching members, the new-basket option and choosing a date that already has a trip, a save followed by undo (basket restored exactly, log updated), and the View records shortcut. Streamlit's test tool cannot operate the editable table, so editing was checked in the browser on a test copy on port 8502 (the real database and log were not touched): ticking Remove gave the right review, Save stored it, and Undo restored the basket. My browser tool could not type into the table's cells (ticks work), so typing a quantity or adding a row by hand is left for me to confirm.
- Found and fixed: after saving a new basket the trip list stayed on "New basket"; it now selects the new trip.
- Result: 317/317 tests pass.
- Confirmed by me (5 Dec 2026): typing a new quantity works, and adding a row by choosing "tropical fruit" from the list gave the review "Add tropical fruit × 1". Typing an item that is not in the dataset ("pomegranate") is thrown away and the cell returns to "Select" — correct under the "Known items only" rule, because only the 167 dataset items can be chosen.

## 5 December 2026 — View records: jumps, basket-size bars, trip stepping and suggestions (D-50)
- `BasketRepository.jump_page()` finds the page holding the first row at or after a date (oldest first), at or before it (newest first), or the first member at or above a number, using only `ORDER BY` and Python slicing (no `OFFSET`, which is not taught). `member_trips()` lists a member's trip dates. `CoOccurrenceGraph.suggest_for()` suggests items not in the basket that are linked to it by lift above 1 in at least 20 shared baskets, ranked by lift; it reuses the graph's existing lift, so no new model is involved.
- Page: a "Go to a page, date or member" panel; the row jumped to is marked ▶ with a note when the nearest day or next member was used; an Items bar column (baskets) and a Repeat column (items); the details panel has Previous/Next trip, "Trip x of n", a close button, the trip timeline and "Often bought with this basket" with the reason for each suggestion.
- Tests: 19 new — 9 for jumping (exact date, first and last day, a day without baskets, a date beyond the data, member jump to the next member, items view and page size, wrong order/view/page size refused, the real data landing where the day starts, member trips) and 10 for suggestions (ranking, never suggesting items already in the basket, the minimum shared baskets, k, lift of 1 or less excluded, links counted, the strongest link kept, empty/unknown/isolated baskets, invalid k or minimum, real-basket suggestions all above chance). Deliberately breaking the code 10 ways: 9 caught at first; the one missed (keeping the first link instead of the strongest) led to a new test where a later link is stronger, which now catches it.
- Found and fixed: the jump buttons first did the database work inside their Streamlit callback, which failed with "Cannot operate on a closed database", because Streamlit runs callbacks at the start of the next run, after the previous run's database has been closed. The callbacks now only record the request, and the jump runs while the page is drawn.
- Checked headlessly on a copy of the project: 1 Mar 2015 newest first → page 232, marked; 31 Dec 2015 (no baskets) → the nearest day, 30 Dec; a date past the end (oldest first) → a plain-English error; the first day → page 1; member 4000 → page 447, starting at member 4001; "abc" → an error; going to page 599; the Items view columns; member 1808's details panel stepping through trips 1–4 with the buttons disabled at the ends, the timeline, suggestions and Close. In the browser (read-only use of the real dashboard): the jump to 1 Mar 2015, the bars, and member 2107's basket opened as trip 5 of 6 with suggestions such as bottled water (bought with sugar 1.37× as often as chance).
- Result: 336/336 tests pass.

## 5 December 2026 — Checked against the brief and rubric; evidence refreshed (D-51)
- Evidence: `make_evidence.py` now writes CRUD evidence (each step's basket and table counts; a basket created and removed; four invalid changes refused, with the counts back to 38,006 records afterwards), a four-criteria filter (milk, 2015, at least 5 items, at least 100 units — 322 records in 300 baskets; the popularity limit drops condensed milk), suggestions for member 2107's basket (bottled water, canned beer, beef, oil, sausage) and the four missing charts.
- Found: my first filter example (beer, at least 500 units) returned nothing, so it was changed to one that shows every filter doing something.
- Result: evidence regenerated, 336/336 tests pass.

## 5 December 2026 — One parent class for user-facing errors (D-52)
- New `BasketSystemError` in `basket_errors.py`; the nine error classes inherit from it. The dashboard's 15 `except USER_ERRORS` became `except BasketSystemError`, and the hand-kept tuple of nine names and its nine imports were removed.
- Tests: 4 new — every error class is a child; children stay distinct kinds; a real `RepositoryError` (member 'abc') is caught by the parent with its message; `ValueError` and `KeyError` are not children. Deliberately breaking it (`GraphError` back to `Exception`) is caught.
- Checked headlessly on a copy: all nine pages open without exceptions, and typing 'abc' as a member on Edit baskets still shows the plain-English error.
- Result: 340/340 tests pass.

## 5 December 2026 — A binary heap for top-k rankings (D-53)
- New `RankingHeap` (brief option B): `(key, position, row)` entries in a `heapq` binary heap, built with `heapify` and emptied with `heappop`. Every top-k list in the graph and analytics now uses it instead of sorting everything and slicing; the breadth-first search keeps its full sort.
- Tests: 8 for the heap (ties, the same answer as sorting for every k from 0 to n+1, k below 1 and above n, empty input, popping until empty, dictionaries with equal keys, input left unchanged, real-data rankings equal to a full sort) and 1 new graph test. Deliberately breaking the code 8 ways: 7 caught at first; the missed one (partner rules ranked by name) slipped through because the small example's counts happened to be in alphabetical order, so a real-data test for whole milk's partners was added and now catches it.
- Result: 349/349 tests pass; every page opens headlessly.

## 5 December 2026 — Dashboard split into one class per page (D-54)
- `Dashboard` (1,554 lines, 80 methods) became a `Page` parent class (`page.py`: the system, `draw()` and 13 shared helpers), nine child classes in their own modules, and a 66-line `app.py` whose `Dashboard` calls `draw()` on the chosen page. A script moved every method's text unchanged and counted them (13 shared + 65 page methods + `__init__` + `show` = 80).
- Found while checking: four class constants (the chart lists and the compare defaults) had been attached to the end of the previous method and landed in the wrong classes; they were moved to the top of `ChartsPage` and `RelationshipsPage`. `save_chart` used a constant from `app.py`; it now uses `system.output_folder`.
- Checked: no undefined names or unused imports; every `self.` call resolves to the page or to `Page`. The old and new dashboards were run headlessly on identical copies through 13 states (every page, an opened basket, a jump, a basket being edited, all eight charts): both drew the same 441 elements, differing only in one query's time in milliseconds. In the browser, the restarted dashboard showed Load data and the Charts page.
- Tests: 5 new (every page is a child of `Page`, overrides `draw()`, sidebar titles in order and unique, the parent's `draw()` refuses to run, helpers are inherited not copied). Deliberately breaking it 4 ways — all caught.
- Result: 354/354 tests pass.

## 9 December 2026 — New dashboard look: top navigation and an Overview page (D-55)
- Page jumps: Streamlit's own `switch_page` cannot be called from a button callback, and the headless tester cannot switch between pages defined as functions. A small prototype showed a working route first: the button's callback only records the page title (`Page.go_to`), and `Dashboard.show` switches page on the next run. This also keeps D-50's rule that callbacks do no real work.
- Found in the browser: the tiles first had fixed heights, which cut off the last insight and the "Open statistics" button; they now stretch to fit. The trend line was grey when there was no comparison (Streamlit greys a metric with no change figure), so with all data the tile now shows the months covered (Jan 2014 – Dec 2015) in theme green. The Overview also logs its visits as a new "Overview" area in the activity log.
- Left out: a pop-up window for basket details, because it would duplicate the View records detail panel.
- Checked headlessly on a copy: every page opens through the bar with no exceptions; the Overview for 2015 shows 6,982 baskets (−999 vs 2014); its buttons open Item relationships and stay there on the next run; "Edit this basket" still opens Edit baskets with the member filled in; with no database only Load data is offered, and after loading the Overview appears (14,963 baskets).
- Tests: 6 new (Overview first in the bar, every page has a Material icon, shortcuts point at real pages, month labels for the first and last month, change text for whole numbers, decimals, zero and no earlier period). Deliberately breaking the code 6 ways: all 6 caught.
- Result: 360/360 tests pass.

## 9 December 2026 — Basket builder and help on every page (D-56)
- Basket builder: a new first tab on Item relationships. Pick items as if they were in a customer's basket and see what to recommend and why, using the existing lift-based `suggest_for`. On all data, whole milk + rolls/buns gives processed cheese first (22 shared baskets, lift 1.32); with one suggestion, an impossible minimum (100,000 baskets) or one month, it shows one row, a plain-English "no item" message or month-sized results, with no exceptions.
- Help: one-sentence tooltips on every input control (64 new, 78 in all, several sharing a wording, such as the SQL ? values and the minimum-shared-baskets boxes), and a "How to use this page" box with 3–4 steps on all ten pages, drawn by one parent method.
- Tests: 8 new (every page has a 3–4 step guide; the parent has none; Basket builder rows checked against lifts worked out by hand: one item, two items ranked by lift, one suggestion, a minimum that removes weak links, an unlinked item and a whole basket giving nothing, and no suggestions). Deliberately breaking the code 7 ways: all 7 caught.
- Result: 368/368 tests pass.

## 9 December 2026 — Statistics and Charts merge undone

## 9 December 2026 — Query plans, measured algorithm costs and an AI-ready export (D-58)
- Query plans (E-9): under every query on the SQL page, SQLite's `EXPLAIN QUERY PLAN` with a one-line summary and each step in plain English. Results on the real data: "One member's baskets" searches `idx_transactions_member`, "Baskets containing an item" searches `idx_basket_items_item`, the date-range query searches `idx_transactions_date`, while "Most bought items" reads every row of `basket_items`, as it must count them all. So the three indexes (E-3) are shown to be used, and the one full read is expected. Typed queries are planned read-only, like running them (E-8).
- Measured costs: a new `AlgorithmTimer` class (one class per module, with its own test file). From January 2015 to all data, the item pairs inside baskets (the size that drives building the graph, O(Σk²)) grew 18.0× and the build time about 22–27×; the graph (V + E) grew 4.5× and the BFS time about 5×; the links grew 4.9× and the top-10 sort and heap times about 6×. All four were within the "roughly in proportion" band (half to double the size growth). At these sizes the heap is only slightly faster than sorting (1.5 ms vs 1.9 ms on all data) and both give the same top 10, which matches the heap evidence from step 5.
- AI-ready export: `BasketAnalytics.basket_item_matrix()` builds a basket × item table of 1s and 0s in about 0.15 s (14,963 × 168). It holds exactly 38,006 ones, the number of rows in `basket_items`, which confirms that no basket–item pair is lost or doubled.
- Refactor: the value checks in `QueryLibrary.run` and the SELECT checks in `run_typed` were moved into `checked_values` and `checked_select`, so planning uses exactly the same checks as running.
- Checked headlessly on a copy: all ten pages open with no exceptions; library and typed queries show their plans; a typed query on a missing table shows a plain-English error; the timings survive a rerun; the export writes 14,963 rows × 168 columns. In the browser: the SQL plan panel and the AI-ready example table.
- Tests: 29 new (10 + 3 query plans, 11 timer, 5 matrix).
- Result: 397/397 tests pass.

## 9 December 2026 — "Analyst console" look undone

## 9 December 2026 — "Bento mono" look undone

## 9 December 2026 — Suggestion test (D-61)
- Built `RecommendationEvaluator` with the date split, the three methods, the exact random chance and plain-English findings; a "Suggestion test" tab on Item relationships; and `evidence/suggestion_evaluation.md` (main result, four cutoffs, four lift minimums). The cutoff does not change the order of the methods. With a minimum of 1 shared basket the lift method fills all 10 places but finds the hidden item only 0.8% of the time, below random: the highest lifts belong to rare pairs, which is why the dashboard keeps a minimum.
- Bug found in the headless check: the blank "suggestions given" cell for random guessing was first written as "—", which Streamlit could not store in a number column (an Arrow conversion warning). Now left empty.
- Tests: 27 new (split boundary on the cutoff day, invalid cutoffs, hand-worked hit rates, random chance and suggestion counts on a 12-record data set, the real-data figures, findings wording). Deliberately breaking the code 6 ways: 5 caught at first; a tie between bought-together and popularity being called a win was missed, so one assertion was added, and all 6 were then caught.
- Checked headlessly on a copy of the project: the tab runs, a changed cutoff hides the old result until the test is run again, and the activity log records each run. Checked in the browser.
- Result: 424/424 tests pass.

## 9 December 2026 — New look: "Midnight produce" bento (D-62)
- Problems found in the browser and fixed: the months label on the lime tile sat on a dark pill and could not be read (the pill is now see-through); the first trend-line rule also darkened the chart's invisible hover areas, drawing stray vertical lines (now only the line, the area under it and its points are changed); Streamlit writes white text on primary buttons, unreadable on lime (one extra rule gives them dark text, the only rule outside the tiles).
- Tests: 4 new for the chart colours (dark board and light text, dark legend, one colour per trend line, network names dark on the lime centre and light elsewhere); the two stylesheet tests now check the lime, coral and sky tiles and allow only the primary-button rule outside them.
- Checked in the browser: Overview for all data and for 2015 (changes readable on the coloured tiles), the Statistics bar chart and the item network chart.
- Light exports (your choice "Yes, light exports"): the dashboard stays dark, but `save()` now repaints each chart for paper first (`paper()`): white background, dark text, darker lime and sky blue. Checked by eye on exported bar, year-comparison and network charts; the first network export had long names ("other vegetables") running off the dark circles in white text and disappearing, so on paper the circles turn light grey and every name is dark. 4 more tests. The charts in `evidence/` were not regenerated and still show the earlier green look.
- Result: 434/434 tests pass.


## 9 December 2026 — Real month ends and the member-date rule (D-63)
- Month periods ended on '-31' for every month (e.g. 2015-02-31). It gave correct results because dates are compared as text, but it is not a real date. Now each month ends on its real last day, with the leap-year rule written out in plain Python.
- Bug found while fixing it: `previous_period()` recognised a whole month by its '-31' end, so after the fix April would have silently lost its "compared with last month" figures. It now compares with the month's real period; a test covers a 30-day month and February.
- The database only made `basket_code` unique, not the member and date it is made from. A unique index on (member_number, transaction_date) now enforces the rule itself. It is added to an existing database when it opens; on a copy of the real database it was added without errors (the data already obeys it), and `EXPLAIN QUERY PLAN` shows SQLite using it for member-and-date lookups.
- Tests: 5 new (every month's last day, leap years including 1900 and 2000, the last day of a month counted, a second basket for the same member and date refused, the rule added to an older database) and 1 updated.
- Result: 439/439 tests pass.


## 9 December 2026 — Configuration file (D-64)
- Item 2 of the nine. The brief's extension list names "use a configuration file", and it was the only item on that list not done.
- `settings.txt` with five settings, read by a new `Settings` class with the taught `open()` and string methods; every mistake is refused with its line number. The hard-coded database path, output folder, dataset path, the "at least 20 shared baskets" minimum (in three pages) and the first rows-per-page choice now come from the file.
- Found while wiring it in: three captions said "at least 20 shared baskets" as fixed text, which would have been wrong after changing the setting; they now show the value in use. Also, the shared error test listed every error class except `EvaluationError` (D-61); it now lists it and `SettingsError`.
- Checked in the browser: Load data shows the settings table with each value's source. With `min_shared_baskets = twenty` put in the file for a moment, the dashboard showed only "Line 12 of the settings file: 'min_shared_baskets' must be a whole number of 1 or more (got 'twenty')"; the file was then restored.
- Tests: 18 new (defaults, missing file, values replacing defaults, notes and spaces, an = inside a value, each kind of mistake with its line, the project's own file, the system keeping the settings) and 2 error classes added to the shared test.
- Result: 457/457 tests pass.


## 9 December 2026 — Repeat purchases (D-65)
- Item 3 of the nine. The scenario's first paragraph names repeat purchases; nothing covered them.
- Results on the real data: 8.4% of member–item pairs are bought on more than one trip; 1,789 of 3,898 members re-bought something; the median wait is 192 days. Whole milk: 26.4% bought again vs 27.8% by chance (habit 0.95) — its repeats are popularity, not habit. Strongest habits: seasonal products 3.07 (4 of 98 buyers, median 244 days, about once a year) and hard cheese 2.08 (12 of 207). Members average 3.8 trips in two years, so there is little repeat behaviour to find — a limitation for the report.
- My first real-data test picked the first item with 1,000+ buyers and assumed it was whole milk; it was other vegetables. Fixed the test to choose by name.
- Tests: 18 new — a six-basket example worked by hand (buyers, who could repeat, rates, expected rates 63.5 / 45.2 / 17.6, habit 0.79, median gap 15 days, ordering, the fewest-buyers boundary, a period that removes a trip), edge cases of the chance formula, days across a leap day and a year end, the median, the findings, real-data figures, and the chart.
- Checked in the browser: the tab shows 8.4%, 1,789 of 3,898 and 192 days, the findings, the table and the chart; no server errors.
- Result: 475/475 tests pass.


## 9 December 2026 — Date search tree (D-66)
- Item 4 of the nine (Option C): a binary search tree from the week 2 lab, used for a real question — which baskets fall between two dates — and compared honestly with SQLite and a plain scan.
- Design points: one node per date (728 nodes, not 14,963); a balanced build from the sorted dates; stack-based walks so a tree built from dates in order (a 728-deep chain) cannot hit the recursion limit; only exact `YYYY-MM-DD` dates accepted, since strptime also takes `2015-1-5`, which would sort out of place.
- Results (1–7 March 2015, 141 baskets): balanced tree height 10, 14 of 728 dates looked at, ≈0.008 ms; chain 430 dates, ≈0.06 ms; SQLite with its date index ≈0.035 ms; scan of all 14,963 baskets ≈0.38 ms. Building the tree takes ≈35 ms, so it only pays for itself after about 100 searches. For the whole two years the tree must visit every date and SQLite is slowest (it builds 14,963 Python values). Conclusion for the report: the tree shows the O(log n) idea clearly, and SQLite's own B-tree index is why the dashboard searches the database.
- My first in-order test built its expected list from `set(PAIRS)`, which kept one date twice; the tree was right and the test was fixed.
- Tests: 17 in the new test file (empty tree, placement, shared dates, the chain, the hand-worked balanced tree, height ⌈log₂ n⌉, a 2,016-deep chain, find, in-order, inclusive ends, skipped subtrees with exact visit counts, every range against a scan, bad dates and ranges) and 3 for the timer comparison; `DateTreeError` added to the shared error test.
- Checked in the browser: SQL queries → Date search tree shows 141 baskets, height 10, "All three agree: Yes" and the four-row comparison.
- Result: 495/495 tests pass.


## 9 December 2026 — Apriori for item trios (D-67)
- Item 5 of the nine. The brief's extensions mention association rules; the graph only covered pairs.
- Checked the data first: baskets average 2.5 items and 10,012 of 14,963 have exactly two, so trios are rare — the most common is in 22 baskets. The default minimum is 10 baskets (3 for short periods).
- Results: 2,600 trio candidates pruned without counting; 33 frequent trios, 99 rules; whole milk + yogurt → sausage is strongest (13%, lift 2.18). Only 13 rules beat the better pair rule by 5+ points — the honest conclusion is that pairs explain most of this data, which supports the graph-based design.
- Runs in about 0.05 s on all data, so it runs when the tab opens.
- One test slip (checked a sentence against the findings list rather than its first item) fixed.
- Tests: 16 — a hand-worked 8-basket example (each level's candidates, pruned and frequent; counts; join and prune; minimums 1 and 3; rule measures, order and gain), bad input, real-data levels, and Apriori against brute force on all data; `MiningError` added to the shared error test.
- Checked in the browser: the Item trios tab shows the findings, the level table (167 / 11,781 / 7,184 counted, 2,600 pruned) and the rules.
- Result: 511/511 tests pass.


## 9 December 2026 — Member segments and the Members page (D-68)
- Item 6 of the nine. Looked at the spread first: trips per member median 4, 90th percentile 6; items per trip median 2.4, 90th percentile 3.3; days since the last trip median 141, 90th percentile 422; 349 members with one trip. Thresholds set from these (6 trips, 3.5 items, 365 days), changeable on the page.
- Rule order matters: a member who shopped 20 times but not for a year is Lapsed, not a Regular; the explanation says why.
- First version listed each segment's most-bought items — the same staples for every segment. Added a "most typical" ranking (share in the segment ÷ share overall, at least 10 of its baskets), which shows real differences (Big-basket: soft and processed cheese ≈2.4×; Regulars: liquor, instant coffee).
- In the browser the share under each figure showed a green up arrow, which reads as growth; turned off with `delta_arrow="off"`.
- My hand-worked profile test used 25 total trips; it is 28 (8+3+3+9+1+4). Test corrected.
- Tests: 19 — one member per segment worked by hand, rule order on overlaps, every boundary, changed thresholds, input left unchanged, reasons, profiles and empty segments, bad thresholds and figures; member figures and group items worked by hand (share and ratio orders, the minimum, nobody, real totals); the chart's colours and labels; the page list; `SegmentError` in the shared error test.
- Checked in the browser: 719 / 248 / 2,167 / 415 / 349, table, chart, Regulars' typical items and members with reasons; no server errors.
- Result: 530/530 tests pass.


## 9 December 2026 — Scale test (D-69)
- Item 7 of the nine. Copies of the raw rows with new member numbers, so cleaning, loading, queries, the graph, the date tree and Apriori all run on 10× and 50× the data.
- First trial timed each query once in seconds; the indexed queries take microseconds and showed as 0, so all times are now milliseconds and the two indexed queries are averaged over 100 runs.
- Full run (about 35 s): 1× 38,006 records, 10× 380,060, 50× 1,900,300 (748,150 baskets, 194,900 members). 1× → 10×: every stage about 9–12×, in line with its Big-O. 10× → 50×: cleaning and the tree stayed in proportion; loading, the graph and Apriori grew faster although their work is exactly 5× more — most likely memory pressure, and the page says "likely". One member's baskets stayed flat (3× over 50× more data) thanks to the index.
- Running 50× in the dashboard would freeze it, so the tab reads the saved CSV; the page first said "about two minutes", corrected to the measured half a minute. Times below 1 ms are shown to four decimals so they do not read as 0.
- Tests: 12 — copies get new members with the same dates and items and leave the originals alone, bad copy counts, sizes exactly 3× at 3 copies, every stage timed, growth rows, the tree search, save and read back, a missing and a damaged file; the chart (log scales, a zero time drawn at 0.001); `ScaleError` in the shared error test.
- Result: 542/542 tests pass.


## 9 December 2026 — Data-integrity checks (D-70)
- Item 8 of the nine. Nine SELECTs that each return the rows breaking one rule: seven problems the schema should prevent and two notes that edits can cause.
- On the real data all nine return no rows; `EXPLAIN QUERY PLAN` shows most use an index (only "Quantities below 1" reads basket_items in full, and the two notes read the small members and items tables).
- A check against a properly built database can only ever pass, which proves little, so the tests build the four tables with no keys or unique rules, plant one fault for each check (an empty basket, a missing member, a line pointing at a missing basket and one at a missing item, a quantity of 0, milk twice in a basket, a member twice on one date, a DD-MM-YYYY date, an unused item and a member with no baskets) and check that each check returns exactly its own fault.
- Tests: 5 — real data passes all nine, each check finds its fault, kinds, counts and the examples limit, every check is a SELECT whose columns match its headings, and a check that cannot run is reported.
- Checked in the browser: SQL queries → Data checks shows 7 of 7 problem checks passed, 0 rows, 0 of 2 notes, and each check's SQL.
- Result: 547/547 tests pass.


## 9 December 2026 — Class diagram from the code (D-71)
- Item 9 of the nine. No diagram tool is installed (no Graphviz, Mermaid CLI or Node), so the generator writes Mermaid text and draws its own picture with matplotlib.
- Reading the classes needs `inspect`, which is not in the materials: recorded as E-11, used only by this evidence script.
- Importing `app.py` started the dashboard (its last line called `main()`); added the standard `if __name__ == "__main__":` guard, which Streamlit honours, and checked the Overview still loads.
- First pass found "Dashboard creates Page" — a false match on `st.Page(`; names after a `.` are now ignored. Nothing linked the pages to `BasketSystem`, so links from `__init__` type hints ("is given") were added.
- First picture put 33 boxes in rows of up to 22 and they overlapped; split into a dashboard panel and a system panel, rows spread evenly and ordered under their parents, and links within a row curved so they do not cross boxes.
- Tests: 11 — modules skipped, counts (33 + 17 error classes including the parent), the system's composition, eleven pages inheriting Page, no false Page link, type-hint links, own methods only, the name matching, Mermaid lines, panels covering every class, rows and the picture written.
- Result: 558/558 tests pass.


## 9 December 2026 — Round 3 begins: "Did you mean" (D-72)
- You chose 11 of the round 3 features that earn marks ("Yes, build all 11"); the cosmetic ones were left out.
- Edit distance by dynamic programming in a new `NameMatcher` class. The plain version gave "mlik" no suggestion (a swap counts as two changes, over the limit for four letters); counting a swap of neighbouring letters as one change fixed it. Comparing with each word of a name lets "mlik" find whole milk and UHT-milk.
- Also fixed: E-11 had been inserted above E-10 in the exceptions table; reordered and E-12 added. The class-diagram test hard-coded 33 classes and failed when this class was added; it now checks every `class` line in the code is in the diagram.
- Checked in the browser: "sasuage" shows "Did you mean: sausage, organic sausage"; clicking sausage fills the box and the results show "item contains 'sausage'"; no errors.
- Tests: 9 — each kind of change costs one, kitten → sitting = 3, empty strings, symmetry, words inside names, order and limits, the allowed distance, blank text, unique names and bad k; `MatchError` in the shared error test.
- Result: 567/567 tests pass.


## 9 December 2026 — Error bursts (D-73)
- Round 3 item 2. A sliding window over the errors, kept in a `deque`: O(E), each error added and removed once; overlapping windows merge into one burst.
- Real log: 3 bursts — 17 errors in 3.4 minutes ("The start date … is after the end date …"), 6 in 2.8 minutes (a reversed month period) and 5 in 1.7 minutes (quantity 0 while testing edits). The reversed-date errors suggest the date pickers could stop an end date before the start.
- Tests: 7 — three errors inside ten minutes, errors spread too far apart, merging with INFO ignored, two separate bursts newest first, changing the window and the count, the most shown message, and bad settings.
- Checked in the browser: Activity log → Problems → Error bursts shows 3 bursts; no errors.
- Result: 574/574 tests pass.


## 9 December 2026 — Member habits and leaderboards (D-74)
- Round 3 item 3. Three new member measures and leaderboards picked with the `RankingHeap`, so the heap now serves members as well as item pairs.
- Findings: median variety 94% — members almost never buy the same item twice, which matches the low repeat rates in D-65; median loyalty 40%; median lifetime 428 days for members with 2+ trips.
- Tests: 4 — habits worked by hand (lifetime 30 days, variety 60%, favourite and loyalty, an alphabetical tie), leaderboard order and ties, the minimum trips and bad input, and the heap against a full sort on real data for all four measures.
- Checked in the browser: Members → Member habits and leaderboards shows the medians and the top 10 of 2,049 members with 4+ trips; no errors.
- Result: 578/578 tests pass.


## 9 December 2026 — Unusual days (D-75)
- Round 3 item 4. Simple anomaly detection: z-scores over every calendar day, so missing days count.
- Found: 31 Dec 2014 has no baskets at all, the only empty day in 729 — probably a gap in the data (or the store was closed). 20 days are beyond ±2 standard deviations (2.7%).
- Tidied one line that chose the start and end dates in a muddled way before committing.
- Tests: 4 — calendar days across a leap day and a year end, a hand-worked January with 26 empty days (mean, standard deviation, z-score), the real figures, and no data, a single day and a bad threshold.
- Checked in the browser: the Overview tile shows 20.5 ± 4.8 baskets, 20 unusual days and the top five; no errors.
- Result: 582/582 tests pass.


## 9 December 2026 — Percentiles and concentration (D-76)
- This is round 3, item 5. It adds percentiles by linear interpolation, the shares held by the top 10%, 20% and 50%, the Gini coefficient and a Lorenz-curve chart.
- Finding: Gini is 0.27 and the top 20% of members make 34.9% of trips, which is not the 80/20 pattern often assumed. Basket sizes are skewed: the mean is 2.54 but the median is 2.
- Tests (8): percentiles worked by hand, bad percentiles, the real spread, concentration worked by hand on [1, 1, 1, 7] (Gini 18 ÷ 40 = 0.45), equal shares giving a Gini of 0, the real concentration, and the Lorenz chart lines and an empty curve.
- Browser check: Statistics → Basket sizes shows the percentiles table, and Members shows 19.6%, 34.9%, 69.5% and a Gini of 0.27 beside the Lorenz curve. No errors.
- Result: 590/590 tests pass.


## 9 December 2026 — Column profile (D-77)
- This is round 3, item 6. The profile is built in the cleaner, using the cleaner's own rules.
- The real file is clean column by column. Its 728 distinct dates agree with the empty 31 Dec 2014 found by unusual days (D-75).
- Overlap found: Load data already lists the rows set aside with their reasons and exports them (round 3 item 7), and it already has a one-hot AI-ready export (item 9). This was raised with you before those items were built.
- Tests (4): the member, date and item columns of `test_data/check_mixed.csv`, all worked by hand, plus the real file and an empty file.
- Browser check: Load data → Check this file with `test_data/check_mixed.csv` shows 'abc' and '31-02-2015' as failing their rules. The file was not loaded and there were no errors.
- Result: 594/594 tests pass.


## 9 December 2026 — Rows set aside upgraded (D-78)
- This is round 3, item 7. You chose the small upgrade, because the list of rows set aside with reasons and an export already existed.
- You also chose a pair-features table for item 9, because the one-hot export already exists.
- Tests (2): the mixed file's three rejected rows with their raw values and the counts by reason, and nothing set aside.
- Browser check: Load data → check `test_data/check_mixed.csv` → Rows set aside (3) shows rows 4, 5 and 6 with their raw values and one of each reason. The file was not loaded and there were no errors.
- Result: 596/596 tests pass.


## 9 December 2026 — Transaction rollback demo (D-79)
- This is round 3, item 8. It shows the all-or-nothing rule that loading and basket edits already rely on (D-14, D-30).
- Tests (3): a failing step rolls everything back and the stored quantities are unchanged; cancelling also rolls back; an unknown basket is refused, and a later load still works, which shows no transaction was left open.
- Browser check: SQL queries → Transactions → Run the transaction on basket 1808 / 21-07-2015 gives 3/3 → 3/6 → 2/4 → (foreign-key error) → 3/3. The database still holds 38,006 rows and 38,765 units. No errors.
- Result: 599/599 tests pass.


## 9 December 2026 — Pair-feature table (D-80)
- This is round 3, item 9, a pair-features table as you chose, because the one-hot basket export already existed.
- Tests (2): a four-basket example worked by hand (bread and milk: support 0.5, confidence 1.0 and 0.67, lift 1.33, Jaccard 0.67), and the minimum and a bad minimum.
- Browser check: Item relationships → Strongest pairs → the export section shows 412 pairs at a minimum of 20, with a 5-row preview. No errors.
- Result: 601/601 tests pass.


## 9 December 2026 — Lift heat map (D-81)
- This is round 3, item 10. It adds a k × k lift grid and a heat map with a diverging scale centred on 1.
- Finding: 99 of the 105 pairs among the 15 most bought items have lift of 1 or below. This is clear visual evidence for using lift over raw counts.
- Design: light cells with dark numbers, so the same chart works on the dark screen and when exported on white. Both versions were checked as images.
- Tests (4): the 3 × 3 grid worked by hand (milk–bread 1.33, milk–eggs 0.67, bread–eggs 1.0), symmetry and 0 for a pair never bought together, the chart's cells, labels and centre, and an empty grid.
- Browser check: Item relationships → Lift heat map shows the 15 × 15 grid and the caption. No errors.
- Result: 605/605 tests pass.


## 9 December 2026 — Glossary (D-82); round 3 complete
- This is round 3, item 11. It adds a Glossary page whose examples are worked out from the data by `worked_examples()`.
- Fixed: a class-diagram test hard-coded 11 page classes. It now counts the page modules, so adding a page cannot break it again. The class diagram was regenerated.
- Tests (2): the pair measures, checked against their formulas, and the other terms, which match their own methods (habit 0.95, 31 Dec 2014, mean 20.53, standard deviation 4.8, median 2, Gini 0.271).
- Browser check: Glossary shows 15 terms; searching 'lift' leaves 1; its button opens Item relationships. No errors.
- Round 3 summary: all 11 chosen features are built (D-72 to D-82). Items 7 and 9 were adjusted after you chose, because parts of them already existed. Tests went from 558 to 607.
- Result: 607/607 tests pass.

## 11 December 2026 — Brief verification and coverage (D-83, E-13)
- You shared a checklist prompt and a table from elsewhere. That table's `Planning/brief-verification.md` did not exist in this project, so I wrote our own from the scenario document and the code. Nothing was copied.
- Result of the check: every requirement in all 7 sections is met. 7 of the 9 deliverables are done; the screenshots and the reflective report are yours.
- Stale evidence found and fixed: `schema.sql` was missing the fourth index, and four newer chart types were not in `evidence/charts/`. `make_evidence.py` was rerun.
- Bug found while checking the new charts: on saved (white) bar charts, the legend box stayed screen-lime while the bars turned dark green. `paper()` now recolours legend boxes too. Test: the legend box matches its bars.
- Coverage: system 99.3% (16 of 2,139 statements not run), dashboard 15.4%, overall 60.1%.
- Result: 608/608 tests pass.

## 11 December 2026 — Data structures page (D-84)
- A walkthrough as a marker (all 12 pages at 1280×800, no errors) found that two of the three structures were hard to find. The date tree was inside SQL queries, and the heap had no page.
- A new Data structures page under Tools has a card per structure and a tab per structure, plus the scale test. SQL queries now holds only SQL. Streamlit's Deploy button is hidden.
- Fixed while building: a block of explanation text broke when written (line breaks instead of `\n`), which the class-diagram test caught as an import error. The first comparison table was cut off at laptop width, so it was replaced by cards.
- Tests (2): the heap gives the same top 5 pairs as a sort (6,260 pairs; top pair other vegetables and whole milk, 222 baskets), and k larger than the pairs and a bad k.
- Browser check: Data structures shows 3 cards and 4 tabs. The heap tab gives the same answer (1.46 ms against 1.82 ms). The tree tab's three methods agree. SQL queries has 4 tabs. The Tools menu lists Data structures first. No Deploy button, no errors.
- Result: 610/610 tests pass.
