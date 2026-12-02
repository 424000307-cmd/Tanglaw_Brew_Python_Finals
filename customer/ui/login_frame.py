"""Staff login screen: server address + username + password."""
import tkinter as tk
from tkinter import ttk


class LoginFrame(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=30)
        self.app = app

        box = ttk.Frame(self, padding=24)
        box.place(relx=0.5, rely=0.45, anchor="center")

        ttk.Label(box, text="BrewDesk", style="Title.TLabel").grid(row=0, column=0, columnspan=2, pady=(0, 2))
        ttk.Label(box, text="Staff sign-in", style="Muted.TLabel").grid(row=1, column=0, columnspan=2, pady=(0, 16))

        self.url_var = tk.StringVar(value=app.client.base_url)
        self.user_var = tk.StringVar()
        self.pass_var = tk.StringVar()

        ttk.Label(box, text="Server address").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(box, textvariable=self.url_var, width=32).grid(row=2, column=1, pady=4, padx=(10, 0))
        ttk.Label(box, text="Username").grid(row=3, column=0, sticky="w", pady=4)
        self.user_entry = ttk.Entry(box, textvariable=self.user_var, width=32)
        self.user_entry.grid(row=3, column=1, pady=4, padx=(10, 0))
        ttk.Label(box, text="Password").grid(row=4, column=0, sticky="w", pady=4)
        self.pass_entry = ttk.Entry(box, textvariable=self.pass_var, show="•", width=32)
        self.pass_entry.grid(row=4, column=1, pady=4, padx=(10, 0))

        self.login_button = ttk.Button(box, text="Log in", command=self.submit)
        self.login_button.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(14, 6))

        self.message_var = tk.StringVar()
        ttk.Label(box, textvariable=self.message_var, style="Error.TLabel", wraplength=360, justify="left").grid(
            row=6, column=0, columnspan=2, sticky="w"
        )

        self.user_entry.focus_set()
        self.bind_all("<Return>", lambda _e: self.submit() if self.winfo_exists() else None)

    def submit(self):
        username = self.user_var.get().strip()
        password = self.pass_var.get()
        if not username or not password:
            self.message_var.set("Enter your username and password.")
            return

        self.app.client.base_url = self.url_var.get().strip().rstrip("/")
        self.login_button.state(["disabled"])
        self.message_var.set("Signing in…")
        client = self.app.client

        self.app.call(self, lambda: client.login(username, password), self._logged_in, self._failed)

    def _logged_in(self, user):
        if not user.get("is_staff"):
            # A customer account was used. Discard its token and refuse access.
            self.app.client.token = None
            self._failed(Exception("This account is not a staff account. Customers use the website."))
            return
        self.unbind_all("<Return>")
        self.app.show_dashboard(user["username"])

    def _failed(self, error):
        self.login_button.state(["!disabled"])
        self.message_var.set(str(error))  # ServerUnreachable already has a helpful message
        self.pass_var.set("")
