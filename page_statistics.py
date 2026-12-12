"""Statistics page: key figures, insights, items, members, activity and basket sizes (R-4.1–R-4.5, R-4.8)."""

import streamlit as st

from basket_errors import BasketSystemError
from page import Page


class StatisticsPage(Page):
    """The Statistics page."""

    title = "Statistics"
    icon = ":material/bar_chart:"
    guide = ("Choose a period. Key figures show the change since the month or year before.",
             "Use the tabs for items, members, activity by day and month, and basket sizes.",
             "Look up any one item, or click a member to see their profile.",
             "Export any table to CSV.")

    def draw(self) -> None:
        """Key figures compared with the previous period, plain-English insights, and tabs for items, members,
        activity and basket sizes, each with a table beside its chart (R-4.1–R-4.5, R-4.8)."""
        st.header("Statistics")
        self.show_guide()
        analytics = self.system.analytics
        try:
            period, description, daily = self.choose_period("stats")
            figures = analytics.key_figures(period)
        except BasketSystemError as error:
            self.show_error(error)
            return
        if figures["baskets"] == 0:
            st.info(f"There are no baskets in {description}. Choose another period.")
            return
        self.show_key_figures(period, description, figures)
        with st.container(border=True):
            for sentence in analytics.insights(period):
                st.write(sentence)
        items_tab, members_tab, activity_tab, sizes_tab, repeat_tab = st.tabs(
            ["Items", "Members", "Activity", "Basket sizes", "Repeat purchases"])
        with items_tab:
            self.statistics_items(period, description)
        with members_tab:
            self.statistics_members(period, description)
        with activity_tab:
            self.statistics_activity(period, description, daily)
        with sizes_tab:
            self.statistics_sizes(period, description, figures)
        with repeat_tab:
            self.statistics_repeats(period, description)
        self.log_change("statistics", f"Viewed statistics for {description}")

    def show_key_figures(self, period, description: str, figures: dict) -> None:
        """Shows the headline figures, each with its change since the previous month or year when there is one."""
        previous = self.system.analytics.previous_period(period)
        before = self.system.analytics.key_figures(previous[0]) if previous else None
        if before is not None and before["baskets"] == 0:
            before = None
        st.subheader(f"Key figures — {description}")
        labels = (("Baskets", "baskets", "{:,}"), ("Members", "members", "{:,}"), ("Units bought", "units", "{:,}"),
                  ("Average basket", "average_basket", "{:.2f}"), ("Trips per member", "trips_per_member", "{:.2f}"))
        for column, (label, key, number_format) in zip(st.columns(5), labels):
            change = None
            if before is not None:
                change = f"{figures[key] - before[key]:+,.2f} vs {previous[1]}" if "." in number_format \
                    else f"{figures[key] - before[key]:+,} vs {previous[1]}"
            column.metric(label, number_format.format(figures[key]), change)
        if previous is None:
            st.caption("Changes are shown for a single month or year. They are not shown for all data or for a date "
                       "range, because finding the matching earlier range needs date arithmetic the course does not cover.")
        elif before is None:
            st.caption(f"No comparison: there are no baskets in {previous[1]}.")

    def statistics_items(self, period, description: str) -> None:
        """Most or least bought items as a table and chart, and a lookup for any one item."""
        analytics, charts = self.system.analytics, self.system.charts
        most_column, k_column = st.columns([3, 2])
        most = most_column.radio("Show", ("Most bought", "Least bought"), horizontal=True, key="stats_most",
                                 help="Most bought ranks items by units bought; least bought shows the rarest "
                                       "items.") == "Most bought"
        k = k_column.slider("How many", 5, 30, 10, key="stats_items_k",
                            help="How many items the table and chart show.")
        rows = analytics.item_frequency(k, most, period)
        table, chart = st.columns(2)
        with table:
            self.show_table(["Item", "Units"], rows, f"{'most' if most else 'least'}_items.csv")
        with chart:
            self.show_chart(charts.top_items_chart(rows, f"{'Most' if most else 'Least'} bought items — {description}"))
        st.subheader("Look up an item")
        names = self.system.repository.item_names()
        item = st.selectbox("Item", names, index=names.index("whole milk"), key="stats_item",
                            help="Look up any one item's figures for this period.")
        detail = analytics.item_detail(item, period)
        if detail["rank"] is None:
            st.info(f"'{item}' was not bought in {description}.")
            return
        columns = st.columns(4)
        columns[0].metric("Units bought", f"{detail['units']:,}")
        columns[1].metric("Baskets containing it", f"{detail['baskets']:,}")
        columns[2].metric("Share of all baskets", "under 0.1%" if detail["share"] < 0.1 else f"{detail['share']}%")
        columns[3].metric("Rank by units", f"{detail['rank']} of {detail['items_in_period']}")
        if len(detail["monthly"]) > 1:
            self.show_chart(charts.activity_chart(detail["monthly"], f"{item.capitalize()} — units per month", "Units"))

    def statistics_members(self, period, description: str) -> None:
        """Most active members (click one for their profile) and how many members made 1, 2, 3… trips."""
        analytics = self.system.analytics
        k = st.slider("How many members", 5, 30, 10, key="stats_members_k",
                      help="How many of the most active members to list.")
        rows = analytics.member_activity(k, period)
        table, chart = st.columns(2)
        with table:
            st.caption("Ranked by trips, then items bought. Click a member to see their profile.")
            selection = st.dataframe([{"Member": m, "Trips": t, "Items bought": i} for m, t, i in rows], hide_index=True,
                                     on_select="rerun", selection_mode="single-row", key=f"stats_members_{description}_{k}")
            self.export_button(lambda: self.system.exporter.export_table(["member", "trips", "items_bought"], rows,
                                                                         "member_activity.csv"), "member_activity.csv")
        with chart:
            self.show_chart(self.system.charts.member_activity_chart(rows, f"Most active members — {description}"))
        if len(selection.selection.rows) > 0:
            self.show_member_profile(rows[selection.selection.rows[0]][0])
        st.subheader("How often members shopped")
        distribution = analytics.trips_distribution(period)
        members = sum(distribution.values())
        self.show_table(["Trips", "Members", "Share of members (%)"],
                        [(trips, count, round(100 * count / members, 1)) for trips, count in distribution.items()],
                        "trips_per_member.csv")
        self.show_concentration(period, description)

    def statistics_activity(self, period, description: str, daily: bool) -> None:
        """Baskets over time with the busiest and quietest periods, and the day-of-the-week pattern."""
        analytics, charts, cleaner = self.system.analytics, self.system.charts, self.system.repository.cleaner
        extremes = analytics.busiest_and_quietest(period)
        columns = st.columns(4)
        columns[0].metric("Busiest day", cleaner.display_date(extremes["busiest_day"][0]),
                          f"{extremes['busiest_day'][1]} baskets", delta_color="off", delta_arrow="off")
        columns[1].metric("Quietest day", cleaner.display_date(extremes["quietest_day"][0]),
                          f"{extremes['quietest_day'][1]} baskets", delta_color="off", delta_arrow="off")
        if extremes["busiest_month"] is not None:
            months = self.system.analytics.MONTH_NAMES
            busiest, quietest = extremes["busiest_month"][0], extremes["quietest_month"][0]
            columns[2].metric("Busiest month", f"{months[int(busiest[5:]) - 1]} {busiest[:4]}",
                              f"{extremes['busiest_month'][1]} baskets",
                              delta_color="off", delta_arrow="off")
            columns[3].metric("Quietest month", f"{months[int(quietest[5:]) - 1]} {quietest[:4]}",
                              f"{extremes['quietest_month'][1]} baskets", delta_color="off", delta_arrow="off")
        activity = analytics.daily_activity(period) if daily else analytics.monthly_activity(period)
        table, chart = st.columns([1, 2])
        with table:
            self.show_table(["Date" if daily else "Month", "Baskets"], activity, "basket_activity.csv")
        with chart:
            self.show_chart(charts.activity_chart(activity, f"Baskets per {'day' if daily else 'month'} — {description}"))
        st.subheader("Day of the week")
        weekdays = analytics.weekday_activity(period)
        table, chart = st.columns([1, 2])
        with table:
            self.show_table(["Day", "Baskets"], weekdays, "baskets_by_weekday.csv")
        with chart:
            self.show_chart(charts.weekday_chart(weekdays, f"Baskets by day of the week — {description}"))

    def statistics_sizes(self, period, description: str, figures: dict) -> None:
        """How many different items baskets hold."""
        sizes = self.system.analytics.basket_sizes(period)
        baskets = sum(sizes.values())
        columns = st.columns(3)
        columns[0].metric("Average basket", f"{figures['average_basket']:.2f} items")
        columns[1].metric("Single-item baskets", f"{100 * sizes.get(1, 0) / baskets:.1f}%")
        columns[2].metric("Largest basket", f"{max(sizes)} items")
        table, chart = st.columns([1, 2])
        with table:
            self.show_table(["Different items", "Baskets", "Share (%)"],
                            [(size, count, round(100 * count / baskets, 1)) for size, count in sizes.items()],
                            "basket_sizes.csv")
        with chart:
            self.show_chart(self.system.charts.basket_size_chart(sizes, f"Basket sizes — {description}"))
        self.show_spread(period)

    def show_spread(self, period) -> None:
        """Percentiles of basket size and of trips per member: the median and the 90th percentile describe a skewed
        spread better than the average alone (D-76)."""
        analytics = self.system.analytics
        sizes, trips = analytics.size_and_trip_values(period)
        st.subheader("Spread: percentiles")
        labels = (("Smallest", "min"), ("25th", "p25"), ("Median (50th)", "median"), ("75th", "p75"),
                  ("90th", "p90"), ("99th", "p99"), ("Largest", "max"), ("Average", "mean"))
        rows = []
        for name, values in (("Different items per basket", sizes), ("Trips per member", trips)):
            figures = analytics.spread(values)
            rows.append([name] + [figures[key] for _, key in labels])
        self.show_table(["Measure"] + [label for label, _ in labels], rows, "percentiles.csv")
        st.caption("The p-th percentile is the value p% of baskets (or members) are at or below, found by linear "
                   "interpolation between ranks in the sorted list. Half of all baskets hold 2 items or fewer, and "
                   "only 1 in 10 holds more than the 90th percentile.")

    def show_concentration(self, period, description: str) -> None:
        """How evenly trips are shared among members: top 10% / 20% / 50% shares, Gini and the Lorenz curve
        (D-76)."""
        analytics = self.system.analytics
        result = analytics.concentration(list(analytics.member_trips(period).values()))
        st.subheader("How concentrated is shopping?")
        figures, chart = st.columns([1, 1])
        with figures:
            first, second = st.columns(2)
            first.metric("Trips by the top 10% of members", f"{result['top10']}%")
            second.metric("Trips by the top 20%", f"{result['top20']}%")
            first.metric("Trips by the top half", f"{result['top50']}%")
            second.metric("Gini coefficient", f"{result['gini']:.2f}",
                          help="0 = every member makes the same number of trips; near 1 = one member makes almost "
                               "all of them.")
            verdict = ("Trips are spread fairly evenly: there is no small group of members doing most of the "
                       "shopping, so loyalty schemes aimed at a 'top 20%' would miss most trips."
                       if result["top20"] < 50 else
                       "A small group of members makes most of the trips: they matter most for loyalty offers.")
            st.caption(f"{verdict} Gini = Σ(2i − n − 1)·xᵢ ÷ (n·Σx), members sorted by trips, fewest first.")
        with chart:
            self.show_chart(self.system.charts.lorenz_chart(result["lorenz"], result["gini"],
                                                            f"How evenly trips are shared — {description}"))

    REPEAT_SORTS = {"Habit score (actual ÷ chance)": "habit", "Repeat rate": "repeat_rate",
                    "Members who bought it again": "bought_again"}

    def statistics_repeats(self, period, description: str) -> None:
        """Repeat purchases (D-65): how often members buy an item again, compared with what its popularity alone
        would give by chance, and how long they wait in between."""
        analytics = self.system.analytics
        summary = analytics.repeat_summary(period)
        columns = st.columns(3)
        columns[0].metric("Member–item pairs bought again", f"{summary['repeated_share']}%",
                          help=f"{summary['repeated_pairs']:,} of {summary['pairs']:,} (member, item) pairs were "
                               f"bought on more than one trip.")
        columns[1].metric("Members who re-bought something", f"{summary['members_repeating']:,} of "
                                                              f"{summary['members']:,}")
        columns[2].metric("Median wait before buying again",
                          "—" if summary["median_days"] is None else f"{summary['median_days']:.0f} days")
        buyers_column, sort_column, k_column = st.columns(3)
        min_buyers = buyers_column.number_input("Only items with at least this many buyers", 1, 2000, 100,
                                                key="repeat_min_buyers",
                                                help="Items with few buyers give rates from a handful of members, "
                                                     "which can swing by chance.")
        sort_label = sort_column.selectbox("Rank by", list(self.REPEAT_SORTS), key="repeat_sort",
                                           help="Habit score compares the repeat rate with the rate expected from "
                                                "the item's popularity: above 1 means a real habit.")
        k = k_column.slider("How many", 5, 30, 12, key="repeat_k", help="How many items the chart shows.")
        rows = analytics.repeat_purchases(period, int(min_buyers))
        key = self.REPEAT_SORTS[sort_label]
        rows.sort(key=lambda row: (-row[key], -row["bought_again"], row["item"]))
        with st.container(border=True):
            for sentence in analytics.repeat_findings(rows):
                st.markdown(f"- {sentence}")
        if len(rows) == 0:
            return
        table, chart = st.columns(2)
        with table:
            self.show_table(["Item", "Buyers", "Buyers with 2+ trips", "Bought again", "Repeat rate (%)",
                             "Expected by chance (%)", "Habit score", "Median days between"],
                            [(row["item"], row["buyers"], row["could_repeat"], row["bought_again"],
                              row["repeat_rate"], row["expected_rate"], row["habit"], row["median_days"])
                             for row in rows], "repeat_purchases.csv")
        with chart:
            self.show_chart(self.system.charts.repeat_chart(rows[:k], f"Bought again vs chance — {description}"))
        with st.expander("How this is worked out"):
            st.markdown(
                "- For every member and item, the dates they bought it are read with one SQL query "
                "(`ORDER BY member, item, date`). A member *bought it again* if it is in two or more of their baskets.\n"
                "- Only buyers with **two or more trips** in the period could buy again, so rates count only them.\n"
                "- **Expected by chance:** if each trip includes the item with probability *p* (its share of all "
                "baskets), a buyer with *n* trips who bought it at least once bought it again with probability "
                "(1 − (1−p)ⁿ − n·p·(1−p)ⁿ⁻¹) ÷ (1 − (1−p)ⁿ). The expected rate averages this over the item's buyers.\n"
                "- **Habit score** = repeat rate ÷ expected rate. Above 1: members come back for it more than its "
                "popularity explains. It is the repeat-purchase version of lift.\n"
                "- **Days between** are the gaps between one purchase of the item and the member's next one.\n"
                "- Cost: one pass over the R records, O(R), plus O(B) per item for its B buyers.")
        self.log_change("statistics_repeats", f"Viewed repeat purchases for {description} (at least {min_buyers} buyers)")
