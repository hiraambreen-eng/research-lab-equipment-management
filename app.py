"""Tk desktop interface and command-line entry point."""

import argparse
import sqlite3
import tkinter as tk
from datetime import date, timedelta
from tkinter import filedialog, messagebox, ttk

from lab import EQUIPMENT_FIELDS, REPORTS, RESEARCHER_FIELDS, Lab


class App:
    def __init__(self, root, lab):
        self.root, self.lab = root, lab
        root.title("Research Lab Equipment Management")
        root.geometry("1080x620")
        root.minsize(760, 460)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("Treeview", rowheight=28)
        style.configure("Heading.TLabel", font=("Segoe UI", 20, "bold"))
        style.configure("Nav.TFrame", background="#17324d")
        nav = ttk.Frame(root, style="Nav.TFrame", padding=14)
        nav.pack(side="left", fill="y")
        self.content = ttk.Frame(root, padding=20)
        self.content.pack(fill="both", expand=True)
        for title, page in [
            ("Dashboard", "dashboard"), ("Equipment", "equipment"),
            ("Researchers", "researchers"), ("Issue and return", "loans"),
            ("Maintenance and calibration", "maintenance"), ("Reports", "reports"), ("Backup", "backup"),
        ]:
            ttk.Button(nav, text=title, command=lambda t=title, p=page: self.show(t, p)).pack(fill="x", pady=4)
        self.show("Dashboard", "dashboard")

    def perform(self, operation, after=None):
        try:
            operation()
        except (ValueError, OSError, sqlite3.Error) as exc:
            messagebox.showerror("Operation failed", str(exc), parent=self.root)
            return
        if after:
            after()
        self.status.set("Operation completed.")

    def form(self, title, fields, submit):
        window = tk.Toplevel(self.root)
        window.title(title)
        window.transient(self.root)
        panel = ttk.Frame(window, padding=16)
        panel.pack(fill="both", expand=True)
        variables = []
        choices = []
        for index, (label, default) in enumerate(fields):
            ttk.Label(panel, text=label).grid(row=index, column=0, sticky="w", padx=(0, 12), pady=3)
            options = default if isinstance(default, dict) else None
            variable = tk.StringVar(window, next(iter(options), "") if options is not None else default)
            entry = (ttk.Combobox(panel, textvariable=variable, values=list(options), state="readonly", width=42)
                     if options is not None else ttk.Entry(panel, textvariable=variable, width=45))
            entry.grid(row=index, column=1, sticky="ew", pady=3)
            if not variables:
                entry.focus_set()
            variables.append(variable)
            choices.append(options)

        def save():
            def operation():
                values = []
                for variable, options in zip(variables, choices):
                    value = variable.get()
                    if options is not None and value not in options:
                        raise ValueError("A required selection is unavailable.")
                    values.append(value if options is None else options[value])
                submit(*values)
            self.perform(operation, lambda: (window.destroy(), self.refresh()))

        ttk.Button(panel, text="Save", command=save).grid(row=len(fields), column=1, sticky="e", pady=(12, 0))
        window.bind("<Return>", lambda _: save())
        window.grab_set()

    def show(self, title, page):
        for child in self.content.winfo_children():
            child.destroy()
        ttk.Label(self.content, text=title, style="Heading.TLabel").pack(anchor="w", pady=(0, 14))
        self.status = tk.StringVar()
        ttk.Label(self.content, textvariable=self.status).pack(side="bottom", anchor="w", pady=(8, 0))
        if page == "dashboard":
            counts = self.lab.dashboard()
            active = sum(counts.get(s, 0) for s in ("Available", "On loan", "In service", "Out of service"))
            metrics = {"Total active equipment": active, "Available": counts["Available"],
                       "Issued": counts["On loan"], "Under maintenance": counts["In service"],
                       "Out of service": counts.get("Out of service", 0), "Archived": counts["Archived"],
                       "Overdue loans": counts["Overdue"], "Calibration due within 30 days": len(self.lab.report("calibration")[1])}
            summary = ttk.Frame(self.content)
            summary.pack(fill="x")
            for index, (label, count) in enumerate(metrics.items()):
                ttk.Label(summary, text=f"{label}   {count}").grid(row=index // 2, column=index % 2, sticky="w", padx=(0, 20), pady=5)
            ttk.Label(self.content, text="Recent activity").pack(anchor="w", pady=(16, 4))
            activity = ttk.Treeview(self.content, columns=("date", "event", "equipment"), show="headings", height=8)
            for column in ("date", "event", "equipment"):
                activity.heading(column, text=column.title())
                activity.column(column, width=115)
            for row in self.lab.recent_activity():
                activity.insert("", "end", values=tuple(row))
            activity.pack(fill="both", expand=True)
            return
        if page == "reports":
            for entity, label in REPORTS.items():
                ttk.Button(self.content, text=f"Export {label}",
                           command=lambda e=entity: self.save_file(e)).pack(anchor="w", pady=4)
            return
        if page == "backup":
            ttk.Button(self.content, text="Create SQLite backup", command=self.save_file).pack(anchor="w")
            return

        actions = ttk.Frame(self.content)
        actions.pack(fill="x", pady=(0, 8))
        search, status = tk.StringVar(), tk.StringVar()
        if page in ("equipment", "researchers"):
            ttk.Label(actions, text="Search").pack(side="left")
            ttk.Entry(actions, textvariable=search, width=15).pack(side="left", padx=4)
        if page in ("equipment", "loans", "maintenance"):
            filters = {"equipment": ("Available", "On loan", "In service", "Out of service", "Archived"),
                       "loans": ("Current", "Overdue", "Returned"), "maintenance": ("Active", "Completed")}
            ttk.Combobox(actions, textvariable=status, values=("", *filters[page]),
                         width=13, state="readonly").pack(side="left", padx=4)
        frame = ttk.Frame(self.content)
        frame.pack(fill="both", expand=True)
        headers, _ = self.lab.report(page)
        headers = [name for name in headers if name != "out_of_service"]
        if page == "equipment":
            headers.remove("status")
            headers.insert(4, "status")
        tree = ttk.Treeview(frame, columns=headers, show="headings", selectmode="browse")
        for name in headers:
            tree.heading(name, text=name.replace("_", " ").title())
            tree.column(name, width=55 if name == "id" else 120, minwidth=50)
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        def refresh(*_):
            _, rows = self.lab.report(page, search.get(), status.get())
            for item in tree.get_children():
                tree.delete(item)
            self.rows = {str(row["id"]): row for row in rows}
            for key, row in self.rows.items():
                if page in ("loans", "maintenance") and status.get() and row["status"] != status.get():
                    continue
                tree.insert("", "end", iid=key, values=tuple("" if row[h] is None else row[h] for h in headers))

        self.refresh = refresh
        search.trace_add("write", refresh)
        status.trace_add("write", refresh)

        def selected():
            if not tree.selection():
                messagebox.showinfo("Select a record", "Select a row in the table.", parent=self.root)
                return None
            return self.rows[tree.selection()[0]]

        def confirm(label, operation):
            row = selected()
            if row is not None and messagebox.askyesno(label, f"{label} record {row['id']}?", parent=self.root):
                self.perform(lambda: operation(row["id"]), refresh)

        def button(label, callback):
            ttk.Button(actions, text=label, command=callback).pack(side="left", padx=4)

        if page in ("equipment", "researchers"):
            fields, extras, operation = (
                (("tag", "name", "category"), EQUIPMENT_FIELDS, self.lab.equipment) if page == "equipment"
                else (("name", "email"), RESEARCHER_FIELDS, self.lab.researcher))

            def record_form(row=None):
                inputs = []
                for field in (*fields, *extras):
                    current = row[field] if row is not None else None
                    label = field.replace("_", " ").title()
                    if field == "out_of_service":
                        options = {"Yes": 1, "No": 0} if current else {"No": 0, "Yes": 1}
                        inputs.append(("Out of service", options))
                    else:
                        inputs.append((label, current or ""))

                def save(*values):
                    operation(*values[:len(fields)], key=row["id"] if row is not None else None,
                              **dict(zip(extras, values[len(fields):])))
                self.form("Edit record" if row is not None else "Register", inputs, save)

            def edit():
                row = selected()
                if row is not None:
                    record_form(row)

            button("Register", record_form)
            button("Edit", edit)
            button("Archive", lambda: confirm("Archive", lambda key: self.lab.archive(page, key)))
            if page == "researchers":
                button("Reactivate", lambda: confirm("Reactivate", self.lab.reactivate_researcher))
        else:
            button("Issue" if page == "loans" else "Start service", lambda: self.start(page))
            def finish():
                row = selected()
                if row is not None:
                    fields = [("Return condition", "")] if page == "loans" else [
                        ("Outcome", ""), ("Next calibration (YYYY-MM-DD)", "")]
                    self.form("Return loan" if page == "loans" else "Complete service", fields,
                              lambda *values: self.lab.finish(page, row["id"], *values))
            button("Return" if page == "loans" else "Complete", finish)
        refresh()

    def start(self, page):
        _, equipment = self.lab.report("equipment", status="Available")
        if page == "maintenance":
            equipment += self.lab.report("equipment", status="Out of service")[1]
        if not equipment:
            messagebox.showinfo("Equipment unavailable", "There is no available equipment.", parent=self.root)
            return
        fields = [("Equipment", {f"{r['tag']} | {r['name']}": r["id"] for r in equipment})]
        if page == "loans":
            _, researchers = self.lab.report("researchers")
            fields += [("Researcher", {f"{r['name']} | {r['email']}": r["id"] for r in researchers if not r["archived"]}),
                       ("Due date (YYYY-MM-DD)", (date.today() + timedelta(days=7)).isoformat()),
                       ("Issue condition", "")]
            self.form("Issue equipment", fields, self.lab.issue)
        else:
            fields += [("Type", {k: k for k in ("Maintenance", "Calibration")}), ("Problem description", ""),
                       ("Scheduled date (YYYY-MM-DD)", date.today().isoformat()), ("Provider", ""), ("Cost", "")]
            self.form("Start service", fields, self.lab.start_service)

    def save_file(self, entity=None):
        extension = ".csv" if entity else ".sqlite3"
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=extension,
                                            initialfile=f"{entity or 'lab-backup'}{extension}")
        if path:
            self.perform(lambda: self.lab.export(entity, path) if entity else self.lab.backup(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="runtime/lab.sqlite3")
    parser.add_argument("--seed", action="store_true", help="Initialize an empty database with demo records and exit")
    parser.add_argument("--seed-expanded", action="store_true", help="Initialize an empty database with the expanded demo")
    parser.add_argument("--as-of", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    if args.seed_expanded and (args.seed or args.db == "runtime/lab.sqlite3"):
        parser.error("--seed-expanded requires a separate --db path and cannot be combined with --seed")
    lab = Lab(args.db)
    if args.seed or args.seed_expanded:
        try:
            (lab.seed_expanded if args.seed_expanded else lab.seed)(args.as_of)
        except ValueError as exc:
            parser.exit(1, f"{exc}\n")
        return
    root = tk.Tk()
    App(root, lab)
    root.mainloop()


if __name__ == "__main__":
    main()
