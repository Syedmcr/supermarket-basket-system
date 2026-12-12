"""SQL queries page: the database design, a parameterised query library, a read-only SELECT box and each query's
plan (R-3.9, E-8, E-9)."""

from datetime import datetime

import streamlit as st

from basket_errors import BasketSystemError
from page import FIRST_DAY, LAST_DAY, Page


class SqlPage(Page):
    """The SQL queries page."""

    title = "SQL queries"
    icon = ":material/terminal:"
    guide = ("In Query library, pick a group and a query, then fill in its values; it runs straight away.",
             "Or write your own SELECT query in the second tab. The database is read-only here.",
             "Export the result to CSV.")

    def draw(self) -> None:
        """The database's design, a library of parameterised SQL queries and a read-only SELECT box
        (R-3.9, R-6.2 "run SQL queries", R-8; exception E-8)."""
        st.header("SQL queries")
        self.show_guide()
        st.caption("Every query runs on the live SQLite database, so edits made on the Edit baskets page show here.")
        counts = self.system.queries.table_counts()
        columns = st.columns(4)
        for column, (table, rows) in zip(columns, counts.items()):
            column.metric(f"{table} rows", f"{rows:,}")
        self.explain_schema()
        library, typed, checks, rollback = st.tabs(["Query library", "Write your own SELECT", "Data checks",
                                                    "Transactions"])
        for tab, draw in ((library, self.sql_library), (typed, self.sql_typed), (checks, self.data_checks),
                          (rollback, self.transactions)):
            with tab:
                try:
                    draw()
                except BasketSystemError as error:
                    self.show_error(error)  # shown inside its own tab, so the other tab still works

    def sql_library(self) -> None:
        """Pick a query by group, adjust its values, and see its SQL, the values sent and the result."""
        queries = self.system.queries
        group = st.radio("Group", queries.groups(), horizontal=True, key="sql_group",
                         help="Ready-made queries, grouped by the kind of question they answer.")
        name = st.selectbox("Query", queries.names(group), key=f"sql_query_{group}",
                            help="Pick a ready-made query to run.")
        query = queries.QUERIES[name]
        st.markdown(f"**{query['question']}**")
        st.caption("SQL skills shown: " + " · ".join(query["skills"]))
        values = [self.query_value(name, label, kind, default) for label, kind, default in query["parameters"]]
        result = queries.run(name, values)
        sql_column, values_column = st.columns([3, 2])
        sql_column.code(result["sql"], language="sql")
        with values_column:
            if len(result["values"]) == 0:
                st.caption("This query takes no values.")
            else:
                st.caption("Values sent for each ? (never written into the SQL, so they cannot change it)")
                st.dataframe([{"?": number, "Value": str(value)}
                              for number, value in enumerate(result["values"], start=1)], hide_index=True)
        self.log_change("sql", f"Ran SQL query '{name}' with {result['values']} ({len(result['rows'])} rows)")
        self.show_query_result(result, "sql_result.csv")
        self.show_plan(queries.plan(name, values))

    def query_value(self, name: str, label: str, kind: str, default):
        """Draws the input for one ? value: a number box, an item list (so names cannot be mistyped), a date or
        text."""
        key = f"sql_{name}_{label}"
        if kind == "number":
            return int(st.number_input(label, min_value=1, value=default, step=1, key=key,
                                       help="This value fills one ? in the query, so it is passed to SQLite safely "
                                            "instead of being pasted into the SQL."))
        if kind == "text":
            names = self.system.repository.item_names()
            return st.selectbox(label, names, index=names.index(default) if default in names else 0, key=key,
                                help="This value fills one ? in the query, so it is passed to SQLite safely instead "
                                     "of being pasted into the SQL.")
        if kind == "date":
            chosen = st.date_input(label, datetime.strptime(default, "%Y-%m-%d"), FIRST_DAY, LAST_DAY, key=key,
                                   format="DD/MM/YYYY",
                                   help="This value fills one ? in the query, so it is passed to SQLite safely "
                                        "instead of being pasted into the SQL.")
            return chosen.strftime("%Y-%m-%d")
        return st.text_input(label, default, key=key,
                             help="This value fills one ? in the query, so it is passed to SQLite safely instead of "
                                  "being pasted into the SQL.")

    def sql_typed(self) -> None:
        """A box for one read-only SELECT query, run with the database set to read-only (E-8)."""
        st.caption(f"One SELECT statement at a time. The database is switched to read-only while it runs, so "
                   f"nothing can be changed, and at most the first {self.system.queries.TYPED_ROW_LIMIT:,} rows are "
                   f"shown. The tables and columns are listed under *Database design* above.")
        text = st.text_area("Your SELECT query", "SELECT item_name\nFROM items\nWHERE item_name LIKE '%cheese%'\n"
                            "ORDER BY item_name;", height=160, key="sql_typed_text",
                            help="Only SELECT queries run, and the database is read-only here, so nothing can be "
                                 "changed.")
        if text.strip() == "":
            st.info("Type a SELECT query above, then press Ctrl+Enter (Cmd+Enter on a Mac) to run it.")
            return
        result = self.system.queries.run_typed(text)
        self.log_change("sql_typed", f"Ran typed SELECT query ({len(result['rows'])} rows)")
        if result["cut_short"]:
            st.warning(f"Only the first {self.system.queries.TYPED_ROW_LIMIT:,} rows are shown. Add a WHERE or "
                       f"LIMIT to narrow the query.")
        self.show_query_result(result, "sql_typed_result.csv")
        self.show_plan(self.system.queries.plan_typed(text))

    def show_query_result(self, result: dict, export_name: str) -> None:
        """Shows a query's row count, time taken, rows and CSV export, plus a bar chart when the result is a
        label and a number."""
        columns = st.columns(2)
        columns[0].metric("Rows returned", f"{len(result['rows']):,}")
        columns[1].metric("Time taken", f"{result['milliseconds']:.1f} ms")
        rows, headings = result["rows"], result["headings"]
        if len(headings) == 2 and len(rows) >= 2 and all(isinstance(row[0], str) and isinstance(row[1], (int, float))
                                                         for row in rows):
            shown = rows[:40]
            st.bar_chart([{headings[0]: label, headings[1]: number} for label, number in shown], x=headings[0],
                         y=headings[1], color=self.system.charts.BAR_COLOUR, sort=False)  # keep the SQL's order
            if len(rows) > len(shown):
                st.caption(f"The chart shows the first {len(shown)} of {len(rows)} rows; the table shows all.")
        self.show_table(headings, rows, export_name)

    def show_plan(self, steps: list[tuple[int, str]]) -> None:
        """Shows how SQLite runs the query (EXPLAIN QUERY PLAN, E-9): a one-line summary of the indexes used, and
        every step with its meaning in plain English (D-58)."""
        queries = self.system.queries
        with st.container(border=True):
            st.markdown("**:material/account_tree: How SQLite runs this query**")
            st.write(queries.plan_summary(steps))
            st.dataframe([{"Step": "    " * depth + detail, "What it means": queries.explain_step(detail)}
                          for depth, detail in steps], hide_index=True)
            st.caption("From SQLite's EXPLAIN QUERY PLAN. SEARCH means only matching rows are read (usually through "
                       "an index); SCAN means a whole table or index is read. The indexes on member, date and item "
                       "are listed under Database design above.")

    def data_checks(self) -> None:
        """Runs every data-integrity check on the live database and shows which passed, with each check's SQL and
        the first rows that break it (D-70)."""
        st.markdown("**Is the data consistent?** Each check is one SELECT that returns the rows breaking a rule, "
                    "so no rows means it passed. They run on the live database, so they also check your edits.")
        results = self.system.queries.run_checks()
        problems = [result for result in results if result["kind"] == "problem"]
        notes = [result for result in results if result["kind"] == "note"]
        failed = [result for result in problems if not result["passed"]]
        columns = st.columns(3)
        columns[0].metric("Problem checks passed", f"{len(problems) - len(failed)} of {len(problems)}")
        columns[1].metric("Rows breaking a rule", f"{sum(result['count'] for result in problems):,}")
        columns[2].metric("Notes", f"{sum(1 for result in notes if not result['passed'])} of {len(notes)} with rows",
                          help="Notes can happen after edits and are not errors.")
        if len(failed) == 0:
            st.success("Every rule holds: the database's keys, unique rules and the cleaning did their job.",
                       icon=":material/verified:")
        else:
            st.error(f"{len(failed)} rule(s) broken: see the checks marked ✗ below.", icon=":material/error:")
        st.dataframe([{"": "✓" if result["passed"] else ("✗" if result["kind"] == "problem" else "ℹ"),
                       "Check": result["name"], "Kind": result["kind"], "Rows found": result["count"],
                       "Why it matters": result["why"]} for result in results], hide_index=True)
        for result in results:
            with st.expander(f"{'✓' if result['passed'] else '✗'} {result['name']} — the SQL"):
                st.code(result["sql"], language="sql")
                if result["passed"]:
                    st.caption("No rows: the rule holds.")
                else:
                    st.caption(f"{result['count']:,} row(s); the first {len(result['examples'])}:")
                    st.dataframe([dict(zip(result["headings"], row)) for row in result["examples"]], hide_index=True)
        self.log_change("sql_checks", f"Ran data checks: {len(problems) - len(failed)} of {len(problems)} passed")

    def transactions(self) -> None:
        """Atomicity shown on a real basket: two changes inside a transaction, then a failure or a cancel, and
        ROLLBACK puts everything back (D-79)."""
        st.caption("Every basket edit and every load runs as one transaction: all of it is stored, or none of it. "
                   "This demo makes two changes to a real basket inside a transaction, then stops it — the data is "
                   "never changed.")
        member_column, date_column, mode_column = st.columns([1, 1, 2])
        member = member_column.text_input("Member number", "1808", key="rollback_member")
        date = date_column.text_input("Date (DD-MM-YYYY)", "21-07-2015", key="rollback_date")
        mode = mode_column.radio("How the transaction ends", ("Step 3 fails (a real foreign-key error)",
                                                               "The user cancels before COMMIT"),
                                 key="rollback_mode")
        if not st.button("Run the transaction", icon=":material/undo:", key="rollback_run"):
            return
        repository = self.system.repository
        try:
            code = repository.cleaner.make_basket_id(repository.check_member(member), repository.check_date(date))
            result = self.system.database.rollback_demo(code, fail=mode.startswith("Step 3"))
        except BasketSystemError as error:
            self.show_error(error)
            return
        self.system.logger.log_action(f"Ran the rollback demo on basket {code}: data unchanged")
        self.show_table(["Step", "SQL", "Item rows", "Units"],
                        [(label, sql, "—" if snapshot is None else snapshot[0],
                          "—" if snapshot is None else snapshot[1]) for label, sql, snapshot in result["steps"]],
                        "rollback_demo.csv")
        st.warning(f"{result['ended']}, so the whole transaction was rolled back.", icon=":material/undo:")
        if result["unchanged"]:
            st.success("The basket is exactly as it was before: steps 1 and 2 were undone together (atomicity).")
