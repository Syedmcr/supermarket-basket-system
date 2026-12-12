"""Edit baskets page: change a whole basket in one transaction, with review and undo (R-3.7, R-3.8)."""

from datetime import datetime

import streamlit as st

from basket_errors import BasketSystemError
from basket_repository import RepositoryError
from page import FIRST_DAY, LAST_DAY, Page


class EditBasketsPage(Page):
    """The Edit baskets page."""

    title = "Edit baskets"
    icon = ":material/edit_note:"
    guide = ("Type a member number and pick one of their trips, or 'new' to add a basket.",
             "Change quantities, add items or tick Remove in the table.",
             "Check the list of changes, then press Save changes. All of them are saved, or none are.",
             "Press Undo this save if you change your mind.")

    def draw(self) -> None:
        """Find one of a member's shopping trips, edit the whole basket in one table, review the changes and save
        them in one transaction, with undo and the basket's edit history (R-3.7, R-3.8, D-16)."""
        st.header("Edit baskets")
        self.show_guide()
        st.caption("Choose a member and one of their shopping trips, edit the basket in the table, check the "
                   "changes, then save them all at once — either every change is stored or none is.")
        repository = self.system.repository
        if "edit_member" not in st.session_state:  # starting values, until "Edit this basket" sets them
            st.session_state["edit_member"] = "1808"
            st.session_state["edit_open_date"] = "2015-07-21"
        if "edit_version" not in st.session_state:
            st.session_state["edit_version"] = 0  # raised after each save so the table starts again from the database
        find_column, member_column = st.columns([2, 1])
        with find_column:
            try:
                member, date = self.choose_trip()
            except BasketSystemError as error:
                self.show_error(error)
                return
        with member_column:
            with st.container(border=True):
                if self.system.analytics.member_profile(member)["trips"] == 0:
                    st.markdown(f"**Member {member}**")
                    st.caption("A new member with no shopping trips yet. Adding items creates their first basket.")
                else:
                    self.member_profile_text(member)
        date_text = datetime.strptime(date, "%Y-%m-%d").strftime("%d-%m-%Y")
        if "edit_message" in st.session_state:
            st.toast(st.session_state["edit_message"], icon=":material/check_circle:")
            del st.session_state["edit_message"]
        try:
            self.edit_basket(str(member), date, date_text)
        except BasketSystemError as error:
            self.show_error(error)
        self.show_undo(str(member), date_text)
        self.show_edit_history(member, date_text)

    def choose_trip(self) -> tuple[int, str]:
        """Member number box and a list of that member's own trips (newest first) plus a new-basket option.
        Returns (member number, YYYY-MM-DD date)."""
        repository, cleaner = self.system.repository, self.system.repository.cleaner
        member = repository.check_member(st.text_input("Member number", key="edit_member",
                                                       help="The member whose baskets you want to change, e.g. 1808."))
        trips = sorted(repository.baskets_from(repository.search(member_text=str(member))[0]),
                       key=lambda trip: trip["date"], reverse=True)
        sizes = {trip["date"]: trip["basket_size"] for trip in trips}
        choices = list(sizes) + ["new"]
        wanted = st.session_state.get("edit_open_date")
        chosen = st.selectbox(f"Shopping trip ({len(trips)} for this member)", choices,
                              index=choices.index(wanted) if wanted in choices else 0, key=f"edit_trip_{member}",
                              format_func=lambda date: "➕ New basket on another date" if date == "new" else
                              f"{cleaner.display_date(date)} · {sizes[date]} item(s)",
                              help="Choose which of this member's trips to edit, newest first, or 'new' to add a "
                                   "basket.")
        if chosen != "new":
            return member, chosen
        day = st.date_input("Date of the new basket", datetime(2015, 12, 30), FIRST_DAY, LAST_DAY,
                            key="edit_new_date", format="DD/MM/YYYY",
                            help="The day of the new shopping trip, between 1 Jan 2014 and 31 Dec 2015.")
        date = day.strftime("%Y-%m-%d")
        if date in sizes:
            st.caption(f"Member {member} already has a basket on that date, so that basket is shown.")
        return member, date

    def edit_basket(self, member_text: str, date: str, date_text: str) -> None:
        """The editable basket table, the review of what would change, and the Save button."""
        repository = self.system.repository
        current = {record["item"]: record["quantity"] for record in repository.get_basket(member_text, date_text)}
        st.subheader(f"Member {member_text}'s basket on {repository.cleaner.display_date(date)}")
        st.caption("Change a quantity, tick Remove, or add a row at the bottom (items come from the list of known "
                   "items). Nothing is saved until you press Save changes.")
        edited = st.data_editor(
            [{"Item": item, "Quantity": quantity, "Remove": False} for item, quantity in current.items()],
            num_rows="dynamic", hide_index=True, key=f"basket_editor_{member_text}_{date}_{st.session_state['edit_version']}",
            column_config={
                "Item": st.column_config.SelectboxColumn("Item", options=repository.item_names(), required=True),
                "Quantity": st.column_config.NumberColumn("Quantity", min_value=1, step=1, format="%d"),
                "Remove": st.column_config.CheckboxColumn("Remove", default=False)})
        after = self.edited_basket(edited)
        changes = repository.basket_difference(current, after)
        if len(changes) == 0:
            if len(current) == 0:
                st.info("This basket is empty. Add a row to the table to create it.")
            return
        st.markdown(f"**Review — {len(changes)} change(s):** basket goes from {len(current)} to {len(after)} "
                    f"different item(s).")
        st.markdown("\n".join(f"- {self.describe_change(change, current)}" for change in changes))
        if len(after) == 0:
            st.warning("Every item is removed, so this shopping trip will be deleted. Undo can bring it back.")
        if st.button("Save changes", type="primary"):
            repository.apply_basket_changes(member_text, date_text, changes)
            for change in changes:
                self.system.logger.log_action(self.change_message(member_text, date_text, change))
            st.session_state["last_save"] = {"member": member_text, "date_text": date_text, "before": current,
                                              "after": after}
            st.session_state["edit_message"] = f"Saved {len(changes)} change(s) to member {member_text}'s basket."
            st.session_state["edit_version"] = st.session_state["edit_version"] + 1
            self.open_trip(member_text, date)  # a new basket is now one of the member's trips: select it
            st.rerun()  # redraw so the table, trip list and member profile show the saved basket

    def edited_basket(self, rows: list[dict]) -> dict[str, int]:
        """Turns the edited table into item → quantity, leaving out removed and blank rows. Raises RepositoryError
        for a row with an item but no quantity (or the reverse) and for an item listed twice."""
        after = {}
        for row in rows:
            item, quantity = row.get("Item"), row.get("Quantity")
            if row.get("Remove") is True or (item is None and quantity is None):
                continue
            if item is None or quantity is None:
                raise RepositoryError("Every new row needs both an item and a quantity (or tick Remove).")
            if item in after:
                raise RepositoryError(f"'{item}' is listed twice. Change its quantity on one row instead.")
            after[item] = int(quantity)
        return after

    def describe_change(self, change: tuple[str, str, str], before: dict[str, int]) -> str:
        """One change in plain English, e.g. 'yogurt: quantity 2 → 3'."""
        action, item, quantity = change
        if action == "add":
            return f"Add **{item}** × {quantity}"
        if action == "update":
            return f"**{item}**: quantity {before[item]} → {quantity}"
        return f"Remove **{item}**"

    def change_message(self, member_text: str, date_text: str, change: tuple[str, str, str]) -> str:
        """The activity-log line for one saved change (the wording the Activity log and Load data pages read)."""
        action, item, quantity = change
        if action == "add":
            return f"Add an item: member {member_text}, {date_text}, {item}, quantity {quantity}"
        if action == "update":
            return f"Change a quantity: member {member_text}, {date_text}, {item}, quantity {quantity}"
        return f"Delete an item: member {member_text}, {date_text}, {item}"

    def show_undo(self, member_text: str, date_text: str) -> None:
        """After a save of this basket: before and after side by side, and a button that reverses the save."""
        saved = st.session_state.get("last_save")
        if saved is None or (saved["member"], saved["date_text"]) != (member_text, date_text):
            return
        repository = self.system.repository
        st.markdown("**Last save**")
        before_column, after_column = st.columns(2)
        for column, label, basket in ((before_column, "Before", saved["before"]), (after_column, "After", saved["after"])):
            with column:
                st.caption(label)
                if len(basket) == 0:
                    st.info("No basket.")
                else:
                    st.dataframe([{"Item": item, "Quantity": quantity} for item, quantity in basket.items()],
                                 hide_index=True)
        now = {record["item"]: record["quantity"] for record in repository.get_basket(member_text, date_text)}
        if now != saved["after"]:
            st.caption("The basket has changed since that save, so it can no longer be undone here.")
            return
        if st.button("Undo this save"):
            changes = repository.basket_difference(saved["after"], saved["before"])
            repository.apply_basket_changes(member_text, date_text, changes)
            for change in changes:
                self.system.logger.log_action(self.change_message(member_text, date_text, change))
            del st.session_state["last_save"]
            st.session_state["edit_message"] = f"Undone: member {member_text}'s basket is back as it was."
            st.session_state["edit_version"] = st.session_state["edit_version"] + 1
            st.rerun()

    def show_edit_history(self, member: int, date_text: str) -> None:
        """Every logged edit of this basket, newest first."""
        logger = self.system.logger
        entries = logger.filter_entries(logger.read_entries()[0], areas=["Edits"], text=f"member {member}, {date_text},")
        with st.expander(f"Edit history of this basket ({len(entries)})"):
            if len(entries) == 0:
                st.caption("This basket has not been edited since the activity log began.")
            else:
                st.dataframe([{"Time": entry["time"], "Change": entry["message"]} for entry in entries],
                             hide_index=True)
