"""Splits a CSV file into good rows and rejected rows. Knows nothing about Azure."""

import csv
import io
from dataclasses import dataclass, field

from ingest.rules import Rule


class BadFile(ValueError):
    """The whole file is unusable, for example because a column is missing."""


@dataclass
class Result:
    good: list[dict] = field(default_factory=list)
    rejected: list[dict] = field(default_factory=list)


class Processor:
    def __init__(self, columns: dict[str, list[Rule]]):
        self.columns = columns

    def run(self, text: str) -> Result:
        reader = csv.DictReader(io.StringIO(text))
        missing = set(self.columns) - set(reader.fieldnames or [])
        if missing:
            raise BadFile(f"missing columns: {', '.join(sorted(missing))}")

        result = Result()
        for row in reader:
            clean = {name: (row[name] or "").strip() for name in self.columns}
            reasons = self._reasons(clean)
            if reasons:
                result.rejected.append({"line": reader.line_num, "reasons": reasons, "row": clean})
            else:
                result.good.append(clean)
        return result

    def _reasons(self, row: dict) -> list[str]:
        found = []
        for name, rules in self.columns.items():
            for rule in rules:
                reason = rule.check(row[name])
                if reason:
                    found.append(f"{name} {reason}")
        return found
