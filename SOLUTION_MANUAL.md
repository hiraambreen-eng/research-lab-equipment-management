# Solution manual

## Database and services

```mermaid
erDiagram
    EQUIPMENT ||--o{ LOANS : "is issued in"
    RESEARCHERS ||--o{ LOANS : "borrows through"
    EQUIPMENT ||--o{ MAINTENANCE : "receives"
    EQUIPMENT {
        integer id PK
        text tag UK
        text name
        text category
        integer archived
        text manufacturer
        text model
        text serial_number
        text location
        text acquired
        text condition
        text calibration_due
        text notes
        integer out_of_service
        text created_at
        text updated_at
    }
    RESEARCHERS {
        integer id PK
        text name
        text email UK
        integer archived
        text code UK
        text department
        text research_group
        text role
    }
    LOANS {
        integer id PK
        integer equipment_id FK
        integer researcher_id FK
        text issued
        text due
        text returned
        text issue_condition
        text return_condition
    }
    MAINTENANCE {
        integer id PK
        integer equipment_id FK
        text kind
        text notes
        text started
        text completed
        text scheduled
        text outcome
        text provider
        real cost
        text next_calibration
    }
```

- `Lab.connect` enables SQLite foreign keys per connection. `Lab.write` starts an immediate transaction before checking availability and commits on success or rolls back on error. SQL values use bound parameters. Table names in internal calls come from fixed code.
- `equipment` and `researcher` insert or update validated records. Tags and emails are unique case-insensitively. `archive` sets a flag and retains related loan and maintenance history. An open loan or service prevents equipment archival, and an open loan prevents researcher archival.
- `issue` requires available equipment, an active researcher, and a due date at least as late as today. `start_service` requires available equipment, a valid service type, and notes. Partial unique indexes permit at most one open loan and one open service per item. Both operations check the inventory view under the same write lock to prevent cross-operation overlap. `finish` stamps today's date onto the selected open loan or service record.
- `report` queries the inventory view with literal case-insensitive search and status filtering, lists researchers, and joins loan and service history with related records. Any open loan with a due date before today is overdue. `dashboard` queries the status counts and overdue count.
- `export` writes UTF-8 CSV with a header. `backup` uses SQLite's backup API and verifies integrity. It requires a new destination path. `seed` inserts the demo records in one transaction and rejects a nonempty database.
- `app.py` provides the command-line entry point and the seven Tkinter screens. `App.show` builds each screen, `form` collects input, `perform` runs service operations and handles errors, and `save_file` routes export and backup requests to the selected path.
- `test_lab.py` uses a newly seeded temporary database for every test. Run it using the command in the [README](README.md).

## How a change moves through the application

`App` is a Python class that owns the widgets and holds a reference to a `Lab` object. `Lab` is a class that opens the database and applies business rules. This keeps submission and navigation code in `app.py` and database work in `lab.py`. The schema and rules use the same transactions and share a small module.

A `Frame` groups widgets. A `Button` runs its Python callback when clicked. A `Treeview` shows records and stores their database IDs for selection. A `Scrollbar` controls the visible portion of a table. An `Entry` takes free text, and a readonly `Combobox` selects an allowed value. Forms open in a modal `Toplevel` window. `StringVar` values feed the form and refresh the table when a search or filter value changes. Tk's event loop dispatches these actions.

The dashboard reads counts when the screen opens and uses those results for its KPI cards and proportional `Canvas` chart. The chart redraws when its width changes. Tables use alternating row backgrounds and status colors. Long result sets and additional columns are accessible through the scrollbars.

For equipment registration, the Save callback reads the widgets and calls `Lab.equipment`. SQLite `INSERT` creates the record. A `SELECT` reads it, and an `UPDATE` changes fields or sets the archive flag. This implements create, read, update and logical removal while keeping references and history intact. `JOIN` retrieves the equipment and researcher attached to each loan. A unique index rejects two asset tags or researcher codes that differ only by case. A foreign key rejects a loan with an unknown equipment or researcher ID.

When two users try to issue the same item, `BEGIN IMMEDIATE` lets only one writer check and change the state at a time. If validation or a database constraint fails, the transaction rolls back. Calibration completion uses the same transaction to update the service record and the equipment due date. The inventory view derives the displayed status, including Out of service. An item marked Out of service can enter maintenance and returns to Out of service on completion unless its operational flag has been cleared.

Dates use `YYYY-MM-DD`. The app records issue, return, service start, and completion using the local day. The upcoming calibration report includes today through 30 days from today and excludes archived equipment. The dashboard lists the latest eight loan and service events. Legacy records can have blank metadata and timestamps because the earlier schema did not capture them.

The Reports screen runs seven SQL queries, then Python's `csv.writer` writes headers and rows and quotes fields as needed. Formula-like strings receive a leading apostrophe before serialization. The Backup screen creates a new destination exclusively and copies a consistent snapshot through SQLite's backup API.

## Manual desktop verification

The user visually inspected all seven redesigned screens and the researcher registration dialog. The steps below reproduce the optional transaction walkthrough. Automated Tk widget checks exercised those workflows. Additional exhaustive manual transactions were not performed for this release.

Create a disposable SQLite snapshot of the expanded demo and launch the app against that snapshot from PowerShell. Run the expanded seed command in the README first if the baseline database is absent.

```powershell
$verificationDb = "runtime/manual-$([guid]::NewGuid().ToString('N')).sqlite3"
$snapshotScript = @'
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

source = Path("runtime/expanded.sqlite3").resolve().as_uri() + "?mode=ro"
target = Path(sys.argv[1])
with closing(sqlite3.connect(source, uri=True)) as original:
    target.touch(exist_ok=False)
    with closing(sqlite3.connect(target)) as snapshot:
        original.backup(snapshot)
'@
.\.venv\Scripts\python.exe -c $snapshotScript $verificationDb
if ($LASTEXITCODE -eq 0) { .\.venv\Scripts\python.exe app.py --db $verificationDb }
```

1. Check the Dashboard for 50 active, 32 Available, 12 Issued and 6 Under maintenance at launch. Overdue and calibration counts depend on the local date. Compare with `SELECT status,count(*) FROM inventory GROUP BY status` and `SELECT count(*) FROM loans WHERE returned IS NULL AND due < date('now','localtime')`.
2. In Equipment, register tag `QA-MANUAL-001` with name `QA scale` and category `Scale`. Add fictional metadata, edit the name, search for the tag, and select the Available filter.
3. In Researchers, register `QA Researcher` with code `QA-R-MANUAL-001` and email `qa@example.invalid`. Search for the code.
4. In Issue and return, issue `QA-MANUAL-001` with the default due date and condition `Working`. Check the updated dashboard. Reopen Issue and confirm that the item is absent from the picker. Select the loan, click Return, record condition `Intact`, save, and verify Available in Equipment.
5. In Maintenance and calibration, start a Calibration for `QA-MANUAL-001` with problem description `QA check`. Confirm that it is absent from the Issue picker. Select the calibration, click Complete, enter outcome `Passed` and a calibration date in the next 30 days, and verify Available again.
6. Export all seven CSVs through Reports to a test directory. Open them with `csv.reader` or a spreadsheet application and check headers and rows against their corresponding tables and reports. Create a backup through Backup at a new path and check it using `sqlite3.connect` and `PRAGMA integrity_check`; expect `ok`. Run `PRAGMA foreign_key_check` and expect zero rows. Try the same backup filename again and verify the app reports that it already exists.
7. Close and relaunch with the same database. Find the edited equipment, the researcher, the returned loan, and the completed calibration. Use Windows Snipping Tool to capture the verified screens and review each capture before adding it to the project.

Create `docs/screenshots/` inside the project. In Windows Snipping Tool, select Window mode, select the app window, and save one PNG per screen. Use `01_dashboard.png`, `02_equipment_management.png`, `03_researcher_management.png`, `04_issue_return.png`, `05_maintenance_calibration.png`, `06_reports.png`, and `07_database_backup.png`. Review the images at full size for readable content and fictional records. Dismiss file dialogs and switch away from any feedback showing a personal filesystem path before capturing.
