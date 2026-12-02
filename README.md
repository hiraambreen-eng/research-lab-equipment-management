# Research Lab Equipment Management

A functional, local, single-user Windows desktop application for equipment inventory, researcher records, loans, maintenance, calibration, CSV exports, and SQLite backups. The demonstration database contains synthetic records.

## Run on Windows

Open PowerShell in this project directory. Use Python with Tcl/Tk and SQLite support. The verified environment was Python 3.14.4, Tk 8.6.15, and SQLite 3.50.4. The application uses only the Python standard library.

```powershell
python -m venv --without-pip .venv
.\.venv\Scripts\python.exe app.py --seed
.\.venv\Scripts\python.exe app.py
```

Seeding requires an empty database. Without `--seed` the application creates an empty database if needed. Run the commands from the project directory so the default path resolves to `runtime/lab.sqlite3`. Use `--db PATH` to select a separate database and `--as-of YYYY-MM-DD` with `--seed` to reproduce the same seed dates. Dashboard due-date checks always use the current local date.

To create and open the Phase II dataset in a separate empty database:

```powershell
.\.venv\Scripts\python.exe app.py --db runtime/expanded.sqlite3 --seed-expanded
.\.venv\Scripts\python.exe app.py --db runtime/expanded.sqlite3
```

Use `--as-of YYYY-MM-DD` with `--seed-expanded` for reproducible record dates. Reopening an existing Phase I database applies additive schema changes. Existing records are kept, legacy researchers receive a stable code, and unknown metadata remains blank.

The expanded demo starts with 50 equipment items, 20 researchers, 12 active loans, 20 returned loans, 6 active service records, and 8 completed service records. The initial inventory distribution is 32 available, 12 issued, and 6 under maintenance. The Reports screen exports inventory, current loans, complete loan history, overdue loans, maintenance history, upcoming calibrations, and researchers.

## Verification

The interface includes a navy sidebar, live dashboard cards and equipment distribution chart, status-colored tables, and dedicated CSV export and backup screens. All 16 regression tests passed after the redesign. Automated Tk checks covered all seven redesigned screens at 900×640, 1180×740, and 1400×850. The user visually inspected all seven redesigned screens and the researcher registration dialog. Automated checks covered the transaction workflows. Additional exhaustive manual transaction testing was outside the final release verification. No screenshot files were available in the publication workspace.

Use the disposable-copy launch procedure in the [solution manual](SOLUTION_MANUAL.md) to try the redesigned interface with fictional records.

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

## Project files

```text
02_Research_Lab_Equipment_Management/
  .gitignore
  app.py
  lab.py
  LICENSE
  test_lab.py
  README.md
  SOLUTION_MANUAL.md
  PROJECT_SUMMARY.md
  PUBLICATION_CHECKLIST.md
```

Local generated directories include `.venv/`, `runtime/`, `exports/`, `backups/`, and `__pycache__/`.

The [solution manual](SOLUTION_MANUAL.md) includes the schema diagram and manual verification steps. The [project summary](PROJECT_SUMMARY.md) records the verification results. The [publication checklist](PUBLICATION_CHECKLIST.md) lists the release gates.

The original project code is distributed under the [MIT License](LICENSE).
