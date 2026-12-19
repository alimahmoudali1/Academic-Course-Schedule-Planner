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
class PrereqProgress:
    """FR-14: each prerequisite with met True/False (None when it can't be checked yet),
    plus the overall FR-06 status. Read-only: building it never changes a plan."""

    status: str
    items: list = field(default_factory=list)  # [(prerequisite Course, met)]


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


@dataclass
class PlanSummary:
    """Read-only summary of a semester plan (FR-20, SD-4). Generating it never changes data."""

    term: object
    sections: list = field(default_factory=list)    # planned sections, by course code
    total_credits: int = 0                          # FR-09
    conflicts: list = field(default_factory=list)   # FR-07, every conflicting pair once

    def is_empty(self):
        return not self.sections

    def has_conflicts(self):
        return bool(self.conflicts)


@dataclass
class CopyResult:
    """Outcome of copying a plan to another term (FR-25).

    plan is the new plan, or None when nothing was created; copied lists the sections
    added to it; skipped lists (label, reason) for every section that couldn't be copied.
    """

    plan: object = None
    copied: list = field(default_factory=list)
    skipped: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    @property
    def ok(self):
        return self.plan is not None
