"""Tk desktop interface and command-line entry point."""

import argparse
import sqlite3
import tkinter as tk
from datetime import date, timedelta
from tkinter import filedialog, messagebox, ttk

from lab import EQUIPMENT_FIELDS, REPORTS, RESEARCHER_FIELDS, Lab

NAVY = "#10233e"
SURFACE = "#ffffff"
BACKGROUND = "#eef3f9"
TEXT = "#182940"
MUTED = "#4b6078"
BLUE = "#2058b0"
STATUS_COLORS = {
    "Available": "#087650", "On loan": "#2058b0", "Current": "#2058b0",
    "In service": "#935605", "Active": "#935605", "Overdue": "#b3243a",
    "Out of service": "#74399c", "Archived": "#53647a",
    "Returned": "#087650", "Completed": "#087650",
}
REPORT_DETAILS = {
    "equipment": "Asset details, operational status, and calibration dates.",
    "current_loans": "Open loans, borrowers, and expected return dates.",
    "loans": "Issue and return records, including recorded conditions.",
    "overdue_loans": "Open loans past their expected return date.",
    "maintenance": "Active and completed service and calibration records.",
    "calibration": "Equipment due for calibration within 30 days.",
    "researchers": "Researcher details and activity status.",
}


class App:
    def __init__(self, root, lab):
        self.root, self.lab = root, lab
        root.title("Research Lab Equipment Management")
        root.geometry("1180x740")
        root.minsize(900, 640)
        root.configure(background=BACKGROUND)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), foreground=TEXT)
        style.configure("TFrame", background=BACKGROUND)
        style.configure("TLabel", background=BACKGROUND)
        style.configure("Heading.TLabel", font=("Segoe UI", 24, "bold"))
        style.configure("Muted.TLabel", foreground=MUTED)
        style.configure("Nav.TFrame", background=NAVY)
        style.configure("Brand.TLabel", background=NAVY, foreground=SURFACE, font=("Segoe UI", 15, "bold"))
        style.configure("Card.TFrame", background=SURFACE, borderwidth=1, relief="solid", bordercolor="#d9e3ef")
        style.configure("Card.TLabel", background=SURFACE)
        style.configure("CardTitle.TLabel", background=SURFACE, font=("Segoe UI", 11, "bold"))
        style.configure("CardDetail.TLabel", background=SURFACE, foreground=MUTED)
        style.configure("Metric.TLabel", background=SURFACE, font=("Segoe UI", 22, "bold"))
        style.configure("TButton", padding=(12, 7), background=SURFACE, bordercolor="#c2d0e1")
        style.map("TButton", background=[("pressed", "#d6e4f6"), ("active", "#e8f0fb")])
        style.configure("Primary.TButton", background=BLUE, foreground=SURFACE, bordercolor=BLUE)
        style.map("Primary.TButton", background=[("pressed", "#163d7c"), ("active", "#194998")])
        for name, background, foreground in (
            ("Nav", NAVY, "#d9e5f5"), ("Selected.Nav", "#244e85", SURFACE)
        ):
            style.configure(f"{name}.TButton", background=background, foreground=foreground,
                            borderwidth=0, relief="flat", anchor="w", padding=(12, 9))
            style.map(f"{name}.TButton", background=[("pressed", "#244e85"), ("active", "#2b4b73")])
        style.configure("Treeview", rowheight=30, background=SURFACE, fieldbackground=SURFACE,
                        bordercolor="#d9e3ef", borderwidth=1)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), background="#dfe9f6",
                        foreground=TEXT, padding=(8, 6), relief="flat")
        style.map("Treeview", background=[("selected", BLUE)], foreground=[("selected", SURFACE)])
        style.configure("TEntry", padding=5, fieldbackground=SURFACE)
        style.configure("TCombobox", padding=5)
        nav = ttk.Frame(root, style="Nav.TFrame", padding=(14, 22))
        nav.pack(side="left", fill="y")
        ttk.Label(nav, text="Lab Equipment", style="Brand.TLabel").pack(anchor="w", padx=8, pady=(0, 22))
        self.content = ttk.Frame(root, padding=(22, 15))
        self.content.pack(fill="both", expand=True)
        self.navigation = {}
        for title, page in [
            ("Dashboard", "dashboard"), ("Equipment", "equipment"),
            ("Researchers", "researchers"), ("Issue and return", "loans"),
            ("Maintenance and calibration", "maintenance"), ("Reports", "reports"), ("Backup", "backup"),
        ]:
            button = ttk.Button(nav, text=title, style="Nav.TButton",
                                command=lambda t=title, p=page: self.show(t, p))
            button.pack(fill="x", pady=2)
            self.navigation[page] = button
        self.show("Dashboard", "dashboard")

    def perform(self, operation, after=None, *, parent=None, feedback="Changes saved."):
        try:
            operation()
        except (ValueError, OSError, sqlite3.Error) as exc:
            messagebox.showerror("Operation failed", str(exc), parent=parent or self.root)
            return
        if after:
            after()
        self.status.set(feedback)

    def form(self, title, fields, submit):
        window = tk.Toplevel(self.root)
        window.title(title)
        window.transient(self.root)
        window.configure(background=BACKGROUND)
        panel = ttk.Frame(window, padding=(20, 12))
        panel.pack(fill="both", expand=True, padx=6, pady=6)
        panel.columnconfigure(1, weight=1)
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
            self.perform(operation, lambda: (window.destroy(), self.refresh()), parent=window)

        buttons = ttk.Frame(panel)
        buttons.grid(row=len(fields), column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text="Cancel", command=window.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Save", command=save, style="Primary.TButton").pack(side="left")
        window.bind("<Return>", lambda _: save())
        window.bind("<Escape>", lambda _: window.destroy())
        window.grab_set()

    def show(self, title, page):
        for key, button in self.navigation.items():
            button.configure(style="Selected.Nav.TButton" if key == page else "Nav.TButton")
        for child in self.content.winfo_children():
            child.destroy()
        ttk.Label(self.content, text=title, style="Heading.TLabel").pack(anchor="w", pady=(0, 14))
        self.status = tk.StringVar()
        feedback = ttk.Label(self.content, textvariable=self.status, style="Muted.TLabel")
        feedback.pack(side="bottom", fill="x", pady=(8, 0))
        feedback.bind("<Configure>", lambda event: feedback.configure(wraplength=event.width))
        if page == "dashboard":
            self.show_dashboard()
            return
        if page == "reports":
            self.show_reports()
            return
        if page == "backup":
            card = ttk.Frame(self.content, style="Card.TFrame", padding=20)
            card.pack(fill="x")
            ttk.Label(card, text="Database snapshot", style="CardTitle.TLabel").pack(anchor="w")
            ttk.Label(card, text="Choose a new .sqlite3 file in your backup folder. The app checks the "
                               "snapshot before reporting success. Existing backup files are preserved.",
                      style="CardDetail.TLabel", wraplength=480).pack(anchor="w", pady=(8, 14))
            ttk.Button(card, text="Create SQLite backup", style="Primary.TButton",
                       command=self.save_file).pack(anchor="w")
            return

        actions = ttk.Frame(self.content)
        actions.pack(fill="x", pady=(0, 8))
        tools = ttk.Frame(self.content)
        tools.pack(fill="x", pady=(0, 10))
        search, status = tk.StringVar(), tk.StringVar(value="All statuses")
        if page in ("equipment", "researchers"):
            ttk.Label(tools, text=f"Search {page}").pack(side="left")
            ttk.Entry(tools, textvariable=search, width=20).pack(side="left", padx=(8, 14))
        if page in ("equipment", "loans", "maintenance"):
            filters = {"equipment": ("Available", "On loan", "In service", "Out of service", "Archived"),
                       "loans": ("Current", "Overdue", "Returned"), "maintenance": ("Active", "Completed")}
            ttk.Label(tools, text="Status").pack(side="left")
            ttk.Combobox(tools, textvariable=status, values=("All statuses", *filters[page]),
                         width=15, state="readonly").pack(side="left", padx=(8, 0))
        frame = ttk.Frame(self.content)
        frame.pack(fill="both", expand=True)
        headers, _ = self.lab.report(page)
        headers = [name for name in headers if name != "out_of_service"]
        if page == "equipment":
            headers.remove("status")
            headers.insert(4, "status")
        if page == "researchers":
            headers = ["id", "code", "name", "email", "archived", "department", "research_group", "role"]
        tree = ttk.Treeview(frame, columns=headers, show="headings", selectmode="browse")
        widths = {"id": 48, "tag": 96, "code": 105, "name": 200, "email": 240,
                  "researcher": 200, "notes": 240, "status": 120, "archived": 92}
        centered = {"id", "archived", "acquired", "issued", "due", "returned", "started",
                    "completed", "scheduled", "calibration_due", "next_calibration"}
        for name in headers:
            anchor = "center" if name in centered else "e" if name == "cost" else "w"
            heading = "Activity" if name == "archived" and page == "researchers" else name.replace("_", " ").title()
            tree.heading(name, text=heading, anchor=anchor)
            tree.column(name, width=widths.get(name, 135), minwidth=48, anchor=anchor, stretch=False)
        self.style_rows(tree)
        vertical = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=tree.xview)
        tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        def refresh(*_):
            active_status = "" if status.get() == "All statuses" else status.get()
            _, rows = self.lab.report(page, search.get(), active_status)
            for item in tree.get_children():
                tree.delete(item)
            self.rows = {str(row["id"]): row for row in rows}
            index = 0
            for key, row in self.rows.items():
                if page in ("loans", "maintenance") and active_status and row["status"] != active_status:
                    continue
                values = ["" if row[h] is None else row[h] for h in headers]
                row_status = row["status"] if "status" in row.keys() else ""
                if page == "researchers":
                    row_status = "Archived" if row["archived"] else "Enabled"
                    values[headers.index("archived")] = row_status
                tree.insert("", "end", iid=key, values=values, tags=(str(index % 2), row_status))
                index += 1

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

        def button(label, callback, primary=False):
            ttk.Button(actions, text=label, command=callback,
                       style="Primary.TButton" if primary else "TButton").pack(side="left", padx=(0, 8))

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

            button("Register", record_form, primary=True)
            button("Edit", edit)
            button("Archive", lambda: confirm("Archive", lambda key: self.lab.archive(page, key)))
            if page == "researchers":
                button("Reactivate", lambda: confirm("Reactivate", self.lab.reactivate_researcher))
        else:
            button("Issue" if page == "loans" else "Start service", lambda: self.start(page), primary=True)
            def finish():
                row = selected()
                if row is not None:
                    fields = [("Return condition", "")] if page == "loans" else [
                        ("Outcome", ""), ("Next calibration (YYYY-MM-DD)", "")]
                    self.form("Return loan" if page == "loans" else "Complete service", fields,
                              lambda *values: self.lab.finish(page, row["id"], *values))
            button("Return" if page == "loans" else "Complete", finish)
        refresh()

    @staticmethod
    def style_rows(tree):
        tree.tag_configure("0", background=SURFACE)
        tree.tag_configure("1", background="#f1f6fc")
        for status, color in STATUS_COLORS.items():
            tree.tag_configure(status, foreground=color)
        tree.tag_configure("Enabled", foreground=STATUS_COLORS["Available"])

    def show_dashboard(self):
        counts = self.lab.dashboard()
        distribution = [
            ("Available", "Available"), ("Issued", "On loan"),
            ("Maintenance", "In service"), ("Out of service", "Out of service"),
        ]
        metrics = [("Active equipment", sum(counts.get(key, 0) for _, key in distribution), TEXT)]
        metrics.extend((label, counts.get(key, 0), STATUS_COLORS[key]) for label, key in distribution)
        metrics.extend([
            ("Overdue loans", counts["Overdue"], STATUS_COLORS["Overdue"]),
            ("Calibration · 30 days", len(self.lab.report("calibration")[1]), STATUS_COLORS["In service"]),
            ("Archived", counts["Archived"], STATUS_COLORS["Archived"]),
        ])
        summary = ttk.Frame(self.content)
        summary.pack(fill="x")
        for column in range(4):
            summary.columnconfigure(column, weight=1, uniform="metric")
        for index, (label, count, color) in enumerate(metrics):
            card = ttk.Frame(summary, style="Card.TFrame", padding=(11, 5))
            card.grid(row=index // 4, column=index % 4, sticky="nsew", padx=(0, 7), pady=(0, 7))
            ttk.Label(card, text=label, style="CardDetail.TLabel").pack(anchor="w")
            ttk.Label(card, text=str(count), style="Metric.TLabel", foreground=color).pack(anchor="w")

        chart_card = ttk.Frame(self.content, style="Card.TFrame", padding=(12, 8))
        chart_card.pack(fill="x", pady=(2, 10))
        ttk.Label(chart_card, text="Active equipment distribution", style="CardTitle.TLabel").pack(anchor="w")
        chart = tk.Canvas(chart_card, height=24, background=SURFACE, highlightthickness=0)
        chart.pack(fill="x", pady=(5, 3))

        def draw(event):
            chart.delete("all")
            total = metrics[0][1]
            if not total:
                chart.create_text(0, 12, anchor="w", text="No active equipment", fill=MUTED, font=("Segoe UI", 10))
                return
            left = 0
            for label, key in distribution:
                count = counts.get(key, 0)
                width = count * event.width / total
                if width:
                    chart.create_rectangle(left, 2, left + width, 22, fill=STATUS_COLORS[key], outline="")
                    if width >= 30:
                        chart.create_text(left + width / 2, 12, text=str(count), fill=SURFACE, font=("Segoe UI", 9, "bold"))
                left += width

        chart.bind("<Configure>", draw)
        legend = ttk.Frame(chart_card, style="Card.TFrame", borderwidth=0, relief="flat")
        legend.pack(fill="x")
        for label, key in distribution:
            ttk.Label(legend, text=f"●  {label}", foreground=STATUS_COLORS[key],
                      style="Card.TLabel").pack(side="left", padx=(0, 14))

        ttk.Label(self.content, text="Recent activity", font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 5))
        frame = ttk.Frame(self.content)
        frame.pack(fill="both", expand=True)
        activity = ttk.Treeview(frame, columns=("date", "event", "equipment"), show="headings", height=6)
        self.style_rows(activity)
        for column in ("date", "event", "equipment"):
            activity.heading(column, text=column.title(), anchor="w")
            activity.column(column, width=115)
        for index, row in enumerate(self.lab.recent_activity()):
            activity.insert("", "end", values=tuple(row), tags=(str(index % 2),))
        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=activity.yview)
        activity.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        activity.pack(fill="both", expand=True)

    def show_reports(self):
        panel = ttk.Frame(self.content)
        panel.pack(fill="both", expand=True)
        for column in range(2):
            panel.columnconfigure(column, weight=1, uniform="report")
        for index, (entity, title) in enumerate(REPORTS.items()):
            card = ttk.Frame(panel, style="Card.TFrame", padding=(11, 7))
            card.grid(row=index // 2, column=index % 2, sticky="nsew", padx=(0, 8), pady=(0, 7))
            ttk.Label(card, text=title, style="CardTitle.TLabel").pack(anchor="w")
            ttk.Label(card, text=REPORT_DETAILS[entity], style="CardDetail.TLabel",
                      wraplength=245).pack(anchor="w", pady=(1, 4))
            ttk.Button(card, text="Export CSV", style="Primary.TButton", width=13,
                       command=lambda key=entity: self.save_file(key)).pack(anchor="w")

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
                                            initialfile=f"{entity or 'lab-backup'}{extension}",
                                            title="Export CSV report" if entity else "Save SQLite backup",
                                            filetypes=[("CSV report", "*.csv")] if entity else [("SQLite database", "*.sqlite3")])
        if path:
            if entity:
                self.perform(lambda: self.lab.export(entity, path), feedback=f"CSV exported to {path}")
            else:
                self.perform(lambda: self.lab.backup(path), feedback=f"Verified backup saved to {path}")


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
