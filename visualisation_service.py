"""Draws the charts the system shows and saves (requirement R-6.3).

Each method takes data already produced by BasketAnalytics or CoOccurrenceGraph and returns a matplotlib
figure, so the charts can be shown on the dashboard, saved as images, and tested without a database.
"""

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm, to_hex
import networkx as nx

from basket_errors import BasketSystemError
from co_occurrence_graph import CoOccurrenceGraph


class VisualisationError(BasketSystemError):
    """Raised when a chart is asked for with nothing to draw."""


class VisualisationService:
    """Builds bar, line and network charts of basket data."""

    # "Midnight produce" theme colours, matching .streamlit/config.toml (D-62)
    BAR_COLOUR = "#C6F24E"          # neon lime
    LINE_COLOUR = "#C6F24E"
    COMPARE_COLOUR = "#FF7A59"      # coral for the earlier year, so two lines are easy to tell apart
    CENTRE_NODE_COLOUR = "#C6F24E"  # the chosen item in the network chart
    NODE_COLOUR = "#2A2E36"         # its neighbours
    EDGE_COLOUR = "#7FD1FF"         # sky blue links
    BOARD_COLOUR = "#121417"        # the chart background, the same as the dashboard's
    TEXT_COLOUR = "#E6E8EC"
    DARK_TEXT_COLOUR = "#1A2200"    # text on the lime centre node
    GRID_COLOUR = "#2A2E36"         # axis lines
    ITEM_COLOURS = ("#C6F24E", "#FF7A59", "#7FD1FF", "#F2C94C", "#B79CFF")  # one per item on the trend chart
    # Saved charts (PNG exports and report figures) are repainted on white, because dark charts print badly. Lime and
    # sky blue are too faint on white, so they become darker shades of the same colours.
    PAPER_COLOUR = "#FFFFFF"
    PAPER_TEXT_COLOUR = "#121417"
    PAPER_GRID_COLOUR = "#C9CDD3"
    PAPER_SWAPS = {"#C6F24E": "#5E8C00", "#7FD1FF": "#2A8CC4", "#F2C94C": "#B8860B"}  # screen colour -> printed colour
    PAPER_NODE_COLOUR = "#E6E8EC"  # the dark circles around the centre item become light grey on paper

    def top_items_chart(self, rows: list[tuple[str, int]], title: str = "Most frequently purchased items"):
        """Horizontal bar chart of (item, total quantity), largest at the top."""
        self.check_not_empty(rows)
        figure, axes = plt.subplots(figsize=(8, 0.4 * len(rows) + 1.5))
        axes.barh([item for item, _ in reversed(rows)], [total for _, total in reversed(rows)], color=self.BAR_COLOUR)
        axes.set_title(title)
        axes.set_xlabel("Units purchased")
        self.finish(figure)
        return figure

    def member_activity_chart(self, rows: list[tuple[int, int, int]], title: str = "Most active members"):
        """Horizontal bar chart of baskets (shopping trips) for (member, baskets, items) rows, most active at the top."""
        self.check_not_empty(rows)
        figure, axes = plt.subplots(figsize=(8, 0.4 * len(rows) + 1.5))
        axes.barh([f"Member {member}" for member, _, _ in reversed(rows)],
                  [baskets for _, baskets, _ in reversed(rows)], color=self.BAR_COLOUR)
        axes.set_title(title)
        axes.set_xlabel("Baskets (shopping trips)")
        self.finish(figure)
        return figure

    def activity_chart(self, rows: list[tuple[str, int]], title: str = "Baskets per month", y_label: str = "Baskets"):
        """Line chart of (period label, count) in time order, e.g. baskets per month or an item's units per month."""
        self.check_not_empty(rows)
        figure, axes = plt.subplots(figsize=(10, 4))
        labels = [label for label, _ in rows]
        axes.plot(labels, [count for _, count in rows], marker="o", color=self.LINE_COLOUR)
        step = max(1, len(labels) // 24)  # show at most about 24 labels so they stay readable
        axes.set_xticks(range(0, len(labels), step))
        axes.set_xticklabels(labels[::step], rotation=90)
        axes.set_title(title)
        axes.set_ylabel(y_label)
        self.finish(figure)
        return figure

    def year_comparison_chart(self, rows: list[tuple[str, int, int]], first: int, second: int):
        """Two lines on a January–December axis comparing baskets per month in two years."""
        self.check_not_empty(rows)
        figure, axes = plt.subplots(figsize=(10, 4))
        months = [month for month, _, _ in rows]
        axes.plot(months, [count for _, count, _ in rows], marker="o", color=self.COMPARE_COLOUR, label=str(first))
        axes.plot(months, [count for _, _, count in rows], marker="o", color=self.BAR_COLOUR, label=str(second))
        axes.set_title(f"Baskets per month — {first} compared with {second}")
        axes.set_ylabel("Baskets")
        axes.legend()
        self.finish(figure)
        return figure

    def item_trend_chart(self, rows: list[dict], title: str = "Units bought per month"):
        """One line per item from item_trends() rows ({"Month": ..., item: units, ...})."""
        self.check_not_empty(rows)
        figure, axes = plt.subplots(figsize=(10, 4))
        months = [row["Month"] for row in rows]
        for number, item in enumerate([key for key in rows[0] if key != "Month"]):
            axes.plot(months, [row[item] for row in rows], marker="o", label=item,
                      color=self.ITEM_COLOURS[number % len(self.ITEM_COLOURS)])
        step = max(1, len(months) // 24)
        axes.set_xticks(range(0, len(months), step))
        axes.set_xticklabels(months[::step], rotation=90)
        axes.set_title(title)
        axes.set_ylabel("Units")
        axes.legend()
        self.finish(figure)
        return figure

    def weekday_chart(self, rows: list[tuple[str, int]], title: str = "Baskets by day of the week"):
        """Bar chart of (day of the week, number of baskets) from Monday to Sunday."""
        self.check_not_empty(rows)
        figure, axes = plt.subplots(figsize=(8, 4))
        axes.bar([day for day, _ in rows], [count for _, count in rows], color=self.BAR_COLOUR)
        axes.set_title(title)
        axes.set_ylabel("Baskets")
        self.finish(figure)
        return figure

    def basket_size_chart(self, sizes: dict[int, int], title: str = "Basket sizes"):
        """Bar chart of how many baskets have each number of different items."""
        self.check_not_empty(sizes)
        figure, axes = plt.subplots(figsize=(8, 4))
        axes.bar([str(size) for size in sizes], list(sizes.values()), color=self.BAR_COLOUR)
        axes.set_title(title)
        axes.set_xlabel("Different items in the basket")
        axes.set_ylabel("Number of baskets")
        self.finish(figure)
        return figure

    SEGMENT_COLOURS = {"Regulars": "#C6F24E", "Big-basket": "#7FD1FF", "Occasional": "#8A919C",
                       "Lapsed": "#FF7A59", "One-visit": "#F2C94C"}

    def segment_chart(self, rows: list[dict], title: str = "Members in each segment"):
        """Horizontal bars of members per segment, each segment in its own colour, first row at the top, with each
        bar's share of members written beside it (rows from MemberSegmenter.profiles)."""
        self.check_not_empty(rows)
        figure, axes = plt.subplots(figsize=(8, 0.6 * len(rows) + 1.5))
        shown = list(reversed(rows))
        bars = axes.barh([row["segment"] for row in shown], [row["members"] for row in shown],
                         color=[self.SEGMENT_COLOURS.get(row["segment"], self.BAR_COLOUR) for row in shown])
        axes.bar_label(bars, labels=[f"{row['share']}%" for row in shown], padding=4, color=self.TEXT_COLOUR)
        axes.set_xlabel("Members")
        axes.set_title(title)
        self.finish(figure)
        return figure

    def scale_chart(self, results: list[dict], stages: tuple, title: str = "Time against data size"):
        """One line per stage of milliseconds against records, both on log scales, so a straight line of slope 1
        means time grows in proportion to the data (results from ScaleTester, stages as ScaleTester.STAGES)."""
        self.check_not_empty(results)
        figure, axes = plt.subplots(figsize=(8, 5))
        records = [result["records"] for result in results]
        for key, name, _ in stages:
            axes.plot(records, [max(result[key], 0.001) for result in results], marker="o", label=name)
        axes.set_xscale("log")
        axes.set_yscale("log")
        axes.set_xlabel("Records (log scale)")
        axes.set_ylabel("Milliseconds (log scale)")
        axes.set_title(title)
        axes.legend(fontsize=7)
        self.finish(figure)
        return figure

    HEAT_LOW, HEAT_MIDDLE, HEAT_HIGH, HEAT_SAME = "#FF7A59", "#F4F5F7", "#C6F24E", "#9AA0A6"

    def lift_heatmap(self, items: list[str], matrix: list[list], title: str = "Lift between the top items"):
        """A k × k grid of lift: coral below 1 (bought together less than chance), pale at 1, lime above 1, grey for
        an item with itself, with the lift written in each cell. The colours are light and the numbers dark, so it
        reads the same on screen and when saved (D-81)."""
        self.check_not_empty(items)
        values = [value for row in matrix for value in row if value is not None]
        grid = [[float("nan") if value is None else value for value in row] for row in matrix]
        colours = LinearSegmentedColormap.from_list("lift", [self.HEAT_LOW, self.HEAT_MIDDLE, self.HEAT_HIGH])
        colours.set_bad(self.HEAT_SAME)
        norm = TwoSlopeNorm(vmin=min(min(values, default=0.99), 0.99), vcenter=1,
                            vmax=max(max(values, default=1.01), 1.01))
        figure, axes = plt.subplots(figsize=(10, 8.5))
        image = axes.imshow(grid, cmap=colours, norm=norm)
        axes.set_xticks(range(len(items)), items, rotation=60, ha="right")
        axes.set_yticks(range(len(items)), items)
        for row, line in enumerate(matrix):
            for column, value in enumerate(line):
                if value is not None:
                    axes.text(column, row, f"{value:.2f}", ha="center", va="center", fontsize=7,
                              color=self.PAPER_TEXT_COLOUR)
        bar = figure.colorbar(image, ax=axes, shrink=0.8)
        bar.set_label("Lift (1 = as often as chance)", color=self.TEXT_COLOUR)
        bar.ax.tick_params(colors=self.TEXT_COLOUR)
        axes.set_title(title)
        self.finish(figure)
        return figure

    def lorenz_chart(self, curve: list[tuple[float, float]], gini: float, title: str = "How evenly trips are shared"):
        """The Lorenz curve (share of members, smallest first, against their share of the total) with the line of
        perfect equality; the gap between them is what the Gini coefficient measures."""
        self.check_not_empty(curve)
        figure, axes = plt.subplots(figsize=(6, 5))
        axes.plot([0, 100], [0, 100], color=self.COMPARE_COLOUR, linestyle="dashed", label="Everyone the same")
        axes.plot([100 * x for x, _ in curve], [100 * y for _, y in curve], color=self.LINE_COLOUR,
                  label=f"Actual (Gini {gini:.2f})")
        axes.set_xlabel("Members, fewest trips first (%)")
        axes.set_ylabel("Share of all trips (%)")
        axes.set_title(title)
        axes.legend()
        self.finish(figure)
        return figure

    def repeat_chart(self, rows: list[dict], title: str = "Bought again: actual vs expected by chance"):
        """Horizontal bars of each item's repeat rate with its rate expected by chance beside it, first row at the
        top (rows from BasketAnalytics.repeat_purchases)."""
        self.check_not_empty(rows)
        figure, axes = plt.subplots(figsize=(8, 0.5 * len(rows) + 1.5))
        shown = list(reversed(rows))
        positions = list(range(len(shown)))
        axes.barh([position + 0.2 for position in positions], [row["repeat_rate"] for row in shown], height=0.4,
                  color=self.BAR_COLOUR, label="Bought again (%)")
        axes.barh([position - 0.2 for position in positions], [row["expected_rate"] for row in shown], height=0.4,
                  color=self.COMPARE_COLOUR, label="Expected by chance (%)")
        axes.set_yticks(positions)
        axes.set_yticklabels([row["item"] for row in shown])
        axes.set_xlabel("Share of buyers with 2+ trips who bought it again (%)")
        axes.set_title(title)
        axes.legend()
        self.finish(figure)
        return figure

    def co_occurrence_chart(self, graph: CoOccurrenceGraph, item: str, k: int, by_lift: bool = False,
                            min_together: int = 1):
        """Network chart of an item and its k best partners: by default the partners bought with it most often
        (lines labelled with baskets together), or with by_lift the strongest genuine links (lines labelled with
        lift). Thicker lines mean stronger links. Drawn with networkx, as in the module's graphs tutorial."""
        measure = "lift" if by_lift else "together"
        partners = [(rule["item"], rule[measure])
                    for rule in graph.also_bought_rules(item, k, measure, min_together)]
        self.check_not_empty(partners)
        drawing = nx.Graph()
        values = [value for _, value in partners]
        strongest, weakest = max(values), min(values)
        for partner, value in partners:
            drawing.add_edge(item, partner, weight=value)
        positions = nx.spring_layout(drawing, seed=1)
        figure, axes = plt.subplots(figsize=(9, 7))
        spread = strongest - weakest if strongest > weakest else 1  # widths run from 1 (weakest) to 8 (strongest)
        nx.draw_networkx_edges(drawing, positions, ax=axes, edge_color=self.EDGE_COLOUR,  # widths follow drawing.edges order
                               width=[1 + 7 * (drawing[a][b]["weight"] - weakest) / spread for a, b in drawing.edges])
        nx.draw_networkx_edge_labels(drawing, positions, ax=axes, font_size=8, font_color=self.TEXT_COLOUR,
                                     bbox={"facecolor": self.BOARD_COLOUR, "edgecolor": "none"},
                                     edge_labels={(a, b): f"{drawing[a][b]['weight']:.2f}" if by_lift
                                                  else drawing[a][b]["weight"] for a, b in drawing.edges})
        nx.draw_networkx_nodes(drawing, positions, ax=axes, node_size=3200,
                               node_color=[self.CENTRE_NODE_COLOUR if node == item else self.NODE_COLOUR for node in drawing])
        self.node_labels(drawing, positions, axes, item, 9)
        axes.set_title(f"{item.capitalize()} — strongest links (lift)" if by_lift
                       else f"Customers who bought {item} also bought…")
        axes.axis("off")
        self.finish(figure)
        return figure

    def group_chart(self, graph: CoOccurrenceGraph, start: str, members: list[str], min_weight: int):
        """Network chart of a related group found by breadth-first search: the start item, the items reached,
        and only the strong links (bought together in at least `min_weight` baskets) between them."""
        self.check_not_empty(members)
        group = [start] + members
        drawing = nx.Graph()
        drawing.add_nodes_from(group)
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                weight = graph.adjacency[group[i]].get(group[j], 0)
                if weight >= min_weight:
                    drawing.add_edge(group[i], group[j], weight=weight)
        positions = nx.spring_layout(drawing, seed=1)
        figure, axes = plt.subplots(figsize=(9, 7))
        nx.draw_networkx_edges(drawing, positions, ax=axes, edge_color=self.EDGE_COLOUR)
        nx.draw_networkx_nodes(drawing, positions, ax=axes, node_size=2200,
                               node_color=[self.CENTRE_NODE_COLOUR if node == start else self.NODE_COLOUR
                                           for node in drawing])
        self.node_labels(drawing, positions, axes, start, 8)
        axes.set_title(f"Items strongly linked to {start} (links of at least {min_weight} baskets)")
        axes.axis("off")
        self.finish(figure)
        return figure

    def node_labels(self, drawing, positions, axes, centre: str, size: int) -> None:
        """Writes each item's name on its circle: dark on the lime centre item, light on the dark ones around it."""
        nx.draw_networkx_labels(drawing, positions, ax=axes, font_size=size, font_color=self.DARK_TEXT_COLOUR,
                                labels={centre: centre})
        nx.draw_networkx_labels(drawing, positions, ax=axes, font_size=size, font_color=self.TEXT_COLOUR,
                                labels={node: node for node in drawing if node != centre})

    def finish(self, figure) -> None:
        """Paints a finished chart onto the dark board of the "Midnight produce" theme (D-62): dark background,
        light title, labels and ticks, dark axis lines and legend, then tidies the spacing."""
        self.paint(figure, self.BOARD_COLOUR, self.TEXT_COLOUR, self.GRID_COLOUR)
        figure.tight_layout()

    def paint(self, figure, background: str, text: str, grid: str) -> None:
        """Gives a chart its background, text and axis-line colours (used for the dark screen and the white paper)."""
        figure.set_facecolor(background)
        for axes in figure.axes:
            axes.set_facecolor(background)
            axes.title.set_color(text)
            axes.xaxis.label.set_color(text)
            axes.yaxis.label.set_color(text)
            axes.tick_params(colors=text)
            for spine in axes.spines.values():
                spine.set_color(grid)
            legend = axes.get_legend()
            if legend is not None:
                legend.get_frame().set_facecolor(background)
                legend.get_frame().set_edgecolor(grid)
                for label in legend.get_texts():
                    label.set_color(text)

    def paper(self, figure) -> None:
        """Repaints a chart for saving: white background, dark text, darker lime and sky blue so bars, lines and
        links stay easy to see. On network charts the dark circles become light grey and every name and number is
        written dark; the lime centre item keeps its colour."""
        self.paint(figure, self.PAPER_COLOUR, self.PAPER_TEXT_COLOUR, self.PAPER_GRID_COLOUR)
        for axes in figure.axes:
            for bar in axes.patches:
                bar.set_facecolor(self.printed(bar.get_facecolor()))
            for line in axes.lines:
                line.set_color(self.printed(line.get_color()))
                line.set_markerfacecolor(self.printed(line.get_markerfacecolor()))
                line.set_markeredgecolor(self.printed(line.get_markeredgecolor()))
            for links in axes.collections:
                if len(links.get_facecolor()) == 0:  # network links
                    links.set_edgecolor([self.printed(colour) for colour in links.get_edgecolor()])
                else:  # network circles
                    links.set_facecolor([self.PAPER_NODE_COLOUR if to_hex(colour).upper() == self.NODE_COLOUR
                                         else colour for colour in links.get_facecolor()])
            for label in axes.texts:  # names on circles and numbers on links
                label.set_color(self.PAPER_TEXT_COLOUR)
                box = label.get_bbox_patch()
                if box is not None:
                    box.set_facecolor(self.PAPER_COLOUR)
            legend = axes.get_legend()
            if legend is not None:
                for handle in legend.get_lines():
                    handle.set_color(self.printed(handle.get_color()))
                for handle in legend.get_patches():  # the coloured boxes of bar-chart legends
                    handle.set_facecolor(self.printed(handle.get_facecolor()))

    def printed(self, colour):
        """Returns the colour a screen colour is printed in (see PAPER_SWAPS); other colours stay the same."""
        return self.PAPER_SWAPS.get(to_hex(colour).upper(), colour)

    def save(self, figure, path: str) -> None:
        """Saves a chart as an image file (PNG) on a white background, ready for a report, and frees its memory."""
        self.paper(figure)
        figure.savefig(path, dpi=150)
        plt.close(figure)

    def check_not_empty(self, data) -> None:
        """Raises VisualisationError if there is nothing to draw."""
        if len(data) == 0:
            raise VisualisationError("There is nothing to chart for this selection. Try a wider period or another item.")
