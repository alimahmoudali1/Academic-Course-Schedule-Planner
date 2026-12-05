"""Shared result types returned by model rules (Design v1.1, "Result types").

These are plain value objects: they hold an answer and never touch the database.
"""
from dataclasses import dataclass, field

# Prerequisite status values (FR-06, SRS v1.1).
NONE_REQUIRED = "NONE_REQUIRED"  # the course has no prerequisites
SATISFIED = "SATISFIED"          # every prerequisite is met
MISSING = "MISSING"              # at least one prerequisite is not met
UNDETERMINED = "UNDETERMINED"    # the student has entered no completed records at all


@dataclass
class PrereqResult:
    """Outcome of PrerequisiteChecker.check (FR-06)."""

    status: str
    missing: list = field(default_factory=list)  # the unmet prerequisite courses

    @property
    def allows_add(self):
        """Only these two statuses let FR-05 add a section; the others block it."""
        return self.status in (NONE_REQUIRED, SATISFIED)


@dataclass
class Conflict:
    """Two sections whose sessions overlap on the same day (FR-07)."""

    section_a: object
    section_b: object
    day: str
    start: object  # datetime.time: where the overlap starts
    end: object    # datetime.time: where the overlap ends


@dataclass
class ValidationResult:
    """Outcome of a model action that can be refused (save, add, update, delete).

    ok is True when the action succeeded; otherwise errors holds every reason.
    """

    ok: bool
    errors: list = field(default_factory=list)
