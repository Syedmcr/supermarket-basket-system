"""Unit tests for MemberSegmenter. Run from the project folder: python -m unittest test_member_segmenter -v"""

import unittest

from member_segmenter import MemberSegmenter, SegmentError

END = "2015-12-31"
# One member for each segment, worked by hand with the default thresholds (6 trips, 365 days, 3.5 items).
MEMBERS = [{"member": 1, "trips": 8, "last_date": "2015-12-01", "average_basket": 2.0},   # Regulars
           {"member": 2, "trips": 3, "last_date": "2015-11-01", "average_basket": 4.0},   # Big-basket
           {"member": 3, "trips": 3, "last_date": "2015-06-30", "average_basket": 2.5},   # Occasional
           {"member": 4, "trips": 9, "last_date": "2014-12-31", "average_basket": 5.0},   # Lapsed (365 days)
           {"member": 5, "trips": 1, "last_date": "2015-12-31", "average_basket": 6.0}]   # One-visit


class SegmenterTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises SegmentError with the expected message."""

    def assert_segment_error(self, action, expected_text: str):
        message = ""
        try:
            action()
        except SegmentError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")


class TestRules(SegmenterTestCase):
    """Checks each rule, their order and the boundaries."""

    def test_one_member_in_each_segment(self):
        rows = MemberSegmenter().segment(MEMBERS, END)
        self.assertEqual([row["segment"] for row in rows], ["Regulars", "Big-basket", "Occasional", "Lapsed",
                                                            "One-visit"])
        self.assertEqual([row["days_since"] for row in rows], [30, 60, 184, 365, 0])

    def test_rule_order_decides_overlaps(self):
        segmenter = MemberSegmenter()
        self.assertEqual(segmenter.segment_of(1, 500, 9.0), "One-visit")  # one trip beats everything
        self.assertEqual(segmenter.segment_of(20, 400, 2.0), "Lapsed")    # a lapsed regular is lapsed
        self.assertEqual(segmenter.segment_of(6, 10, 9.0), "Regulars")    # a regular with big baskets is a regular

    def test_boundaries(self):
        segmenter = MemberSegmenter()
        self.assertEqual(segmenter.segment_of(6, 364, 2.0), "Regulars")
        self.assertEqual(segmenter.segment_of(5, 364, 2.0), "Occasional")
        self.assertEqual(segmenter.segment_of(2, 365, 2.0), "Lapsed")
        self.assertEqual(segmenter.segment_of(2, 0, 3.5), "Big-basket")
        self.assertEqual(segmenter.segment_of(2, 0, 3.49), "Occasional")

    def test_changed_thresholds(self):
        rows = MemberSegmenter(regular_trips=3, lapsed_days=100, big_basket=5).segment(MEMBERS, END)
        self.assertEqual([row["segment"] for row in rows], ["Regulars", "Regulars", "Lapsed", "Lapsed", "One-visit"])

    def test_input_is_not_changed(self):
        MemberSegmenter().segment(MEMBERS, END)
        self.assertTrue("segment" not in MEMBERS[0])

    def test_reasons(self):
        segmenter = MemberSegmenter()
        reasons = [segmenter.reason(row) for row in segmenter.segment(MEMBERS, END)]
        self.assertEqual(reasons, ["8 trips (≥ 6) and shopped in the last 365 days.",
                                   "4.0 items per trip (≥ 3.5) with 3 trips (< 6).",
                                   "3 trips (< 6), 2.5 items per trip (< 3.5), shopped in the last 365 days.",
                                   "Last trip 365 days before the period's end (≥ 365).",
                                   "Shopped once in the period."])


class TestProfiles(SegmenterTestCase):
    """Checks the per-segment summary."""

    def test_profiles_worked_by_hand(self):
        segmenter = MemberSegmenter()
        rows = segmenter.profiles(segmenter.segment(MEMBERS + [dict(MEMBERS[0], member=6, trips=4,
                                                                    last_date="2015-12-21")], END))
        regulars = rows[0]  # member 6 has 4 trips, shopped 10 days ago: Occasional, with member 3
        self.assertEqual([row["segment"] for row in rows], list(MemberSegmenter.SEGMENTS))
        self.assertEqual((regulars["members"], regulars["share"], regulars["trip_share"]), (1, 16.7, 28.6))  # 8 of 28 trips
        occasional = rows[2]
        self.assertEqual((occasional["members"], occasional["average_trips"], occasional["average_basket"],
                          occasional["median_days_since"]), (2, 3.5, 2.25, 97.0))  # days 184 and 10

    def test_empty_segment_and_no_members(self):
        segmenter = MemberSegmenter()
        rows = segmenter.profiles(segmenter.segment(MEMBERS[:1], END))
        self.assertEqual((rows[1]["members"], rows[1]["share"], rows[1]["median_days_since"]), (0, 0.0, None))
        self.assertEqual([row["members"] for row in segmenter.profiles([])], [0, 0, 0, 0, 0])

    def test_median(self):
        self.assertEqual(MemberSegmenter().median([3, 1, 2]), 2)
        self.assertEqual(MemberSegmenter().median([4, 1]), 2.5)


class TestInputChecks(SegmenterTestCase):
    """Checks that bad thresholds and figures are refused."""

    def test_bad_thresholds(self):
        self.assert_segment_error(lambda: MemberSegmenter(regular_trips=1), "2 or more trips")
        self.assert_segment_error(lambda: MemberSegmenter(regular_trips=2.5), "2 or more trips")
        self.assert_segment_error(lambda: MemberSegmenter(lapsed_days=0), "1 or more days")
        self.assert_segment_error(lambda: MemberSegmenter(big_basket=1), "more than 1 item")

    def test_bad_figures(self):
        self.assert_segment_error(lambda: MemberSegmenter().segment([{"member": 1}], END), "need trips")
        self.assert_segment_error(lambda: MemberSegmenter().segment(MEMBERS, "31-12-2015"), "YYYY-MM-DD")


if __name__ == "__main__":
    unittest.main()
