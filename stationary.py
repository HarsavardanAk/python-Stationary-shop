"""
Stationery Shop Manager
-----------------------
A modern, themed inventory manager built with Tkinter / ttk.

Features
  * Dashboard cards (items, units in stock, stock value, low-stock alerts)
  * Sortable, striped table with live search
  * Add / Update / Delete / Clear with full input validation
  * Low-stock and out-of-stock colour highlighting
  * Export to CSV, keyboard shortcuts, status bar with clock
  * Auto-migrates your old "database_proj" text file on first run
"""

import csv
import os
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

# ----------------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------------
DB_FILE = "stationery_db.csv"
LEGACY_FILE = "database_proj"          # old format: name id qty discount price
FIELDS = ["name", "item_id", "qty", "discount", "price"]
LOW_STOCK = 10
CURRENCY = "₹"

C = {
    "bg": "#F1F5F9",
    "card": "#FFFFFF",
    "sidebar": "#0F172A",
    "sidebar_text": "#CBD5E1",
    "primary": "#4F46E5",
    "primary_hover": "#4338CA",
    "success": "#16A34A",
    "success_hover": "#15803D",
    "danger": "#DC2626",
    "danger_hover": "#B91C1C",
    "neutral": "#E2E8F0",
    "neutral_hover": "#CBD5E1",
    "text": "#0F172A",
    "muted": "#64748B",
    "border": "#CBD5E1",
    "row_alt": "#F8FAFC",
    "low_bg": "#FEF3C7",
    "out_bg": "#FEE2E2",
}

FONT = "Segoe UI"


# ----------------------------------------------------------------------------
# Custom flat button with hover effect
# ----------------------------------------------------------------------------
class FlatButton(tk.Label):
    def __init__(self, master, text, command, bg, hover, fg="white", **kw):
        super().__init__(
            master, text=text, bg=bg, fg=fg, cursor="hand2",
            font=(FONT, 10, "bold"), padx=16, pady=9, **kw,
        )
        self._bg, self._hover, self._cmd = bg, hover, command
        self.bind("<Enter>", lambda e: self.config(bg=self._hover))
        self.bind("<Leave>", lambda e: self.config(bg=self._bg))
        self.bind("<Button-1>", lambda e: self._cmd())


# ----------------------------------------------------------------------------
# Main application
# ----------------------------------------------------------------------------
class StationeryApp:
    def __init__(self, root):
        self.root = root
        self.items = []
        self.selected_id = None
        self.sort_col, self.sort_rev = "name", False

        root.title("Stationery Shop Manager")
        root.geometry("1280x740")
        root.minsize(1100, 650)
        root.configure(bg=C["bg"])

        self._styles()
        self._load()
        self._build_sidebar()
        self._build_main()
        self._build_statusbar()
        self._bind_keys()
        self.refresh()
        self._tick()
        root.protocol("WM_DELETE_WINDOW", self.quit_app)

    # ------------------------------------------------------------------ style
    def _styles(self):
        s = ttk.Style()
        s.theme_use("clam")

        s.configure("TFrame", background=C["bg"])
        s.configure("Card.TFrame", background=C["card"])

        s.configure(
            "Modern.TEntry", fieldbackground="white", foreground=C["text"],
            bordercolor=C["border"], lightcolor=C["border"],
            darkcolor=C["border"], padding=8,
        )
        s.map(
            "Modern.TEntry",
            bordercolor=[("focus", C["primary"])],
            lightcolor=[("focus", C["primary"])],
            darkcolor=[("focus", C["primary"])],
        )

        s.configure(
            "Treeview", background="white", fieldbackground="white",
            foreground=C["text"], rowheight=34, borderwidth=0,
            font=(FONT, 10),
        )
        s.configure(
            "Treeview.Heading", background=C["sidebar"], foreground="white",
            font=(FONT, 10, "bold"), padding=9, relief="flat",
        )
        s.map(
            "Treeview.Heading", background=[("active", C["primary"])],
        )
        s.map(
            "Treeview",
            background=[("selected", C["primary"])],
            foreground=[("selected", "white")],
        )
        s.configure(
            "Vertical.TScrollbar", background=C["neutral"],
            troughcolor=C["bg"], bordercolor=C["bg"], arrowsize=14,
        )

    # --------------------------------------------------------------- sidebar
    def _build_sidebar(self):
        sb = tk.Frame(self.root, bg=C["sidebar"], width=230)
        sb.pack(side="left", fill="y")
        sb.pack_propagate(False)

        tk.Label(
            sb, text="✎", bg=C["sidebar"], fg=C["primary"],
            font=(FONT, 34, "bold"),
        ).pack(pady=(30, 0))
        tk.Label(
            sb, text="STATIONERY", bg=C["sidebar"], fg="white",
            font=(FONT, 16, "bold"),
        ).pack()
        tk.Label(
            sb, text="SHOP MANAGER", bg=C["sidebar"], fg=C["sidebar_text"],
            font=(FONT, 9, "bold"),
        ).pack(pady=(0, 30))

        nav = [
            ("▦   Inventory", self.refresh),
            ("＋   Add Item", lambda: self.e_name.focus_set()),
            ("⌕   Search", lambda: self.search_entry.focus_set()),
            ("⇩   Export CSV", self.export_csv),
        ]
        for text, cmd in nav:
            b = tk.Label(
                sb, text=text, bg=C["sidebar"], fg=C["sidebar_text"],
                font=(FONT, 11), anchor="w", padx=28, pady=12, cursor="hand2",
            )
            b.pack(fill="x")
            b.bind("<Enter>", lambda e, w=b: w.config(bg="#1E293B", fg="white"))
            b.bind("<Leave>", lambda e, w=b: w.config(bg=C["sidebar"], fg=C["sidebar_text"]))
            b.bind("<Button-1>", lambda e, c=cmd: c())

        tk.Frame(sb, bg=C["sidebar"]).pack(expand=True, fill="both")
        FlatButton(
            sb, "⏻   Exit", self.quit_app, C["danger"], C["danger_hover"],
        ).pack(fill="x", padx=24, pady=24)

    # ------------------------------------------------------------- main area
    def _build_main(self):
        main = tk.Frame(self.root, bg=C["bg"])
        main.pack(side="left", fill="both", expand=True, padx=24, pady=(20, 0))

        # Header
        head = tk.Frame(main, bg=C["bg"])
        head.pack(fill="x")
        tk.Label(
            head, text="Inventory Dashboard", bg=C["bg"], fg=C["text"],
            font=(FONT, 22, "bold"),
        ).pack(side="left")
        self.clock = tk.Label(head, bg=C["bg"], fg=C["muted"], font=(FONT, 10))
        self.clock.pack(side="right")

        # Stat cards
        cards = tk.Frame(main, bg=C["bg"])
        cards.pack(fill="x", pady=16)
        self.stat_vars = {}
        specs = [
            ("items", "TOTAL ITEMS", C["primary"]),
            ("units", "UNITS IN STOCK", C["success"]),
            ("value", "STOCK VALUE", "#0EA5E9"),
            ("low", "LOW / OUT OF STOCK", C["danger"]),
        ]
        for i, (key, title, color) in enumerate(specs):
            cards.columnconfigure(i, weight=1, uniform="c")
            card = tk.Frame(cards, bg=C["card"], highlightthickness=1,
                            highlightbackground=C["border"])
            card.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 12, 0))
            tk.Frame(card, bg=color, width=5).pack(side="left", fill="y")
            inner = tk.Frame(card, bg=C["card"])
            inner.pack(side="left", padx=16, pady=12)
            tk.Label(inner, text=title, bg=C["card"], fg=C["muted"],
                     font=(FONT, 8, "bold")).pack(anchor="w")
            v = tk.StringVar(value="0")
            self.stat_vars[key] = v
            tk.Label(inner, textvariable=v, bg=C["card"], fg=C["text"],
                     font=(FONT, 20, "bold")).pack(anchor="w")

        # Body: form (left) + table (right)
        body = tk.Frame(main, bg=C["bg"])
        body.pack(fill="both", expand=True)
        self._build_form(body)
        self._build_table(body)

    def _build_form(self, parent):
        form = tk.Frame(parent, bg=C["card"], highlightthickness=1,
                        highlightbackground=C["border"], width=320)
        form.pack(side="left", fill="y", padx=(0, 16))
        form.pack_propagate(False)

        self.form_title = tk.Label(
            form, text="Item Details", bg=C["card"], fg=C["text"],
            font=(FONT, 14, "bold"),
        )
        self.form_title.pack(anchor="w", padx=20, pady=(18, 4))
        tk.Label(
            form, text="Fill in the fields or double-click a row to edit.",
            bg=C["card"], fg=C["muted"], font=(FONT, 9), wraplength=270,
            justify="left",
        ).pack(anchor="w", padx=20, pady=(0, 10))

        self.vars = {k: tk.StringVar() for k in FIELDS}
        labels = [
            ("name", "Item Name"),
            ("item_id", "Item ID"),
            ("qty", "Quantity"),
            ("price", f"Item Price ({CURRENCY})"),
            ("discount", f"Discount Amount ({CURRENCY})"),
        ]
        entries = {}
        for key, text in labels:
            tk.Label(form, text=text, bg=C["card"], fg=C["muted"],
                     font=(FONT, 9, "bold")).pack(anchor="w", padx=20, pady=(8, 2))
            e = ttk.Entry(form, textvariable=self.vars[key], style="Modern.TEntry",
                          font=(FONT, 11))
            e.pack(fill="x", padx=20)
            entries[key] = e
        self.final_var = tk.StringVar(value=f"{CURRENCY}0.00")
        prev = tk.Frame(form, bg="#EEF2FF")
        prev.pack(fill="x", padx=20, pady=(14, 0))
        tk.Label(prev, text="FINAL PRICE", bg="#EEF2FF", fg=C["primary"],
                 font=(FONT, 8, "bold")).pack(side="left", padx=12, pady=10)
        tk.Label(prev, textvariable=self.final_var, bg="#EEF2FF", fg=C["primary"],
                 font=(FONT, 14, "bold")).pack(side="right", padx=12)
        for k in ("price", "discount"):
            self.vars[k].trace_add("write", lambda *_: self._update_preview())
        self.e_name = entries["name"]
        self.e_id = entries["item_id"]

        btns = tk.Frame(form, bg=C["card"])
        btns.pack(fill="x", padx=20, pady=(22, 0))
        btns.columnconfigure((0, 1), weight=1, uniform="b")
        self.add_btn = FlatButton(btns, "＋ Add Item", self.add_item,
                                  C["success"], C["success_hover"])
        self.add_btn.grid(row=0, column=0, sticky="ew", padx=(0, 5), pady=(0, 10))
        FlatButton(btns, "✔ Update", self.update_item, C["primary"],
                   C["primary_hover"]).grid(row=0, column=1, sticky="ew", padx=(5, 0), pady=(0, 10))
        FlatButton(btns, "🗑 Delete", self.delete_item, C["danger"],
                   C["danger_hover"]).grid(row=1, column=0, sticky="ew", padx=(0, 5))
        FlatButton(btns, "⟲ Clear", self.clear_form, C["neutral"],
                   C["neutral_hover"], fg=C["text"]).grid(row=1, column=1, sticky="ew", padx=(5, 0))

    def _build_table(self, parent):
        right = tk.Frame(parent, bg=C["bg"])
        right.pack(side="left", fill="both", expand=True)

        # Search bar
        bar = tk.Frame(right, bg=C["card"], highlightthickness=1,
                       highlightbackground=C["border"])
        bar.pack(fill="x", pady=(0, 10))
        tk.Label(bar, text="⌕", bg=C["card"], fg=C["muted"],
                 font=(FONT, 15)).pack(side="left", padx=(14, 4))
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        self.search_entry = tk.Entry(
            bar, textvariable=self.search_var, relief="flat", bg=C["card"],
            fg=C["text"], font=(FONT, 11), insertbackground=C["text"],
        )
        self.search_entry.pack(side="left", fill="x", expand=True, ipady=10)
        tk.Label(bar, text="Search by name or ID", bg=C["card"], fg=C["muted"],
                 font=(FONT, 9)).pack(side="right", padx=14)

        # Table
        wrap = tk.Frame(right, bg=C["card"], highlightthickness=1,
                        highlightbackground=C["border"])
        wrap.pack(fill="both", expand=True)

        cols = ("item_id", "name", "qty", "price", "discount", "final", "status")
        heads = {
            "item_id": ("ID", 90, "center"), "name": ("Item Name", 220, "w"),
            "qty": ("Qty", 70, "center"), "price": ("Price", 100, "e"),
            "discount": ("Discount", 100, "e"), "final": ("Final Price", 110, "e"), "status": ("Status", 110, "center"),
        }
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings",
                                 selectmode="browse")
        for c in cols:
            text, width, anchor = heads[c]
            self.tree.heading(c, text=text, command=lambda c=c: self.sort_by(c))
            self.tree.column(c, width=width, anchor=anchor)

        self.tree.tag_configure("odd", background=C["row_alt"])
        self.tree.tag_configure("low", background=C["low_bg"], foreground="#92400E")
        self.tree.tag_configure("out", background=C["out_bg"], foreground="#991B1B")

        vsb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Double-1>", lambda e: self.e_name.focus_set())

        # Legend
        leg = tk.Frame(right, bg=C["bg"])
        leg.pack(fill="x", pady=8)
        for color, text in [(C["low_bg"], f"Low stock (≤ {LOW_STOCK})"),
                            (C["out_bg"], "Out of stock")]:
            tk.Frame(leg, bg=color, width=14, height=14,
                     highlightthickness=1, highlightbackground=C["border"]
                     ).pack(side="left", padx=(0, 6))
            tk.Label(leg, text=text, bg=C["bg"], fg=C["muted"],
                     font=(FONT, 9)).pack(side="left", padx=(0, 16))

    def _build_statusbar(self):
        self.status = tk.StringVar(value="Ready")
        bar = tk.Frame(self.root, bg=C["sidebar"], height=28)
        bar.pack(side="bottom", fill="x")
        tk.Label(bar, textvariable=self.status, bg=C["sidebar"],
                 fg=C["sidebar_text"], font=(FONT, 9), anchor="w"
                 ).pack(side="left", padx=14)
        tk.Label(bar, text="Ctrl+N New  •  Ctrl+S Save/Update  •  Del Delete  •  Ctrl+F Search",
                 bg=C["sidebar"], fg=C["muted"], font=(FONT, 9)
                 ).pack(side="right", padx=14)

    def _bind_keys(self):
        r = self.root
        r.bind("<Control-n>", lambda e: self.clear_form())
        r.bind("<Control-s>", lambda e: self.update_item() if self.selected_id else self.add_item())
        r.bind("<Control-f>", lambda e: self.search_entry.focus_set())
        r.bind("<Delete>", lambda e: self.delete_item()
               if self.root.focus_get() == self.tree else None)
        r.bind("<Return>", lambda e: self.add_item()
               if self.root.focus_get() in (self.e_name, self.e_id) and not self.selected_id else None)

    # ------------------------------------------------------------------ data
    def _load(self):
        if os.path.exists(DB_FILE):
            with open(DB_FILE, newline="", encoding="utf-8") as f:
                self.items = [
                    {k: row.get(k, "") for k in FIELDS}
                    for row in csv.DictReader(f)
                ]
        elif os.path.exists(LEGACY_FILE):
            self._migrate_legacy()

    def _migrate_legacy(self):
        """Old format: '<name> <id> <qty> <discount> <price>' per line."""
        with open(LEGACY_FILE, encoding="utf-8") as f:
            for line in f:
                p = line.split()
                if len(p) >= 5:
                    self.items.append({
                        "name": " ".join(p[:-4]), "item_id": p[-4],
                        "qty": p[-3], "discount": p[-2], "price": p[-1],
                    })
        self._save()

    def _save(self):
        with open(DB_FILE, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(self.items)

    # ------------------------------------------------------------ validation
    def _read_form(self):
        v = {k: self.vars[k].get().strip() for k in FIELDS}
        if not v["name"]:
            return self._err("Item name is required.", self.e_name)
        if not v["item_id"]:
            return self._err("Item ID is required.", self.e_id)
        try:
            qty = int(v["qty"])
            if qty < 0:
                raise ValueError
        except ValueError:
            return self._err("Quantity must be a whole number (0 or more).")
        try:
            price = float(v["price"])
            if price < 0:
                raise ValueError
        except ValueError:
            return self._err("Item price must be a positive number.")
        try:
            disc = float(v["discount"] or 0)
            if disc < 0 or disc > price:
                raise ValueError
        except ValueError:
            return self._err("Discount price must be a number between 0 and the item price.")
        return {
            "name": v["name"], "item_id": v["item_id"], "qty": str(qty),
            "price": f"{price:.2f}", "discount": f"{disc:.2f}",
        }

    def _err(self, msg, widget=None):
        messagebox.showwarning("Invalid input", msg)
        if widget:
            widget.focus_set()
        return None

    def _find(self, item_id):
        return next((i for i in self.items if i["item_id"] == item_id), None)

    # --------------------------------------------------------------- actions
    def add_item(self):
        data = self._read_form()
        if not data:
            return
        if self._find(data["item_id"]):
            return self._err("An item with this ID already exists.", self.e_id)
        self.items.append(data)
        self._save()
        self.clear_form()
        self.refresh()
        self.status.set(f"Added “{data['name']}”")
        messagebox.showinfo("Item added", "Item added successfully!")

    def update_item(self):
        if not self.selected_id:
            return messagebox.showinfo("Update", "Select an item from the table first.")
        data = self._read_form()
        if not data:
            return
        if data["item_id"] != self.selected_id and self._find(data["item_id"]):
            return self._err("Another item already uses this ID.", self.e_id)
        target = self._find(self.selected_id)
        target.update(data)
        self._save()
        self.clear_form()
        self.refresh()
        self.status.set(f"Updated “{data['name']}”")

    def delete_item(self):
        if not self.selected_id:
            return messagebox.showinfo("Delete", "Select an item from the table first.")
        item = self._find(self.selected_id)
        if messagebox.askyesno("Delete item", f"Delete “{item['name']}” permanently?"):
            self.items.remove(item)
            self._save()
            self.clear_form()
            self.refresh()
            self.status.set(f"Deleted “{item['name']}”")

    def clear_form(self):
        for v in self.vars.values():
            v.set("")
        self.selected_id = None
        self.form_title.config(text="Item Details")
        if self.tree.selection():
            self.tree.selection_remove(self.tree.selection())
        self.e_name.focus_set()

    def on_select(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        item = self._find(sel[0])
        if not item:
            return
        self.selected_id = item["item_id"]
        for k in FIELDS:
            self.vars[k].set(item[k])
        self.form_title.config(text="Edit Item")
        self.status.set(f"Selected “{item['name']}”")

    def sort_by(self, col):
        self.sort_rev = not self.sort_rev if self.sort_col == col else False
        self.sort_col = col
        self.refresh()

    def export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", filetypes=[("CSV files", "*.csv")],
            initialfile=f"stationery_{datetime.now():%Y%m%d}.csv",
        )
        if path:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=FIELDS)
                w.writeheader()
                w.writerows(self.items)
            self.status.set(f"Exported {len(self.items)} items to {os.path.basename(path)}")

    # --------------------------------------------------------------- display
    @staticmethod
    def _final(item):
        """Selling price after the discount amount is taken off."""
        return max(float(item["price"]) - float(item["discount"] or 0), 0)

    def _update_preview(self):
        try:
            p = float(self.vars["price"].get() or 0)
            d = float(self.vars["discount"].get() or 0)
            self.final_var.set(f"{CURRENCY}{max(p - d, 0):,.2f}")
        except ValueError:
            self.final_var.set("—")

    @staticmethod
    def _status(qty):
        return "Out of stock" if qty == 0 else "Low stock" if qty <= LOW_STOCK else "In stock"

    def _sort_key(self, item):
        v = item[self.sort_col]
        if self.sort_col == "status":
            return int(item["qty"])
        if self.sort_col == "final":
            return self._final(item)
        if self.sort_col in ("qty", "price", "discount"):
            return float(v or 0)
        return v.lower()

    def refresh(self):
        q = self.search_var.get().strip().lower() if hasattr(self, "search_var") else ""
        rows = [i for i in self.items
                if q in i["name"].lower() or q in i["item_id"].lower()]
        rows.sort(key=self._sort_key, reverse=self.sort_rev)

        self.tree.delete(*self.tree.get_children())
        for n, it in enumerate(rows):
            qty = int(it["qty"])
            tag = "out" if qty == 0 else "low" if qty <= LOW_STOCK else ("odd" if n % 2 else "")
            self.tree.insert(
                "", "end", iid=it["item_id"], tags=(tag,),
                values=(it["item_id"], it["name"], qty,
                        f"{CURRENCY}{float(it['price']):,.2f}",
                        f"-{CURRENCY}{float(it['discount']):,.2f}",
                        f"{CURRENCY}{self._final(it):,.2f}",
                        self._status(qty)),
            )
        if self.selected_id and self.tree.exists(self.selected_id):
            self.tree.selection_set(self.selected_id)

        total_units = sum(int(i["qty"]) for i in self.items)
        value = sum(int(i["qty"]) * self._final(i) for i in self.items)
        low = sum(1 for i in self.items if int(i["qty"]) <= LOW_STOCK)
        self.stat_vars["items"].set(str(len(self.items)))
        self.stat_vars["units"].set(f"{total_units:,}")
        self.stat_vars["value"].set(f"{CURRENCY}{value:,.0f}")
        self.stat_vars["low"].set(str(low))
        if q:
            self.status.set(f"{len(rows)} result(s) for “{q}”")

    def _tick(self):
        self.clock.config(text=datetime.now().strftime("%A, %d %B %Y   %I:%M:%S %p"))
        self.root.after(1000, self._tick)

    def quit_app(self):
        if messagebox.askyesno("Quit", "Do you want to quit?"):
            self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    StationeryApp(root)
    root.mainloop()