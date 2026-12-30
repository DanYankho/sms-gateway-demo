"""Where finished reports go: a CSV file in the field, memory in the demo."""

from __future__ import annotations

import csv
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Protocol

from .content import REPORT_FIELDS

TIME_FORMAT = "%Y-%m-%d, %H:%M:%S"
CSV_HEADER = ["Phone", "Language", "Group", *REPORT_FIELDS, "Timestamp"]


@dataclass(frozen=True)
class Report:
    phone: str
    lang: str
    group: str
    answers: tuple[str, ...]
    timestamp: float  # epoch seconds

    def to_row(self) -> list[str]:
        padded = list(self.answers) + [""] * (len(REPORT_FIELDS) - len(self.answers))
        stamp = datetime.fromtimestamp(self.timestamp).strftime(TIME_FORMAT)
        return [self.phone, self.lang, self.group, *padded[: len(REPORT_FIELDS)], stamp]


class ReportStore(Protocol):
    def save(self, report: Report) -> None: ...


@dataclass
class MemoryReportStore:
    reports: list[Report] = field(default_factory=list)

    def save(self, report: Report) -> None:
        self.reports.append(report)


class CsvReportStore:
    """Append reports to a CSV file, writing the header the first time."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()

    def save(self, report: Report) -> None:
        with self._lock:
            is_new = not self.path.exists()
            with self.path.open("a", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                if is_new:
                    writer.writerow(CSV_HEADER)
                writer.writerow(report.to_row())
