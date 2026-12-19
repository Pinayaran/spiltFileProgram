"""Background-thread plumbing: run a script off the GUI thread and stream its
print() output back into a queue the GUI thread can drain."""

import queue
import sys
import threading
from pathlib import Path

DONE = "__DONE__"


class TextRedirector:
    """Sends print() output to the GUI queue, and optionally to a log file."""

    def __init__(self, log_queue, log_file=None):
        self.log_queue = log_queue
        self.log_file = Path(log_file) if log_file else None
        if self.log_file:
            self.log_file.parent.mkdir(parents=True, exist_ok=True)

    def write(self, text):
        # print() calls write() twice: once with the text, once with "\n".
        # Only skip a genuinely empty write — stripping here would drop the
        # standalone "\n" and glue every line together in the console.
        if not text:
            return

        self.log_queue.put(text)
        if self.log_file:
            with self.log_file.open("a", encoding="utf-8") as handle:
                handle.write(text)

    def flush(self):
        pass


class _StdoutDispatcher:
    """A single, permanent replacement for sys.stdout that routes each thread's
    print() output to the redirector registered for that thread.

    Because sys.stdout is process-wide, having every TaskRunner swap it in and
    out only works for one job at a time. Instead we install this dispatcher
    once and let each worker thread register its own redirector — so several
    jobs can run at once and their output stays separated by thread. Threads
    with nothing registered (the GUI main thread, stray library threads) fall
    through to the real stdout.
    """

    def __init__(self, real_stdout):
        self._real = real_stdout
        self._routes = {}  # thread ident -> TextRedirector
        self._lock = threading.Lock()

    def register(self, ident, redirector):
        with self._lock:
            self._routes[ident] = redirector

    def unregister(self, ident):
        with self._lock:
            self._routes.pop(ident, None)

    def write(self, text):
        with self._lock:
            target = self._routes.get(threading.get_ident())
        (target or self._real).write(text)

    def flush(self):
        self._real.flush()


_dispatcher = None
_dispatcher_lock = threading.Lock()


def _ensure_dispatcher():
    """Install the shared stdout dispatcher on first use (idempotent)."""
    global _dispatcher
    with _dispatcher_lock:
        if _dispatcher is None:
            _dispatcher = _StdoutDispatcher(sys.stdout)
            sys.stdout = _dispatcher
    return _dispatcher


class TaskRunner:
    """Runs one job at a time in a daemon thread with stdout redirected."""

    def __init__(self, log_file=None):
        self.log_queue = queue.Queue()
        self.log_file = log_file
        self.stop_event = threading.Event()
        self._thread = None

    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self, job):
        """job(stop_event) runs in the background; it may print() freely."""
        if self.is_running():
            return False

        self.stop_event.clear()
        self._thread = threading.Thread(
            target=self._run, args=(job,), daemon=True
        )
        self._thread.start()
        return True

    def request_stop(self):
        self.stop_event.set()

    def _run(self, job):
        # Route only THIS thread's print() to our queue; other jobs keep their
        # own routes, so multiple tabs can run at the same time.
        dispatcher = _ensure_dispatcher()
        ident = threading.get_ident()
        dispatcher.register(ident, TextRedirector(self.log_queue, self.log_file))
        try:
            job(self.stop_event)
        except Exception as exc:
            print(f"\nERROR: {exc}\n")
        finally:
            dispatcher.unregister(ident)
            self.log_queue.put(DONE)
