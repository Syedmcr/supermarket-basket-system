"""View records page: browse every basket or record, jump to a page, date or member, open any basket (R-3.5)."""

from datetime import datetime

import streamlit as st

from basket_errors import BasketSystemError
from page import FIRST_DAY, LAST_DAY, Page


class ViewRecordsPage(Page):
    """The View records page."""

    title = "View records"
    icon = ":material/table_view:"
    guide = ("Choose Baskets (one row per shopping trip) or Items, the sort order and rows per page.",
             "Move with the page buttons, or open Go to a page, date or member to jump straight there.",
             "Click a row to see the whole basket, the member's profile and items often bought with it; step through "
             "the member's other trips.",
             "Press Edit this basket to change it on the Edit baskets page.")

    def draw(self) -> None:
        """Browse every record or basket, sorted and page by page, and open any row to see the whole basket and
        the member's profile (R-3.5)."""
        st.header("View records")
        self.show_guide()
        repository = self.system.repository
        cleaner = repository.cleaner
        first_day, last_day = repository.date_range()
        columns = st.columns(3)
        columns[0].metric("Records", f"{repository.record_count():,}")
        columns[1].metric("Baskets", f"{repository.basket_count():,}")
        columns[2].metric("Covering", f"{cleaner.display_date(first_day)[7:]} – {cleaner.display_date(last_day)[7:]}",
                          help=f"{cleaner.display_date(first_day)} to {cleaner.display_date(last_day)}")

        view_column, sort_column, size_column = st.columns([2, 2, 1])
        view = view_column.radio("View", ("Baskets", "Items"), horizontal=True,
                                 help="Baskets: one row per shopping trip. Items: one row per item bought.")
        sorts = repository.BASKET_SORTS if view == "Baskets" else tuple(repository.RECORD_SORTS)
        sort = sort_column.selectbox("Sort", sorts, index=1,
                                     help="The order the records are listed in.")
        sizes = sorted(set([25, 50, 100, self.system.settings.get("rows_per_page")]))  # the setting is the default
        page_size = size_column.selectbox("Rows", sizes, index=sizes.index(self.system.settings.get("rows_per_page")),
                                          help="How many rows each page shows (rows_per_page in settings.txt sets "
                                               "the first choice).")
        total = repository.basket_count() if view == "Baskets" else repository.record_count()
        pages = max(1, (total + page_size - 1) // page_size)
        self.records_jump_controls(view, sort, page_size, pages)
        page = self.page_controls(f"{view}|{sort}|{page_size}", pages)

        target = st.session_state.get("records_jump_target")  # the row a jump landed on, marked with ▶
        if view == "Baskets":
            rows = repository.get_baskets_page(page, page_size, sort)
            shown = [{"Date": ("▶ " if target == (row["basket_id"], None) else "") + cleaner.display_date(row["date"]),
                      "Member": row["member_number"], "Items": row["basket_size"], "Basket": row["matching_items"]}
                     for row in rows]
            settings = {"Items": st.column_config.ProgressColumn(
                "Items", help="Different items in the basket; the bar is full for the largest basket.", min_value=0,
                max_value=max(repository.basket_sizes().values()), format="%d")}
        else:
            rows = repository.get_records_page(page, page_size, sort)
            shown = [{"Date": ("▶ " if target == (row["basket_id"], row["item"]) else "")
                      + cleaner.display_date(row["date"]), "Member": row["member_number"], "Item": row["item"],
                      "Qty": row["quantity"], "Repeat": "bought more than once" if row["quantity"] > 1 else ""}
                     for row in rows]
            settings = {"Repeat": st.column_config.TextColumn(
                "Repeat", help="The same member bought this item more than once that day (kept as a quantity, D-7).")}
        first = (page - 1) * page_size + 1
        st.caption(f"Showing {first:,}–{first + len(rows) - 1:,} of {total:,} {view.lower()}. "
                   f"Click a row to see the whole basket and the member's profile.")
        selection = st.dataframe(shown, hide_index=True, on_select="rerun", selection_mode="single-row",
                                 column_config=settings, key=f"records_table_{view}_{sort}_{page_size}_{page}")
        chosen = rows[selection.selection.rows[0]]["basket_id"] if len(selection.selection.rows) > 0 else None
        if chosen != st.session_state.get("records_last_clicked"):  # a new click (or none) decides what is open
            st.session_state["records_last_clicked"] = chosen
            st.session_state["records_open"] = chosen
        if st.session_state.get("records_open") is not None:
            self.show_basket_details(st.session_state["records_open"])

        name = f"{view.lower()}_{sort.lower().replace(' ', '_')}"
        export_page, export_all = st.columns(2)
        with export_page:
            self.export_button(lambda: self.export_view(view, rows, f"{name}_page_{page}.csv"),
                               f"{name}_page_{page}.csv")
        with export_all:
            self.export_button(lambda: self.export_view(view, repository.all_baskets(sort) if view == "Baskets"
                                                        else repository.get_records(total, sort), f"{name}_all.csv"),
                               f"{name}_all.csv")
        self.log_change("view", f"Viewed {view.lower()}, {sort.lower()}, page {page} of {pages}")

    def records_jump_controls(self, view: str, sort: str, page_size: int, pages: int) -> None:
        """Go to a page number, or jump to where a date (date orders) or a member (member order) starts."""
        with st.expander("Go to a page, date or member"):
            page_column, date_column, member_column = st.columns(3)
            with page_column:
                st.number_input("Page", min_value=1, max_value=pages, value=1, step=1, key="records_goto_page",
                                help="Type a page number, then press Go to page.")
                st.button("Go to page", on_click=self.request_jump, args=("page",))
            with date_column:
                if sort in ("Oldest first", "Newest first"):
                    st.date_input("Date", datetime(2015, 3, 1), FIRST_DAY, LAST_DAY, key="records_goto_date",
                                  format="DD/MM/YYYY",
                                  help="Opens the page holding this date, or the nearest day that has baskets.")
                    st.button("Jump to date", on_click=self.request_jump, args=("date",))
                else:
                    st.caption("Jump to a date works when sorted Oldest first or Newest first.")
            with member_column:
                if sort == "Member number":
                    st.text_input("Member number", "2000", key="records_goto_member",
                                  help="Opens the page holding this member's baskets.")
                    st.button("Jump to member", on_click=self.request_jump, args=("member",))
                else:
                    st.caption("Jump to a member works when sorted by Member number.")
        if "records_jump_request" in st.session_state:
            kind = st.session_state["records_jump_request"]
            del st.session_state["records_jump_request"]
            try:
                self.records_jump(view, sort, page_size, kind)
            except BasketSystemError as error:
                self.show_error(error)

    def request_jump(self, kind: str) -> None:
        """Button callback: remembers which jump was asked for. The jump itself runs while the page is drawn,
        because a callback runs before the page's database connection is opened."""
        st.session_state["records_jump_request"] = kind

    def records_jump(self, view: str, sort: str, page_size: int, kind: str) -> None:
        """Moves to the chosen page, or to the page where the date or member starts, marking that row with ▶."""
        repository, cleaner = self.system.repository, self.system.repository.cleaner
        st.session_state["records_jump_target"] = None
        if kind == "page":
            st.session_state["records_page"] = int(st.session_state["records_goto_page"])
            return
        if kind == "date":
            wanted = st.session_state["records_goto_date"].strftime("%Y-%m-%d")
            page, row = repository.jump_page(view, sort, page_size, date=wanted)
            found, asked = row["date"], cleaner.display_date(wanted)
            st.info(f"{asked}: page {page:,}, marked ▶." if found == wanted else
                    f"No baskets on {asked}; page {page:,} starts with the nearest day that has some, "
                    f"{cleaner.display_date(found)} (marked ▶).")
        else:
            wanted = repository.check_member(st.session_state["records_goto_member"])
            page, row = repository.jump_page(view, sort, page_size, member=wanted)
            st.info(f"Member {wanted}: page {page:,}, marked ▶." if row["member_number"] == wanted else
                    f"Member {wanted} has no baskets; page {page:,} starts with the next member, "
                    f"{row['member_number']} (marked ▶).")
        st.session_state["records_page"] = page
        st.session_state["records_jump_target"] = (row["basket_id"], None if view == "Baskets" else row["item"])

    def show_basket_details(self, basket_code: str) -> None:
        """Shows one whole basket with Previous/Next trip buttons for its member, the member's trips, items
        often bought with this basket, and the member's profile, with a shortcut to edit the basket."""
        repository, cleaner = self.system.repository, self.system.repository.cleaner
        basket = repository.get_basket_by_code(basket_code)
        if len(basket) == 0:
            st.info("That basket no longer exists.")
            return
        member, date = basket[0]["member_number"], basket[0]["date"]
        trips = repository.member_trips(member)
        position = trips.index(date)
        with st.container(border=True):
            basket_column, member_column = st.columns(2)
            with basket_column:
                st.subheader(f"Basket — {cleaner.display_date(date)}")
                previous, label, following, close = st.columns([2, 2, 2, 1])
                previous.button("‹ Previous trip", disabled=position == 0, on_click=self.open_basket,
                                args=(cleaner.make_basket_id(member, trips[position - 1]),))
                label.markdown(f"Trip **{position + 1}** of {len(trips)}")
                following.button("Next trip ›", disabled=position == len(trips) - 1, on_click=self.open_basket,
                                 args=(cleaner.make_basket_id(member, trips[min(position + 1, len(trips) - 1)]),))
                close.button("✕", help="Close", on_click=self.open_basket, args=(None,))
                st.dataframe([{"Item": record["item"], "Qty": record["quantity"]} for record in basket], hide_index=True)
                st.caption("Trips: " + " · ".join(f"**{cleaner.display_date(trip)}**" if trip == date
                                                  else cleaner.display_date(trip) for trip in trips))
                st.button("Edit this basket", on_click=self.open_in_editor, args=(str(member), date))
                self.basket_suggestions([record["item"] for record in basket])
            with member_column:
                self.member_profile_text(member)

    def open_basket(self, basket_code: str | None) -> None:
        """Button callback: opens another basket in the details panel (None closes it)."""
        st.session_state["records_open"] = basket_code

    def basket_suggestions(self, items: list[str]) -> None:
        """Items not in the basket that its items are bought with more often than chance (lift, D-44)."""
        minimum = self.system.settings.get("min_shared_baskets")
        suggestions = self.system.analytics.graph_for().suggest_for(items, 3, minimum)
        st.markdown("**Often bought with this basket**")
        if len(suggestions) == 0:
            st.caption(f"No item is linked to these items strongly enough (lift above 1 in at least {minimum} "
                       f"shared baskets).")
            return
        st.markdown("\n".join(f"- **{suggestion['item']}** — bought with {suggestion['because']} "
                               f"{suggestion['lift']:.2f}× as often as chance" for suggestion in suggestions))
        st.caption(f"Based on patterns in all baskets (lift, at least {minimum} shared baskets), not a trained model.")

    def open_in_editor(self, member: str, date: str) -> None:
        """Button callback: switches to the Edit baskets page with this member and date filled in."""
        self.go_to("Edit baskets")
        st.session_state["edit_member"] = member
        self.open_trip(member, date)

    def export_view(self, view: str, rows: list[dict], filename: str) -> str:
        """Exports records, or baskets as a table, to the named CSV file and returns its path."""
        if view == "Items":
            return self.system.exporter.export_records(rows, filename)
        headings = ["basket_id", "member_number", "date", "basket_size", "matching_items"]
        return self.system.exporter.export_table(headings, [[row[key] for key in headings] for row in rows], filename)
