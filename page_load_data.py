"""Load data page: check a CSV, see how it is cleaned, then load or refresh the data, and export it ready for machine
learning (R-2, R-6.2, R-4.1; D-58)."""

from datetime import datetime

import streamlit as st

from basket_errors import BasketSystemError
from page import Page



class LoadDataPage(Page):
    """The Load data page."""

    title = "Load data"
    icon = ":material/upload_file:"
    guide = ("Type the path of a CSV file, or upload one, then press Check. Nothing is stored yet.",
             "Read what the check found: rows read, rows set aside and why, and item names that were tidied.",
             "Press Replace the database with this file to load it. If baskets were edited since the last load, tick "
             "the box first, because loading undoes those edits.")

    def draw(self) -> None:
        """Check a CSV before it replaces the data, see exactly how it is cleaned, then load it; plus what is loaded
        now and what is in the database (R-2, R-6.2 load/refresh, R-4.1)."""
        st.header("Load data")
        self.show_guide()
        st.caption("Check a CSV file first: it is read and cleaned without touching the database. Then replace the "
                   "database with it. Loading replaces all data, so any basket edits are undone.")
        self.show_current_dataset()
        st.subheader("1. Choose a file and check it")
        from_disk, from_upload = st.columns(2)
        with from_disk:
            csv_path = st.text_input("CSV file on this computer", self.system.settings.get("dataset_path"),
                                     help="The path of a CSV file with Member_number, Date and itemDescription "
                                          "columns.")
            if st.button("Check this file"):
                self.check_file(csv_path)
        with from_upload:
            uploaded = st.file_uploader("…or upload a CSV file", type="csv",
                                        help="Upload a CSV file with the same three columns instead of typing a path.")
            if uploaded is not None and st.button("Check the uploaded file"):
                try:
                    self.check_file(self.system.save_upload(uploaded.name, uploaded.getvalue()))
                except BasketSystemError as error:
                    self.show_error(error)
        if "load_message" in st.session_state:
            st.success(st.session_state["load_message"])
        if "checked" in st.session_state:
            self.show_check(st.session_state["checked"])
        if self.system.has_data():
            self.show_database_contents()
            self.ai_ready_export()

    def show_current_dataset(self) -> None:
        """Which file the data came from, when, and the edits made since — read from the activity log, so it
        survives restarts."""
        history = self.system.load_history()
        with st.container(border=True):
            if history["last_load"] is None:
                st.markdown("**Current dataset:** no load is recorded in the activity log yet."
                            + ("" if self.system.has_data() else " The database is empty."))
                return
            load = history["last_load"]
            path, details = load["message"][len("Loaded '"):].split("': ", 1)  # "Loaded '<path>': <counts>"
            st.markdown(f"**Current dataset:** `{path}`")
            edits = len(history["edits_since"])
            st.caption(f"Loaded {self.log_time(load['time'])} — {details}. "
                       + ("No basket edits since then." if edits == 0 else
                          f"{edits} basket edit(s) since then; loading a file again would undo them."))

    def check_file(self, csv_path: str) -> None:
        """Reads and cleans a file without storing it and keeps the result to show on the page."""
        try:
            result = self.system.check_dataset(csv_path)
        except BasketSystemError as error:
            if "checked" in st.session_state:
                del st.session_state["checked"]  # do not leave an earlier file's results under this error
            self.show_error(error)
            return
        if "load_message" in st.session_state:
            del st.session_state["load_message"]
        st.session_state["checked"] = {"path": csv_path, "result": result, "loaded": False}
        self.system.logger.log_action(f"Checked '{csv_path}': {result['report']['rows_read']} rows read, "
                                      f"{len(result['report']['rows_set_aside'])} would be set aside")

    def show_check(self, checked: dict) -> None:
        """The cleaning pipeline, rows before and after cleaning, tidied names, rows set aside, and the load step."""
        result, report = checked["result"], checked["result"]["report"]
        cleaner = self.system.repository.cleaner
        heading = "Cleaning report for the data now loaded" if checked["loaded"] else "2. Check results"
        st.subheader(f"{heading} — `{checked['path']}`")
        steps = st.columns(4)
        steps[0].metric("Rows read", f"{report['rows_read']:,}", help="Every row under the header.")
        steps[1].metric("Rows set aside", f"{len(report['rows_set_aside']):,}",
                        help="A missing value, a member number that is not a whole number above zero, or a date "
                             "that is not a real DD-MM-YYYY date. Listed below with the reason.")
        steps[2].metric("Repeats merged into quantity", f"{report['repeated_rows']:,}",
                        help=f"The same member, date and item more than once: kept as a quantity, not deleted, "
                             f"because the data cannot tell a duplicate from a second purchase "
                             f"({report['repeated_combinations']:,} combinations, D-7).")
        steps[3].metric("Clean records", f"{report['records_out']:,}", help="One per member, date and item.")
        with st.expander("Cleaning rules applied, in order"):
            st.markdown(
                "1. **Columns**: the file must have `Member_number`, `Date` and `itemDescription` (any order; extra "
                "columns are ignored).\n"
                "2. **Missing values**: a row with a blank value is set aside.\n"
                "3. **Member number**: must be a whole number above zero.\n"
                "4. **Date**: must be a real date written `DD-MM-YYYY` (31-02-2015 is refused); stored as "
                "`YYYY-MM-DD` so dates sort correctly.\n"
                "5. **Item names**: extra spaces removed and lower case, so `'cream cheese '` and `'cream cheese'` "
                "are one item. Different products are never merged.\n"
                "6. **Repeats**: the same member, date and item again adds 1 to the quantity.\n"
                "7. **Baskets**: one basket per member per date (`<member>_<date>`).")
        would_store = result["would_store"]
        profile_tab, sample_tab, names_tab, aside_tab = st.tabs(["Column profile",
                                                                 f"Before and after (first {len(result['sample'])} rows)",
                                                    f"Item names tidied ({len(report['names_changed'])})",
                                                    f"Rows set aside ({len(report['rows_set_aside'])})"])
        with profile_tab:
            self.show_profile(result["profile"])
        with sample_tab:
            st.dataframe(result["sample"], hide_index=True)
        with names_tab:
            if len(report["names_changed"]) == 0:
                st.info("No item names needed tidying.")
            else:
                st.caption("Quotes show spaces.")
                st.dataframe([{"Original name": f"'{name}'", "Cleaned name": cleaner.tidy_item(name), "Rows": rows}
                              for name, rows in report["names_changed"].items()], hide_index=True)
        with aside_tab:
            if len(report["rows_set_aside"]) == 0:
                st.success("Every row passed the checks.")
            else:
                details, kinds = result["rejections"]
                st.caption("By reason: " + "; ".join(f"{kind} — {count}" for kind, count in kinds) +
                           ". Each row is shown as it was in the file (blank = missing).")
                self.show_table(["Row", "Reason", "Member_number", "Date", "itemDescription"], details,
                                "rows_set_aside.csv")
        if not checked["loaded"]:
            self.load_step(checked["path"], would_store)

    def show_profile(self, profile: list[dict]) -> None:
        """Each raw column before cleaning: filled, missing, different values, values failing its rule and the
        range of the valid ones (D-77)."""
        st.caption("Each column of the file before cleaning. 'Fail the rule' counts values that the cleaning rule "
                   "for that column would refuse (rules 3 and 4 below); those rows are set aside.")
        self.show_table(["Column", "Filled in", "Missing", "Different raw values", "Fail the rule",
                         "Examples that fail", "Valid values"],
                        [(row["column"], row["filled"], row["missing"], row["different"], row["invalid"],
                          ", ".join(f"'{value}'" for value in row["invalid_examples"]), row["summary"])
                         for row in profile], "column_profile.csv")

    def load_step(self, csv_path: str, would_store: dict) -> None:
        """What loading would store, a warning about edits it would undo, and the button that replaces the data."""
        st.subheader("3. Replace the database with this file")
        if would_store["records"] == 0:
            st.error("No row in this file passed the checks, so there is nothing to load. The current data is kept.")
            return
        cleaner = self.system.repository.cleaner
        st.markdown(f"Loading will store **{would_store['records']:,} records** in **{would_store['baskets']:,} "
                    f"baskets** from **{would_store['members']:,} members**, **{would_store['items']:,} items**, "
                    f"{cleaner.display_date(would_store['first_date'])} – "
                    f"{cleaner.display_date(would_store['last_date'])}.")
        edits = self.system.load_history()["edits_since"]
        confirmed = True
        if len(edits) > 0:
            st.warning(f"Loading undoes the {len(edits)} basket edit(s) made since the last load:")
            st.dataframe([{"Time": edit["time"], "Edit": edit["message"]} for edit in reversed(edits)],
                         hide_index=True)
            confirmed = st.checkbox(f"I understand that {len(edits)} edit(s) will be undone",
                                    help="Loading replaces the whole database, so basket edits made since the last "
                                         "load are lost.")
        if st.button("Replace the database with this file", type="primary", disabled=not confirmed):
            try:
                self.system.load_dataset(csv_path)
            except BasketSystemError as error:
                self.show_error(error)
                return
            st.session_state["checked"]["loaded"] = True
            st.session_state["load_message"] = f"'{csv_path}' was loaded and stored in the database."
            st.rerun()  # redraw so the current-dataset card and every figure show the new data

    def show_database_contents(self) -> None:
        """Headline figures, date coverage and the database design."""
        st.subheader("What is in the database")
        summary = self.system.analytics.summary()
        columns = st.columns(5)
        for column, (label, key) in zip(columns, (("Records", "records"), ("Units purchased", "purchases"),
                                                  ("Members", "members"), ("Items", "items"),
                                                  ("Baskets", "baskets"))):
            column.metric(label, f"{summary[key]:,}")
        first, last = self.system.repository.date_range()
        cleaner = self.system.repository.cleaner
        days = (datetime.strptime(last, "%Y-%m-%d") - datetime.strptime(first, "%Y-%m-%d")).days + 1
        st.caption(f"Covers {cleaner.display_date(first)} – {cleaner.display_date(last)}: baskets on "
                   f"{len(self.system.analytics.daily_activity()):,} of those {days:,} days.")
        self.explain_schema()
        self.show_settings()

    def show_settings(self) -> None:
        """Shows every setting in use, its value and whether it came from settings.txt or is the default (D-64)."""
        settings = self.system.settings
        with st.expander("Settings in use", icon=":material/settings:"):
            source = (f"Read from `{settings.path}` when the dashboard started." if settings.from_file
                      else "No settings file was found, so every setting is its default.")
            st.caption(f"{source} Change a value in the file and restart the dashboard to use it.")
            st.dataframe(settings.rows(), hide_index=True)

    def ai_ready_export(self) -> None:
        """Explains and exports the baskets as a basket × item table of 1s and 0s, the input machine-learning tools
        such as association-rule mining and recommenders expect (D-58). A small real example is shown first."""
        st.subheader("AI-ready export")
        analytics = self.system.analytics
        summary = analytics.summary()
        st.write(f"For machine learning, the baskets can be saved as one table with a row per basket and a column per "
                 f"item: 1 if the basket holds the item, 0 if not (\"one-hot\" encoding). This is the usual input for "
                 f"association-rule mining (such as Apriori) and recommender models. For all the data it has "
                 f"{summary['baskets']:,} rows and {summary['items'] + 1:,} columns (the basket id and one per item).")
        first, _ = self.system.repository.date_range()
        headings, rows = analytics.basket_item_matrix((first, first))
        shown = rows[:4]
        bought = [column for column in range(1, len(headings)) if any(row[column] == 1 for row in shown)]
        st.caption(f"Example: the first {len(shown)} baskets of {self.system.repository.cleaner.display_date(first)}, "
                   f"showing only the item columns they use (every other column is 0 for them).")
        st.dataframe([{"basket_id": row[0], **{headings[column]: row[column] for column in bought}} for row in shown],
                     hide_index=True)
        self.export_button(lambda: self.system.exporter.export_table(*analytics.basket_item_matrix(),
                                                                     "basket_item_matrix.csv"),
                           "basket_item_matrix.csv")
