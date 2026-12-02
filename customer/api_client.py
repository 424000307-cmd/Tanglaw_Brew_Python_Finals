import requests

from config import DEFAULT_SERVER_URL, REQUEST_TIMEOUT_SECONDS


class ApiClientError(Exception):
    def __init__(self, status, message, details=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.details = details or {}

    def __str__(self):
        if self.details:
            extra = "; ".join(f"{field}: {text}" for field, text in self.details.items())
            return f"{self.message} ({extra})"
        return self.message


class ServerUnreachable(ApiClientError):
    def __init__(self, base_url):
        super().__init__(
            0,
            f"Cannot reach the server at {base_url}. "
            "Is 'python manage.py runserver' running, and is the address correct?",
        )


class ApiClient:
    def __init__(self, base_url=DEFAULT_SERVER_URL):
        self.base_url = base_url.rstrip("/")
        self.token = None

    # Main
    def _request(self, method, path, json=None, params=None):
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Token {self.token}"
        try:
            response = requests.request(
                method,
                f"{self.base_url}{path}",
                json=json,
                params=params,
                headers=headers,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except (requests.ConnectionError, requests.Timeout):
            raise ServerUnreachable(self.base_url)
        except requests.RequestException as error:  
            raise ApiClientError(0, f"Request failed: {error}")

        try:
            data = response.json()
        except ValueError:
            data = None

        if not response.ok:
            if isinstance(data, dict) and "error" in data:
                raise ApiClientError(response.status_code, data["error"], data.get("details"))
            raise ApiClientError(response.status_code, f"Server returned HTTP {response.status_code}.")
        if data is None:
            raise ApiClientError(response.status_code, "Server sent an unexpected (non-JSON) reply.")
        return data

    # auth
    def login(self, username, password):
        data = self._request("POST", "/api/auth/login/", json={"username": username, "password": password})
        self.token = data["token"]
        return data["user"]

    def logout(self):
        try:
            if self.token:
                self._request("POST", "/api/auth/logout/")
        finally:
            self.token = None

    # orders
    def list_orders(self, params=None):
        return self._request("GET", "/api/orders/", params=params)["results"]

    def set_order_status(self, order_id, status):
        return self._request("PATCH", f"/api/orders/{order_id}/", json={"status": status})

    # menu
    def list_menu(self):
        return self._request("GET", "/api/menu/")["results"]

    def create_menu_item(self, payload):
        return self._request("POST", "/api/menu/", json=payload)

    def update_menu_item(self, item_id, payload):
        return self._request("PATCH", f"/api/menu/{item_id}/", json=payload)

    def toggle_menu_item(self, item_id):
        return self._request("POST", f"/api/menu/{item_id}/toggle/")

    def daily_summary(self):
        return self._request("GET", "/api/summary/")
