"""The parent class of every error the system shows to users (requirement R-7, handle invalid inputs)."""


class BasketSystemError(Exception):
    """Parent of every error raised with a plain-English message the user can act on. Each part of the system has
    its own child class (e.g. RepositoryError, GraphError), so a caller can catch one kind of problem, while the
    dashboard catches them all with `except BasketSystemError` — new parts only need a new child class."""
