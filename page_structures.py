"""Data structures page: the three structures the system is built on — the co-occurrence graph (brief option A),
the binary heap (option B) and the balanced date tree (option C) — side by side, each with what it stores, its
algorithms, their Big-O, a live demonstration and a link to where it is used; plus the scale test (design D-84)."""

from datetime import datetime

import streamlit as st

from algorithm_timer import AlgorithmTimer
from basket_errors import BasketSystemError
from page import FIRST_DAY, LAST_DAY, Page
from scale_tester import ScaleTester

STRUCTURES = [
    {"Structure": "Co-occurrence graph", "Brief option": "A", "Class": "CoOccurrenceGraph",
     "Stores": "Items as nodes; an edge weighted by the baskets two items share (adjacency list: dict of dicts)",
     "Algorithms": "Partner ranking, breadth-first search over strong links, basket suggestions, lift matrix",
     "Big-O": "Build O(Σk²); look up a pair O(1); BFS O(V + E)", "Used on": "Item relationships"},
    {"Structure": "Binary min-heap (priority queue)", "Brief option": "B", "Class": "RankingHeap",
     "Stores": "Rows in a list arranged as a binary tree, the best row always first",
     "Algorithms": "Top-k selection: strongest pairs, most connected items, member leaderboards",
     "Big-O": "Build O(n); take k O(k log n)", "Used on": "Members"},
    {"Structure": "Balanced binary search tree of dates", "Brief option": "C", "Class": "BasketDateTree",
     "Stores": "One node per date holding its basket IDs; earlier dates left, later right",
     "Algorithms": "Balanced build, insert, in-order traversal, range search",
     "Big-O": "Build O(n log n); range search O(log n + m)", "Used on": "Data structures (below)"},
]


class DataStructuresPage(Page):
    """The Data structures page."""

    title = "Data structures"
    icon = ":material/account_tree:"
    guide = ("The three cards compare the data structures; each tab shows one of them working on the data.",
             "Change the item, the number of pairs or the dates and the results update straight away.",
             "Use the buttons to open the pages where each structure is used.")

    def draw(self) -> None:
        """The comparison table, then one tab per structure and the scale test."""
        st.header("Data structures")
        self.show_guide()
        if not self.system.has_data():
            st.info("Load a dataset first: every demonstration runs on the data.")
            return
        st.caption("The brief offers three options for the advanced data structure. This system uses all three, "
                   "each where it suits the question best. Each has its own class and test file.")
        for column, structure in zip(st.columns(len(STRUCTURES)), STRUCTURES):
            with column.container(border=True, height="stretch"):
                st.markdown(f"**Option {structure['Brief option']}: {structure['Structure']}**")
                st.caption(f"`{structure['Class']}`")
                st.markdown(f"**Stores:** {structure['Stores']}  \n"
                            f"**Algorithms:** {structure['Algorithms']}  \n"
                            f"**Big-O:** {structure['Big-O']}  \n"
                            f"**Used on:** {structure['Used on']}")
        graph_tab, heap_tab, tree_tab, scale_tab = st.tabs(["Co-occurrence graph", "Heap (top-k)",
                                                            "Date search tree", "Scale test"])
        for tab, draw in ((graph_tab, self.graph_demo), (heap_tab, self.heap_demo), (tree_tab, self.date_tree),
                          (scale_tab, self.scale_test)):
            with tab:
                try:
                    draw()
                except BasketSystemError as error:
                    self.show_error(error)
        self.log_change("structures", "Viewed the data structures page")

    def graph_demo(self) -> None:
        """The graph's size and one item's neighbours, ranked by lift, as a table and a network chart."""
        graph = self.system.analytics.graph_for(None)
        summary = graph.summary()
        columns = st.columns(3)
        columns[0].metric("Nodes (items)", f"{summary['items']:,}")
        columns[1].metric("Edges (pairs bought together)", f"{summary['links']:,}")
        columns[2].metric("Density", f"{100 * graph.density():.0f}%",
                          help="The share of all possible item pairs that were bought together at least once.")
        item_column, k_column = st.columns([2, 1])
        names = sorted(graph.adjacency)
        item = item_column.selectbox("Item (node)", names, index=names.index("whole milk") if "whole milk" in names
                                     else 0, key="structures_item", help="Its neighbours are read straight from "
                                                                        "the adjacency list.")
        k = k_column.slider("Neighbours to show", 3, 12, 6, key="structures_k")
        minimum = self.system.settings.get("min_shared_baskets")
        rules = graph.also_bought_rules(item, k, "lift", minimum)
        if len(rules) == 0:
            st.info(f"{item} shares {minimum} or more baskets with no other item.")
        else:
            table, chart = st.columns([2, 3])
            with table:
                self.show_table(["Neighbour", "Baskets together (edge weight)", "Lift"],
                                [(rule["item"], rule["together"], round(rule["lift"], 2)) for rule in rules],
                                "graph_neighbours.csv")
            with chart:
                self.show_chart(self.system.charts.co_occurrence_chart(graph, item, k, True, minimum))
        st.caption(f"Neighbours that share at least {minimum} baskets with {item}, strongest link (lift) first. "
                   f"Reading one item's neighbours is O(d) for d neighbours; picking the best k uses the heap.")
        st.button("Explore it on Item relationships", icon=":material/arrow_forward:", key="structures_to_graph",
                  on_click=self.go_to, args=("Item relationships",))

    def heap_demo(self) -> None:
        """Top-k pairs picked by the heap and by a full sort: same answer, and the time each took."""
        k = st.slider("How many of the most-shared pairs to pick (k)", 1, 50, 10, key="structures_heap_k")
        result = AlgorithmTimer(self.system.analytics, repeats=20).heap_versus_sort(k)
        columns = st.columns(4)
        columns[0].metric("Pairs (n)", f"{result['pairs']:,}")
        columns[1].metric("Heap: build + k pops", f"{result['heap_ms']:.2f} ms", help="O(n + k log n)")
        columns[2].metric("Sort everything, keep k", f"{result['sort_ms']:.2f} ms", help="O(n log n)")
        columns[3].metric("Same answer", "Yes" if result["same"] else "NO")
        self.show_table(["Rank", "Item", "Bought with", "Baskets together"],
                        [(rank, first, second, together) for rank, (first, second, together)
                         in enumerate(result["top"], start=1)], "heap_top_pairs.csv")
        st.caption("Average of 20 runs on this computer. Both ways give the same pairs. With 6,260 pairs the times "
                   "are close, because Python's sort is fast compiled code and both work out every pair's sort key "
                   "once. The heap's O(n + k log n) only pulls ahead on far larger data with a small k, which is why "
                   "it is used for top-k lists and a plain sort for full rankings.")
        with st.expander("How the heap works"):
            st.markdown(
                "- **Structure** (`RankingHeap`): a list arranged as a binary tree; the row at position i has "
                "children at 2i + 1 and 2i + 2, and each row sorts before its children, so the best row is always "
                "at position 0.\n"
                "- **Build**: `heapq.heapify` arranges all n rows in O(n).\n"
                "- **Take the best**: `heappop` removes position 0 and repairs the tree in O(log n), so the top k "
                "cost O(k log n) and the other rows are never fully sorted.\n"
                "- **Used for**: the strongest pairs, the most connected items, the Overview's strongest link and "
                "the member leaderboards (trips, lifetime, variety, loyalty).")
        st.button("See the member leaderboards", icon=":material/arrow_forward:", key="structures_to_members",
                  on_click=self.go_to, args=("Members",))

    def date_tree(self) -> None:
        """Finds every basket between two dates three ways — a binary search tree of dates, SQLite with its date
        index, and a plain scan — and compares the nodes visited and the times (D-66)."""
        st.markdown("**Which baskets fall between two dates?** Three ways to answer, timed on this computer.")
        start_column, end_column = st.columns(2)
        start = start_column.date_input("From", datetime(2015, 3, 1), FIRST_DAY, LAST_DAY, key="tree_start",
                                        format="DD/MM/YYYY", help="First date of the range (included).")
        end = end_column.date_input("To", datetime(2015, 3, 7), FIRST_DAY, LAST_DAY, key="tree_end",
                                    format="DD/MM/YYYY", help="Last date of the range (included).")
        result = AlgorithmTimer(self.system.analytics, repeats=20).date_search(start.strftime("%Y-%m-%d"),
                                                                                end.strftime("%Y-%m-%d"))
        columns = st.columns(4)
        columns[0].metric("Baskets found", f"{result['baskets']:,}")
        columns[1].metric("Dates in the tree", f"{result['dates']:,}")
        columns[2].metric("Balanced tree height", result["balanced_height"],
                          help=f"log₂({result['dates']}) ≈ {result['dates'].bit_length() - 1}: each level halves "
                               f"the dates left to search.")
        columns[3].metric("All three agree", "Yes" if result["same_baskets"] else "NO")
        st.dataframe([
            {"Method": "Balanced date tree", "Looks at": f"{result['balanced_visited']:,} of {result['dates']:,} dates",
             "Big-O": "O(log n + m)", "Time (ms)": round(result["tree_ms"], 3)},
            {"Method": "Tree built by inserting dates in order (a chain)",
             "Looks at": f"{result['chain_visited']:,} of {result['dates']:,} dates", "Big-O": "O(n)",
             "Time (ms)": round(result["chain_ms"], 3)},
            {"Method": "SQLite with idx_transactions_date", "Looks at": "the index (a B-tree), then the rows",
             "Big-O": "O(log R + m)", "Time (ms)": round(result["sql_ms"], 3)},
            {"Method": "Plain scan of every basket", "Looks at": f"{result['records_scanned']:,} baskets",
             "Big-O": "O(R)", "Time (ms)": round(result["scan_ms"], 3)}], hide_index=True)
        searches = result["build_ms"] / max(result["scan_ms"] - result["tree_ms"], 0.001)
        st.caption(f"n = dates, R = baskets, m = baskets found; average of 20 runs. Building the balanced tree took "
                   f"{result['build_ms']:.1f} ms, so it pays for itself only after about {searches:,.0f} searches "
                   f"like this one compared with a scan. SQLite's time includes turning rows into Python values.")
        with st.expander("How the date tree works"):
            st.markdown(
                "- **Structure** (`BasketDateTree`): each node holds one date and the IDs of its baskets; earlier dates "
                "go left, later dates go right — the binary search tree from the week 2 lab. Dates are stored as "
                "`YYYY-MM-DD` text, which sorts in date order.\n"
                "- **Balanced build**: the dates are sorted, the middle one becomes the root and each half is built "
                "the same way, so the height is about log₂ n. Inserting the dates in order instead gives a chain as "
                "tall as the number of dates — the worst case, shown in the second row. (AVL rotations, from the "
                "lab, would keep the tree balanced while dates are added one by one; the data here does not change "
                "while it is searched, so one balanced build is enough.)\n"
                "- **Range search**: an in-order walk (left → node → right) that skips a left subtree when the node is "
                "already on or before the start, and a right subtree when it is on or after the end.\n"
                "- **No recursion**: the walks use a stack and the height uses a queue, so a chain of thousands of "
                "dates cannot hit Python's recursion limit.\n"
                "- **SQLite** already keeps a B-tree index on `transaction_date` (a wider, balanced cousin of this "
                "tree), which is why the database is used for searches everywhere else in the dashboard.")

    SCALE_RESULTS = "evidence/scale_test.csv"

    def short_ms(self, milliseconds: float) -> float:
        """Rounds a time for a table: four decimals below 1 ms, so microsecond queries do not show as 0."""
        return round(milliseconds, 4 if milliseconds < 1 else 1)

    def scale_test(self) -> None:
        """The saved scale test: the dataset copied 10 and 50 times as if the store had more members, every stage
        timed, and each stage's growth compared with the growth of the data (D-69)."""
        results = ScaleTester.read(self.SCALE_RESULTS)
        if len(results) < 2:
            st.info(f"No scale test has been saved yet. Run `python scale_tester.py` in the project folder (under a "
                    f"minute); it writes {self.SCALE_RESULTS}.")
            return
        st.markdown("**Would the system cope with a bigger store?** The dataset was copied as if there were 10 and 50 "
                    "times as many members (same dates and items, new member numbers) and every stage was timed.")
        st.caption(f"Saved results from `{self.SCALE_RESULTS}`, made by `python scale_tester.py`. Running it here "
                   f"would freeze the dashboard for about half a minute, so the page shows the saved run.")
        st.dataframe([{"Copies": row["copies"], "Records": f"{row['records']:,}", "Baskets": f"{row['baskets']:,}",
                       "Members": f"{row['members']:,}"} | {name: self.short_ms(row[key]) for key, name, _ in
                                                             ScaleTester.STAGES} for row in results], hide_index=True)
        st.caption("Times in milliseconds. The two indexed queries are averaged over 100 runs; the rest are one run.")
        table, chart = st.columns([3, 2])
        growth = ScaleTester.growth_rows(results)
        with table:
            st.dataframe([{"Stage": row["stage"], "Big-O": row["big_o"],
                           f"{results[0]['copies']}× (ms)": self.short_ms(row["smallest_ms"]),
                           f"{results[-1]['copies']}× (ms)": self.short_ms(row["largest_ms"]),
                           "Data grew": f"{row['size_ratio']:.0f}×", "Time grew": f"{row['time_ratio']:.1f}×"}
                          for row in growth], hide_index=True)
        with chart:
            self.show_chart(self.system.charts.scale_chart(results, ScaleTester.STAGES))
        with st.expander("What the scale test shows"):
            st.markdown(
                "- **Linear stages** (cleaning, loading, top items, the graph, the tree, Apriori) should grow about as "
                "fast as the data: on the log–log chart their lines rise with slope about 1.\n"
                "- **Indexed queries** (one member, one month) use SQLite's B-tree indexes, so their time depends "
                "on the rows *found*, not the whole table. One member's baskets stay almost flat because each copy "
                "is a different member; a month's count grows with the copies because each copy adds baskets to "
                "that month.\n"
                "- **Apriori** keeps the fewest baskets at 10 per copy, so it looks for the same patterns at every "
                "size.\n"
                "- **In the saved run**, from 1× to 10× every stage grew close to 10×. From 10× to 50× the graph and "
                "Apriori grew faster than the data although their work grows exactly in proportion (the same "
                "baskets, repeated). The likely cause is memory, not the algorithms: 1.9 million records as Python "
                "dictionaries no longer fit the processor's caches, and Python's garbage collector runs more often.\n"
                "- Copies repeat the same shopping patterns, so this tests size, not variety: a real store ten times "
                "larger would also have more different items and more links, which would make the graph and "
                "Apriori grow faster than shown here.")
