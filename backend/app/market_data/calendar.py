import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Protocol

from app.market_data.catalog import DATA_DIR


class SessionCalendar(Protocol):
    def issue_for(self, session_date: date) -> str | None:
        """Return a validation code when a date is not covered or not a session."""


@dataclass(frozen=True, slots=True)
class XNYSCalendar:
    coverage_start: date
    coverage_end: date
    sessions: frozenset[date]

    def __post_init__(self) -> None:
        if self.coverage_start > self.coverage_end:
            raise ValueError("XNYS calendar coverage start must not be after end")
        if not self.sessions:
            raise ValueError("XNYS calendar must contain at least one session")
        if any(not self.coverage_start <= session <= self.coverage_end for session in self.sessions):
            raise ValueError("XNYS session falls outside declared calendar coverage")

    def issue_for(self, session_date: date) -> str | None:
        if not self.coverage_start <= session_date <= self.coverage_end:
            return "calendar_out_of_coverage"
        if session_date not in self.sessions:
            return "not_xnys_session"
        return None


def load_demo_calendar(path: Path | None = None) -> XNYSCalendar:
    """Load the explicitly bounded XNYS schedule shipped with the demo data."""
    calendar_path = path or DATA_DIR / "xnys_calendar_demo.json"
    payload = json.loads(calendar_path.read_text(encoding="utf-8"))
    return XNYSCalendar(
        coverage_start=date.fromisoformat(payload["coverage_start"]),
        coverage_end=date.fromisoformat(payload["coverage_end"]),
        sessions=frozenset(date.fromisoformat(value) for value in payload["sessions"]),
    )
