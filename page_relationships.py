"""Item relationships page: the co-occurrence graph, its algorithms and association-rule measures (R-5, R-4.6, R-4.7)."""

import streamlit as st

from algorithm_timer import AlgorithmTimer
from basket_errors import BasketSystemError
from co_occurrence_graph import CoOccurrenceGraph
from page import Page
from recommendation_evaluator import RecommendationEvaluator


class RelationshipsPage(Page):
    """The Item relationships page."""

    title = "Item relationships"
    icon = ":material/hub:"
    guide = ("Choose a period.",
             "In Basket builder, pick the items in a customer's basket to see what to recommend and why.",
             "Use the other tabs to explore one item's partners, compare items, see the strongest pairs, related "
             "groups and the most connected items; Suggestion test checks how well suggestions predict real baskets.",
             "Lift above 1 means two items go together more often than chance; open the box below the figures for "
             "more.")
    COMPARE_DEFAULTS = ["whole milk", "yogurt", "soda", "sausage"]
    BUILDER_DEFAULTS = ["whole milk", "rolls/buns"]
    # (name, size that drives its cost, its Big-O in that size, time measured) for the growth sentences
    TEST_CUTOFFS = {"1 Jan 2015": "2015-01-01", "1 Apr 2015": "2015-04-01", "1 Jul 2015": "2015-07-01",
                    "1 Oct 2015": "2015-10-01"}
    GROWTH_CHECKS = (("Building the graph", "basket_pairs", "O(Σk²)", "build_ms"),
                     ("Breadth-first search", "graph_size", "O(V + E)", "bfs_ms"),
                     ("Top 10 pairs by sorting", "links", "O(E log E)", "sort_ms"),
                     ("Top 10 pairs by the heap", "links", "O(E + k log E)", "heap_ms"))

    def draw(self) -> None:
        """The co-occurrence graph and its algorithms, with association-rule measures that correct raw counts for
        popularity: item explorer, strongest pairs, related groups (BFS) and most connected items (R-5, R-4.6, R-4.7)."""
        st.header("Item relationships")
        self.show_guide()
        try:
            period, description, _ = self.choose_period("graph")
            graph = self.system.analytics.graph_for(period)
        except BasketSystemError as error:
            self.show_error(error)
            return
        size = graph.summary()
        if size["items"] == 0:
            st.info(f"There are no baskets in {description}. Choose another period.")
            return
        columns = st.columns(4)
        columns[0].metric("Baskets", f"{graph.basket_total:,}")
        columns[1].metric("Items (nodes)", f"{size['items']:,}")
        columns[2].metric("Links (edges)", f"{size['links']:,}")
        columns[3].metric("Density", f"{100 * graph.density():.0f}%",
                          help="The share of all possible item pairs that were bought together at least once.")
        self.explain_measures()
        # min_shared_baskets from settings.txt; smaller periods have fewer shared baskets, so they start lower
        default_minimum = self.system.settings.get("min_shared_baskets") if graph.basket_total >= 3000 else 3
        builder, explorer, compare, pairs, heat, trios, groups, connected, test = st.tabs(
            ["Basket builder", "Item explorer", "Compare items", "Strongest pairs", "Lift heat map", "Item trios",
             "Related groups", "Most connected", "Suggestion test"])
        try:
            with builder:
                self.basket_builder(graph, description, default_minimum)
            with explorer:
                item = self.relationships_explorer(graph, description, default_minimum)
            with compare:
                self.relationships_compare(graph, description, default_minimum)
            with pairs:
                self.relationships_pairs(graph, description, default_minimum)
            with heat:
                self.lift_heat_map(graph, description)
            with trios:
                self.relationships_trios(period, description, graph.basket_total)
            with groups:
                self.relationships_groups(graph, description)
            with connected:
                self.relationships_connected(graph, description)
            with test:
                self.suggestion_test()
        except BasketSystemError as error:
            self.show_error(error)
            return
        self.explain_algorithms()
        self.log_change("relationships", f"Explored item relationships for {item} ({description})")

    def explain_measures(self) -> None:
        """Plain-English explanation of the association-rule measures."""
        with st.expander("What do together, confidence and lift mean?"):
            st.markdown(
                "- **Together**: how many baskets contain both items.\n"
                "- **Support**: the share of *all* baskets that contain both.\n"
                "- **Confidence**: of the baskets with the first item, the share that also have the second — "
                "\"customers who bought A also bought B, x% of the time\".\n"
                "- **Lift**: how much more often the two are bought together than if shoppers chose them at random. "
                "**Above 1** = a real link; **about 1** = no link; **below 1** = less often than chance.\n\n"
                "Raw counts favour popular items: whole milk is in so many baskets that it appears with almost "
                "everything. Lift corrects for that. Very rare pairs can get a huge lift by accident, so lift lists "
                "only include pairs bought together in at least a minimum number of baskets.")

    def explain_algorithms(self) -> None:
        """The data structure, algorithms and their Big-O costs (R-5.3)."""
        with st.expander("How it works — data structure, algorithms and their cost"):
            st.markdown(
                "- **Data structure**: a weighted adjacency list (a dictionary of dictionaries), e.g. "
                "`{'whole milk': {'yogurt': 167, …}, …}`, stored in both directions, plus how many baskets contain "
                "each item. Building it costs **O(Σk²)** over basket sizes k (every pair in every basket).\n"
                "- **Also bought / neighbour ranking**: sort one item's neighbours — **O(d log d)** for d neighbours.\n"
                "- **Support, confidence, lift**: arithmetic on stored counts — **O(1)** per pair.\n"
                "- **Strongest pairs**: visit every link once and sort — **O(E log E)**.\n"
                "- **Related groups**: breadth-first search with a queue (`collections.deque`), following only links "
                "of at least the chosen strength — **O(V + E)**.\n"
                "- **Most connected**: sort items by number of neighbours (degree) — **O(V log V)**.")
            self.measured_costs()

    def measured_costs(self) -> None:
        """Times the algorithms on a month, a year and all the data when asked, and says whether each time grew in
        proportion to the size its Big-O depends on (D-58). Measuring takes about a second, so it is not automatic."""
        st.markdown("**Measured on this computer**")
        st.caption("Times each algorithm on January 2015, 2015 and all the data (average of 5 runs; the records are "
                   "fetched first, so database time is not counted). Timings vary a little from run to run.")
        if st.button("Measure now", icon=":material/timer:", key="measure_algorithms"):
            analytics = self.system.analytics
            timer = AlgorithmTimer(analytics)
            st.session_state["algorithm_timings"] = [
                timer.measure(analytics.month_period(2015, 1), "January 2015"),
                timer.measure(analytics.year_period(2015), "2015"), timer.measure(None, "All data")]
            self.system.logger.log_action("Explored item relationships: measured the algorithms' running times")
        if "algorithm_timings" not in st.session_state:
            return
        rows = st.session_state["algorithm_timings"]
        st.dataframe([{"Data": row["label"], "Baskets": row["baskets"], "Item pairs in baskets (Σk²)":
                       row["basket_pairs"], "Items (V)": row["items"], "Links (E)": row["links"],
                       "Build graph (ms)": round(row["build_ms"], 2), "BFS (ms)": round(row["bfs_ms"], 2),
                       "Suggestions (ms)": round(row["suggest_ms"], 2), "Top 10 by sort (ms)": round(row["sort_ms"], 2),
                       "Top 10 by heap (ms)": round(row["heap_ms"], 2),
                       "Heap = sort": "yes" if row["same_top_k"] else "NO"} for row in rows], hide_index=True)
        st.markdown("\n".join(self.growth_sentences(rows[0], rows[-1])))

    def growth_sentences(self, smaller: dict, larger: dict) -> list[str]:
        """One sentence per algorithm: how much its size and its time grew from the smallest to the largest data,
        and whether that matches its Big-O."""
        timer = AlgorithmTimer(self.system.analytics)
        sentences = []
        for name, size_key, big_o, time_key in self.GROWTH_CHECKS:
            size_ratio, time_ratio = timer.growth(smaller, larger, size_key, time_key)
            verdict = (f"roughly in proportion, as {big_o} predicts" if timer.in_line(size_ratio, time_ratio) else
                       f"not in proportion to {big_o}: at these sizes fixed costs, such as Python's own overhead, "
                       f"outweigh the growth")
            sentences.append(f"- **{name}**: from {smaller['label']} to {larger['label']} the size grew "
                             f"{size_ratio:.1f}× and the time {time_ratio:.1f}× — {verdict}.")
        return sentences

    def rule_rows(self, rules: list[dict]) -> list[dict]:
        """Formats partner rules for a table: counts, percentages and lift to two decimals."""
        return [{"Also bought": rule["item"], "Together": rule["together"],
                 "Confidence (%)": round(100 * rule["confidence"], 1), "Support (%)": round(100 * rule["support"], 2),
                 "Lift": round(rule["lift"], 2)} for rule in rules]

    def suggestion_rows(self, graph: CoOccurrenceGraph, suggestions: list[dict], basket_size: int) -> list[dict]:
        """Formats suggestions for a table: the item to suggest, the basket item it is most linked to, how many
        baskets the two share, the lift and how many of the basket's items it is linked to."""
        return [{"Suggest": suggestion["item"], "Because of": suggestion["because"],
                 "Bought together": graph.association(suggestion["because"], suggestion["item"])["together"],
                 "Lift": round(suggestion["lift"], 2),
                 "Linked to": f"{suggestion['links']} of your {basket_size} item{'s' if basket_size != 1 else ''}"}
                for suggestion in suggestions]

    def basket_builder(self, graph: CoOccurrenceGraph, description: str, default_minimum: int) -> None:
        """Pick any items, as if they were in a customer's basket, and see which items to recommend with them and
        why (the same lift-based suggestions as View records, for any items, period and number of suggestions)."""
        names = sorted(graph.adjacency)
        basket = st.multiselect("Items in the basket", names, key="builder_items",
                                default=[name for name in self.BUILDER_DEFAULTS if name in names],
                                help="Pick the items a customer already has, as if they were in their trolley.")
        k_column, minimum_column = st.columns(2)
        k = k_column.slider("How many suggestions", 1, 10, 5, key="builder_k",
                            help="The most items to recommend. Fewer may be shown if only a few are strongly linked.")
        minimum = minimum_column.number_input("At least this many shared baskets", min_value=1, value=default_minimum,
                                              step=1, key=f"builder_min_{default_minimum}",
                                              help="Links seen in fewer baskets than this are ignored, because a "
                                                   "handful of baskets can make lift look high by chance.")
        if len(basket) == 0:
            st.info("Pick one or more items to see what to recommend.")
            return
        self.log_change("builder", f"Explored item suggestions for a basket of {len(basket)} item"
                                   f"{'s' if len(basket) != 1 else ''} ({description})")
        rows = self.suggestion_rows(graph, graph.suggest_for(basket, k, int(minimum)), len(basket))
        if len(rows) == 0:
            st.info(f"No item is bought with these items more often than chance in at least {int(minimum)} shared "
                    f"baskets in {description}. Try a lower minimum or a longer period.")
            return
        top = rows[0]
        st.success(f"Top suggestion: recommend **{top['Suggest']}** — bought with {top['Because of']} in "
                   f"{top['Bought together']} baskets, {top['Lift']:.2f}× as often as chance would predict.")
        self.show_table(list(top), [list(row.values()) for row in rows], "basket_suggestions.csv")
        st.caption(f"Based on patterns in the baskets of {description} (lift, at least {int(minimum)} shared "
                   f"baskets), not a trained model.")

    def relationships_explorer(self, graph: CoOccurrenceGraph, description: str, default_minimum: int) -> str:
        """One item's partners sorted by count or by lift, with key figures and the network chart."""
        names = sorted(graph.adjacency)
        item_column, sort_column = st.columns(2)
        item = item_column.selectbox("Item", names, index=names.index("whole milk") if "whole milk" in names else 0,
                                     key="rel_item",
                                     help="The item whose partners are listed.")
        by_lift = sort_column.radio("Sort partners by", ("Most often together", "Strongest link (lift)"),
                                    horizontal=True, key="rel_sort",
                                    help="Together counts shared baskets; lift corrects for popularity, so above 1 "
                                         "means a genuine link.") != "Most often together"
        with st.expander("Options"):
            k = st.slider("How many partners", 3, 20, 8, key="rel_k",
                          help="How many partners to list.")
            minimum = st.number_input("Only partners bought together in at least this many baskets", min_value=1,
                                      value=default_minimum, step=1, key=f"rel_min_{default_minimum}",
                                      help="Links seen in fewer baskets than this are ignored, because a handful of "
                                           "baskets can make lift look high by chance.")
        rules = graph.also_bought_rules(item, k, "lift" if by_lift else "together", int(minimum))
        columns = st.columns(4)
        columns[0].metric("Baskets with it", f"{graph.item_baskets[item]:,}")
        columns[1].metric("Bought with", f"{len(graph.adjacency[item]):,} items")
        if len(rules) == 0:
            st.info(f"No item was bought with '{item}' in at least {int(minimum)} baskets in {description}. "
                    f"Lower the minimum in Options.")
            return item
        best_count = graph.also_bought_rules(item, 1, "together", int(minimum))[0]
        best_lift = graph.also_bought_rules(item, 1, "lift", int(minimum))[0]
        columns[2].metric(f"Most often with {best_count['item']}", f"{best_count['together']} baskets")
        columns[3].metric(f"Strongest link: {best_lift['item']}", f"lift {best_lift['lift']:.2f}")
        table, chart = st.columns([3, 2])
        with table:
            self.show_table(list(self.rule_rows(rules)[0]), [list(row.values()) for row in self.rule_rows(rules)],
                            f"also_bought_{item.replace('/', '_').replace(' ', '_')}.csv")
        with chart:
            self.show_chart(self.system.charts.co_occurrence_chart(graph, item, k))
            st.caption("The network shows the partners bought together most often; thicker lines mean more baskets.")
        if best_count["lift"] < 1:
            st.warning(f"{best_count['item'].capitalize()} is bought with {item} most often ({best_count['together']} "
                       f"baskets), but less often than chance would predict (lift {best_count['lift']:.2f}) — both are "
                       f"simply popular. The strongest genuine link is {best_lift['item']} (lift {best_lift['lift']:.2f}).")
        return item

    def relationships_compare(self, graph: CoOccurrenceGraph, description: str, default_minimum: int) -> None:
        """Up to four items' networks side by side, all drawn by count or all by lift with the same options."""
        names = sorted(graph.adjacency)
        items = st.multiselect("Items to compare (up to 4)", names, max_selections=4, key="rel_compare_items",
                               default=[name for name in self.COMPARE_DEFAULTS if name in names],
                               help="Up to four items, each drawn with its own network.")
        sort_column, k_column, minimum_column = st.columns(3)
        by_lift = sort_column.radio("Draw links by", ("Most often together", "Strongest link (lift)"),
                                    key="rel_compare_sort",
                                    help="Together counts shared baskets; lift corrects for popularity, so above 1 "
                                         "means a genuine link.") != "Most often together"
        k = k_column.slider("Partners per item", 3, 10, 6, key="rel_compare_k",
                            help="How many partners each network shows.")
        minimum = minimum_column.number_input("At least this many baskets together", min_value=1,
                                              value=default_minimum, step=1, key=f"rel_compare_min_{default_minimum}",
                                              help="Links seen in fewer baskets than this are ignored, because a "
                                                   "handful of baskets can make lift look high by chance.")
        if len(items) == 0:
            st.info("Choose at least one item to compare.")
            return
        st.caption("Lift above 1 means a genuine link; below 1 means the two are only together because both are "
                   "popular." if by_lift else "Numbers on the lines are baskets bought together. Switch to lift to "
                   "see which links are genuine rather than just popular.")
        for start in range(0, len(items), 2):
            for column, item in zip(st.columns(2), items[start:start + 2]):
                with column:
                    with st.container(border=True):
                        self.compare_card(graph, item, k, by_lift, int(minimum), description)

    def compare_card(self, graph: CoOccurrenceGraph, item: str, k: int, by_lift: bool, minimum: int,
                     description: str) -> None:
        """One item's card on the Compare tab: key figures, its network and one sentence about its links."""
        st.markdown(f"#### {item}")
        left, right = st.columns(2)
        left.metric("Baskets with it", f"{graph.item_baskets[item]:,}")
        right.metric("Bought with", f"{len(graph.adjacency[item]):,} items")
        rules = graph.also_bought_rules(item, k, "lift" if by_lift else "together", minimum)
        if len(rules) == 0:
            st.info(f"No partner was bought with {item} in at least {minimum} baskets in {description}.")
            return
        self.show_chart(self.system.charts.co_occurrence_chart(graph, item, k, by_lift, minimum))
        genuine = [rule for rule in graph.also_bought_rules(item, 100000, "lift", minimum) if rule["lift"] > 1]
        if len(genuine) == 0:
            st.caption(f"None of {item}'s partners is bought with it more often than chance (lift above 1).")
        else:
            st.caption(f"{len(genuine)} partner(s) with lift above 1; the strongest is {genuine[0]['item']} "
                       f"(lift {genuine[0]['lift']:.2f}, {genuine[0]['together']} baskets).")

    def relationships_pairs(self, graph: CoOccurrenceGraph, description: str, default_minimum: int) -> None:
        """The strongest pairs by count or lift; click a pair to compare the two items."""
        sort_column, k_column, minimum_column = st.columns(3)
        by_lift = sort_column.radio("Rank pairs by", ("Most often together", "Strongest link (lift)"),
                                    key="rel_pairs_sort",
                                    help="Together counts shared baskets; lift corrects for popularity, so above 1 "
                                         "means a genuine link.") != "Most often together"
        k = k_column.slider("How many pairs", 5, 30, 10, key="rel_pairs_k",
                            help="How many pairs to list.")
        minimum = minimum_column.number_input("At least this many baskets together", min_value=1,
                                              value=default_minimum, step=1, key=f"rel_pairs_min_{default_minimum}",
                                              help="Links seen in fewer baskets than this are ignored, because a "
                                                   "handful of baskets can make lift look high by chance.")
        pairs = graph.strongest_pairs(k, "lift" if by_lift else "together", int(minimum))
        if len(pairs) == 0:
            st.info(f"No pairs were bought together in at least {int(minimum)} baskets in {description}.")
            return
        rows = [{"Item": pair["first"], "Bought with": pair["second"], "Together": pair["together"],
                 "Support (%)": round(100 * pair["support"], 2), "Lift": round(pair["lift"], 2)} for pair in pairs]
        st.caption("Click a pair to compare the two items.")
        selection = st.dataframe(rows, hide_index=True, on_select="rerun", selection_mode="single-row",
                                 key=f"rel_pairs_table_{by_lift}_{k}_{minimum}_{description}")
        self.export_button(lambda: self.system.exporter.export_table(list(rows[0]), [list(r.values()) for r in rows],
                                                                     "strongest_pairs.csv"), "strongest_pairs.csv")
        if len(selection.selection.rows) > 0:
            pair = pairs[selection.selection.rows[0]]
            first, second = pair["first"], pair["second"]
            forward, backward = graph.association(first, second), graph.association(second, first)
            with st.container(border=True):
                st.markdown(f"#### {first} and {second}")
                columns = st.columns(5)
                columns[0].metric(f"Baskets with {first}", f"{graph.item_baskets[first]:,}")
                columns[1].metric(f"Baskets with {second}", f"{graph.item_baskets[second]:,}")
                columns[2].metric("With both", f"{forward['together']:,}")
                columns[3].metric("Lift", f"{forward['lift']:.2f}")
                columns[4].metric("Support", f"{100 * forward['support']:.2f}%")
                st.write(f"{100 * forward['confidence']:.1f}% of baskets with **{first}** also had **{second}**; "
                         f"{100 * backward['confidence']:.1f}% of baskets with **{second}** also had **{first}**.")
        best = pairs[0]
        st.caption(f"Top pair: {best['first']} and {best['second']} — {best['together']} baskets together, "
                   f"lift {best['lift']:.2f}.")
        self.pair_feature_export(graph, description, int(minimum))

    def pair_feature_export(self, graph: CoOccurrenceGraph, description: str, minimum: int) -> None:
        """Every pair with its measures as one table, ready to train a recommender (D-80)."""
        with st.expander("Export every pair as a feature table for machine learning", icon=":material/table:"):
            rows = graph.pair_features(minimum)
            if len(rows) == 0:
                st.info(f"No pairs share {minimum} or more baskets in {description}.")
                return
            st.caption(f"{len(rows):,} pairs bought together in at least {minimum} baskets in {description}, one row "
                       f"each, with {len(graph.PAIR_FEATURES) - 2} numeric features: baskets with each item and with "
                       f"both, support, confidence both ways, lift, and Jaccard (both ÷ either). This is the usual "
                       f"input for training a model to rank suggestions — e.g. predict whether a pair is bought "
                       f"together again in a later period (as the suggestion test does). First 5 rows:")
            st.dataframe(rows[:5], hide_index=True)
            self.export_button(lambda: self.system.exporter.export_table(
                list(graph.PAIR_FEATURES), [[row[name] for name in graph.PAIR_FEATURES] for row in rows],
                "pair_features.csv"), "pair_features.csv")

    def relationships_trios(self, period, description: str, baskets: int) -> None:
        """Apriori for three items: rules "baskets with A and B also had C", the candidates counted and pruned at
        each level, and whether each rule says more than the pairs alone (D-67)."""
        st.caption("The other tabs look at pairs. Apriori looks for three items bought together, keeping only sets "
                   "whose smaller sets are all frequent, so most candidates are never counted.")
        minimum_column, sort_column = st.columns(2)
        minimum = minimum_column.number_input("Fewest baskets a set must be in", 1, 500, 10 if baskets >= 3000 else 3,
                                              key=f"trio_min_{baskets >= 3000}",
                                              help="Items, pairs and trios in fewer baskets than this are dropped. "
                                                   "Trios are rare here: the most common is in 22 of 14,963 baskets.")
        sort_by = sort_column.radio("Rank rules by", ("Lift", "Gain over pairs", "Baskets"), horizontal=True,
                                    key="trio_sort", help="Gain over pairs: how many percentage points knowing both "
                                                          "items adds to the better of the two pair rules.")
        miner = self.system.analytics.miner_for(period, int(minimum))
        rules = miner.trio_rules()
        with st.container(border=True):
            for sentence in miner.findings(rules):
                st.markdown(f"- {sentence}")
        level_column, rule_column = st.columns([2, 3])
        with level_column:
            st.markdown("**Apriori, level by level**")
            st.dataframe([{"Set size": level["size"], "Candidates counted": level["candidates"],
                           "Pruned without counting": level["pruned"], "Frequent": level["frequent"]}
                          for level in miner.levels], hide_index=True)
            st.caption(f"Without pruning, every one of the {miner.trios_in_baskets():,} different trios found in "
                       f"baskets would have to be counted.")
        with rule_column:
            if len(rules) == 0:
                return
            key = {"Lift": "lift", "Gain over pairs": "gain", "Baskets": "together"}[sort_by]
            rules.sort(key=lambda rule: (-rule[key], -rule["lift"], rule["if"], rule["then"]))
            rows = [(f"{rule['if'][0]} + {rule['if'][1]}", rule["then"], rule["together"],
                     round(100 * rule["support"], 2), round(100 * rule["confidence"], 1),
                     round(100 * rule["best_pair_confidence"], 1), round(rule["gain"], 1), round(rule["lift"], 2))
                    for rule in rules]
            self.show_table(["If the basket has", "It also has", "Baskets", "Support (%)", "Confidence (%)",
                             "Best pair alone (%)", "Gain (points)", "Lift"], rows, "item_trios.csv")
        with st.expander("How Apriori works here"):
            st.markdown(
                "- **Level 1**: count every item; keep those in at least the fewest baskets.\n"
                "- **Level 2**: every pair of kept items is a candidate; count them in one pass over the baskets.\n"
                "- **Level 3 — join and prune**: two kept pairs sharing their first item, (A, B) and (A, C), join "
                "into (A, B, C), but only if (B, C) was also kept — a trio cannot be frequent if one of its pairs is "
                "not (the Apriori property). Pruned candidates are never counted.\n"
                "- **Rule {A, B} → C**: confidence = baskets with all three ÷ baskets with A and B; lift = confidence "
                "÷ C's share of baskets.\n"
                "- **Best pair alone** is the higher confidence of A → C and B → C from the pairs. If knowing both "
                "items barely raises it, the trio adds little to the pair graph.\n"
                "- Cost: one pass over the baskets per level, each basket producing its k-item subsets of kept "
                "items — the pruning keeps that number small.")

    def relationships_groups(self, graph: CoOccurrenceGraph, description: str) -> None:
        """Breadth-first search from an item over strong links only, shown as a list and a network of the group."""
        names = sorted(graph.adjacency)
        item_column, weight_column = st.columns(2)
        item = item_column.selectbox("Start from", names, index=names.index("whole milk") if "whole milk" in names else 0,
                                     key="rel_group_item",
                                     help="The search spreads out from this item along strong links (breadth-first "
                                          "search).")
        top = max([max(neighbours.values()) for neighbours in graph.adjacency.values() if neighbours] + [1])
        start = 100 if top > 150 else max(1, top // 3)  # 100 suits the full data (D-35); smaller periods scale down
        min_weight = weight_column.slider("Only follow links bought together in at least this many baskets", 1, top,
                                          start, key=f"rel_group_weight_{top}",
                                          help="Weaker links are not followed, so a higher value gives a smaller, "
                                               "tighter group.")
        related = graph.related_items(item, min_weight)
        growth = ", ".join(f"{len(graph.related_items(item, limit))} at {limit}"
                           for limit in (200, 100, 50, 20) if limit <= top)
        st.write(f"**{len(related)}** item(s) reached from **{item}**" + (": " + ", ".join(related) if related else "."))
        if growth:
            st.caption(f"How the group grows as the limit drops — {growth}. Popular items link to almost everything, "
                       f"so low limits pull in most of the store.")
        if len(related) == 0:
            st.info("Lower the limit to find related items.")
            return
        shown = related[:20]
        chart, _ = st.columns([2, 1])  # keep the network a readable size rather than full width
        with chart:
            self.show_chart(self.system.charts.group_chart(graph, item, shown, min_weight))
        if len(related) > len(shown):
            st.caption(f"The chart shows the first {len(shown)} items reached; the list above has all {len(related)}.")

    def lift_heat_map(self, graph: CoOccurrenceGraph, description: str) -> None:
        """Lift between every pair of the most bought items as a heat map (D-81)."""
        k = st.slider("How many of the most bought items", 5, 25, 15, key="rel_heat_k",
                      help="The items in the most baskets in the period.")
        items, matrix = graph.lift_matrix(k)
        self.show_chart(self.system.charts.lift_heatmap(items, matrix, f"Lift between the top {len(items)} items — "
                                                                       f"{description}"))
        pairs = [(matrix[row][column], items[row], items[column]) for row in range(len(items))
                 for column in range(row + 1, len(items))]
        above = sorted([pair for pair in pairs if pair[0] > 1], reverse=True)
        lowest = min(pairs)
        st.caption(f"Only {len(above)} of the {len(pairs)} pairs of these popular items have lift above 1"
                   + (f" (strongest: {above[0][1]} and {above[0][2]}, {above[0][0]:.2f})" if above else "")
                   + f"; the weakest is {lowest[1]} and {lowest[2]} ({lowest[0]:.2f}). Popular items are each in "
                     f"many baskets, so they meet often by chance alone — raw counts make them look linked, but lift "
                     f"shows most are bought together less often than chance. Coral = below 1, pale = about 1, lime "
                     f"= above 1.")
        self.export_button(lambda: self.system.exporter.export_table(
            ["item"] + items, [[item] + ["" if value is None else value for value in row]
                               for item, row in zip(items, matrix)], "lift_matrix.csv"), "lift_matrix.csv")

    def relationships_connected(self, graph: CoOccurrenceGraph, description: str) -> None:
        """Items with the most different partners (degree), as an interactive bar chart."""
        k = st.slider("How many items", 5, 30, 15, key="rel_connected_k",
                      help="How many of the best-connected items to list.")
        rows = graph.most_connected(k)
        st.bar_chart([{"Item": item, "Bought with (different items)": degree} for item, degree in rows], x="Item",
                     y="Bought with (different items)", horizontal=True, sort="-Bought with (different items)",
                     color=self.system.charts.BAR_COLOUR)
        st.caption(f"{rows[0][0].capitalize()} was bought with {rows[0][1]} of the other "
                   f"{len(graph.adjacency) - 1} items in {description}.")
        self.export_button(lambda: self.system.exporter.export_table(["item", "different_items_bought_with"], rows,
                                                                     "most_connected.csv"), "most_connected.csv")

    def suggestion_test(self) -> None:
        """Tests the suggestions on baskets the graph has not seen (D-61): learn from the baskets before a cutoff date,
        hide each item of every later basket in turn, and count how often each method suggests it. Uses all the data
        whatever period is chosen above, because the test needs its own split into earlier and later baskets."""
        st.markdown("Do the suggestions predict what customers really buy? The graph learns only from baskets "
                    "**before** the cutoff. Every later basket with two or more items is then tested by hiding each "
                    "of its items in turn and asking each method for suggestions from the rest. A **hit** means the "
                    "hidden item was among the first k suggestions.")
        cutoff_column, minimum_column = st.columns(2)
        cutoff_label = cutoff_column.selectbox("Learn from baskets before", list(self.TEST_CUTOFFS), index=2,
                                               key="test_cutoff",
                                               help="Baskets before this date build the graph; baskets from this date "
                                                    "on are used only for testing, so nothing is learned from them.")
        minimum = minimum_column.number_input("Lift suggestions: at least this many shared baskets", min_value=1,
                                              value=self.system.settings.get("min_shared_baskets"), step=1,
                                              key="test_min",
                                              help="The same minimum as the Basket builder: links seen in fewer "
                                                   "baskets are ignored by the lift method.")
        settings = (self.TEST_CUTOFFS[cutoff_label], int(minimum))
        st.caption("Uses all the data, whatever period is chosen above. Takes a second or two.")
        if st.button("Run the test", icon=":material/science:", key="run_suggestion_test"):
            evaluator = RecommendationEvaluator(self.system.repository.get_all_records())
            st.session_state["suggestion_test"] = (settings, evaluator.evaluate(*settings))
            self.system.logger.log_action(f"Explored item relationships: tested the suggestions (learned before "
                                          f"{settings[0]}, at least {settings[1]} shared baskets)")
        stored = st.session_state.get("suggestion_test")
        if stored is None or stored[0] != settings:
            st.info("Choose the settings and click **Run the test**.")
            return
        self.show_test_result(stored[1], cutoff_label)

    def show_test_result(self, result: dict, cutoff_label: str) -> None:
        """Key figures, the hit-rate table and chart for every method and random guessing, and the findings."""
        columns = st.columns(3)
        columns[0].metric("Baskets learned from", f"{result['training_baskets']:,}", help=f"Before {cutoff_label}.")
        columns[1].metric("Baskets tested", f"{result['test_baskets']:,}", help=f"From {cutoff_label} on.")
        columns[2].metric("Test cases (hidden items)", f"{result['cases']:,}",
                          help=f"Skipped: {result['skipped']['single_item_baskets']} one-item baskets and "
                               f"{result['skipped']['unseen_items']} items never seen before the cutoff.")
        k_values = RecommendationEvaluator.K_VALUES
        headings = ["Method"] + [f"Hit rate in top {k} (%)" for k in k_values] + ["Suggestions given (average)"]
        rows = [[method] + [round(rates[k], 1) for k in k_values] +
                [round(result["average_given"][method], 1) if method in result["average_given"] else None]  # random guessing gives no list (blank)
                for method, rates in result["hit_rates"].items()]
        self.show_table(headings, rows, "suggestion_test.csv")
        # full width, so the legend has room for all four method names
        st.line_chart([{"Suggestions shown (k)": k, **{method: round(rates[k], 1)
                                                     for method, rates in result["hit_rates"].items()}}
                       for k in k_values], x="Suggestions shown (k)", y=list(result["hit_rates"]),
                      y_label="Hit rate (%)", height=300)
        evaluator = RecommendationEvaluator([])
        st.markdown("\n".join(f"- {line}" for line in evaluator.findings(result, 5)))
        with st.expander("What this means for the dashboard"):
            st.markdown("- On this data, *what is popular* predicts the next item better than *what goes with the "
                        "basket*: baskets hold only about 2.5 items and most item links are weak.\n"
                        "- The lift suggestions are therefore best read as **cross-selling ideas** — items linked to "
                        "the basket more than chance — not as predictions. A real shop would test them with an A/B "
                        "trial that measures extra sales, which a hit rate cannot show.\n"
                        "- A recommender for this shop should start from popularity and use the basket to re-rank, "
                        "and needs more data per customer (longer baskets, prices) to beat that baseline.")
