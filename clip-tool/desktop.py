"""Desktop entry point for PT Auto Edit. Each tool runs in its own Python process."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from urllib.request import ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parent
FOLDERS = {"clip": ROOT, "edit": ROOT.parent / "edit-tool"}
PORTS = {"clip": 8765, "edit": 8771}
HOME = {"clip": "/", "edit": "/editor"}
INFO = "/desktop/instance"
LIVE = "/desktop/window"


def origin(tool):
    return f"http://localhost:{PORTS[tool]}"


def browser():
    for relative in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
        for location in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(location)
            if base and (Path(base) / relative).is_file():
                return str(Path(base) / relative)
    raise RuntimeError("Install Chrome or Edge to open PT Auto Edit.")


def revision(tool):
    digest = hashlib.sha256(Path(__file__).read_bytes())
    for p in sorted(FOLDERS[tool].glob("*.py")):
        digest.update(p.name.encode())
        digest.update(p.read_bytes())
    return digest.hexdigest()


def has_jobs(app):
    exports = list(app.EXPORTS.values())
    processes = [e.get("proc") for e in exports]
    for name in ("JOBS", "SETUP_JOBS", "WORD_JOBS"):
        processes.extend(getattr(app, name, {}).copy().values())
    if any(e.get("timer") for e in exports) or any(p and p.poll() is None for p in processes):
        return True
    if hasattr(app, "editor"):
        ed = app.editor
        with ed.LOCK:
            return (any(job.get("state") == "running" for jobs in ed.JOBS.values() for job in jobs.values())
                    or any(job.get("state") == "working" for job in ed.RMBG.copy().values()))
    return False


class DesktopServer(ThreadingHTTPServer):
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def process_request(self, request, address):
        with self.state_lock:
            self.requests += 1
        super().process_request(request, address)

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            with self.state_lock:
                self.requests -= 1


def instance(tool):
    direct = build_opener(ProxyHandler({}))
    try:
        with direct.open(origin(tool) + INFO, timeout=.6) as response:
            return json.load(response)
    except (OSError, ValueError):
        return {}


def ensure_tool(tool):
    expected = {"folder": str(FOLDERS[tool]), "revision": revision(tool)}
    if instance(tool) == expected:
        return
    child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--serve", tool],
                             cwd=FOLDERS[tool], creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(50):
        if instance(tool) == expected:
            return
        if child.poll() is not None:
            # Another launch may have won the bind and still be starting.
            time.sleep(.25)
            if instance(tool) == expected:
                return
            break
        time.sleep(.15)
    name = "Livestream Clip Tool" if tool == "clip" else "Edit Tool"
    raise RuntimeError(f"Could not start {name} on port {PORTS[tool]}. Close any older {name} window or console after its jobs finish, then try again.")


def handler(app, tool, version):
    class DesktopHandler(app.H):
        def do_POST(self):
            choices = {"/desktop/open/" + key: key for key in FOLDERS}
            if self.path in choices:
                if self.headers.get("Origin") != origin(tool):
                    return self.send(403, {"error": "Open the tool from its local window."})
                target = choices[self.path]
                try:
                    if target != tool:
                        ensure_tool(target)
                    return self.send(200, {"url": origin(target) + "/desktop/enter"})
                except (RuntimeError, OSError) as error:
                    return self.send(503, {"error": str(error)})
            return super().do_POST()

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path == INFO:
                with self.server.state_lock:
                    self.server.idle_after = max(self.server.idle_after, time.monotonic() + 5)
                return self.send(200, {"folder": str(FOLDERS[tool]), "revision": version})
            if path == "/desktop/choose":
                return self.send(200, (ROOT / "tool-chooser.html").read_bytes(), "text/html; charset=utf-8")
            if path == "/desktop/switch.js":
                return self.send(200, (ROOT / "tool-switch.js").read_bytes(), "application/javascript")
            if path == "/desktop/enter":
                home = json.dumps(HOME[tool])
                page = f"""<!doctype html><meta charset="utf-8"><script>
let dest = {home};
try {{ const saved = new URL(sessionStorage.getItem('pt-return') || dest, location.origin);
if (saved.origin === location.origin && saved.pathname === dest) dest = saved.href; }} catch {{}}
location.replace(dest);</script>"""
                return self.send(200, page.encode(), "text/html; charset=utf-8")
            if path == "/desktop/icon.ico":
                return self.send(200, (ROOT / "desktop.ico").read_bytes(), "image/x-icon")
            if path == LIVE:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                try:
                    while True:
                        self.wfile.write(b": window open\n\n")
                        self.wfile.flush()
                        time.sleep(1)
                except OSError:
                    return
                finally:
                    with self.server.state_lock:
                        self.server.idle_after = time.monotonic() + 5
            return super().do_GET()

        def send(self, code, body, ctype="application/json"):
            if ctype.startswith("text/html") and isinstance(body, bytes):
                extra = (b'<link rel="icon" href="/desktop/icon.ico">'
                         b'<script>window.clipConnection = new EventSource("/desktop/window");</script>'
                         b'<script src="/desktop/switch.js" defer></script>')
                body = body.replace(b"</head>", extra + b"</head>", 1)
            return super().send(code, body, ctype)
    return DesktopHandler


def serve(tool):
    # Both apps use modules named server and clip. Import from the selected installation only.
    sys.path.insert(0, str(FOLDERS[tool]))
    os.chdir(FOLDERS[tool])
    import server as app
    with DesktopServer(("127.0.0.1", PORTS[tool]), handler(app, tool, revision(tool))) as http:
        http.state_lock = threading.Lock()
        http.requests = 0
        http.idle_after = time.monotonic() + 60
        http.timeout = .5
        while True:
            http.handle_request()
            with http.state_lock:
                if not http.requests and time.monotonic() >= http.idle_after and not has_jobs(app):
                    break


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--serve", choices=FOLDERS)
    group.add_argument("--open", choices=FOLDERS)
    args = parser.parse_args()
    try:
        if args.serve:
            serve(args.serve)
        else:
            exe = browser()
            tool = args.open or "clip"
            ensure_tool(tool)
            page = HOME[tool] if args.open else "/desktop/choose"
            subprocess.Popen([exe, "--app=" + origin(tool) + page])
    except Exception as error:
        if args.serve:
            raise
        ctypes.windll.user32.MessageBoxW(0, str(error), "PT Auto Edit", 16)

