import csv
import tempfile
import unittest
from pathlib import Path

from pipeline import DeliveryEvent, WorkItem, load_work_items, reconcile, run


class ReconciliationTests(unittest.TestCase):
    def test_latest_matching_event_controls_each_result(self):
        items = [WorkItem("W-1", "REF-1", "ITEM-A", 2)]
        events = [
            DeliveryEvent("REF-1", "ITEM-A", self.time("2026-01-01T10:00:00"), "IN_TRANSIT", 0),
            DeliveryEvent("REF-1", "ITEM-A", self.time("2026-01-02T10:00:00"), "DELIVERED", 2),
        ]

        self.assertEqual(reconcile(items, events)[0]["status"], "READY")

    def test_missing_and_incomplete_evidence_are_explicit(self):
        items = [
            WorkItem("W-1", "REF-1", "ITEM-A", 2),
            WorkItem("W-2", "REF-2", "ITEM-B", 1),
        ]
        events = [
            DeliveryEvent("REF-1", "ITEM-A", self.time("2026-01-01T10:00:00"), "DELIVERED", 1)
        ]

        rows = reconcile(items, events)

        self.assertEqual(rows[0]["reason"], "DELIVERED_QUANTITY_TOO_LOW")
        self.assertEqual(rows[1]["reason"], "NO_MATCHING_EVENT")

    def test_duplicate_work_item_ids_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "items.csv"
            path.write_text(
                "work_item_id,external_reference,item_code,requested_quantity\n"
                "W-1,REF-1,ITEM-A,1\n"
                "W-1,REF-2,ITEM-B,1\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "duplicate work_item_id"):
                load_work_items(path)

    def test_synthetic_fixtures_produce_a_reviewable_report(self):
        root = Path(__file__).parents[1]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.csv"
            summary = run(
                root / "fixtures" / "work_items.csv",
                root / "fixtures" / "delivery_events.csv",
                output,
            )
            with output.open(newline="", encoding="utf-8") as source:
                rows = list(csv.DictReader(source))

        self.assertEqual(summary, {"READY": 1, "REVIEW": 3})
        self.assertEqual(len(rows), 4)
        self.assertEqual({row["reason"] for row in rows}, {
            "MATCHED_DELIVERY",
            "LATEST_EVENT_IN_TRANSIT",
            "DELIVERED_QUANTITY_TOO_LOW",
            "NO_MATCHING_EVENT",
        })

    @staticmethod
    def time(value):
        from datetime import datetime

        return datetime.fromisoformat(value)


if __name__ == "__main__":
    unittest.main()
