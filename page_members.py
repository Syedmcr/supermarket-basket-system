"""Members page: member segments by recency, trips and basket size, what each segment buys, and every member's
segment with the reason (R-4; design D-68)."""

import streamlit as st

from basket_errors import BasketSystemError
from member_segmenter import MemberSegmenter
from page import Page


class MembersPage(Page):
    """The Members page."""

    title = "Members"
    icon = ":material/groups:"
    guide = ("Choose a period. Every member who shopped in it is placed in one segment.",
             "Change the three thresholds to redraw the segments.",
             "Pick a segment to see what its members buy and who they are; click a member for their profile.")

    def draw(self) -> None:
        """Segments, their profiles and chart, one segment in detail, and how the rules work."""
        st.header("Members")
        self.show_guide()
        try:
            period, description, _ = self.choose_period("members")
            members, end = self.system.analytics.member_figures(period)
            if end is None:
                st.info(f"There are no baskets in {description}. Choose another period.")
                return
            segmenter = self.choose_rules()
            segmented = segmenter.segment(members, end)
        except BasketSystemError as error:
            self.show_error(error)
            return
        profiles = segmenter.profiles(segmented)
        st.caption(f"{len(segmented):,} members shopped in {description}. Recency is counted back from the period's "
                   f"last basket, {self.system.repository.cleaner.display_date(end)}.")
        for column, profile in zip(st.columns(len(profiles)), profiles):
            column.metric(profile["segment"], f"{profile['members']:,}", f"{profile['share']}% of members",
                          delta_color="off", delta_arrow="off", help=MemberSegmenter.DESCRIPTIONS[profile["segment"]].capitalize())
        table, chart = st.columns(2)
        with table:
            self.show_table(["Segment", "Members", "Share (%)", "Average trips", "Average items per trip",
                             "Median days since last trip", "Share of all trips (%)"],
                            [(row["segment"], row["members"], row["share"], row["average_trips"],
                              row["average_basket"], row["median_days_since"], row["trip_share"]) for row in profiles],
                            "member_segments.csv")
        with chart:
            self.show_chart(self.system.charts.segment_chart(profiles, f"Members in each segment — {description}"))
        try:
            self.segment_detail(segmenter, segmented, period, description)
        except BasketSystemError as error:
            self.show_error(error)
        try:
            self.leaderboards(period, description)
        except BasketSystemError as error:
            self.show_error(error)
        self.explain_rules(segmenter)
        self.log_change("members", f"Viewed member segments for {description} (regular {segmenter.regular_trips} "
                                   f"trips, lapsed {segmenter.lapsed_days} days, big basket {segmenter.big_basket})")

    def choose_rules(self) -> MemberSegmenter:
        """Three thresholds, starting from values chosen from the data (about the top tenth of members for trips
        and basket size, a year for lapsed)."""
        trips_column, days_column, basket_column = st.columns(3)
        regular_trips = trips_column.number_input("Regulars: at least this many trips", 2, 50, 6, key="segment_trips",
                                                  help="6 trips is about the top tenth of members over two years.")
        lapsed_days = days_column.number_input("Lapsed: no trip for this many days", 1, 730, 365, key="segment_days",
                                               help="Counted back from the period's last basket.")
        big_basket = basket_column.number_input("Big-basket: at least this many items per trip", 1.5, 10.0, 3.5, 0.5,
                                                key="segment_basket",
                                                help="Average different items per trip; 3.5 is about the top tenth.")
        return MemberSegmenter(int(regular_trips), int(lapsed_days), float(big_basket))

    def segment_detail(self, segmenter: MemberSegmenter, segmented: list[dict], period, description: str) -> None:
        """One segment: what it is, the items its members buy, and its members with the reason for each."""
        st.subheader("Look inside a segment")
        name_column, view_column = st.columns(2)
        name = name_column.selectbox("Segment", MemberSegmenter.SEGMENTS, key="segment_pick",
                                     help="The segment to look inside.")
        typical = view_column.radio("Items", ("Most typical of the segment", "Most bought"), horizontal=True,
                                    key="segment_items",
                                    help="Most typical: bought by this segment more than by members in general "
                                         "(items in at least 10 of its baskets). Most bought: the largest share of its "
                                         "baskets, usually the store's best sellers.") == "Most typical of the segment"
        rows = [row for row in segmented if row["segment"] == name]
        st.caption(f"**{name}** {MemberSegmenter.DESCRIPTIONS[name]}.")
        if len(rows) == 0:
            st.info(f"No members are {name} with these thresholds.")
            return
        items = self.system.analytics.group_items({row["member"] for row in rows}, period, 8, typical)
        items_column, members_column = st.columns([2, 3])
        with items_column:
            if len(items) == 0:
                st.info("No item is in 10 or more of this segment's baskets.")
            else:
                self.show_table(["Item", "In its baskets (%)", "In all baskets (%)", "Ratio"],
                                [(item["item"], item["share"], item["overall"], item["ratio"]) for item in items],
                                f"segment_items_{name.lower()}.csv")
        with members_column:
            rows.sort(key=lambda row: (-row["trips"], row["days_since"], row["member"]))
            cleaner = self.system.repository.cleaner
            selection = st.dataframe([{"Member": row["member"], "Trips": row["trips"],
                                       "Last trip": cleaner.display_date(row["last_date"]),
                                       "Days since": row["days_since"], "Items per trip": row["average_basket"],
                                       "Why": segmenter.reason(row)} for row in rows],
                                     hide_index=True, on_select="rerun", selection_mode="single-row",
                                     key=f"segment_members_{name}_{description}")
            self.export_button(lambda: self.system.exporter.export_table(
                ["member", "trips", "last_trip", "days_since", "items_per_trip", "segment"],
                [(row["member"], row["trips"], row["last_date"], row["days_since"], row["average_basket"],
                  row["segment"]) for row in rows], f"members_{name.lower()}.csv"), f"members_{name.lower()}.csv")
        if len(selection.selection.rows) > 0:
            self.show_member_profile(rows[selection.selection.rows[0]]["member"])

    def leaderboards(self, period, description: str) -> None:
        """Lifetime, variety and loyalty for every member, and the top members on any of them, picked with the
        heap (D-74)."""
        analytics = self.system.analytics
        st.subheader("Member habits and leaderboards")
        habits = analytics.member_habits(period)
        repeat = [row for row in habits if row["trips"] >= 2]
        columns = st.columns(3)
        columns[0].metric("Median lifetime", f"{analytics.median([row['lifetime_days'] for row in repeat]):.0f} days",
                          help="Days from first to last trip, for members with 2 or more trips.")
        columns[1].metric("Median variety", f"{analytics.median([row['variety'] for row in habits]):.0f}%",
                          help="Different items as a share of units bought; 100% means never the same item twice.")
        columns[2].metric("Median loyalty", f"{analytics.median([row['loyalty'] for row in repeat]):.0f}%",
                          help="Share of a member's trips that include their favourite item (2+ trips).")
        measure_column, trips_column, k_column = st.columns(3)
        measure = measure_column.selectbox("Rank members by", list(analytics.LEADERBOARDS), key="board_measure",
                                           help="Each measure is explained under the table.")
        min_trips = trips_column.number_input("Only members with at least this many trips", 1, 11, 4,
                                              key="board_trips",
                                              help="With one or two trips, variety and loyalty are 100% by chance.")
        k = k_column.slider("How many", 5, 25, 10, key="board_k")
        rows = analytics.leaderboard(habits, measure, k, int(min_trips))
        cleaner = self.system.repository.cleaner
        self.show_table(["Rank", "Member", "Trips", "First trip", "Last trip", "Lifetime (days)", "Variety (%)",
                         "Favourite item", "Loyalty (%)"],
                        [(rank, row["member"], row["trips"], cleaner.display_date(row["first_date"]),
                          cleaner.display_date(row["last_date"]), row["lifetime_days"], row["variety"],
                          row["favourite"], row["loyalty"]) for rank, row in enumerate(rows, start=1)],
                        f"leaderboard_{analytics.LEADERBOARDS[measure][0]}.csv")
        eligible = sum(1 for row in habits if row["trips"] >= min_trips)
        st.caption(f"**{measure}**: {analytics.LEADERBOARDS[measure][1]}. Top {len(rows)} of {eligible:,} members, "
                   f"picked with the RankingHeap — heapify O(M), then {k} pops O(k log M) — instead of sorting all "
                   f"{eligible:,}. Ties go to more trips, then the lower member number. {description.capitalize()}.")

    def explain_rules(self, segmenter: MemberSegmenter) -> None:
        with st.expander("How members are segmented"):
            st.markdown(
                "The rules are checked in this order and the first that fits decides, so every member is in exactly "
                "one segment:\n"
                "1. **One-visit** — one trip in the period: too little to judge anything else.\n"
                f"2. **Lapsed** — no trip in the last {segmenter.lapsed_days} days of the period, however often they "
                "shopped before. Checked before Regulars, because a regular who stopped coming needs a win-back "
                "offer, not a loyalty one.\n"
                f"3. **Regulars** — {segmenter.regular_trips} or more trips.\n"
                f"4. **Big-basket** — {segmenter.big_basket} or more different items per trip on average.\n"
                "5. **Occasional** — everyone else.\n\n"
                "These are the recency, frequency and basket-size ideas behind RFM segmentation, with fixed rules "
                "rather than a clustering algorithm, so each member's segment is explained in one sentence (the "
                "*Why* column). The dataset has no prices, so basket size stands in for spending. Cost: one SQL "
                "query grouped by member, then O(M) for M members.")
