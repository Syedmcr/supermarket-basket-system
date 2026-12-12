"""Streamlit dashboard for the Supermarket Basket Data Management and AI-Ready Analytics System
(requirements R-6.1, R-6.2; exception E-5).

Run from the project folder:  streamlit run app.py
All program logic lives in BasketSystem and the classes it uses. Each page is its own class (page_*.py), a child of
Page (page.py); this file only builds the pages, draws the navigation bar and shows the page the user chooses.
"""

import streamlit as st

from basket_system import BasketSystem
from page import Page
from page_activity_log import ActivityLogPage
from page_charts import ChartsPage
from page_edit_baskets import EditBasketsPage
from page_glossary import GlossaryPage
from page_load_data import LoadDataPage
from page_members import MembersPage
from page_overview import OverviewPage
from page_relationships import RelationshipsPage
from page_search import SearchPage
from page_sql import SqlPage
from page_statistics import StatisticsPage
from page_structures import DataStructuresPage
from page_view_records import ViewRecordsPage
from settings import Settings, SettingsError

SETTINGS_FILE = "settings.txt"  # database path, output folder and defaults (D-64)
TILE_STYLES = "bento.css"  # the coloured bento tiles (D-60, E-10)


class Dashboard:
    """Holds one object per page, grouped into the sections of the navigation bar, and shows the chosen page."""

    def __init__(self, system: BasketSystem):
        """Creates every page on the same system. Adding a page means adding one class here; nothing else changes
        (Open-Closed Principle)."""
        self.system = system
        self.load_page = LoadDataPage(system)
        self.sections: dict[str, list[Page]] = {
            "": [OverviewPage(system)],
            "Data": [self.load_page, ViewRecordsPage(system), SearchPage(system), EditBasketsPage(system)],
            "Insights": [StatisticsPage(system), MembersPage(system), ChartsPage(system), RelationshipsPage(system)],
            "Tools": [DataStructuresPage(system), SqlPage(system), ActivityLogPage(system), GlossaryPage(system)]}

    def show(self) -> None:
        """Draws the navigation bar across the top and the chosen page; until data is loaded only the load page is
        offered. Each page draws itself in its own way when the bar runs it (polymorphism)."""
        if not self.system.has_data():
            st.info("No data yet — load the dataset first.")
            self.load_page.draw()
            if self.system.has_data():
                st.rerun()  # data has just been loaded: redraw with every page available
            return
        links = {}  # title -> Streamlit page, so a button on any page can open another page by its title
        for pages in self.sections.values():
            for page in pages:
                links[page.title] = st.Page(page.draw, title=page.title, icon=page.icon,
                                            url_path=page.title.lower().replace(" ", "-"),
                                            default=page.title == "Overview")
        requested = st.session_state.pop("go_to_page", None)  # set by Page.go_to() from a button
        if requested is not None:
            st.switch_page(links[requested])
        chosen = st.navigation({section: [links[page.title] for page in pages]
                                for section, pages in self.sections.items()}, position="top")
        if chosen.title != self.load_page.title and "load_message" in st.session_state:
            del st.session_state["load_message"]  # the "loaded" message only belongs on the load page
        chosen.run()


def main() -> None:
    """Opens the system for this run of the page, draws the dashboard, then closes the database."""
    st.set_page_config(page_title="Supermarket Basket System", layout="wide")
    with open(TILE_STYLES, encoding="utf-8") as file:
        st.html(f"<style>{file.read()}</style>")  # only styles, so it takes no space on the page
    try:
        settings = Settings(SETTINGS_FILE)
    except SettingsError as error:  # a mistake in settings.txt: say which line, and run nothing else
        st.error(f"{error} Fix {SETTINGS_FILE} and reload the page.")
        return
    system = BasketSystem(settings.get("database_path"), settings.get("output_folder"), settings)
    try:
        Dashboard(system).show()
    finally:
        system.close()



if __name__ == "__main__":  # streamlit run app.py runs this file as __main__; importing it (the class diagram) does not
    main()
