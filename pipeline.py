"""Reconcile synthetic work-item and delivery-event exports."""

from __future__ import annotations

import csv
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable


WORK_ITEM_FIELDS = {
    "work_item_id",
    "external_reference",
    "item_code",
    "requested_quantity",
}
DELIVERY_EVENT_FIELDS = {
    "external_reference",
    "item_code",
    "event_time",
    "event_status",
    "delivered_quantity",
}


@dataclass(frozen=True)
class WorkItem:
    work_item_id: str
    external_reference: str
    item_code: str
    requested_quantity: int

    @property
    def match_key(self) -> tuple[str, str]:
        return (self.external_reference, self.item_code)


@dataclass(frozen=True)
class DeliveryEvent:
    external_reference: str
    item_code: str
    event_time: datetime
    event_status: str
    delivered_quantity: int

    @property
    def match_key(self) -> tuple[str, str]:
        return (self.external_reference, self.item_code)


def _clean(value: str) -> str:
    return " ".join(value.strip().split())


def _identifier(value: str) -> str:
    return _clean(value).upper()


def _positive_integer(value: str, *, field: str, row_number: int) -> int:
    try:
        number = int(_clean(value))
    except ValueError as error:
        raise ValueError(f"row {row_number}: {field} must be an integer") from error
    if number < 0:
        raise ValueError(f"row {row_number}: {field} must not be negative")
    return number


def _read_rows(path: Path, required_fields: set[str]) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as source:
        reader = csv.DictReader(source)
        missing = required_fields.difference(reader.fieldnames or [])
        if missing:
            raise ValueError(f"{path.name}: missing fields: {', '.join(sorted(missing))}")
        return list(reader)


def load_work_items(path: Path) -> list[WorkItem]:
    items = []
    seen_ids = set()
    for row_number, row in enumerate(_read_rows(path, WORK_ITEM_FIELDS), start=2):
        work_item_id = _identifier(row["work_item_id"])
        if work_item_id in seen_ids:
            raise ValueError(f"row {row_number}: duplicate work_item_id {work_item_id}")
        seen_ids.add(work_item_id)
        items.append(
            WorkItem(
                work_item_id=work_item_id,
                external_reference=_identifier(row["external_reference"]),
                item_code=_identifier(row["item_code"]),
                requested_quantity=_positive_integer(
                    row["requested_quantity"],
                    field="requested_quantity",
                    row_number=row_number,
                ),
            )
        )
    return items


def load_delivery_events(path: Path) -> list[DeliveryEvent]:
    events = []
    for row_number, row in enumerate(_read_rows(path, DELIVERY_EVENT_FIELDS), start=2):
        try:
            event_time = datetime.fromisoformat(_clean(row["event_time"]))
        except ValueError as error:
            raise ValueError(f"row {row_number}: event_time must be ISO 8601") from error
        events.append(
            DeliveryEvent(
                external_reference=_identifier(row["external_reference"]),
                item_code=_identifier(row["item_code"]),
                event_time=event_time,
                event_status=_identifier(row["event_status"]),
                delivered_quantity=_positive_integer(
                    row["delivered_quantity"],
                    field="delivered_quantity",
                    row_number=row_number,
                ),
            )
        )
    return events


def reconcile(
    work_items: Iterable[WorkItem], delivery_events: Iterable[DeliveryEvent]
) -> list[dict[str, str]]:
    latest_events: dict[tuple[str, str], DeliveryEvent] = {}
    for event in delivery_events:
        previous = latest_events.get(event.match_key)
        if previous is None or event.event_time > previous.event_time:
            latest_events[event.match_key] = event

    report = []
    for item in work_items:
        event = latest_events.get(item.match_key)
        if event is None:
            status, reason, event_time, delivered_quantity = (
                "REVIEW",
                "NO_MATCHING_EVENT",
                "",
                "",
            )
        elif event.event_status != "DELIVERED":
            status, reason, event_time, delivered_quantity = (
                "REVIEW",
                f"LATEST_EVENT_{event.event_status}",
                event.event_time.isoformat(),
                str(event.delivered_quantity),
            )
        elif event.delivered_quantity < item.requested_quantity:
            status, reason, event_time, delivered_quantity = (
                "REVIEW",
                "DELIVERED_QUANTITY_TOO_LOW",
                event.event_time.isoformat(),
                str(event.delivered_quantity),
            )
        else:
            status, reason, event_time, delivered_quantity = (
                "READY",
                "MATCHED_DELIVERY",
                event.event_time.isoformat(),
                str(event.delivered_quantity),
            )

        report.append(
            {
                "work_item_id": item.work_item_id,
                "status": status,
                "reason": reason,
                "event_time": event_time,
                "requested_quantity": str(item.requested_quantity),
                "delivered_quantity": delivered_quantity,
            }
        )
    return report


def write_report(path: Path, report: list[dict[str, str]]) -> None:
    fieldnames = [
        "work_item_id",
        "status",
        "reason",
        "event_time",
        "requested_quantity",
        "delivered_quantity",
    ]
    with path.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(destination, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(report)


def run(work_items_path: Path, events_path: Path, output_path: Path) -> Counter[str]:
    report = reconcile(load_work_items(work_items_path), load_delivery_events(events_path))
    write_report(output_path, report)
    return Counter(row["status"] for row in report)


def main(arguments: list[str]) -> int:
    if len(arguments) != 3:
        print("usage: pipeline.py WORK_ITEMS DELIVERY_EVENTS OUTPUT", file=sys.stderr)
        return 2
    summary = run(*(Path(argument) for argument in arguments))
    print(f"ready={summary['READY']} review={summary['REVIEW']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
