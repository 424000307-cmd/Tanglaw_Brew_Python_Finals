import tkinter as tk
from tkinter import messagebox, ttk

from api_client import ApiClient, ApiClientError, ServerUnreachable
from config import DEFAULT_SERVER_URL
from ui.async_task import run_in_background
from ui.login_frame import LoginFrame
from ui.menu_frame import MenuFrame
from ui.orders_frame import OrdersFrame
from ui.summary_frame import SummaryFrame


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Tanglaw Brew -Staff Dashboard")
        self.geometry("1040x640")
        self.minsize(880, 540)

        self._setup_style()
        self.client = ApiClient(DEFAULT_SERVER_URL)
        self.username = None
        self.notebook = None

        # Bottom status bar: always visible, shows connection state.
        self.status_bar = tk.Frame(self, bg="#16302b")
        self.status_bar.pack(side="bottom", fill="x")
        self.connection_var = tk.StringVar(value="Not connected")
        self.connection_label = tk.Label(
            self.status_bar, textvariable=self.connection_var, bg="#16302b", fg="#f1f4ef",
            anchor="w", padx=12, pady=5,
        )
        self.connection_label.pack(side="left", fill="x")

        self.body = ttk.Frame(self)
        self.body.pack(side="top", fill="both", expand=True)

        self.show_login()

    # styling
    def _setup_style(self):
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Treeview", rowheight=28, font=("Segoe UI", 10))
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"))
        style.configure("TButton", padding=(10, 5))
        style.configure("Title.TLabel", font=("Georgia", 20, "bold"))
        style.configure("Card.TLabel", font=("Georgia", 28, "bold"))
        style.configure("Muted.TLabel", foreground="#5d6a66")
        style.configure("Error.TLabel", foreground="#a63a32")

    # connection feedback
    def set_connection(self, ok, detail=""):
        if ok:
            self.connection_var.set(f"●  Connected to {self.client.base_url}")
            self.status_bar.configure(bg="#2f7a4d")
            self.connection_label.configure(bg="#2f7a4d")
        else:
            self.connection_var.set(f"●  Server unreachable - {detail}")
            self.status_bar.configure(bg="#a63a32")
            self.connection_label.configure(bg="#a63a32")

    # shared API caller
    def call(self, owner, func, on_success=None, on_error=None):

        def success(result):
            self.set_connection(True)
            if on_success:
                on_success(result)

        def failure(error):
            if isinstance(error, ServerUnreachable):
                self.set_connection(False, "check that Django is running")
            elif isinstance(error, ApiClientError):
                self.set_connection(True)
                if error.status == 401 and self.username:
                    messagebox.showwarning("Session ended", "Please log in again.")
                    self.show_login()
                    return
            if on_error:
                on_error(error)
            else:
                messagebox.showerror("Tanglaw Brew", str(error))

        run_in_background(owner, func, success, failure)

    # screens
    def _clear_body(self):
        self.notebook = None
        for child in self.body.winfo_children():
            child.destroy()

    def show_login(self):
        self.username = None
        self.client.token = None
        self._clear_body()
        LoginFrame(self.body, self).pack(fill="both", expand=True)

    def show_dashboard(self, username):
        self.username = username
        self._clear_body()

        header = ttk.Frame(self.body, padding=(14, 10))
        header.pack(fill="x")
        ttk.Label(header, text="Tanglaw Brew counter", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="Log out", command=self.logout).pack(side="right")
        ttk.Label(header, text=f"Signed in as {username}", style="Muted.TLabel").pack(side="right", padx=12)

        self.notebook = ttk.Notebook(self.body)
        self.notebook.pack(fill="both", expand=True, padx=14, pady=(0, 10))
        self.orders_tab = OrdersFrame(self.notebook, self)
        self.menu_tab = MenuFrame(self.notebook, self)
        self.summary_tab = SummaryFrame(self.notebook, self)
        self.notebook.add(self.orders_tab, text="  Order queue  ")
        self.notebook.add(self.menu_tab, text="  Menu & stock  ")
        self.notebook.add(self.summary_tab, text="  Daily summary  ")
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        for tab in (self.orders_tab, self.menu_tab, self.summary_tab):
            tab.refresh()

    def _on_tab_changed(self, _event):
        selected = self.nametowidget(self.notebook.select())
        selected.refresh()

    def logout(self):
      
        old_session = ApiClient(self.client.base_url)
        old_session.token = self.client.token
        run_in_background(self, old_session.logout)
        self.show_login()
