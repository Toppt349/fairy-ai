"""A real little web site on 127.0.0.1 and a way to run agent-thread code while Qt keeps running (shared by the browser tests)."""

import asyncio
import functools
import http.server
import os
import tempfile
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --no-sandbox")

from PySide6.QtWidgets import QApplication  # noqa: E402

PAGES = {
    "index.html": """<title>Shop</title><h1>Fairy shop</h1>
<a href="list.html">Products</a> <a href="login.html">Sign in</a>
<button id=b onclick="document.title='Clicked'">Say hi</button>
<input id=q placeholder="Search"><button onclick="location.href='result.html?q='+document.getElementById('q').value">Go</button>
<button style="display:none">Hidden</button><button disabled>Off</button>
<button onclick="document.body.insertAdjacentHTML('beforeend','<p id=done>Done</p>')">Delete account</button>
<select id=s><option>One</option><option>Two</option></select>""",
    "list.html": "<title>Products</title><h1>Products</h1><p>Tea 40 baht</p><a href='index.html'>Home</a>"
    + "<p style='margin-top:3000px'>The end</p>",
    "login.html": "<title>Sign in</title><input name=user placeholder=User><input type=password placeholder=Secret><button>Sign in</button>",
    "result.html": "<title>Result</title><script>document.write('<h1>Result for '+decodeURIComponent(location.search.slice(3))+'</h1>')</script>",
    "late.html": "<title>Late</title><script>setTimeout(()=>document.body.insertAdjacentHTML('beforeend','<button>Appeared</button>'),900)</script>",
    "dialog.html": "<title>Dialog</title><button onclick=\"alert('hi'); if (confirm('sure?')) document.title='yes'; else document.title='no'\">Ask</button>",
    "popup.html": "<title>Popup</title><a href='list.html' target='_blank'>Open new</a>",
    "download.html": "<title>Download</title><a href='list.html' download='x.txt'>Get file</a>",
}


class Site:
    def __init__(self):
        self.folder = tempfile.TemporaryDirectory()
        for name, body in PAGES.items():
            with open(os.path.join(self.folder.name, name), "w", encoding="utf-8") as file:
                file.write("<meta charset=utf-8>" + body)
        handler = functools.partial(_Quiet, directory=self.folder.name)
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_port}/"

    def close(self):
        self.server.shutdown()
        self.server.server_close()
        self.folder.cleanup()


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):  # noqa: N802
        if self.path.startswith("/hang"):
            time.sleep(6)
        try:
            super().do_GET()
        except OSError:  # The page gave up and closed the connection
            pass


def application():
    return QApplication.instance() or QApplication([])


def run_in_thread(coroutine_function, *, seconds=60):
    """Run `await coroutine_function()` in a worker thread (like the agent) while this thread pumps Qt."""
    app = application()
    box = {}

    def work():
        try:
            box["result"] = asyncio.run(coroutine_function())
        except BaseException as error:  # noqa: BLE001 - re-raised below
            box["error"] = error

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    end = time.monotonic() + seconds
    while thread.is_alive() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.005)
    if thread.is_alive():
        raise TimeoutError("worker thread did not finish")
    if "error" in box:
        raise box["error"]
    return box.get("result")
