# Research Lab Equipment Management

A Windows desktop application for equipment inventory, researcher records, loans, maintenance, calibration, CSV exports, and SQLite backups.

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

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

## Project files

```text
02_Research_Lab_Equipment_Management/
  .gitignore
  app.py
  lab.py
  test_lab.py
  README.md
  SOLUTION_MANUAL.md
  PROJECT_SUMMARY.md
  PUBLICATION_CHECKLIST.md
```

Local generated directories include `.venv/`, `runtime/`, `exports/`, `backups/`, and `__pycache__/`.

The [solution manual](SOLUTION_MANUAL.md) includes the schema diagram and manual verification steps. The [project summary](PROJECT_SUMMARY.md) records the verification results. The [publication checklist](PUBLICATION_CHECKLIST.md) lists the release gates.
