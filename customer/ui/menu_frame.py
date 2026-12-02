"""Menu & stock management: view items, add/edit, toggle Available / Out of Stock."""
import tkinter as tk
from tkinter import messagebox, ttk

CATEGORIES = {"Coffee": "COFFEE", "Tea & Others": "TEA", "Pastry": "PASTRY"}


class MenuFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        self.items = {}   # menu item id -> dict from the API

        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 8))
        ttk.Button(bar, text="Add item", command=self.add_item).pack(side="left")
        self.edit_button = ttk.Button(bar, text="Edit selected", command=self.edit_item, state="disabled")
        self.edit_button.pack(side="left", padx=6)
        self.toggle_button = ttk.Button(bar, text="Toggle availability", command=self.toggle_item, state="disabled")
        self.toggle_button.pack(side="left")
        ttk.Button(bar, text="Refresh", command=self.refresh).pack(side="right")

        columns = ("name", "category", "price", "stock", "availability")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", selectmode="browse", height=14)
        spec = {"name": ("Item", 260, "w"), "category": ("Category", 130, "w"), "price": ("Price", 90, "e"),
                "stock": ("Stock", 80, "e"), "availability": ("Availability", 130, "w")}
        for name, (title, width, anchor) in spec.items():
            self.tree.heading(name, text=title)
            self.tree.column(name, width=width, anchor=anchor, stretch=(name == "name"))
        self.tree.tag_configure("out", background="#f3dcda")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_buttons())
        self.tree.bind("<Double-1>", lambda _e: self.edit_item())

    # -------------------------------------------------------------- loading
    def refresh(self):
        client = self.app.client
        self.app.call(self, client.list_menu, self._show_items,
                      on_error=lambda e: messagebox.showerror("Menu", str(e)))

    def _show_items(self, items):
        selected = self._selected_id()
        self.items = {i["id"]: i for i in items}
        self.tree.delete(*self.tree.get_children())
        for item in items:
            available = item["is_available"]
            self.tree.insert(
                "", "end", iid=str(item["id"]), tags=() if available else ("out",),
                values=(item["name"], item["category_label"], f"₱{item['price']}", item["stock_quantity"],
                        "Available" if available else "Out of Stock"),
            )
        if selected in self.items:
            self.tree.selection_set(str(selected))
        self._update_buttons()

    def _selected_id(self):
        chosen = self.tree.selection()
        return int(chosen[0]) if chosen else None

    def _update_buttons(self):
        state = "normal" if self._selected_id() else "disabled"
        self.edit_button.configure(state=state)
        self.toggle_button.configure(state=state)

    # -------------------------------------------------------------- actions
    def add_item(self):
        ItemDialog(self, self.app, item=None, on_saved=self.refresh)

    def edit_item(self):
        item = self.items.get(self._selected_id())
        if item:
            ItemDialog(self, self.app, item=item, on_saved=self.refresh)

    def toggle_item(self):
        item_id = self._selected_id()
        if not item_id:
            return
        client = self.app.client
        self.app.call(
            self,
            lambda: client.toggle_menu_item(item_id),
            lambda _r: self.refresh(),
            on_error=lambda e: messagebox.showerror("Could not change availability", str(e)),
        )


class ItemDialog(tk.Toplevel):
    """Pop-up form used for both 'Add item' (item=None) and 'Edit item'."""

    def __init__(self, parent, app, item, on_saved):
        super().__init__(parent)
        self.app, self.item, self.on_saved = app, item, on_saved
        self.title("Edit menu item" if item else "Add menu item")
        self.transient(parent.winfo_toplevel())
        self.resizable(False, False)

        form = ttk.Frame(self, padding=18)
        form.pack()

        category_label = next((k for k, v in CATEGORIES.items() if item and v == item["category"]), "Coffee")
        self.name_var = tk.StringVar(value=item["name"] if item else "")
        self.category_var = tk.StringVar(value=category_label)
        self.price_var = tk.StringVar(value=item["price"] if item else "")
        self.stock_var = tk.StringVar(value=str(item["stock_quantity"]) if item else "0")
        self.desc_var = tk.StringVar(value=item["description"] if item else "")
        self.available_var = tk.BooleanVar(value=item["is_available"] if item else True)

        rows = [
            ("Name", ttk.Entry(form, textvariable=self.name_var, width=30)),
            ("Category", ttk.Combobox(form, textvariable=self.category_var, values=list(CATEGORIES),
                                      state="readonly", width=27)),
            ("Price (₱)", ttk.Entry(form, textvariable=self.price_var, width=30)),
            ("Stock", ttk.Entry(form, textvariable=self.stock_var, width=30)),
            ("Description", ttk.Entry(form, textvariable=self.desc_var, width=30)),
        ]
        for row, (label, widget) in enumerate(rows):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", pady=4)
            widget.grid(row=row, column=1, pady=4, padx=(10, 0))
        ttk.Checkbutton(form, text="Available for ordering", variable=self.available_var).grid(
            row=len(rows), column=1, sticky="w", pady=4, padx=(10, 0)
        )

        self.error_var = tk.StringVar()
        ttk.Label(form, textvariable=self.error_var, style="Error.TLabel", wraplength=320, justify="left").grid(
            row=len(rows) + 1, column=0, columnspan=2, sticky="w", pady=(6, 0)
        )

        buttons = ttk.Frame(form)
        buttons.grid(row=len(rows) + 2, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right", padx=(6, 0))
        self.save_button = ttk.Button(buttons, text="Save", command=self.save)
        self.save_button.pack(side="right")

        self.grab_set()
        rows[0][1].focus_set()

    def save(self):
        try:
            stock = int(self.stock_var.get())
        except ValueError:
            self.error_var.set("Stock must be a whole number.")
            return

        payload = {
            "name": self.name_var.get().strip(),
            "category": CATEGORIES[self.category_var.get()],
            "price": self.price_var.get().strip(),
            "stock_quantity": stock,
            "description": self.desc_var.get().strip(),
            "is_available": bool(self.available_var.get()),
        }
        client = self.app.client
        if self.item:
            call = lambda: client.update_menu_item(self.item["id"], payload)
        else:
            call = lambda: client.create_menu_item(payload)

        self.save_button.state(["disabled"])
        self.error_var.set("Saving…")
        self.app.call(self, call, self._saved, self._failed)

    def _saved(self, _result):
        self.on_saved()
        self.destroy()

    def _failed(self, error):
        self.save_button.state(["!disabled"])
        self.error_var.set(str(error))
