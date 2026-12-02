"""Run a slow function (a network call) in a background thread so the window
never freezes, then deliver the result back on Tkinter's main thread.

Tkinter widgets must only be touched from the main thread, so the worker thread
puts its result into a Queue and the main thread picks it up with `after()`.
"""
import queue
import threading


def run_in_background(owner, func, on_success=None, on_error=None):
    """Call func() in a thread; then call on_success(result) or on_error(exception)
    on the main thread. If `owner` (a widget) is destroyed meanwhile, the result is dropped."""
    results = queue.Queue()

    def worker():
        try:
            results.put((True, func()))
        except Exception as error:  # noqa: BLE001 - we hand every error to the UI
            results.put((False, error))

    def poll():
        try:
            ok, value = results.get_nowait()
        except queue.Empty:
            if owner.winfo_exists():
                owner.after(40, poll)
            return
        if not owner.winfo_exists():
            return
        if ok:
            if on_success:
                on_success(value)
        elif on_error:
            on_error(value)

    threading.Thread(target=worker, daemon=True).start()
    owner.after(40, poll)
