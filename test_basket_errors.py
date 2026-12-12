"""Unit tests for BasketSystemError. Run from the project folder: python -m unittest test_basket_errors -v"""

import unittest

from activity_logger import LoggerError
from association_miner import MiningError
from basket_analytics import AnalyticsError
from basket_date_tree import DateTreeError
from basket_errors import BasketSystemError
from basket_repository import BasketRepository, RepositoryError
from co_occurrence_graph import GraphError
from data_loader import DataLoadError
from database_manager import DatabaseError, DatabaseManager
from member_segmenter import SegmentError
from name_matcher import MatchError
from query_library import QueryError
from recommendation_evaluator import EvaluationError
from report_exporter import ExportError
from scale_tester import ScaleError
from settings import SettingsError
from visualisation_service import VisualisationError

ERROR_CLASSES = (AnalyticsError, DatabaseError, DataLoadError, DateTreeError, EvaluationError, ExportError, GraphError, LoggerError,
                 MatchError, MiningError, QueryError, RepositoryError, ScaleError, SegmentError, SettingsError, VisualisationError)


class TestBasketSystemError(unittest.TestCase):
    """Checks that every user-facing error is a BasketSystemError, so one `except` catches them all."""

    def test_every_error_class_is_a_child(self):
        for error_class in ERROR_CLASSES:
            self.assertTrue(issubclass(error_class, BasketSystemError), error_class.__name__)

    def test_children_are_still_different_kinds(self):
        self.assertTrue(not issubclass(RepositoryError, GraphError) and not issubclass(GraphError, RepositoryError))

    def test_real_error_caught_by_the_parent_with_its_message(self):
        database = DatabaseManager(":memory:")
        database.create_tables()
        message, caught_kind = "", None
        try:
            BasketRepository(database).check_member("abc")
        except BasketSystemError as error:
            message = str(error)
            caught_kind = type(error)
        database.close()
        self.assertEqual(caught_kind, RepositoryError)
        self.assertTrue("abc" in message, message)

    def test_programming_errors_are_not_caught(self):
        self.assertTrue(not issubclass(ValueError, BasketSystemError) and not issubclass(KeyError, BasketSystemError))


if __name__ == "__main__":
    unittest.main()
