"""Overview page: the dashboard's home, a grid of tiles with the headline figures, the strongest item link, the top
items, three insights and shortcuts to the other pages (R-4.1–R-4.7, R-6.2; design D-55, bento tiles D-62)."""

import streamlit as st

from page import Page

# Shortcut buttons at the bottom of the page: (label, icon, page they open)
SHORTCUTS = (("Find a basket", ":material/table_view:", "View records"),
             ("Search and filter", ":material/search:", "Search and filter"),
             ("Edit a basket", ":material/edit_note:", "Edit baskets"),
             ("See the charts", ":material/insert_chart:", "Charts"),
             ("Run SQL queries", ":material/terminal:", "SQL queries"))


class OverviewPage(Page):
    """The Overview page."""

    title = "Overview"
    icon = ":material/dashboard:"
    guide = ("Choose All data, 2014 or 2015 at the top right; every tile uses that period.",
             "Read the headline tiles. For a single year, the small arrows show the change since the year before.",
             "Use a tile's button, or a shortcut at the bottom, to open the page with the full detail.")

    def draw(self) -> None:
        """Headline figures with a monthly trend, the strongest item link, top items and insights for all data or one
        year, laid out as tiles of different sizes (a "bento" grid), plus one-click shortcuts."""
        analytics = self.system.analytics
        first, last = self.system.repository.date_range()
        years = [str(year) for year in range(int(first[:4]), int(last[:4]) + 1)]
        top, chooser = st.columns([3, 2], vertical_alignment="bottom")
        top.header("Overview")
        choice = chooser.segmented_control("Period", ["All data"] + years, default="All data", required=True,
                                           key="overview_period",
                                           help="Every tile uses only the baskets in this period.")
        self.show_guide()
        period = None if choice == "All data" else analytics.year_period(int(choice))
        description = "all data" if period is None else choice
        self.log_change("overview", f"Viewed overview for {description}")
        figures = analytics.key_figures(period)
        if figures["baskets"] == 0:
            st.info(f"There are no baskets in {description}. Choose another period.")
            return
        self.figure_tiles(period, figures)
        self.insight_tiles(period, description)
        self.unusual_days_tile(period, description)
        self.shortcut_tiles()

    def figure_tiles(self, period, figures: dict) -> None:
        """One large tile for baskets with its month-by-month trend, and four smaller figure tiles beside it."""
        previous = self.system.analytics.previous_period(period)
        before = self.system.analytics.key_figures(previous[0]) if previous else None
        if before is not None and before["baskets"] == 0:
            before = None
        large, middle, right = st.columns([2, 1, 1])
        change = self.change(figures, before, previous, "baskets")
        months = self.system.analytics.monthly_activity(period)
        covered = f"{self.month_label(months[0][0])} – {self.month_label(months[-1][0])}"
        # The large tile is lime, Members coral and Trips per member sky blue (bento.css). With no comparison, the
        # months covered take the delta's place; bento.css draws the trend line dark so it shows on the lime.
        with large.container(key="tile_lime_baskets", border=True, height="stretch"):
            st.metric("Baskets (shopping trips)", f"{figures['baskets']:,}", change or covered,
                      chart_data=[baskets for _, baskets in months], chart_type="area",
                      delta_color="normal" if change else "gray", delta_arrow="auto" if change else "off",
                      help="The line shows baskets per month in this period. With a comparison, red means fewer "
                           "baskets than the year before and green means more.")
        with middle.container(key="tile_coral_members", border=True):
            st.metric("Members", f"{figures['members']:,}", self.change(figures, before, previous, "members"))
        middle.metric("Units bought", f"{figures['units']:,}", self.change(figures, before, previous, "units"),
                      border=True)
        right.metric("Average basket", f"{figures['average_basket']:.2f} items",
                     self.change(figures, before, previous, "average_basket"), border=True)
        with right.container(key="tile_sky_trips", border=True):
            st.metric("Trips per member", f"{figures['trips_per_member']:.2f}",
                      self.change(figures, before, previous, "trips_per_member"))

    def month_label(self, month: str) -> str:
        """Turns a YYYY-MM month into a short label such as 'Jan 2014'."""
        return f"{self.system.analytics.MONTH_NAMES[int(month[5:7]) - 1]} {month[:4]}"

    def change(self, figures: dict, before: dict | None, previous, key: str) -> str | None:
        """Returns the change since the previous year as text (e.g. "-735 vs 2014"), or None when there is none."""
        if before is None:
            return None
        difference = figures[key] - before[key]
        if isinstance(difference, float):
            return f"{difference:+,.2f} vs {previous[1]}"
        return f"{difference:+,} vs {previous[1]}"

    def insight_tiles(self, period, description: str) -> None:
        """Tiles for the strongest item link (by lift), the most bought items and three plain-English insights."""
        analytics = self.system.analytics
        pair_tile, items_tile, insight_tile = st.columns([1, 1, 2])  # tiles of different widths (bento)
        with pair_tile.container(border=True, height="stretch"):
            st.markdown("**:material/hub: Strongest item link**")
            minimum = self.system.settings.get("min_shared_baskets")
            pairs = analytics.graph_for(period).strongest_pairs(1, "lift", minimum)
            if len(pairs) == 0:
                st.caption(f"No two items share {minimum} or more baskets in this period.")
            else:
                pair = pairs[0]
                st.markdown(f"#### {pair['first']} + {pair['second']}")
                st.caption(f"Bought together in {pair['together']} baskets, {pair['lift']:.2f}× as often as chance "
                           f"would predict (lift, at least {minimum} shared baskets).")
            st.button("Explore item links", icon=":material/arrow_forward:", key="overview_to_relationships",
                      on_click=self.go_to, args=("Item relationships",))
        with items_tile.container(border=True, height="stretch"):
            st.markdown("**:material/trophy: Most bought items**")
            for position, (item, units) in enumerate(analytics.item_frequency(3, period=period), start=1):
                st.markdown(f"{position}. **{item}** — {units:,} units")
            st.button("Open statistics", icon=":material/arrow_forward:", key="overview_to_statistics",
                      on_click=self.go_to, args=("Statistics",))
        with insight_tile.container(border=True, height="stretch"):
            st.markdown(f"**:material/lightbulb: Insights — {description}**")
            for sentence in analytics.insights(period):
                st.markdown(f"- {sentence}")

    def unusual_days_tile(self, period, description: str) -> None:
        """The days with far more or fewer baskets than normal, more than 2 standard deviations from the average
        (D-75)."""
        analytics = self.system.analytics
        result = analytics.unusual_days(period)
        with st.container(border=True):
            st.markdown(f"**:material/warning: Unusual days — {description}**")
            st.caption(f"A normal day has {result['mean']:.1f} ± {result['std']:.1f} baskets (average ± one standard "
                       f"deviation, over all {result['days']:,} calendar days). {len(result['unusual'])} days are more "
                       f"than 2 standard deviations away ({100 * len(result['unusual']) / result['days']:.1f}% of "
                       f"days; about 5% would be expected if daily counts followed a normal curve).")
            cleaner = self.system.repository.cleaner
            for column, row in zip(st.columns(5), result["unusual"][:5]):
                column.metric(cleaner.display_date(row["date"]), f"{row['baskets']} baskets",
                              f"{row['z']:+.1f} standard deviations", delta_color="normal",
                              help="Busier than normal" if row["kind"] == "busy" else
                                   "Quieter than normal" + (" — no baskets at all: possibly missing data"
                                                            if row["baskets"] == 0 else ""))

    def shortcut_tiles(self) -> None:
        """One button per common job, together in one tile; the first, the most common job, is a lime button.
        Each opens its page."""
        with st.container(key="shortcuts", border=True):
            for column, (label, icon, title) in zip(st.columns(len(SHORTCUTS)), SHORTCUTS):
                column.button(label, icon=icon, key=f"shortcut_{title}", width="stretch", on_click=self.go_to,
                              args=(title,), type="primary" if title == SHORTCUTS[0][2] else "secondary")
