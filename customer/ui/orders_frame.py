"""Live order queue: Treeview of orders + buttons to advance / cancel them."""
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from config import AUTO_REFRESH_MS, STATUS_COLORS

# Drop-down choice -> query parameters sent to GET /api/orders/
FILTERS = {
    "Active orders": {"active": "1"},
    "Today (all statuses)": {"today": "1"},
    "All orders": {},
    "Pending": {"status": "PENDING"},
    "Preparing": {"status": "PREPARING"},
    "Ready": {"status": "READY"},
    "Completed": {"status": "COMPLETED"},
    "Cancelled": {"status": "CANCELLED"},
}


def format_time(iso_text):
    return datetime.fromisoformat(iso_text).astimezone().strftime("%b %d, %I:%M %p")


class OrdersFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        self.orders = {}          # order id (int) -> order dict from the API
        self._after_id = None

        # ---- toolbar
        bar = ttk.Frame(self)
        bar.pack(fill="x", pady=(0, 8))
        ttk.Label(bar, text="Show:").pack(side="left")
        self.filter_var = tk.StringVar(value="Active orders")
        box = ttk.Combobox(bar, textvariable=self.filter_var, values=list(FILTERS), state="readonly", width=20)
        box.pack(side="left", padx=6)
        box.bind("<<ComboboxSelected>>", lambda _e: self.refresh())
        ttk.Button(bar, text="Refresh", command=self.refresh).pack(side="left", padx=6)
        self.auto_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text="Auto-refresh", variable=self.auto_var).pack(side="left", padx=6)
        self.info_var = tk.StringVar()
        ttk.Label(bar, textvariable=self.info_var, style="Muted.TLabel").pack(side="right")

        # ---- table
        columns = ("id", "customer", "items", "total", "time", "status")
        self.tree = ttk.Treeview(self, columns=columns, show="headings", selectmode="browse", height=12)
        headings = {"id": ("Order", 60), "customer": ("Customer", 110), "items": ("Items", 330),
                    "total": ("Total", 90), "time": ("Placed", 120), "status": ("Status", 100)}
        for name, (title, width) in headings.items():
            self.tree.heading(name, text=title)
            self.tree.column(name, width=width, anchor="e" if name == "total" else "w",
                             stretch=(name == "items"))
        for status, color in STATUS_COLORS.items():
            self.tree.tag_configure(status, background=color)

        scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="top", fill="both", expand=True)
        scrollbar.place(in_=self.tree, relx=1.0, rely=0, relheight=1.0, anchor="ne")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_buttons())

        # ---- detail + action buttons
        lower = ttk.Frame(self)
        lower.pack(fill="x", pady=(10, 0))
        self.detail_var = tk.StringVar(value="Select an order to see its details.")
        ttk.Label(lower, textvariable=self.detail_var, wraplength=600, justify="left").pack(side="left", anchor="n")

        actions = ttk.Frame(lower)
        actions.pack(side="right")
        self.advance_button = ttk.Button(actions, text="Advance status", command=self.advance, state="disabled")
        self.advance_button.pack(side="left", padx=6)
        self.cancel_button = ttk.Button(actions, text="Cancel order", command=self.cancel, state="disabled")
        self.cancel_button.pack(side="left")

        self._schedule_auto_refresh()

    # ----------------------------------------------------------- data loading
    def refresh(self, quiet=False):
        params = FILTERS[self.filter_var.get()]
        client = self.app.client
        self.app.call(
            self,
            lambda: client.list_orders(params),
            self._show_orders,
            on_error=(lambda e: self.info_var.set("Could not refresh")) if quiet else self._load_failed,
        )

    def _load_failed(self, error):
        self.info_var.set("Could not refresh")
        messagebox.showerror("Order queue", str(error))

    def _show_orders(self, orders):
        selected = self._selected_id()
        self.orders = {o["id"]: o for o in orders}

        self.tree.delete(*self.tree.get_children())
        for order in orders:
            items = ", ".join(f"{line['quantity']}x {line['name']}" for line in order["items"])
            self.tree.insert(
                "", "end", iid=str(order["id"]), tags=(order["status"],),
                values=(f"#{order['id']}", order["customer"], items, f"₱{order['total_amount']}",
                        format_time(order["created_at"]), order["status_label"]),
            )
        if selected in self.orders:
            self.tree.selection_set(str(selected))
        self.info_var.set(f"{len(orders)} order(s) · updated {datetime.now().strftime('%I:%M:%S %p')}")
        self._update_buttons()

    def _schedule_auto_refresh(self):
        def tick():
            if self.auto_var.get() and self.app.notebook and self.app.notebook.select() == str(self):
                self.refresh(quiet=True)
            self._after_id = self.after(AUTO_REFRESH_MS, tick)

        self._after_id = self.after(AUTO_REFRESH_MS, tick)

    def destroy(self):
        if self._after_id:
            self.after_cancel(self._after_id)
        super().destroy()

    # --------------------------------------------------------------- actions
    def _selected_id(self):
        chosen = self.tree.selection()
        return int(chosen[0]) if chosen else None

    def _selected_order(self):
        order_id = self._selected_id()
        return self.orders.get(order_id) if order_id else None

    @staticmethod
    def _forward_status(order):
        """The next 'normal' step (anything except Cancelled), or None."""
        for status in order["next_statuses"]:
            if status != "CANCELLED":
                return status
        return None

    def _update_buttons(self):
        order = self._selected_order()
        if not order:
            self.detail_var.set("Select an order to see its details.")
            self.advance_button.configure(text="Advance status", state="disabled")
            self.cancel_button.configure(state="disabled")
            return

        lines = "\n".join(
            f"  {l['quantity']} x {l['name']}  @ ₱{l['unit_price']}  =  ₱{l['line_total']}" for l in order["items"]
        )
        note = f"\nNote: {order['notes']}" if order["notes"] else ""
        self.detail_var.set(f"Order #{order['id']} for {order['customer']}\n{lines}{note}")

        forward = self._forward_status(order)
        if forward:
            self.advance_button.configure(text=f"Mark as {forward.title()}", state="normal")
        else:
            self.advance_button.configure(text="Advance status", state="disabled")
        self.cancel_button.configure(state="normal" if "CANCELLED" in order["next_statuses"] else "disabled")

    def advance(self):
        order = self._selected_order()
        forward = self._forward_status(order) if order else None
        if forward:
            self._set_status(order["id"], forward)

    def cancel(self):
        order = self._selected_order()
        if order and messagebox.askyesno("Cancel order", f"Cancel order #{order['id']}? Its stock will be returned."):
            self._set_status(order["id"], "CANCELLED")

    def _set_status(self, order_id, status):
        client = self.app.client
        self.advance_button.configure(state="disabled")
        self.cancel_button.configure(state="disabled")
        self.app.call(
            self,
            lambda: client.set_order_status(order_id, status),
            lambda _result: self.refresh(),
            on_error=self._status_failed,
        )

    def _status_failed(self, error):
        messagebox.showerror("Could not update order", str(error))
        self.refresh()
