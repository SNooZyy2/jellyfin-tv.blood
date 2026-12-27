import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Proxy:
    def __init__(self, target, port):
        self.target = target
        self.url = f"http://127.0.0.1:{port}"
        self.port = port
        self.server = None
        self.requests = []
        self.image_delay = 0.0
        self.rejecting = False
        self.expire_next_code = False
        self.pace = None
        self.down = False
        self.failing = {}
        self.delays = {}
        self.replaced = {}

    def restore(self):
        self.pace = None
        self.down = False

    def deliver(self, handler, body):
        if self.pace is None or not handler.path.startswith("/Videos/"):
            handler.wfile.write(body)
            return
        for start in range(0, len(body), 16384):
            if self.down:
                handler.close_connection = True
                return
            handler.wfile.write(body[start : start + 16384])
            time.sleep(16384 / self.pace)

    def start(self):
        proxy = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                proxy.forward(self)

            def do_POST(self):
                proxy.forward(self)

            def log_message(self, *arguments):
                pass

        ThreadingHTTPServer.allow_reuse_address = True
        self.server = ThreadingHTTPServer(("127.0.0.1", self.port), Handler)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

    def seen(self, path):
        return [
            entry
            for entry in list(self.requests)
            if urllib.parse.urlsplit(entry["url"]).path == path
        ]

    def forward(self, handler):
        entry = {
            "method": handler.command,
            "url": handler.path,
            "headers": dict(handler.headers),
            "status": None,
        }
        self.requests.append(entry)
        if self.down:
            entry["status"] = 599
            handler.close_connection = True
            return
        status, content_type, body, extra = self.answer(handler, entry)
        entry["status"] = status
        entry["answer"] = body
        try:
            handler.send_response(status)
            handler.send_header("Content-Type", content_type)
            handler.send_header("Content-Length", str(len(body)))
            for key, value in extra.items():
                handler.send_header(key, value)
            handler.end_headers()
            self.deliver(handler, body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def answer(self, handler, entry):
        path = urllib.parse.urlsplit(handler.path).path
        if (
            self.rejecting
            and not path.startswith("/QuickConnect")
            and path != "/Users/AuthenticateWithQuickConnect"
        ):
            return 401, "application/json", b"{}", {}
        if path in self.replaced:
            return 200, "application/json", self.replaced[path], {}
        if path in self.failing:
            return self.failing.pop(path), "application/json", b"{}", {}
        if self.expire_next_code and path == "/QuickConnect/Connect":
            self.expire_next_code = False
            return 404, "application/json", b"{}", {}
        if "/Images/" in path:
            time.sleep(self.image_delay)
        time.sleep(self.delays.get(path, 0))
        length = int(handler.headers.get("Content-Length") or 0)
        data = handler.rfile.read(length) if length else None
        entry["body"] = data
        if handler.command == "POST" and data is None:
            data = b""
        headers = {
            key: value
            for key, value in handler.headers.items()
            if key.lower() in ("authorization", "content-type", "range")
        }
        request = urllib.request.Request(
            self.target + handler.path,
            data=data,
            headers=headers,
            method=handler.command,
        )
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return (
                    response.status,
                    response.headers.get("Content-Type", ""),
                    response.read(),
                    {
                        key: response.headers[key]
                        for key in ("Content-Range", "Accept-Ranges")
                        if key in response.headers
                    },
                )
        except urllib.error.HTTPError as error:
            return error.code, error.headers.get("Content-Type", ""), error.read(), {}

    def code(self):
        answers = [
            entry
            for entry in self.seen("/QuickConnect/Initiate")
            if entry["status"] == 200
        ]
        return json.loads(answers[-1]["answer"])["Code"] if answers else None
