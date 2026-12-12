"""Search and filter page: combine member, item, period, basket size and popularity filters (R-3.6, R-4.8)."""

import streamlit as st

from basket_errors import BasketSystemError
from name_matcher import NameMatcher
from page import Page


class SearchPage(Page):
    """The Search and filter page."""

    title = "Search and filter"
    icon = ":material/search:"
    guide = ("Fill in any of the filters: member, item name, period, basket size and popularity. Empty filters are "
             "ignored.",
             "The results update straight away: see the records, the baskets, a summary and the SQL that was run.",
             "Export any results table to CSV.")

    def draw(self) -> None:
        """Combined search and filter: any mix of member, item, period, basket size and item popularity, with
        record, basket and summary views, the SQL that ran, and CSV export (R-3.6, R-4.8)."""
        st.header("Search and filter")
        self.show_guide()
        st.caption("Every filter is optional and they all apply together. Leave a box empty to ignore it.")
        repository = self.system.repository
        largest = max(repository.basket_sizes().values())
        with st.container(border=True):
            member_column, item_column = st.columns(2)
            member = member_column.text_input("Member number", placeholder="e.g. 1808",
                                              help="Only baskets of this member; leave it empty for every member.")
            item = item_column.text_input("Item name contains", placeholder="e.g. milk", key="search_item",
                                          help="Only records whose item name includes this text, e.g. 'milk' finds "
                                               "whole milk and UHT-milk.")
            period, description, _ = self.choose_period("search")
            size_column, popularity_column = st.columns(2)
            smallest_size, largest_size = size_column.slider("Basket size (different items in the whole basket)",
                                                             1, largest, (1, largest),
                                                             help="Only baskets with this many different items; drag "
                                                                  "both ends to set a range.")
            min_total = popularity_column.number_input("Only items bought at least this many times in the period "
                                                       "(0 = no limit)", min_value=0, value=0, step=10,
                                                       help="Hides rarely bought items; leave it at 0 to keep every "
                                                            "item.")
        self.did_you_mean(item)
        try:
            records, sql, parameters = repository.search(
                member, item, period,
                smallest_size if smallest_size > 1 else None, largest_size if largest_size < largest else None,
                int(min_total) if min_total > 0 else None)
        except BasketSystemError as error:
            self.show_error(error)
            return
        filters = self.describe_filters(member, item, description, smallest_size, largest_size, largest, min_total)
        self.log_change("search", f"Searched — {filters} ({len(records)} records)")

        summary = self.system.analytics.summarise_records(records, 10)
        st.write(f"**{filters}**")
        columns = st.columns(5)
        for column, (label, key) in zip(columns, (("Records", "records"), ("Units", "purchases"),
                                                  ("Baskets", "baskets"), ("Members", "members"), ("Items", "items"))):
            column.metric(label, f"{summary[key]:,}")
        if len(records) == 0:
            st.info("No records match these filters. Try removing one.")
            return
        records_tab, baskets_tab, summary_tab, sql_tab = st.tabs(["Records", "Baskets", "Summary", "SQL used"])
        with records_tab:
            self.show_records(records, "search_records.csv")
        with baskets_tab:
            baskets = repository.baskets_from(records)
            headings = ["basket_id", "member_number", "date", "basket_size", "matching_items"]
            self.show_table(headings, [[basket[key] for key in headings] for basket in baskets], "search_baskets.csv")
        with summary_tab:
            left, right = st.columns(2)
            with left:
                st.subheader("Most bought in these results")
                self.show_table(["item", "units"], summary["top_items"], "search_top_items.csv")
            with right:
                st.subheader("Most active members in these results")
                self.show_table(["member", "trips (baskets)", "items bought"], summary["top_members"],
                                "search_top_members.csv")
        with sql_tab:
            st.write("The database query that ran. Every value goes in as a `?` parameter, never into the SQL text, "
                     "which protects against SQL injection.")
            st.code(sql, language="sql")
            st.write(f"Parameter values, in order: `{parameters}`")
            if smallest_size > 1 or largest_size < largest or min_total > 0:
                st.caption("Basket size and item popularity are then applied in Python, because filtering on them "
                           "inside SQL needs subqueries, which the course does not cover.")

    def did_you_mean(self, item: str) -> None:
        """When no item name contains the typed text, offers the closest names by edit distance (D-72); a click puts
        the name in the item box and runs the search again."""
        matcher = NameMatcher(self.system.repository.item_names())
        if item.strip() == "" or matcher.contains(item):
            return
        suggestions = matcher.suggest(item, 3)
        if len(suggestions) == 0:
            st.warning(f"No item name contains '{item.strip()}', and none is close to it.", icon=":material/search_off:")
            return
        st.warning(f"No item name contains '{item.strip()}'. Did you mean:", icon=":material/spellcheck:")
        for column, (name, distance) in zip(st.columns(len(suggestions) + 2), suggestions):
            column.button(name, key=f"did_you_mean_{name}", on_click=self.use_suggestion, args=(name,),
                          help=f"{distance} letter change{'s' if distance != 1 else ''} away")

    def use_suggestion(self, name: str) -> None:
        """Puts a suggested name in the item box (runs before the page is drawn again)."""
        st.session_state["search_item"] = name
        self.system.logger.log_action(f"Search: used the suggestion '{name}'")

    def describe_filters(self, member: str, item: str, period: str, smallest: int, largest_chosen: int,
                         largest: int, min_total: int) -> str:
        """Describes the active filters in words, for the results heading and the activity log."""
        parts = []
        if member.strip() != "":
            parts.append(f"member {member.strip()}")
        if item.strip() != "":
            parts.append(f"item contains '{item.strip()}'")
        if period != "all data":
            parts.append(period)
        if smallest > 1 or largest_chosen < largest:
            parts.append(f"basket size {smallest}–{largest_chosen}")
        if min_total > 0:
            parts.append(f"items bought at least {int(min_total)} times")
        return "Filters: " + (", ".join(parts) if parts else "none (all records)")
