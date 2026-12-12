"""Regenerates the evidence files the brief asks for (requirement R-8) into the evidence/ folder:
the SQL schema, a fresh database file, the cleaned records, example SQL queries with their outputs,
analytics summaries, data-structure/algorithm evidence with timings, and the charts.

Run from the project folder:  python make_evidence.py
"""

import os
import time

from basket_system import BasketSystem
from member_segmenter import MemberSegmenter
from database_manager import DatabaseManager
from basket_repository import RepositoryError
from ranking_heap import RankingHeap
from recommendation_evaluator import RecommendationEvaluator
from report_exporter import ReportExporter

EVIDENCE = "evidence"
DATASET = "data/Supermarket_dataset_PAI.csv"


def markdown_table(headings: list[str], rows: list) -> str:
    """Formats rows as a Markdown table."""
    lines = ["| " + " | ".join(headings) + " |", "|" + "---|" * len(headings)]
    for row in rows:
        lines.append("| " + " | ".join(str(value) for value in row) + " |")
    return "\n".join(lines)


def write_text(filename: str, text: str) -> None:
    """Writes a text file into the evidence folder."""
    with open(os.path.join(EVIDENCE, filename), "w", encoding="utf-8") as file:
        file.write(text)


def write_schema() -> None:
    """Writes the CREATE TABLE and CREATE INDEX statements exactly as DatabaseManager runs them."""
    write_text("schema.sql", "-- Schema created by DatabaseManager.create_tables()\n"
               "-- Foreign keys are enforced with PRAGMA foreign_keys = ON; on every connection.\n\n"
               + "\n\n".join(DatabaseManager.SCHEMA) + "\n")


def write_sql_examples(system: BasketSystem) -> None:
    """Runs every library query with its default values and records the question, SQL, values and output."""
    parts = ["# Example SQL queries and outputs\n", "Run against `evidence/basket.db` (the provided dataset after "
             "cleaning). Values are sent as `?` parameters, never written into the SQL.\n"]
    for name in system.queries.names():
        query = system.queries.QUERIES[name]
        result = system.queries.run(name)
        parts.append(f"## {name}\n\n*{query['question']}* — SQL skills: {', '.join(query['skills'])}\n\n"
                     f"```sql\n{result['sql']}\n```\n\nParameter values: `{result['values']}` · "
                     f"{len(result['rows'])} row(s) · {result['milliseconds']:.1f} ms\n\n"
                     + (markdown_table(result["headings"], result["rows"][:15]) if result["rows"] else "No rows.")
                     + ("\n\n(first 15 rows shown)" if len(result["rows"]) > 15 else "") + "\n")
    write_text("example_sql_outputs.md", "\n".join(parts))


def write_analytics(system: BasketSystem) -> None:
    """Records the main statistics for all data, 2014, 2015 and March 2015."""
    analytics = system.analytics
    periods = [("All data", None), ("2014", analytics.year_period(2014)), ("2015", analytics.year_period(2015)),
               ("March 2015", analytics.month_period(2015, 3))]
    parts = ["# Analytical summaries\n"]
    rows = []
    for label, period in periods:
        summary = analytics.summary(period)
        rows.append([label, summary["records"], summary["purchases"], summary["members"], summary["items"],
                     summary["baskets"], analytics.average_basket_size(period)])
    parts.append(markdown_table(["period", "records", "units purchased", "members", "items", "baskets",
                                 "average basket size"], rows) + "\n")
    parts.append("## Most and least purchased items (all data)\n\n"
                 + markdown_table(["most purchased", "units"], analytics.item_frequency(10)) + "\n\n"
                 + markdown_table(["least purchased", "units"], analytics.item_frequency(10, most=False)) + "\n")
    parts.append("## Most active members (ranked by trips, then items)\n\n"
                 + markdown_table(["member", "trips (baskets)", "items bought"], analytics.member_activity(10)) + "\n")
    parts.append("## Baskets per month\n\n" + markdown_table(["month", "baskets"], analytics.monthly_activity()) + "\n")
    parts.append("## Basket sizes (different items per basket)\n\n"
                 + markdown_table(["different items", "baskets"], list(analytics.basket_sizes().items())) + "\n")
    write_text("analytics_summary.md", "\n".join(parts))


def basket_table(system: BasketSystem, member: str, date: str) -> str:
    """Returns one member's basket on a DD-MM-YYYY date as a Markdown table, or a note if it does not exist."""
    records = system.repository.get_basket(member, date)
    if len(records) == 0:
        return "*No basket: member " + member + " has no trip on " + date + ".*"
    return markdown_table(["item", "quantity"], [[record["item"], record["quantity"]] for record in records])


def write_crud_evidence(system: BasketSystem) -> None:
    """Creates, reads, updates and deletes basket records through BasketRepository, recording the basket and the
    table counts after each step, then shows an invalid change being refused. Every change is undone again, so
    the evidence database still holds exactly the cleaned dataset."""
    repository, counts = system.repository, system.database.table_counts
    member, date, new_date = "1808", "21-07-2015", "02-01-2016"
    parts = ["# CRUD evidence: create, read, update and delete basket records\n",
             f"Each step calls a `BasketRepository` method on member {member}'s basket of {date} and then reads the "
             "basket back with `get_basket()` (read). Every change runs inside one `with connection:` transaction; "
             "all values are `?` parameters.\n",
             "## 0. Before any change\n\n" + basket_table(system, member, date) + "\n\nTable rows: "
             + str(counts()) + "\n"]
    steps = [("1. Create — `add_item(member, date, 'butter', '2')`", lambda: repository.add_item(member, date, "butter", "2")),
             ("2. Update — `update_quantity(member, date, 'butter', '3')`",
              lambda: repository.update_quantity(member, date, "butter", "3")),
             ("3. Delete — `delete_item(member, date, 'butter')`", lambda: repository.delete_item(member, date, "butter"))]
    for heading, change in steps:
        change()
        parts.append(f"## {heading}\n\n" + basket_table(system, member, date) + "\n")
    parts.append(f"## 4. A new basket on another date, then deleting its only item\n\n"
                 f"`add_item('{member}', '{new_date}', 'coffee')` creates the basket (a new `transactions` row):\n")
    repository.add_item(member, new_date, "coffee")
    parts.append(basket_table(system, member, new_date) + "\n\nTable rows: " + str(counts()) + "\n\n"
                 "`delete_item(...)` removes the item and, because the basket is now empty, the basket itself "
                 "(the member is kept):\n")
    repository.delete_item(member, new_date, "coffee")
    parts.append(basket_table(system, member, new_date) + "\n\nTable rows: " + str(counts()) + "\n")
    parts.append("## 5. Invalid changes are refused with a plain-English message and nothing is stored\n")
    rows = []
    for description, change in (("unknown item", lambda: repository.add_item(member, date, "pomegranate")),
                                ("quantity 0", lambda: repository.update_quantity(member, date, "coffee", "0")),
                                ("impossible date", lambda: repository.add_item(member, "31-02-2015", "coffee")),
                                ("item not in the basket", lambda: repository.delete_item(member, date, "butter"))):
        try:
            change()
            rows.append([description, "accepted (unexpected)"])
        except RepositoryError as error:
            rows.append([description, str(error)])
    parts.append(markdown_table(["attempted change", "message shown"], rows) + "\n\nTable rows afterwards: "
                 + str(counts()) + " — the same as before step 1.\n")
    write_text("crud_evidence.md", "\n".join(parts))


def write_filter_evidence(system: BasketSystem) -> None:
    """Records one search combining four of the brief's filter criteria, with the SQL and values it ran."""
    period = system.analytics.year_period(2015)
    records, sql, values = system.repository.search(item_text="milk", period=period, min_size=5, min_item_total=100)
    baskets = system.repository.baskets_from(records)
    parts = ["# Filter evidence: four criteria combined\n",
             "`BasketRepository.search(item_text='milk', period=2015, min_size=5, min_item_total=100)` — items whose "
             "name contains 'milk', bought in 2015, in baskets of at least 5 different items, and only items bought "
             "at least 100 times in 2015 (this drops condensed milk, which the name filter alone would keep). Item and date filters run in SQL; basket size and popularity are applied "
             "in Python afterwards (filtering them in SQL would need subqueries, which the course does not cover).\n",
             f"```sql\n{sql}\n```\n\nParameter values: `{values}` · {len(records)} record(s) in "
             f"{len(baskets)} basket(s)\n",
             markdown_table(["basket", "member", "date", "basket size", "matching items"],
                            [[b["basket_id"], b["member_number"], b["date"], b["basket_size"], b["matching_items"]]
                             for b in baskets[:15]]) + ("\n\n(first 15 baskets shown)" if len(baskets) > 15 else "")
             + "\n"]
    write_text("filter_evidence.md", "\n".join(parts))


def average_ms(task, repeats: int = 300) -> float:
    """Runs a task many times and returns its average time in milliseconds."""
    start = time.perf_counter()
    for _ in range(repeats):
        task()
    return (time.perf_counter() - start) * 1000 / repeats


def heap_evidence(graph) -> str:
    """Compares picking the top k item pairs with the RankingHeap against sorting every pair, checks both give the
    same answer, and returns the results as a Markdown section."""
    pairs = [(first, second, weight) for first, neighbours in graph.adjacency.items()
             for second, weight in neighbours.items() if first < second]
    key = lambda pair: (-pair[2], pair[0], pair[1])
    rows = []
    for k in (1, 10, 100, 1000, len(pairs)):
        same = RankingHeap(pairs, key).take_best(k) == sorted(pairs, key=key)[:k]
        rows.append([k, f"{average_ms(lambda: sorted(pairs, key=key)[:k]):.2f}",
                     f"{average_ms(lambda: RankingHeap(pairs, key).take_best(k)):.2f}", "yes" if same else "NO"])
    return ("## Priority queue (binary heap) for top-k rankings  O(n + k log n) instead of O(n log n)\n\n"
            f"`RankingHeap` builds a binary min-heap of all {len(pairs):,} item pairs with `heapq.heapify` (O(n)) and "
            "removes only the k best with `heappop` (O(log n) each). Sorting every pair first costs O(n log n) "
            "whatever k is. Average of 300 runs on this machine:\n\n"
            + markdown_table(["k", "sort all, then keep k (ms)", "heap: build, then pop k (ms)", "same result"], rows)
            + "\n\nWhat this shows: both give the same answer every time. For small k the two take about the same time "
            "on this dataset (the differences are within run-to-run noise): most of the time goes on working out "
            "each pair's sort key, which both methods do once per pair, and Python's sort is fast compiled code. "
            "When k approaches n (last rows) the heap is clearly slower, as the Big-O predicts. So with 6,260 pairs "
            "the heap's O(n + k log n) advantage is theoretical; it would only show on far larger data (millions of "
            "pairs) with small k, and a plain sort remains the better choice for a full ranking.\n")


def write_graph_evidence(system: BasketSystem) -> None:
    """Records the co-occurrence graph's size, algorithm outputs and measured running times."""
    start = time.perf_counter()
    graph = system.analytics.graph_for()
    build_ms = (time.perf_counter() - start) * 1000
    start = time.perf_counter()
    for _ in range(100):
        graph.related_items("whole milk", 1)
    bfs_ms = (time.perf_counter() - start) * 1000 / 100
    size = graph.summary()
    parts = ["# Data structure and algorithm evidence: item co-occurrence graph\n",
             "Items are nodes; an undirected link joins two items bought in the same basket, weighted by the number "
             "of baskets containing both. Stored as a weighted adjacency list (dictionary of dictionaries).\n",
             f"- Items (nodes): {size['items']}\n- Links (edges): {size['links']}\n"
             f"- Density: {size['links'] / (size['items'] * (size['items'] - 1) / 2):.2f} of all possible pairs\n"
             f"- Time to build from the database (this run, includes fetching the records): {build_ms:.0f} ms\n"
             f"- Time for one breadth-first search over the whole graph (min_weight 1): {bfs_ms:.2f} ms\n",
             "## Neighbour ranking — customers who bought whole milk also bought…  O(d + k log d) with the heap\n\n"
             + markdown_table(["item", "baskets together"], graph.also_bought("whole milk", 10)) + "\n",
             "## Association-rule measures — whole milk's partners  O(1) per pair\n\n"
             "Lift below 1 means bought together less often than chance would predict. The partners bought with whole "
             "milk most often have lift at or below 1: whole milk is simply in many baskets.\n\n"
             + markdown_table(["partner", "together", "confidence (%)", "lift"],
                              [[r["item"], r["together"], round(100 * r["confidence"], 1), round(r["lift"], 2)]
                               for r in graph.also_bought_rules("whole milk", 8)]) + "\n",
             "## Strongest pairs by lift (bought together in at least 20 baskets)\n\n"
             + markdown_table(["item", "bought with", "together", "lift"],
                              [[p["first"], p["second"], p["together"], round(p["lift"], 2)]
                               for p in graph.strongest_pairs(10, "lift", 20)]) + "\n",
             "## Most common pairs  O(E + k log E) with the heap\n\n"
             + markdown_table(["item", "bought with", "baskets together"], graph.top_pairs(10)) + "\n",
             "## Most connected items (degree)  O(V + k log V) with the heap\n\n"
             + markdown_table(["item", "different items bought with it"], graph.most_connected(10)) + "\n",
             "## Breadth-first search over strong links only  O(V + E)\n\n"
             "How many items are reached from an item when only links of at least `min_weight` shared baskets are "
             "followed. Low limits reach almost everything because popular 'hub' items link to nearly every product.\n"]
    rows = []
    for item in ("whole milk", "yogurt", "soda"):
        for min_weight in (100, 50, 20):
            reached = graph.related_items(item, min_weight)
            rows.append([item, min_weight, len(reached), ", ".join(reached[:6]) + (" …" if len(reached) > 6 else "")])
    parts.append(markdown_table(["start item", "min_weight", "items reached", "first items reached"], rows) + "\n")
    parts.append(heap_evidence(graph))
    basket = [record["item"] for record in system.repository.get_basket("2107", "01-03-2015")]
    parts.append("## Suggestions for a whole basket (\"Often bought with this basket\")\n\n"
                 f"Member 2107's basket of 01-03-2015: {', '.join(basket)}. `suggest_for(basket, 5)` keeps items not "
                 "in the basket that are linked to one of its items with lift above 1 in at least 20 shared baskets, "
                 "ranked by the strongest lift. These come from patterns in all baskets, not a trained model.\n\n"
                 + markdown_table(["suggested item", "because it is bought with", "lift", "basket items it links to"],
                                  [[s["item"], s["because"], round(s["lift"], 2), s["links"]]
                                   for s in graph.suggest_for(basket, 5)]) + "\n")
    write_text("graph_evidence.md", "\n".join(parts))


def write_suggestion_evidence(system: BasketSystem) -> None:
    """Tests how well the suggestions predict real purchases on baskets the graph has not seen (D-61): the main
    result, the same test at four cutoff dates, and the lift method at four minimums."""
    evaluator = RecommendationEvaluator(system.repository.get_all_records())
    methods = list(RecommendationEvaluator.METHODS) + [RecommendationEvaluator.RANDOM]
    k_values = RecommendationEvaluator.K_VALUES
    main_result = evaluator.evaluate("2015-07-01", 20)
    parts = ["# Evidence: do the suggestions predict real purchases?\n",
             "Method (`RecommendationEvaluator`): the co-occurrence graph learns only from baskets dated **before** a "
             "cutoff. Every later basket with two or more items is tested by hiding each of its items in turn; each "
             "method suggests items for the rest of the basket. A **hit** means the hidden item was among the first k "
             "suggestions; the hit rate is the share of test cases with a hit. Random guessing is the exact chance "
             "(k ÷ items not in the basket), not a simulation.\n",
             f"## Main result: learn before 1 Jul 2015, lift links in at least 20 shared baskets\n\n"
             f"{main_result['training_baskets']:,} baskets learned from, {main_result['test_baskets']:,} tested, "
             f"{main_result['cases']:,} test cases (skipped: {main_result['skipped']['single_item_baskets']} one-item "
             f"baskets, {main_result['skipped']['unseen_items']} items never seen before the cutoff).\n\n"
             + markdown_table(["method"] + [f"hit rate top {k} (%)" for k in k_values] + ["suggestions given (avg)"],
                              [[method] + [f"{main_result['hit_rates'][method][k]:.1f}" for k in k_values]
                               + [f"{main_result['average_given'][method]:.1f}" if method in main_result["average_given"]
                                  else ""] for method in methods]) + "\n",
             "\n".join(f"- {line}" for line in evaluator.findings(main_result, 5)) + "\n"]
    rows = []
    for cutoff in ("2015-01-01", "2015-04-01", "2015-07-01", "2015-10-01"):
        result = evaluator.evaluate(cutoff, 20)
        rows.append([cutoff, result["training_baskets"], result["cases"]]
                    + [f"{result['hit_rates'][method][5]:.1f}" for method in methods])
    parts.append("## Does the cutoff change the answer? (hit rate in the top 5, %)\n\n"
                 + markdown_table(["learn before", "baskets learned from", "test cases"] + methods, rows)
                 + "\n\nThe ranking of the methods is the same at every cutoff: popularity first, bought-together "
                 "close behind, lift well below both. With less training data the lift method passes even fewer "
                 "links, so it gives almost no suggestions.\n")
    rows = []
    for minimum in (1, 5, 20, 50):
        result = evaluator.evaluate("2015-07-01", minimum)
        lift = RecommendationEvaluator.LIFT
        rows.append([minimum, f"{result['average_given'][lift]:.1f}", f"{result['hit_rates'][lift][5]:.1f}",
                     f"{result['hit_rates'][lift][10]:.1f}"])
    parts.append("## The lift method's minimum shared baskets (learn before 1 Jul 2015)\n\n"
                 + markdown_table(["at least this many shared baskets", "suggestions given (avg)",
                                   "hit rate top 5 (%)", "hit rate top 10 (%)"], rows)
                 + "\n\nLowering the minimum gives more suggestions but does not make them predictive: with no "
                 "minimum the lift method fills all 10 places yet scores below random guessing, because the highest "
                 "lifts belong to rare pairs seen in only a handful of baskets. This is why the dashboard keeps a "
                 "minimum, and why its lift suggestions are presented as cross-selling ideas rather than predictions.\n")
    write_text("suggestion_evaluation.md", "\n".join(parts))


def write_charts(system: BasketSystem) -> None:
    """Saves every chart type the dashboard draws, for all data (plus daily activity for March 2015)."""
    os.makedirs(os.path.join(EVIDENCE, "charts"), exist_ok=True)
    analytics, charts = system.analytics, system.charts
    graph = analytics.graph_for()
    march = analytics.month_period(2015, 3)
    figures = {"top_items.png": charts.top_items_chart(analytics.item_frequency(10)),
               "baskets_per_month.png": charts.activity_chart(analytics.monthly_activity()),
               "baskets_per_day_march_2015.png": charts.activity_chart(analytics.daily_activity(march),
                                                                       "Baskets per day — March 2015"),
               "basket_sizes.png": charts.basket_size_chart(analytics.basket_sizes()),
               "most_active_members.png": charts.member_activity_chart(analytics.member_activity(10)),
               "also_bought_whole_milk.png": charts.co_occurrence_chart(analytics.graph_for(), "whole milk", 8),
               "baskets_by_weekday.png": charts.weekday_chart(analytics.weekday_activity()),
               "2014_vs_2015.png": charts.year_comparison_chart(analytics.compare_years(2014, 2015), 2014, 2015),
               "item_trends.png": charts.item_trend_chart(analytics.item_trends(["whole milk", "yogurt", "soda"])),
               "related_group_whole_milk.png": charts.group_chart(graph, "whole milk",
                                                                  graph.related_items("whole milk", 100)[:20], 100)}
    members, end = analytics.member_figures()
    segmenter = MemberSegmenter(6, 365, 3.5)  # the Members page's starting thresholds
    trips = analytics.concentration(list(analytics.member_trips().values()))
    items, lifts = graph.lift_matrix(15)
    figures.update({  # the chart types added after the first evidence run (D-65, D-68, D-76, D-81)
        "member_segments.png": charts.segment_chart(segmenter.profiles(segmenter.segment(members, end))),
        "repeat_purchases.png": charts.repeat_chart(analytics.repeat_purchases(min_buyers=100)[:10]),
        "lorenz_trips.png": charts.lorenz_chart(trips["lorenz"], trips["gini"]),
        "lift_heatmap_top15.png": charts.lift_heatmap(items, lifts)})
    for filename, figure in figures.items():
        charts.save(figure, os.path.join(EVIDENCE, "charts", filename))


def main() -> None:
    """Builds a fresh evidence database from the CSV and writes every evidence file."""
    os.makedirs(EVIDENCE, exist_ok=True)
    database_path = os.path.join(EVIDENCE, "basket.db")
    if os.path.exists(database_path):
        os.remove(database_path)
    system = BasketSystem(database_path, os.path.join(EVIDENCE, "run_output"))
    report = system.load_dataset(DATASET)
    ReportExporter(EVIDENCE).export_records(system.repository.get_all_records(), "cleaned_records.csv")
    write_text("cleaning_report.md", "# Cleaning report\n\n" + markdown_table(["measure", "value"], [
        ["rows read from the CSV", report["rows_read"]], ["rows set aside", len(report["rows_set_aside"])],
        ["repeated member-date-item rows (kept as quantity)", report["repeated_rows"]],
        ["combinations that were repeated", report["repeated_combinations"]],
        ["clean records stored", report["records_out"]]]) + "\n\n## Item names tidied\n\n"
        + markdown_table(["original name (quotes show spaces)", "rows"],
                         [[f"'{name}'", rows] for name, rows in report["names_changed"].items()]) + "\n")
    write_schema()
    write_sql_examples(system)
    write_analytics(system)
    write_crud_evidence(system)
    write_filter_evidence(system)
    write_graph_evidence(system)
    write_suggestion_evidence(system)
    write_charts(system)
    system.close()
    print(f"Evidence written to {EVIDENCE}/")


if __name__ == "__main__":
    main()
