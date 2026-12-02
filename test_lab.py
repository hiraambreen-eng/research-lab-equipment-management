import csv
import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from lab import REPORTS, SCHEMA, Lab


class LabTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name)
        self.lab = Lab(self.path / "lab.sqlite3")
        self.today = date.today()
        self.lab.seed(self.today)

    def test_seed_counts(self):
        for table, count in zip(("equipment", "researchers", "loans", "maintenance"), (12, 6, 3, 2)):
            self.assertEqual(len(self.lab.report(table)[1]), count)
        self.assertEqual(self.lab.dashboard(), {"Available": 8, "On loan": 2, "In service": 1,
                                                "Archived": 1, "Overdue": 1})
        with self.assertRaises(ValueError):
            self.lab.seed(self.today)

    def test_equipment_edit_search_archive_and_persistence(self):
        key = self.lab.equipment("QA-001", "Test scale", "Scale")
        self.lab.equipment("QA-002", "Edited scale", "Scale", key)
        self.assertEqual(self.lab.report("equipment", "qa-002", "Available")[1][0]["id"], key)
        self.lab.archive("equipment", key)
        self.assertEqual(Lab(self.lab.path).report("equipment", "QA-002")[1][0]["status"], "Archived")

    def test_validation(self):
        for operation in (
            lambda: self.lab.equipment("", "Name", "Category"),
            lambda: self.lab.equipment("demo-001", "Name", "Category"),
            lambda: self.lab.researcher("Name", "invalid"),
            lambda: self.lab.researcher("Name", "DEMO1@example.invalid"),
            lambda: self.lab.issue(6, 1, "not-a-date"),
            lambda: self.lab.issue(6, 1, (self.today - timedelta(days=1)).isoformat()),
            lambda: self.lab.start_service(6, "Other", "test"),
        ):
            with self.subTest(operation=operation), self.assertRaises(ValueError):
                operation()
        self.assertEqual(self.lab.dashboard()["Available"], 8)

    def test_issue_return_and_history(self):
        key = self.lab.issue(6, 1, self.today.isoformat())
        for operation in (lambda: self.lab.issue(6, 2, self.today.isoformat()),
                          lambda: self.lab.start_service(6, "Calibration", "Test"),
                          lambda: self.lab.archive("equipment", 6)):
            with self.assertRaises(ValueError):
                operation()
        self.lab.finish("loans", key)
        with self.assertRaises(ValueError):
            self.lab.finish("loans", key)
        self.assertEqual(self.lab.report("loans")[1][-1]["status"], "Returned")
        self.assertEqual(self.lab.dashboard()["Available"], 8)

    def test_service_lifecycle(self):
        key = self.lab.start_service(6, "Calibration", "Check")
        with self.assertRaises(ValueError):
            self.lab.issue(6, 1, self.today.isoformat())
        with self.assertRaises(ValueError):
            self.lab.start_service(6, "Maintenance", "Check")
        self.lab.finish("maintenance", key)
        self.assertEqual(self.lab.report("maintenance")[1][-1]["status"], "Completed")
        self.lab.issue(6, 1, self.today.isoformat())

    def test_researcher_management(self):
        key = self.lab.researcher("QA researcher", "qa@example.invalid")
        self.lab.researcher("Edited QA", "edited@example.invalid", key)
        self.assertEqual(self.lab.report("researchers")[1][-1]["name"], "Edited QA")
        with self.assertRaises(ValueError):
            self.lab.archive("researchers", 1)
        self.lab.archive("researchers", key)
        with self.assertRaises(ValueError):
            self.lab.issue(6, key, self.today.isoformat())

    def test_concurrent_issue(self):
        def issue(researcher):
            try:
                return self.lab.issue(6, researcher, self.today.isoformat())
            except ValueError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(key is not None for key in pool.map(issue, (1, 2))), 1)

    def test_reports(self):
        for table in ("equipment", "researchers", "loans", "maintenance"):
            path = self.path / f"{table}.csv"
            self.lab.export(table, path)
            headers, rows = self.lab.report(table)
            with path.open(newline="", encoding="utf-8-sig") as stream:
                self.assertEqual(list(csv.reader(stream)), [headers] + [
                    ["" if cell is None else str(cell) for cell in row] for row in rows])

    def test_backup_and_integrity(self):
        path = self.path / "backup.sqlite3"
        self.lab.backup(path)
        with self.assertRaises(FileExistsError):
            self.lab.backup(path)
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
            self.assertEqual(db.execute("SELECT count(*) FROM equipment").fetchone()[0], 12)

    def test_foreign_key_rollback(self):
        with self.assertRaises(ValueError):
            with self.lab.write() as db:
                db.execute("UPDATE equipment SET name='Changed' WHERE id=1")
                db.execute("UPDATE loans SET researcher_id=999 WHERE id=1")
        self.assertNotEqual(self.lab.report("equipment")[1][0]["name"], "Changed")

    def test_legacy_migration_preserves_records(self):
        path = self.path / "legacy.sqlite3"
        with closing(sqlite3.connect(path)) as db, db:
            db.executescript(SCHEMA)
            self.assertNotIn("code", [row[1] for row in db.execute("PRAGMA table_info(researchers)")])
            db.execute("INSERT INTO equipment VALUES(1,'OLD','Legacy equipment','Scale',0)")
            db.execute("INSERT INTO researchers VALUES(1,'Legacy researcher','legacy@example.invalid',0)")
            db.execute("INSERT INTO loans VALUES(1,1,1,'2026-01-01','2026-01-02',NULL)")
        for _ in range(2):
            reopened = Lab(path)
            self.assertEqual(reopened.report("equipment")[1][0]["status"], "On loan")
            self.assertEqual(reopened.report("researchers")[1][0]["code"], "LEGACY-0001")
            self.assertEqual(reopened.report("loans")[1][0]["issued"], "2026-01-01")
            with closing(reopened.connect()) as db:
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_researcher_codes_search_and_reactivation(self):
        key = self.lab.researcher("QA Person", "phase2@example.invalid", code="R-QA", department="Demo physics")
        with self.assertRaises(ValueError):
            self.lab.researcher("Duplicate", "duplicate@example.invalid", code="r-qa")
        self.assertEqual(self.lab.report("researchers", "physics")[1][0]["id"], key)
        self.lab.archive("researchers", key)
        with self.assertRaises(ValueError):
            self.lab.issue(6, key, self.today.isoformat())
        self.lab.reactivate_researcher(key)
        self.lab.issue(6, key, self.today.isoformat())

    def test_equipment_details_and_unavailable_states(self):
        with self.assertRaises(ValueError):
            self.lab.equipment("INVALID", "Test", "Scale", acquired="20261202")
        self.assertFalse(self.lab.report("equipment", "INVALID")[1])
        key = self.lab.equipment("DETAILS", "Test", "Scale", manufacturer="Demo maker", out_of_service=1)
        row = self.lab.report("equipment", "details", "Out of service")[1][0]
        self.assertEqual(row["manufacturer"], "Demo maker")
        self.assertTrue(row["created_at"])
        for item in (key, 12):
            with self.assertRaises(ValueError):
                self.lab.issue(item, 1, self.today.isoformat())
        service = self.lab.start_service(key, "Maintenance", "Test")
        self.lab.finish("maintenance", service, "Inspected")
        self.assertEqual(self.lab.report("equipment", "details")[1][0]["status"], "Out of service")

    def test_conditions_and_calibration_rollback(self):
        loan = self.lab.issue(6, 1, self.today.isoformat(), "Working")
        self.lab.finish("loans", loan, "Intact")
        self.assertEqual(tuple(self.lab.report("loans")[1][-1])[6:8], ("Working", "Intact"))
        service = self.lab.start_service(6, "Calibration", "Test", self.today.isoformat(), "Demo provider", "2.50")
        with self.assertRaises(ValueError):
            self.lab.finish("maintenance", service, "Passed", "1900-01-01")
        self.assertEqual(self.lab.report("maintenance")[1][-1]["status"], "Active")
        due = (self.today + timedelta(days=30)).isoformat()
        self.lab.finish("maintenance", service, "Passed", due)
        self.assertEqual(self.lab.report("calibration")[1][0]["calibration_due"], due)
        self.lab.equipment("NEXT", "Outside window", "Test", calibration_due=(self.today + timedelta(days=31)).isoformat())
        self.assertEqual(len(self.lab.report("calibration")[1]), 1)

    def test_expanded_counts_and_calibration_reports(self):
        demo = Lab(self.path / "expanded.sqlite3")
        demo.seed_expanded(self.today)
        self.assertEqual({table: len(demo.report(table)[1]) for table in REPORTS},
                         {"equipment": 50, "researchers": 20, "loans": 32, "maintenance": 14,
                          "current_loans": 12, "overdue_loans": 4, "calibration": 10})
        self.assertEqual(demo.dashboard(), {"Available": 32, "On loan": 12, "In service": 6,
                                           "Archived": 0, "Overdue": 4})
        with self.assertRaises(ValueError):
            demo.seed_expanded(self.today)
        self.assertEqual(len(demo.recent_activity()), 8)
        for table in REPORTS:
            path = self.path / f"{table}.csv"
            demo.export(table, path)
            headers, rows = demo.report(table)
            with path.open(newline="", encoding="utf-8-sig") as stream:
                self.assertEqual(list(csv.reader(stream)), [headers] + [
                    ["" if cell is None else str(cell) for cell in row] for row in rows])

    def test_csv_formula_injection(self):
        self.lab.equipment("CSV-QA", "=SUM(1,2)", "Test", manufacturer="  +17", model="@SUM(3)",
                           serial_number="-2", location="\ttext", notes='comma, quote " and newline\n')
        path = self.path / "equipment.csv"
        self.lab.export("equipment", path)
        with path.open(newline="", encoding="utf-8-sig") as stream:
            row = list(csv.DictReader(stream))[-1]
        for key, value in {"name": "=SUM(1,2)", "manufacturer": "  +17", "model": "@SUM(3)",
                           "serial_number": "-2", "location": "\ttext"}.items():
            self.assertEqual(row[key], "'" + value)
        self.assertEqual(row["notes"], 'comma, quote " and newline\n')


if __name__ == "__main__":
    unittest.main()
