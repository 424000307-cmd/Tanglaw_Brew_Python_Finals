import os


DEFAULT_SERVER_URL = os.environ.get("BREWDESK_URL", "http://127.0.0.1:8000")

REQUEST_TIMEOUT_SECONDS = 5  
AUTO_REFRESH_MS = 5000       

STATUS_COLORS = {
    "PENDING": "#fbefc9",
    "PREPARING": "#dbe8f7",
    "READY": "#d8efdf",
    "COMPLETED": "#ececec",
    "CANCELLED": "#f3dcda",
}
