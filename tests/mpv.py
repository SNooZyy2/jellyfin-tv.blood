import json
import os
import signal
import socket
from pathlib import Path


class Mpv:
    def __init__(self, path):
        self.connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.connection.settimeout(5)
        self.connection.connect(str(path))
        self.stream = self.connection.makefile("rb")
        self.requests = 0

    def command(self, *words):
        self.requests += 1
        message = {"command": list(words), "request_id": self.requests}
        self.connection.sendall(json.dumps(message).encode() + b"\n")
        while True:
            answer = json.loads(self.stream.readline())
            if answer.get("request_id") == self.requests and "event" not in answer:
                return answer.get("data")

    def get(self, name):
        return self.command("get_property", name)

    def close(self):
        self.stream.close()
        self.connection.close()


def processes():
    for process in Path("/proc").iterdir():
        if process.name.isdigit():
            try:
                arguments = (process / "cmdline").read_bytes().split(b"\0")
                state = (process / "stat").read_text().rsplit(")", 1)[1].split()[0]
            except OSError:
                continue
            if state != "Z":
                yield int(process.name), arguments


def players():
    return [
        pid
        for pid, arguments in processes()
        if Path(os.fsdecode(arguments[0])).name == "mpv"
    ]


def crash():
    for pid in players():
        os.kill(pid, signal.SIGKILL)
