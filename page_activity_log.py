"""Activity log page: key figures, charts, filtered entries, data changes and problems (R-7)."""

from datetime import datetime

import streamlit as st

from basket_errors import BasketSystemError
from page import Page

ERROR_COLOUR = "#E24B4A"  # muted red, used only for errors in the activity chart


class ActivityLogPage(Page):
    """The Activity log page."""

    title = "Activity log"
    icon = ":material/history:"
    guide = ("Use the tabs: all activity, data changes only, or problems shown to users.",
             "Filter by type, part of the dashboard, dates or text in the message.",
             "Export what is shown to CSV.")

    def draw(self) -> None:
        """Review the activity log: key figures, activity charts, every entry with filters, the data changes made
        and the problems users met (R-7)."""
        st.header("Activity log")
        self.show_guide()
        logger = self.system.logger
        entries, unreadable = logger.read_entries()
        if len(entries) == 0:
            st.info("Nothing has been logged yet.")
            return
        figures = logger.summary(entries)
        columns = st.columns(5)
        columns[0].metric("Entries", f"{figures['entries']:,}")
        columns[1].metric("Actions", f"{figures['actions']:,}")
        columns[2].metric("Errors shown", f"{figures['errors']:,}",
                          help=f"{100 * figures['errors'] / figures['entries']:.1f}% of all entries.")
        columns[3].metric("Data changes", f"{figures['data_changes']:,}",
                          help="Loads, uploads and every add, change or delete made to a basket.")
        last = self.log_time(figures["last"])  # e.g. "Sat 05 Dec 2026, 19:12": date in the label, time as the value
        columns[4].metric(f"Last activity · {last[:10]}", last[-5:], help=figures["last"])
        st.caption(f"Logged since {self.log_time(figures['first'])}. The log is append-only: the program never edits "
                   f"or deletes entries, so it can be trusted as an audit trail."
                   + (f" {unreadable} line(s) in the file could not be read and are left out." if unreadable else ""))
        self.log_charts(entries)
        everything, changes, problems = st.tabs(["All activity", "Data changes", "Problems"])
        for tab, draw in ((everything, self.log_all), (changes, self.log_changes), (problems, self.log_problems)):
            with tab:
                try:
                    draw(entries)
                except BasketSystemError as error:
                    self.show_error(error)

    def log_charts(self, entries: list[dict]) -> None:
        """Entries per day (actions and errors stacked) and entries per part of the dashboard."""
        day_column, area_column = st.columns([3, 2])
        with day_column:
            st.markdown("**Entries per day**")
            st.bar_chart([{"Day": day, "Actions": actions, "Errors": errors}
                          for day, actions, errors in self.system.logger.per_day(entries)],
                         x="Day", y=["Actions", "Errors"], color=[self.system.charts.BAR_COLOUR, ERROR_COLOUR])
        with area_column:
            st.markdown("**Entries per part of the dashboard**")
            st.bar_chart([{"Area": area, "Entries": count} for area, count in self.system.logger.per_area(entries)],
                         x="Area", y="Entries", horizontal=True, sort="-Entries",
                         color=self.system.charts.BAR_COLOUR)

    def log_table(self, entries: list[dict], key: str, export_name: str) -> None:
        """Shows entries page by page (50 a page) with a CSV export of all of them."""
        if len(entries) == 0:
            st.info("No entries match these filters.")
            return
        pages = (len(entries) + 49) // 50
        page = self.page_controls(f"{key}|{len(entries)}|{entries[0]['time']}", pages, key=key)
        shown = entries[(page - 1) * 50:page * 50]
        st.caption(f"Showing {(page - 1) * 50 + 1:,}–{(page - 1) * 50 + len(shown):,} of {len(entries):,} entries.")
        st.dataframe([{"Time": entry["time"], "Level": entry["level"], "Area": entry["area"],
                       "Message": entry["message"]} for entry in shown], hide_index=True)
        self.export_button(lambda: self.system.exporter.export_table(
            ["time", "level", "area", "message"],
            [[entry["time"], entry["level"], entry["area"], entry["message"]] for entry in entries], export_name),
            export_name)

    def log_all(self, entries: list[dict]) -> None:
        """Every entry, filtered by level, area, dates and text, newest or oldest first."""
        logger = self.system.logger
        first_day = datetime.strptime(entries[0]["date"], "%Y-%m-%d")
        last_day = datetime.strptime(entries[-1]["date"], "%Y-%m-%d")
        level_column, order_column = st.columns(2)
        level = level_column.radio("Show", ("All", "Actions", "Errors"), horizontal=True, key="log_level",
                                   help="Actions are things users did; errors are problems shown to users.")
        order = order_column.radio("Order", ("Newest first", "Oldest first"), horizontal=True, key="log_order",
                                   help="Newest first puts the latest activity at the top.")
        areas_found = [area for area, _ in logger.per_area(entries)]
        areas = st.multiselect("Parts of the dashboard", sorted(areas_found), default=sorted(areas_found),
                               key="log_areas",
                               help="Only show entries from these parts of the dashboard.")
        start_column, end_column, text_column = st.columns([1, 1, 2])
        start = start_column.date_input("From", first_day, first_day, last_day, key="log_start", format="DD/MM/YYYY",
                                        help="The first day of entries to show.")
        end = end_column.date_input("To", last_day, first_day, last_day, key="log_end", format="DD/MM/YYYY",
                                    help="The last day of entries to show.")
        text = text_column.text_input("Message contains", key="log_text",
                                      help="Only show entries whose message includes this text, e.g. 'Saved' or a "
                                           "member number. Capitals do not matter.")
        levels = {"All": "All", "Actions": "INFO", "Errors": "ERROR"}
        kept = logger.filter_entries(entries, levels[level], areas, start.strftime("%Y-%m-%d"),
                                     end.strftime("%Y-%m-%d"), text, order == "Newest first")
        self.log_table(kept, "log_all", "activity_log_filtered.csv")

    def log_changes(self, entries: list[dict]) -> None:
        """The audit trail: only the actions that changed the database, newest first."""
        st.caption("Every load or upload of a dataset and every item added, changed or deleted in a basket.")
        self.log_table(self.system.logger.filter_entries(entries, areas=list(self.system.logger.DATA_CHANGE_AREAS)),
                       "log_changes", "activity_log_data_changes.csv")

    def log_problems(self, entries: list[dict]) -> None:
        """The errors users were shown, grouped, most frequent first."""
        rows = self.system.logger.problems(entries)
        if len(rows) == 0:
            st.success("No errors have been shown to users.")
            return
        st.caption(f"{len(rows)} different problem(s), shown {sum(row[1] for row in rows)} time(s) in all. Frequent "
                   f"problems point to where the dashboard could guide users better.")
        self.show_table(["Problem shown", "Times", "Last shown"], rows, "activity_log_problems.csv")
        self.error_bursts(entries)

    def error_bursts(self, entries: list[dict]) -> None:
        """Bursts of errors close together in time: a sign that someone was stuck (D-73)."""
        st.subheader("Error bursts")
        minutes_column, count_column = st.columns(2)
        minutes = minutes_column.number_input("Within this many minutes", 1, 120, 10, key="burst_minutes",
                                              help="How close together the errors must be.")
        at_least = count_column.number_input("At least this many errors", 2, 50, 3, key="burst_count",
                                             help="How many errors make a burst.")
        bursts = self.system.logger.error_bursts(entries, int(minutes), int(at_least))
        if len(bursts) == 0:
            st.success(f"No {int(at_least)} or more errors within {int(minutes)} minutes of each other.")
            return
        st.caption(f"{len(bursts)} burst(s), newest first. A burst usually means someone was stuck: the most shown "
                   f"message says where. Found with a sliding window over the errors kept in a queue — O(E).")
        self.show_table(["Started", "Ended", "Errors", "Minutes", "Most shown message", "Areas"],
                        [(row["start"], row["end"], row["errors"], row["minutes"], row["message"],
                          ", ".join(row["areas"])) for row in bursts], "activity_log_bursts.csv")
