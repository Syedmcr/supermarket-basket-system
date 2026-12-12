"""Charts page: a dashboard of interactive charts with PNG and CSV downloads (R-6.3)."""

import os

import streamlit as st

from basket_errors import BasketSystemError
from page import Page


class ChartsPage(Page):
    """The Charts page."""

    title = "Charts"
    icon = ":material/insert_chart:"
    guide = ("Choose a period.",
             "Pick the charts to draw in Charts to show.",
             "Open a chart's Options to change what it shows.",
             "Export any chart as a PNG picture.")
    CHARTS = ("Top items", "Baskets over time", "2014 compared with 2015", "Item trends", "Basket sizes",
              "Most active members", "Day of the week", "Also-bought network")
    DEFAULT_CHARTS = ["Top items", "Baskets over time", "Basket sizes", "Day of the week"]
    WIDE_CHARTS = ("2014 compared with 2015", "Item trends")  # need a full row to stay readable

    def draw(self) -> None:
        """A dashboard of interactive charts, two per row, all for the same period. Each chart sits in its own card
        with an Options drop-down, a one-line takeaway, and PNG and CSV downloads (R-6.3). On-screen charts are
        Streamlit's built-in ones (hover for values, zoom on time charts; E-5); PNGs are drawn with matplotlib."""
        st.header("Charts")
        self.show_guide()
        chosen = st.multiselect("Charts to show", self.CHARTS, default=self.DEFAULT_CHARTS, key="charts_chosen",
                                help="Pick which charts to draw on this page.")
        if len(chosen) == 0:
            st.info("Choose at least one chart to show.")
            return
        try:
            period, description, daily = self.choose_period("charts")
            if self.system.analytics.summary(period)["baskets"] == 0:
                st.info(f"There are no baskets in {description}. Choose another period.")
                return
            draw = {"Top items": self.chart_top_items, "Baskets over time": self.chart_over_time,
                    "2014 compared with 2015": self.chart_years, "Item trends": self.chart_item_trends,
                    "Basket sizes": self.chart_sizes, "Most active members": self.chart_members,
                    "Day of the week": self.chart_weekdays, "Also-bought network": self.chart_network}
            waiting = []  # a half-width chart waiting for a partner to share its row
            for chart in [name for name in self.CHARTS if name in chosen]:
                if chart in self.WIDE_CHARTS:
                    with st.container(border=True):
                        draw[chart](period, description, daily)
                    continue
                waiting.append(chart)
                if len(waiting) == 2:
                    self.draw_row(waiting, draw, period, description, daily)
                    waiting = []
            if len(waiting) == 1:
                self.draw_row(waiting, draw, period, description, daily)
        except BasketSystemError as error:
            self.show_error(error)
            return
        self.log_change("charts", f"Viewed charts ({', '.join(chosen)}) for {description}")

    def draw_row(self, charts: list[str], draw: dict, period, description: str, daily: bool) -> None:
        """Draws one or two half-width chart cards side by side."""
        for column, chart in zip(st.columns(2), charts):
            with column:
                with st.container(border=True):
                    draw[chart](period, description, daily)

    def chart_downloads(self, figure_maker, headings: list[str], rows: list, name: str) -> None:
        """Offers the chart as a PNG (drawn with matplotlib only when asked for) and its data as a CSV."""
        png, csv = st.columns(2)
        with png:
            self.export_button(lambda: self.save_chart(figure_maker(), f"{name}.png"), f"{name}.png")
        with csv:
            self.export_button(lambda: self.system.exporter.export_table(headings, rows, f"{name}.csv"), f"{name}.csv")

    def save_chart(self, figure, filename: str) -> str:
        """Saves a matplotlib chart into output/charts and returns its path."""
        folder = os.path.join(self.system.output_folder, "charts")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, filename)
        self.system.charts.save(figure, path)
        return path

    def chart_top_items(self, period, description: str, daily: bool) -> None:
        """Most or least bought items as horizontal bars."""
        heading = st.empty()  # the title goes here, above the Options drop-down
        with st.expander("Options"):
            most = st.radio("Show", ("Most bought", "Least bought"), horizontal=True, key="chart_most",
                            help="Most bought ranks items by units bought; least bought shows the rarest "
                                 "items.") == "Most bought"
            k = st.slider("How many items", 5, 30, 10, key="chart_items_k",
                          help="How many items the bar chart shows.")
        rows = self.system.analytics.item_frequency(k, most, period)
        title = f"{'Most' if most else 'Least'} bought items — {description}"
        heading.markdown("#### " + title)
        st.bar_chart([{"Item": item, "Units": units} for item, units in rows], x="Item", y="Units", horizontal=True,
                     sort="-Units" if most else "Units", color=self.system.charts.BAR_COLOUR)
        first, last = rows[0], rows[-1]
        st.caption(f"{first[0].capitalize()} {'leads' if most else 'is lowest'} with {first[1]:,} "
                   f"unit{'s' if first[1] != 1 else ''}; number {len(rows)} on this list, {last[0]}, has {last[1]:,}.")
        self.chart_downloads(lambda: self.system.charts.top_items_chart(rows, title), ["item", "units"], rows,
                             f"{'most' if most else 'least'}_items")

    def chart_over_time(self, period, description: str, daily: bool) -> None:
        """Baskets per month or per day as a line you can zoom into."""
        heading = st.empty()  # the title goes here, above the Options drop-down
        with st.expander("Options"):
            step = st.radio("Show baskets per", ("Month", "Day"), index=1 if daily else 0, horizontal=True,
                            key="chart_step",
                            help="Month shows the overall trend; Day shows busy and quiet days.")
        analytics = self.system.analytics
        rows = analytics.daily_activity(period) if step == "Day" else analytics.monthly_activity(period)
        title = f"Baskets per {step.lower()} — {description}"
        heading.markdown("#### " + title)
        st.line_chart([{step: label, "Baskets": count} for label, count in rows], x=step, y="Baskets",
                      color=self.system.charts.LINE_COLOUR)
        peak = sorted(rows, key=lambda row: (-row[1], row[0]))[0]
        low = sorted(rows, key=lambda row: (row[1], row[0]))[0]
        st.caption(f"Peak: {self.readable_period(peak[0])} with {peak[1]:,} baskets. "
                   f"Lowest: {self.readable_period(low[0])} with {low[1]:,}. "
                   f"Drag across the chart to zoom in; double-click to zoom back out.")
        self.chart_downloads(lambda: self.system.charts.activity_chart(rows, title), [step.lower(), "baskets"], rows,
                             f"baskets_per_{step.lower()}")

    def readable_period(self, label: str) -> str:
        """Turns 'YYYY-MM' into 'May 2014' and 'YYYY-MM-DD' into 'Thu 28 Aug 2014'."""
        if len(label) == 7:
            return f"{self.system.analytics.MONTH_NAMES[int(label[5:]) - 1]} {label[:4]}"
        return self.system.repository.cleaner.display_date(label)

    def chart_years(self, period, description: str, daily: bool) -> None:
        """2014 and 2015 as two lines on the same January–December axis (always the whole of both years)."""
        rows = self.system.analytics.compare_years(2014, 2015)
        st.markdown("#### Baskets per month — 2014 compared with 2015")
        st.line_chart([{"Month": f"{number:02d} {month}", "2014": first, "2015": second}
                       for number, (month, first, second) in enumerate(rows, start=1)],
                      x="Month", y=["2014", "2015"], y_label="Baskets",
                      color=[self.system.charts.COMPARE_COLOUR, self.system.charts.BAR_COLOUR])
        first_total, second_total = sum(r[1] for r in rows), sum(r[2] for r in rows)
        lower_months = len([r for r in rows if r[2] < r[1]])
        st.caption(("This chart always covers both whole years, whatever period is chosen above. " if period else "") +
                   f"2015 had {abs(second_total - first_total):,} {'fewer' if second_total < first_total else 'more'} "
                   f"baskets than 2014 ({100 * (second_total - first_total) / first_total:+.1f}%), and was lower in "
                   f"{lower_months} of 12 months. Click a year in the legend to highlight it.")
        self.chart_downloads(lambda: self.system.charts.year_comparison_chart(rows, 2014, 2015),
                             ["month", "2014", "2015"], rows, "baskets_2014_vs_2015")

    def chart_item_trends(self, period, description: str, daily: bool) -> None:
        """Monthly units for up to five items on one chart."""
        heading = st.empty()  # the title goes here, above the Options drop-down
        names = self.system.repository.item_names()
        with st.expander("Options"):
            items = st.multiselect("Items to compare (up to 5)", names, default=["whole milk", "yogurt", "soda"],
                                   max_selections=5, key="chart_trend_items",
                                   help="Each item gets its own line, so you can compare how often each is bought "
                                        "over time.")
        if len(items) == 0:
            st.info("Choose at least one item to draw its trend.")
            return
        rows = self.system.analytics.item_trends(items, period)
        title = f"Units bought per month — {description}"
        heading.markdown("#### " + title)
        st.line_chart(rows, x="Month", y=items, y_label="Units")
        totals = sorted([(item, sum(row[item] for row in rows)) for item in items], key=lambda pair: (-pair[1], pair[0]))
        st.caption("Total units in this period: " + ", ".join(f"{item} {units:,}" for item, units in totals)
                   + ". Click an item in the legend to highlight it.")
        self.chart_downloads(lambda: self.system.charts.item_trend_chart(rows, title), ["Month"] + items,
                             [[row[key] for key in ["Month"] + items] for row in rows], "item_trends")

    def chart_sizes(self, period, description: str, daily: bool) -> None:
        """How many baskets hold 1, 2, 3… different items."""
        sizes = self.system.analytics.basket_sizes(period)
        rows = list(sizes.items())
        title = f"Basket sizes — {description}"
        st.markdown("#### " + title)
        st.bar_chart([{"Different items": size, "Baskets": count} for size, count in rows], x="Different items",
                     y="Baskets", sort=False, color=self.system.charts.BAR_COLOUR)
        common = sorted(rows, key=lambda row: (-row[1], row[0]))[0]
        st.caption(f"{100 * common[1] / sum(sizes.values()):.0f}% of baskets had {common[0]} different items; "
                   f"the average was {self.system.analytics.average_basket_size(period):.2f}.")
        self.chart_downloads(lambda: self.system.charts.basket_size_chart(sizes, title), ["different_items", "baskets"],
                             rows, "basket_sizes")

    def chart_members(self, period, description: str, daily: bool) -> None:
        """The most active members by trips."""
        heading = st.empty()  # the title goes here, above the Options drop-down
        with st.expander("Options"):
            k = st.slider("How many members", 5, 30, 10, key="chart_members_k",
                          help="How many of the most active members the chart shows.")
        rows = self.system.analytics.member_activity(k, period)
        title = f"Most active members — {description}"
        heading.markdown("#### " + title)
        st.bar_chart([{"Member": str(member), "Trips": trips, "Items bought": items} for member, trips, items in rows],
                     x="Member", y="Trips", horizontal=True, sort="-Trips", color=self.system.charts.BAR_COLOUR)
        st.caption(f"Member {rows[0][0]} made the most trips ({rows[0][1]}). Hover over a bar for the exact figure.")
        self.chart_downloads(lambda: self.system.charts.member_activity_chart(rows, title),
                             ["member", "trips", "items_bought"], rows, "most_active_members")

    def chart_weekdays(self, period, description: str, daily: bool) -> None:
        """Baskets on each day of the week."""
        rows = self.system.analytics.weekday_activity(period)
        title = f"Baskets by day of the week — {description}"
        st.markdown("#### " + title)
        st.bar_chart([{"Day": f"{number} {day}", "Baskets": count} for number, (day, count) in enumerate(rows, start=1)],
                     x="Day", y="Baskets", sort=False, color=self.system.charts.BAR_COLOUR)
        busiest = sorted(rows, key=lambda row: -row[1])[0]
        quietest = sorted(rows, key=lambda row: row[1])[0]
        st.caption(f"Busiest: {busiest[0]} ({busiest[1]:,} baskets). Quietest: {quietest[0]} ({quietest[1]:,}).")
        self.chart_downloads(lambda: self.system.charts.weekday_chart(rows, title), ["day", "baskets"], rows,
                             "baskets_by_weekday")

    def chart_network(self, period, description: str, daily: bool) -> None:
        """The 'also bought' network for one item (drawn with networkx, which Streamlit has no built-in chart for)."""
        graph = self.system.analytics.graph_for(period)
        names = sorted(graph.adjacency)
        with st.expander("Options"):
            item = st.selectbox("Item", names, index=names.index("whole milk") if "whole milk" in names else 0,
                                key="chart_network_item",
                                help="The item at the centre of the network.")
            k = st.slider("How many related items", 3, 15, 8, key="chart_network_k",
                          help="How many partner items are drawn around it; thicker lines mean more shared baskets.")
        neighbours = graph.also_bought(item, k)
        if len(neighbours) == 0:
            st.info(f"'{item}' was never bought with another item in {description}.")
            return
        self.show_chart(self.system.charts.co_occurrence_chart(graph, item, k))
        st.caption(f"{item.capitalize()} was bought most often with {neighbours[0][0]} ({neighbours[0][1]} baskets). "
                   f"Thicker lines mean more baskets bought together. This chart is a picture, not interactive.")
        self.chart_downloads(lambda: self.system.charts.co_occurrence_chart(graph, item, k), ["item", "baskets_together"],
                             neighbours, f"also_bought_{item.replace('/', '_').replace(' ', '_')}")
