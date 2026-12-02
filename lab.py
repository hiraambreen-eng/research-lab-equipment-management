"""SQLite schema and application services."""

import csv
import math
import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import date, timedelta
from pathlib import Path

EQUIPMENT_FIELDS = ("manufacturer", "model", "serial_number", "location", "acquired",
                    "condition", "calibration_due", "notes", "out_of_service")
RESEARCHER_FIELDS = ("code", "department", "research_group", "role")
REPORTS = {
    "equipment": "Equipment inventory", "current_loans": "Current equipment loans",
    "loans": "Complete issue/return history", "overdue_loans": "Overdue loans",
    "maintenance": "Maintenance history", "calibration": "Upcoming calibration",
    "researchers": "Researchers",
}
EXTENSIONS = {
    "equipment": dict.fromkeys((*EQUIPMENT_FIELDS, "created_at", "updated_at"), "TEXT"),
    "researchers": dict.fromkeys(RESEARCHER_FIELDS, "TEXT"),
    "loans": {"issue_condition": "TEXT", "return_condition": "TEXT"},
    "maintenance": {"scheduled": "TEXT", "outcome": "TEXT", "provider": "TEXT",
                    "cost": "REAL CHECK(cost >= 0)", "next_calibration": "TEXT"},
}
EXTENSIONS["equipment"]["out_of_service"] = "INTEGER NOT NULL DEFAULT 0 CHECK(out_of_service IN (0,1))"

SCHEMA = """
CREATE TABLE IF NOT EXISTS equipment (
    id INTEGER PRIMARY KEY, tag TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL, category TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1))
);
CREATE TABLE IF NOT EXISTS researchers (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    archived INTEGER NOT NULL DEFAULT 0 CHECK(archived IN (0,1))
);
CREATE TABLE IF NOT EXISTS loans (
    id INTEGER PRIMARY KEY, equipment_id INTEGER NOT NULL REFERENCES equipment(id),
    researcher_id INTEGER NOT NULL REFERENCES researchers(id),
    issued TEXT NOT NULL, due TEXT NOT NULL CHECK(due >= issued),
    returned TEXT CHECK(returned >= issued)
);
CREATE UNIQUE INDEX IF NOT EXISTS open_loan ON loans(equipment_id) WHERE returned IS NULL;
CREATE INDEX IF NOT EXISTS borrower ON loans(researcher_id, returned);
CREATE TABLE IF NOT EXISTS maintenance (
    id INTEGER PRIMARY KEY, equipment_id INTEGER NOT NULL REFERENCES equipment(id),
    kind TEXT NOT NULL CHECK(kind IN ('Maintenance','Calibration')),
    notes TEXT NOT NULL, started TEXT NOT NULL,
    completed TEXT CHECK(completed >= started)
);
CREATE UNIQUE INDEX IF NOT EXISTS open_service ON maintenance(equipment_id) WHERE completed IS NULL;
CREATE VIEW IF NOT EXISTS inventory AS
SELECT e.*, CASE
    WHEN archived THEN 'Archived'
    WHEN EXISTS(SELECT 1 FROM loans l WHERE l.equipment_id=e.id AND returned IS NULL) THEN 'On loan'
    WHEN EXISTS(SELECT 1 FROM maintenance m WHERE m.equipment_id=e.id AND completed IS NULL) THEN 'In service'
    ELSE 'Available' END AS status
FROM equipment e;
"""


class Lab:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self.connect()) as db:
            db.executescript(SCHEMA)
        with self.write() as db:
            changed = False
            for table, fields in EXTENSIONS.items():
                existing = {row["name"] for row in db.execute(f"PRAGMA table_info({table})")}
                for name, definition in fields.items():
                    if name not in existing:
                        db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")
                        changed = True
            if changed:
                db.execute("DROP VIEW inventory")
                view = SCHEMA[SCHEMA.index("CREATE VIEW"):]
                db.execute(view.replace("ELSE 'Available'", "WHEN out_of_service THEN 'Out of service' ELSE 'Available'"))
                db.execute("UPDATE researchers SET code=printf('LEGACY-%04d',id) WHERE code IS NULL")
                db.execute("CREATE UNIQUE INDEX IF NOT EXISTS researcher_code ON researchers(code COLLATE NOCASE)")

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        return db

    @contextmanager
    def write(self):
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
            except sqlite3.IntegrityError as exc:
                raise ValueError(f"Database constraint rejected the change ({exc}).") from exc

    @staticmethod
    def required(value):
        value = value.strip()
        if not value:
            raise ValueError("Complete all fields.")
        return value

    @staticmethod
    def day(value):
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
                raise ValueError
            return date.fromisoformat(value).isoformat()
        except ValueError as exc:
            raise ValueError("Enter a valid date in YYYY-MM-DD format.") from exc

    @staticmethod
    def record(db, table, key):
        row = db.execute(f"SELECT * FROM {table} WHERE id=?", (key,)).fetchone()
        if row is None:
            raise ValueError("Select an existing record.")
        return row

    def equipment(self, tag, name, category, key=None, **details):
        values = tuple(map(self.required, (tag, name, category)))
        with self.write() as db:
            if key is None:
                key = db.execute("""INSERT INTO equipment(tag,name,category,created_at,updated_at)
                    VALUES(?,?,?,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)""", values).lastrowid
            current = self.record(db, "inventory", key)
            if details.get("out_of_service") and current["status"] in ("On loan", "In service"):
                raise ValueError("Close the active loan or service first.")
            if "out_of_service" in details and details["out_of_service"] not in (0, 1):
                raise ValueError("Choose a valid operational status.")
            for field in ("acquired", "calibration_due"):
                if field in details:
                    details[field] = self.day(details[field]) if details[field] else None
            self.details(db, "equipment", key, EQUIPMENT_FIELDS, details)
            db.execute("UPDATE equipment SET tag=?,name=?,category=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (*values, key))
            return key

    @staticmethod
    def details(db, table, key, allowed, values):
        fields = [field for field in allowed if field in values]
        if fields:
            columns = ",".join(f"{field}=?" for field in fields)
            db.execute(f"UPDATE {table} SET {columns} WHERE id=?", (*[values[field] for field in fields], key))

    def researcher(self, name, email, key=None, **details):
        name, email = map(self.required, (name, email))
        local, sep, domain = email.partition("@")
        if not (local and sep and "." in domain and all(domain.split("."))) or "@" in domain or any(c.isspace() for c in email):
            raise ValueError("Enter a valid email address.")
        with self.write() as db:
            if key is None:
                key = db.execute("INSERT INTO researchers(name,email) VALUES(?,?)", (name, email)).lastrowid
                details.setdefault("code", f"R-{key:04d}")
            self.record(db, "researchers", key)
            if "code" in details:
                details["code"] = self.required(details["code"])
            self.details(db, "researchers", key, RESEARCHER_FIELDS, details)
            db.execute("UPDATE researchers SET name=?,email=? WHERE id=?", (name, email, key))
            return key

    def archive(self, entity, key):
        with self.write() as db:
            if entity == "equipment":
                if self.record(db, "inventory", key)["status"] in ("On loan", "In service"):
                    raise ValueError("Close the current loan or service before archiving.")
                db.execute("UPDATE equipment SET archived=1,updated_at=CURRENT_TIMESTAMP WHERE id=?", (key,))
            elif entity == "researchers":
                self.record(db, "researchers", key)
                if db.execute("SELECT 1 FROM loans WHERE researcher_id=? AND returned IS NULL", (key,)).fetchone():
                    raise ValueError("Return all outstanding loans before archiving.")
                db.execute("UPDATE researchers SET archived=1 WHERE id=?", (key,))
            else:
                raise ValueError("Unknown record type.")

    def reactivate_researcher(self, key):
        with self.write() as db:
            self.record(db, "researchers", key)
            db.execute("UPDATE researchers SET archived=0 WHERE id=?", (key,))

    def issue(self, equipment, researcher, due, issue_condition=None):
        today, due = date.today().isoformat(), self.day(due)
        if due < today:
            raise ValueError("Due date must be today or later.")
        with self.write() as db:
            if self.record(db, "inventory", equipment)["status"] != "Available":
                raise ValueError("Equipment is unavailable.")
            if self.record(db, "researchers", researcher)["archived"]:
                raise ValueError("Researcher is archived.")
            return db.execute("INSERT INTO loans(equipment_id,researcher_id,issued,due,issue_condition) VALUES(?,?,?,?,?)",
                              (equipment, researcher, today, due, issue_condition)).lastrowid

    def start_service(self, equipment, kind, notes, scheduled=None, provider=None, cost=None):
        if kind not in ("Maintenance", "Calibration"):
            raise ValueError("Choose Maintenance or Calibration.")
        with self.write() as db:
            if self.record(db, "inventory", equipment)["status"] not in ("Available", "Out of service"):
                raise ValueError("Equipment is unavailable.")
            scheduled = self.day(scheduled) if scheduled else date.today().isoformat()
            if cost not in ("", None):
                cost = float(cost)
                if not math.isfinite(cost) or cost < 0:
                    raise ValueError("Cost must be a finite nonnegative number.")
            else:
                cost = None
            return db.execute("""INSERT INTO maintenance(equipment_id,kind,notes,started,scheduled,provider,cost)
                              VALUES(?,?,?,?,?,?,?)""",
                              (equipment, kind, self.required(notes), date.today().isoformat(),
                               scheduled, provider, cost)).lastrowid

    def finish(self, entity, key, condition=None, next_calibration=None):
        updates = {
            "loans": "UPDATE loans SET returned=?,return_condition=? WHERE id=? AND returned IS NULL",
            "maintenance": "UPDATE maintenance SET completed=?,outcome=? WHERE id=? AND completed IS NULL",
        }
        today = date.today().isoformat()
        with self.write() as db:
            if not db.execute(updates[entity], (today, condition, key)).rowcount:
                raise ValueError("Select an open record.")
            if entity == "maintenance" and next_calibration:
                due = self.day(next_calibration)
                if due < today:
                    raise ValueError("Next calibration cannot precede completion.")
                equipment = self.record(db, entity, key)["equipment_id"]
                db.execute("UPDATE maintenance SET next_calibration=? WHERE id=?", (due, key))
                db.execute("UPDATE equipment SET calibration_due=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (due, equipment))

    def report(self, entity, search="", status=""):
        today = date.today().isoformat()
        queries = {
            "equipment": """SELECT * FROM inventory WHERE
                (instr(lower(tag),lower(?)) OR instr(lower(name),lower(?)) OR instr(lower(category),lower(?)))
                AND (?='' OR status=?) ORDER BY id""",
            "researchers": """SELECT * FROM researchers WHERE instr(lower(name || ' ' || email || ' ' ||
                coalesce(code,'') || ' ' || coalesce(department,'') || ' ' || coalesce(research_group,'')),lower(?)) ORDER BY id""",
            "loans": """SELECT l.id,e.tag,r.name AS researcher,l.issued,l.due,l.returned,l.issue_condition,l.return_condition,
                CASE WHEN returned IS NOT NULL THEN 'Returned' WHEN due<? THEN 'Overdue' ELSE 'Current' END AS status
                FROM loans l JOIN equipment e ON e.id=l.equipment_id
                JOIN researchers r ON r.id=l.researcher_id {filter} ORDER BY l.id""",
            "maintenance": """SELECT m.id,e.tag,m.kind,m.notes,m.started,m.completed,
                m.scheduled,m.outcome,m.provider,m.cost,m.next_calibration,
                CASE WHEN completed IS NULL THEN 'Active' ELSE 'Completed' END AS status
                FROM maintenance m JOIN equipment e ON e.id=m.equipment_id ORDER BY m.id""",
            "calibration": """SELECT id,tag,name,location,calibration_due,status FROM inventory
                WHERE NOT archived AND calibration_due BETWEEN ? AND ? ORDER BY calibration_due,id""",
        }
        loan_query = queries["loans"]
        for name, clause in (("loans", ""), ("current_loans", "WHERE returned IS NULL"),
                             ("overdue_loans", "WHERE returned IS NULL AND due<?")):
            queries[name] = loan_query.format(filter=clause)
        params = {"equipment": (search, search, search, status, status), "loans": (today,),
                  "current_loans": (today,), "overdue_loans": (today, today), "researchers": (search,),
                  "calibration": (today, (date.today() + timedelta(days=30)).isoformat())}
        with closing(self.connect()) as db:
            cursor = db.execute(queries[entity], params.get(entity, ()))
            return [col[0] for col in cursor.description], cursor.fetchall()

    def dashboard(self):
        with closing(self.connect()) as db:
            rows = db.execute("SELECT status,count(*) FROM inventory GROUP BY status")
            counts = dict.fromkeys(("Available", "On loan", "In service", "Archived"), 0)
            counts.update(dict(rows))
            counts["Overdue"] = db.execute("SELECT count(*) FROM loans WHERE returned IS NULL AND due<?",
                                           (date.today().isoformat(),)).fetchone()[0]
            return counts

    def recent_activity(self):
        with closing(self.connect()) as db:
            return db.execute("""SELECT day, event, tag FROM (
                SELECT issued AS day,'Issued' AS event,e.tag FROM loans JOIN equipment e ON e.id=equipment_id
                UNION ALL SELECT returned,'Returned',e.tag FROM loans JOIN equipment e ON e.id=equipment_id
                UNION ALL SELECT started,'Service started',e.tag FROM maintenance JOIN equipment e ON e.id=equipment_id
                UNION ALL SELECT completed,'Service completed',e.tag FROM maintenance JOIN equipment e ON e.id=equipment_id
                ) WHERE day IS NOT NULL ORDER BY day DESC,event,tag LIMIT 8""").fetchall()

    def export(self, entity, path):
        if Path(path).resolve() == self.path.resolve():
            raise ValueError("Select a separate CSV destination.")
        headers, rows = self.report(entity)
        with open(path, "w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.writer(stream)
            writer.writerow(headers)
            writer.writerows(
                ["'" + cell if isinstance(cell, str) and
                 (cell.startswith(("\t", "\r", "\n")) or cell.lstrip().startswith(("=", "+", "-", "@", "＝", "＋", "－", "＠")))
                 else cell for cell in row] for row in rows
            )

    def backup(self, path):
        with open(path, "xb"):
            pass
        try:
            with closing(self.connect()) as source, closing(sqlite3.connect(path)) as target:
                source.backup(target)
                if target.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("Backup integrity check failed.")
        except Exception:
            Path(path).unlink(missing_ok=True)
            raise

    def seed(self, reference):
        """Populate an empty database using a supplied reference date."""
        with self.write() as db:
            if any(db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone()
                   for table in ("equipment", "researchers", "loans", "maintenance")):
                raise ValueError("Demo initialization requires an empty database.")
            db.executemany("INSERT INTO equipment(id,tag,name,category,archived) VALUES(?,?,?,?,?)",
                           [(n, f"DEMO-{n:03}", f"{kind} {n}", kind, int(n == 12))
                            for n, kind in enumerate(("Microscope", "Balance", "Centrifuge") * 4, 1)])
            db.executemany("INSERT INTO researchers(id,name,email,archived,code) VALUES(?,?,?,0,?)",
                           [(n, f"Demo Researcher {n}", f"demo{n}@example.invalid", f"DEMO-R{n:03}") for n in range(1, 7)])
            started = (reference - timedelta(days=14)).isoformat()
            before = (reference - timedelta(days=2)).isoformat()
            after = (reference + timedelta(days=7)).isoformat()
            db.executemany("INSERT INTO loans(id,equipment_id,researcher_id,issued,due,returned) VALUES(?,?,?,?,?,?)",
                           [(1, 1, 1, started, before, None), (2, 2, 2, started, after, None),
                            (3, 3, 3, started, before, before)])
            db.executemany("INSERT INTO maintenance(id,equipment_id,kind,notes,started,completed) VALUES(?,?,?,?,?,?)",
                           [(1, 4, "Maintenance", "Synthetic inspection", started, None),
                            (2, 5, "Calibration", "Synthetic calibration", started, before)])

    def seed_expanded(self, reference):
        def day(offset):
            return (reference + timedelta(days=offset)).isoformat()

        with self.write() as db:
            if any(db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() for table in EXTENSIONS):
                raise ValueError("Expanded demo initialization requires an empty database.")
            db.executemany("""INSERT INTO equipment(id,tag,name,category,manufacturer,model,serial_number,
                location,acquired,condition,calibration_due,notes,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                [(n, f"QA-{n:03}", f"Demo Instrument {n}", ("Optics", "Measurement")[n % 2],
                  "Fictional Instruments", f"Model {n % 5}", f"SYN-{n:05}", f"Demo Lab {n % 4 + 1}",
                  day(-120), "Good", day(n) if n <= 10 else None, "Synthetic record",
                  day(-120) + " 00:00:00", day(-120) + " 00:00:00") for n in range(1, 51)])
            db.executemany("""INSERT INTO researchers(id,name,email,code,department,research_group,role)
                VALUES(?,?,?,?,?,?,?)""",
                [(n, f"Fictional Researcher {n}", f"fictional{n}@example.invalid", f"QA-R{n:03}",
                  "Demo Science", f"Synthetic Group {n % 4 + 1}", "Researcher") for n in range(1, 21)])
            db.executemany("""INSERT INTO loans(equipment_id,researcher_id,issued,due,returned,
                issue_condition,return_condition) VALUES(?,?,?,?,?,?,?)""",
                [(n, n, day(-12), day(-2 if n <= 4 else 8), None, "Good", None) for n in range(1, 13)]
                + [(n, (n - 1) % 20 + 1, day(-70), day(-60), day(-61), "Good", "Good")
                   for n in range(1, 21)])
            db.executemany("""INSERT INTO maintenance(equipment_id,kind,notes,started,scheduled,
                completed,outcome,provider,cost) VALUES(?,?,?,?,?,?,?,?,?)""",
                [(n, "Maintenance", "Synthetic inspection", day(-5), day(-6),
                  None, None, "Fictional Service", None) for n in range(13, 19)]
                + [(n, "Calibration", "Synthetic calibration", day(-90), day(-90), day(-89),
                    "Passed", "Fictional Service", 25) for n in range(1, 9)])
