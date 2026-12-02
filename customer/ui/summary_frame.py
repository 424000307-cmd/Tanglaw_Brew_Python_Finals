"""Daily summary: counts and total sales for today, read from the database via the API."""
import tkinter as tk
from tkinter import messagebox, ttk


class SummaryFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=20)
        self.app = app

        top = ttk.Frame(self)
        top.pack(fill="x")
        self.date_var = tk.StringVar(value="Today")
        ttk.Label(top, textvariable=self.date_var, style="Title.TLabel").pack(side="left")
        ttk.Button(top, text="Refresh", command=self.refresh).pack(side="right")

        grid = ttk.Frame(self)
        grid.pack(fill="x", pady=24)
        self.values = {}
        cards = [
            ("active_orders", "Active orders right now"),
            ("completed_today", "Completed today"),
            ("cancelled_today", "Cancelled today"),
            ("orders_today", "All orders placed today"),
            ("total_sales", "Total sales today (completed)"),
        ]
        for column, (key, label) in enumerate(cards):
            card = ttk.Frame(grid, padding=14, relief="solid", borderwidth=1)
            card.grid(row=0, column=column, sticky="nsew", padx=6)
            grid.columnconfigure(column, weight=1, uniform="cards")
            var = tk.StringVar(value="-")
            ttk.Label(card, textvariable=var, style="Card.TLabel").pack(anchor="w")
            ttk.Label(card, text=label, style="Muted.TLabel", wraplength=150).pack(anchor="w", pady=(4, 0))
            self.values[key] = var

        ttk.Label(
            self,
            text="Sales count only orders that were placed today and are marked Completed.",
            style="Muted.TLabel",
        ).pack(anchor="w")

    def refresh(self):
        client = self.app.client
        self.app.call(self, client.daily_summary, self._show,
                      on_error=lambda e: messagebox.showerror("Daily summary", str(e)))

    def _show(self, data):
        self.date_var.set(f"Summary for {data['date']}")
        for key in ("active_orders", "completed_today", "cancelled_today", "orders_today"):
            self.values[key].set(str(data[key]))
        self.values["total_sales"].set(f"₱{data['total_sales']}")
