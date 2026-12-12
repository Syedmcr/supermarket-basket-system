"""Glossary page: every measure and method the dashboard uses, in plain English, with its formula and a worked
example computed from the real data, and a button to the page that uses it (design D-82)."""

import streamlit as st

from basket_errors import BasketSystemError
from name_matcher import NameMatcher
from page import Page


class GlossaryPage(Page):
    """The Glossary page."""

    title = "Glossary"
    icon = ":material/menu_book:"
    guide = ("Type a word to find a term, or read them in order.",
             "Every example uses the data now loaded, so the numbers match the other pages.",
             "Use the button under a term to open the page where it is used.")

    def draw(self) -> None:
        """A search box, then one tile per term that matches it."""
        st.header("Glossary")
        self.show_guide()
        if not self.system.has_data():
            st.info("Load a dataset first: the examples are worked out from the data.")
            return
        try:
            terms = self.terms(self.system.analytics.worked_examples())
        except BasketSystemError as error:
            self.show_error(error)
            return
        search = st.text_input("Find a term", placeholder="e.g. lift", key="glossary_search",
                               help="Matches the name or the explanation of a term.").strip().lower()
        shown = [term for term in terms if search in (term[0] + " " + term[1]).lower()]
        st.caption(f"{len(shown)} of {len(terms)} terms. All examples are for all data.")
        for name, meaning, formula, example, page in shown:
            with st.container(border=True):
                st.markdown(f"#### {name}")
                st.markdown(meaning)
                if formula != "":
                    st.code(formula, language=None)
                st.markdown(f"**Example from the data:** {example}")
                st.button(f"See it on {page}", icon=":material/arrow_forward:", key=f"glossary_{name}",
                          on_click=self.go_to, args=(page,))
        self.log_change("glossary", f"Viewed the glossary ({search or 'all terms'})")

    def terms(self, w: dict) -> list[tuple[str, str, str, str, str]]:
        """(term, meaning, formula, worked example, page) for each term, filled in with the real numbers."""
        first, second, habit, day = w["first"], w["second"], w["habit"], w["day"]
        sizes, spread = w["concentration"], w["sizes"]
        matcher = NameMatcher(self.system.repository.item_names())
        cleaner = self.system.repository.cleaner
        return [
            ("Basket", "Everything one member bought on one date. The data has no till receipts, so a member's "
             "items on the same day are treated as one shopping trip.", "basket = (member number, date)",
             f"The data holds {w['baskets']:,} baskets.", "View records"),
            ("Support", "How common a pair is: the share of all baskets that contain both items.",
             "support(A, B) = baskets with A and B ÷ all baskets",
             f"{first} and {second} are together in {w['together']} of {w['baskets']:,} baskets: support = "
             f"{w['together']} ÷ {w['baskets']:,} = {100 * w['support']:.2f}%.", "Item relationships"),
            ("Confidence", "Of the baskets with the first item, the share that also have the second: \"customers "
             "who bought A also bought B\". It differs depending on which item comes first.",
             "confidence(A → B) = baskets with A and B ÷ baskets with A",
             f"{first} → {second} = {w['together']} ÷ {w['first_baskets']:,} = {100 * w['confidence']:.1f}%; "
             f"{second} → {first} = {w['together']} ÷ {w['second_baskets']:,} = "
             f"{100 * w['confidence_back']:.1f}%.", "Item relationships"),
            ("Lift", "How much more often two items are bought together than if shoppers picked them at random. "
             "Above 1 is a real link, about 1 is chance, below 1 means they go together less than chance. It "
             "corrects for popular items, which meet often just because they are in many baskets.",
             "lift(A, B) = confidence(A → B) ÷ (baskets with B ÷ all baskets)",
             f"{first} and {second}: {100 * w['confidence']:.1f}% ÷ ({w['second_baskets']:,} ÷ {w['baskets']:,}) = "
             f"{w['lift']:.2f} — below 1, although they are one of the most common pairs.", "Item relationships"),
            ("Jaccard similarity", "Shared baskets as a share of the baskets with at least one of the two items; "
             "0 = never together, 1 = always together.", "Jaccard(A, B) = baskets with both ÷ baskets with either",
             f"{w['together']} ÷ ({w['first_baskets']:,} + {w['second_baskets']:,} − {w['together']}) = "
             f"{w['jaccard']:.3f}.", "Item relationships"),
            ("Apriori", "A way to find item trios without counting every possible trio: a trio can only be common "
             "if all three of its pairs are common, so trios containing a rare pair are never counted (pruned).",
             "keep {A, B, C} as a candidate only if {A, B}, {A, C} and {B, C} are all frequent",
             "The Item trios tab shows how many candidates were pruned at each level.", "Item relationships"),
            ("Habit score", "Whether members buy an item again more often than its popularity alone would make "
             "happen by chance. Above 1 is a habit; about 1 is popularity.",
             "habit = actual repeat rate ÷ repeat rate expected by chance",
             f"{first}: {habit['repeat_rate']}% of its buyers who shopped again bought it again, against "
             f"{habit['expected_rate']}% expected by chance: {habit['repeat_rate']} ÷ {habit['expected_rate']} = "
             f"{habit['habit']} — popularity, not habit.", "Statistics"),
            ("Mean and standard deviation", "The average, and how far values typically are from it.",
             "mean = Σx ÷ n;  standard deviation = √(Σ(x − mean)² ÷ n)",
             f"A day has {w['mean']:.1f} baskets on average, with a standard deviation of {w['std']:.1f}.",
             "Overview"),
            ("Z-score (unusual day)", "How many standard deviations a value is from the average. Beyond ±2 counts "
             "as unusual.", "z = (value − mean) ÷ standard deviation",
             f"{cleaner.display_date(day['date'])} had {day['baskets']} baskets: z = ({day['baskets']} − "
             f"{w['mean']:.2f}) ÷ {w['std']:.2f} = {day['z']:.2f}, the most unusual day.", "Overview"),
            ("Percentile and median", "The value that p% of values are at or below. The 50th percentile is the "
             "median, the middle value, which an unusually large value cannot pull up as it can the average.",
             "position in the sorted values = (n − 1) × p ÷ 100, between two values by interpolation",
             f"Median basket {spread['median']:.0f} items, 90th percentile {spread['p90']:.0f}, average "
             f"{spread['mean']}: a few large baskets pull the average above the median.", "Statistics"),
            ("Gini coefficient", "How unevenly a total is shared: 0 if everyone has the same, near 1 if one person "
             "has almost all of it.", "G = Σ(2i − n − 1)·xᵢ ÷ (n·Σx), values sorted smallest first",
             f"Trips per member: Gini {sizes['gini']:.2f}; the top 20% of members make {sizes['top20']}% of trips — "
             f"fairly even, not an 80/20 pattern.", "Statistics"),
            ("Edit distance", "The fewest one-letter changes (add, remove, replace, or swap two neighbours) that "
             "turn one word into another. Used to suggest what a misspelt search meant.",
             "worked out with dynamic programming, one row of a table at a time: O(m × n)",
             f"'mlik' → 'milk' is {matcher.edit_distance('mlik', 'milk')} change (a swap), so searching 'mlik' "
             f"suggests {', '.join(name for name, _ in matcher.suggest('mlik', 3))}.", "Search and filter"),
            ("Heap (priority queue)", "A structure that always gives the smallest (best) item next. To find the "
             "top k of n, build it once and take k: faster than sorting everything when k is small.",
             "heapify O(n), then k pops O(k log n), against O(n log n) to sort",
             "The member leaderboards pick the top 10 of thousands of members this way.", "Data structures"),
            ("Transaction (atomicity)", "A group of database changes that is stored completely or not at all. If "
             "any step fails, ROLLBACK undoes the earlier steps.", "BEGIN; … ; COMMIT;  or, on a failure, ROLLBACK;",
             "The Transactions tab changes a real basket twice, hits a foreign-key error, and shows it come back "
             "unchanged.", "SQL queries"),
            ("Big-O", "How the work grows as the data grows, ignoring constant factors: O(n) doubles when the data "
             "doubles, O(n²) quadruples.", "", "The Scale test tab times each algorithm on 1× to 50× the data.",
             "Data structures"),
        ]
