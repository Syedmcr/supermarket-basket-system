"""The parent class of every dashboard page (requirements R-6.1, R-6.2; exception E-5). Each page of the Streamlit
dashboard is a child class in its own page_*.py module that inherits these shared helpers and overrides draw().
"""

from datetime import datetime

import matplotlib.pyplot as plt
import streamlit as st

from basket_errors import BasketSystemError
from basket_system import BasketSystem

FIRST_DAY, LAST_DAY = datetime(2014, 1, 1), datetime(2015, 12, 31)  # the dataset's date range, for date pickers


class Page:
    """One page of the dashboard. Children set `title` and `icon` (shown in the navigation bar) and override draw(); the
    Dashboard calls draw() on whichever page is chosen without needing to know which page it is (polymorphism).
    Every page uses the same BasketSystem for every action, so no page talks to the database directly."""

    title = ""
    icon = ""  # a Material icon shown beside the title in the navigation bar, e.g. ":material/search:"
    guide: tuple[str, ...] = ()  # the numbered steps in the page's "How to use this page" box

    def __init__(self, system: BasketSystem):
        """Keeps the system whose services the page uses."""
        self.system = system

    def draw(self) -> None:
        """Draws the page. Every child class must override this."""
        raise NotImplementedError(f"{type(self).__name__} must define draw().")

    def show_guide(self) -> None:
        """Shows the page's steps in a closed "How to use this page" box under its heading."""
        with st.expander("How to use this page", icon=":material/help:"):
            st.markdown("\n".join(f"{number}. {step}" for number, step in enumerate(self.guide, start=1)))

    def go_to(self, title: str) -> None:
        """Button callback: asks the Dashboard to open the page with this title on the next run. Callbacks only
        record the request, because they run before the page is drawn (see D-50)."""
        st.session_state["go_to_page"] = title

    def show_error(self, error: Exception) -> None:
        """Shows a problem to the user and records it in the activity log."""
        st.error(str(error))
        self.system.logger.log_error(str(error))

    def log_change(self, key: str, message: str) -> None:
        """Logs what the user is viewing only when it changes, because Streamlit redraws the page on every click."""
        if st.session_state.get(f"last_logged_{key}") != message:
            self.system.logger.log_action(message)
            st.session_state[f"last_logged_{key}"] = message

    def show_records(self, records: list[dict], export_name: str) -> None:
        """Shows records as a table with a button to export exactly these records to CSV."""
        st.caption(f"{len(records)} record(s)")
        if len(records) == 0:
            st.info("No records match this search.")
            return
        st.dataframe(records, hide_index=True)
        self.export_button(lambda: self.system.exporter.export_records(records, export_name), export_name)

    def show_table(self, headings: list[str], rows: list, export_name: str) -> None:
        """Shows a statistics table with a button to export it to CSV."""
        if len(rows) == 0:
            st.info("No data for this selection.")
            return
        st.dataframe([dict(zip(headings, row)) for row in rows], hide_index=True)
        self.export_button(lambda: self.system.exporter.export_table(headings, rows, export_name), export_name)

    def export_button(self, export, export_name: str) -> None:
        """Saves the shown data (CSV) or chart (PNG) into output/ when clicked, then offers it as a download."""
        if st.button(f"Export to {export_name}", key=f"export_{export_name}"):
            try:
                path = export()
            except BasketSystemError as error:
                self.show_error(error)
                return
            self.system.logger.log_action(f"Exported {export_name}")
            st.success(f"Saved to {path}")
            is_chart = export_name.endswith(".png")
            with open(path, "rb") as file:
                st.download_button("Download the chart" if is_chart else "Download the CSV", file.read(),
                                   file_name=export_name, mime="image/png" if is_chart else "text/csv",
                                   key=f"download_{export_name}")

    def choose_period(self, key: str) -> tuple[tuple[str, str] | None, str, bool]:
        """Lets the user pick all data, a year, a month or a date range. Returns (period, description,
        True if daily detail suits the period better than monthly)."""
        kind = st.segmented_control("Period", ("All data", "Year", "Month", "Date range"), default="All data",
                                    required=True, key=f"{key}_kind",
                                    help="Every figure on this page uses only the baskets in this period.")
        if kind == "Year":
            year = st.selectbox("Year", (2014, 2015), key=f"{key}_year",
                                help="The calendar year to show; the data covers 2014 and 2015.")
            return self.system.analytics.year_period(year), f"{year}", False
        if kind == "Month":
            year = st.selectbox("Year", (2014, 2015), key=f"{key}_month_year",
                                help="The year of the month to show.")
            month = st.selectbox("Month", range(1, 13), key=f"{key}_month",
                                 format_func=lambda number: datetime(2000, number, 1).strftime("%B"),
                                 help="The month to show, in the year chosen beside it.")
            return (self.system.analytics.month_period(year, month),
                    datetime(year, month, 1).strftime("%B %Y"), True)
        if kind == "Date range":
            start = st.date_input("From", FIRST_DAY, FIRST_DAY, LAST_DAY, key=f"{key}_start", format="DD/MM/YYYY",
                                  help="The first day to include; the data runs from 1 Jan 2014 to 31 Dec 2015.")
            end = st.date_input("To", LAST_DAY, FIRST_DAY, LAST_DAY, key=f"{key}_end", format="DD/MM/YYYY",
                                help="The last day to include; it must not be before the From date.")
            days = (end - start).days
            return ((start.strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")),
                    f"{start.strftime('%d-%m-%Y')} to {end.strftime('%d-%m-%Y')}", days <= 62)
        return None, "all data", False

    def show_chart(self, figure) -> None:
        """Shows a matplotlib chart and frees its memory."""
        st.pyplot(figure)
        plt.close(figure)

    def page_controls(self, signature: str, pages: int, key: str = "records") -> int:
        """Draws First / Previous / Next / Last buttons and returns the current page. The page goes back to 1
        whenever the signature (what is being paged: view, sort, filters, page size) changes. `key` keeps each
        page's position separate."""
        if st.session_state.get(f"{key}_signature") != signature:
            st.session_state[f"{key}_signature"] = signature
            st.session_state[f"{key}_page"] = 1
        page = min(st.session_state[f"{key}_page"], pages)
        first, previous, label, following, last = st.columns([1, 1, 2, 1, 1])
        if first.button("« First", disabled=page == 1, key=f"{key}_first"):
            page = 1
        if previous.button("‹ Previous", disabled=page == 1, key=f"{key}_previous"):
            page = page - 1
        if following.button("Next ›", disabled=page == pages, key=f"{key}_next"):
            page = page + 1
        if last.button("Last »", disabled=page == pages, key=f"{key}_last"):
            page = pages
        st.session_state[f"{key}_page"] = page
        label.markdown(f"**Page {page:,} of {pages:,}**")
        return page

    def show_member_profile(self, member: int) -> None:
        """Shows one member's profile in a bordered box."""
        with st.container(border=True):
            self.member_profile_text(member)

    def member_profile_text(self, member: int) -> None:
        """Writes a member's trips, items bought, first and last visit and most-bought items."""
        cleaner = self.system.repository.cleaner
        profile = self.system.analytics.member_profile(member)
        st.subheader(f"Member {member}")
        st.write(f"**{profile['trips']}** trips · **{profile['items_bought']}** items bought")
        st.write(f"First visit {cleaner.display_date(profile['first_visit'])}  \n"
                 f"Last visit {cleaner.display_date(profile['last_visit'])}")
        st.write("Buys most: " + ", ".join(profile["top_items"]))

    def open_trip(self, member: str, date: str) -> None:
        """Makes the Edit baskets page select this member's trip on this YYYY-MM-DD date next time it is drawn
        (the trip list remembers its last choice, so that memory is cleared)."""
        st.session_state["edit_open_date"] = date
        if f"edit_trip_{member}" in st.session_state:
            del st.session_state[f"edit_trip_{member}"]

    def explain_schema(self) -> None:
        """Shows the CREATE TABLE and CREATE INDEX statements with the design explained in plain English."""
        with st.expander("Database design — tables, keys and indexes"):
            st.markdown(
                "- **members**, **items**: one row per member and per item name.\n"
                "- **transactions**: one row per basket (one member on one date), linked to members by "
                "`member_number` (a **foreign key**, enforced so a basket cannot point at a missing member).\n"
                "- **basket_items**: one row per item in a basket, with its `quantity`; linked to transactions and "
                "items. `UNIQUE(transaction_id, item_id)` stops the same item being stored twice in one basket.\n"
                "- **Indexes** on member, date and item make searches on those columns fast without reading every "
                "row.")
            st.code("\n\n".join(self.system.queries.schema()), language="sql")

    def log_time(self, time: str) -> str:
        """Turns a log timestamp into an easy-to-read one, e.g. 'Sat 05 Dec 2026, 19:12'."""
        return datetime.strptime(time, self.system.logger.TIMESTAMP_FORMAT).strftime("%a %d %b %Y, %H:%M")
