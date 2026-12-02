# Project summary

The application manages lab inventory, researchers, loan history, and equipment service in a local SQLite database. Demo data uses fictional records and reserved `example.invalid` addresses. Before real laboratory deployment, the operator needs to establish access controls, retention practices, and backup handling for actual records.

The separate master handoff was not supplied. Demo counts and rules reflect the execution command and the assumptions documented in the [solution manual](SOLUTION_MANUAL.md).

The generated demo contains 12 equipment items, 6 researchers, 3 loans, and 2 maintenance/calibration records. The observed inventory showed 8 Available, 2 On loan, 1 In service, and 1 Archived. One open loan was Overdue. The two service records include one open and one completed record.

Ten automated tests passed in 1.241 seconds, with zero failures and zero skips. An automated Tk event-loop check rendered all seven application screens. This Phase I run covered automated rendering.

Four generated CSV files were read back and matched against the application queries, with 12 equipment, 6 researcher, 3 loan, and 2 service data rows. The demo database and its backup both returned `ok` for SQLite integrity and zero foreign-key violations.

## Phase II requirements reconciliation

| Area | Phase I coverage | Phase II changes |
| --- | --- | --- |
| Equipment | Unique tag, ID, name, category, archive, search and filtering | Manufacturer, model, serial, location, acquisition, condition, notes, calibration date, timestamps and out-of-service state |
| Researchers | Name, email, archive and linked history | Unique code, department, group, role, search and reactivation |
| Loans | Issue, due and return dates, history, overdue detection and transaction guards | Issue and return condition fields, current and overdue report queries, status filter |
| Maintenance | Active and completed service, maintenance/calibration types, overlap prevention | Schedule, provider, cost, outcome, next calibration date and status filter |
| Dashboard | Inventory and overdue counts | Active total, out-of-service count, 30-day calibration count and recent activity |
| Reporting | Inventory, researchers, all loans and maintenance | Current loans, overdue loans, upcoming calibration and formula-safe text serialization across all seven CSVs |
| Backup | SQLite snapshot, integrity check and exclusive destination | Reverified no overwrite and checked foreign-key integrity on the exported snapshot |
| Scope | Local portfolio application | Institutional access controls and multi-user deployment are outside the application's scope |

The original database still contains 12 equipment, 6 researchers, 3 loans and 2 service records. SQL checks on the separate expanded database found 50 equipment, 20 researchers, 12 active loans, 20 returned loans, 6 active service records and 8 completed service records. Inventory distribution was 32 Available, 12 On loan and 6 In service. Four loans were overdue and ten calibration dates were within the next 30 days.

The final Phase II suite passed 16 tests in 2.279 seconds with zero failures and zero skips. A programmatic Tk widget walkthrough exercised all seven screens, including data entry, edit, issue and return, dashboard refresh, service completion, export, backup and reopening the database. The walkthrough supplied file paths in place of interacting with the native file picker. The desktop helper did not enumerate a targetable app window, so this Phase II run covered automated interaction.

The expanded CSVs were read back and matched query results. Data-row counts were 50 inventory, 12 current loans, 32 complete loan history, 4 overdue loans, 14 maintenance history, 10 upcoming calibration and 20 researchers. The expanded backup opened read-only, returned `ok` for integrity, had zero foreign-key violations and rejected a second attempt at the same destination.

## Phase III release audit

All 16 regression tests passed in 2.294 seconds. The actual Tkinter entry point started using the dedicated environment and a disposable SQLite copy of the expanded demo. The process remained running during the startup check. This Phase III startup check did not include desktop interaction.

A fresh virtual environment created with `--without-pip` successfully seeded an expanded database. The original and expanded demo databases and audited backup passed integrity and foreign-key checks. Fresh and existing expanded CSVs matched the seven report queries. A new backup passed verification and refused reuse of the destination.

## Professional interface verification

The user manually navigated all seven screens on the earlier interface. The redesigned interface was checked programmatically using real Tk widgets and a disposable copy of the expanded database. All seven screens rendered at 900×640, 1180×740, and 1400×850. Geometry assertions checked control visibility, label and button widths, and window bounds. The dashboard reflected a new loan, and the Canvas chart rendered the equipment distribution.

The walkthrough exercised registration, editing, searching, filtering, researcher registration, issue and return, service completion, seven CSV exports and database backup. It supplied file paths programmatically instead of interacting with native dialogs. All CSVs matched the report queries, and the backup passed integrity and foreign-key checks and rejected reuse of the destination. SHA-256 checks showed the original and expanded demo databases were byte-for-byte unchanged.

The 16 regression tests passed in 2.528 seconds. The updated app process started on a separate inspection copy. The desktop automation helper could not target the window, so this automated run produced no screenshots. The user subsequently confirmed visual inspection of all seven redesigned screens and the researcher registration dialog. Additional exhaustive manual transaction testing was not performed. No screenshot files were accessible for inclusion in the publication commit.
