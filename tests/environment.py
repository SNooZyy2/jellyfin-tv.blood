import json
import os
import tempfile
from pathlib import Path

from screen import Screen
from jellyfin import Jellyfin
from proxy import Proxy

BINARY = Path(os.environ["JELLYFIN_TV_BINARY"])
OUTPUT = Path(os.environ["JELLYFIN_TV_RESULTS"])

server = Jellyfin(os.environ["JELLYFIN_TV_SERVER"])
proxy = Proxy(os.environ["JELLYFIN_TV_SERVER"], 8765)


class Client:
    def __init__(self, language="", audio=""):
        self.language = language
        self.audio = audio
        self.state = Path(tempfile.mkdtemp(prefix="state-"))
        self.directory = self.state / "jellyfin-tv"
        self.session = self.directory / "session.json"
        self.screen = None
        self.starts = 0

    def start(self, program=BINARY):
        self.starts += 1
        settings = {
            "JELLYFIN_TV_SERVER": proxy.url,
            "XDG_STATE_HOME": str(self.state),
            "JELLYFIN_TV_LANG": self.language,
            "JELLYFIN_TV_AUDIO": self.audio,
            "JELLYFIN_TV_MPV_OPTIONS": "--vo=gpu --gpu-sw=yes --gpu-dumb-mode=yes --ao=null --hwdec=no",
        }
        self.screen = Screen(
            program, OUTPUT, settings, log=f"app-{self.state.name}-{self.starts}.log"
        )
        return self.screen

    def stop(self):
        if self.screen:
            self.screen.close()
            self.screen = None

    def token(self):
        if not self.session.exists():
            return ""
        return json.loads(self.session.read_text())["token"]

    def sign_in(self):
        screen = self.screen or self.start()
        code = screen.wait(proxy.code, "Quick Connect code")
        server.call("POST", "/QuickConnect/Authorize", code=code)
        screen.wait(self.token, "token file")
        return code


def set_up_server():
    server.set_up()
    server.allow_short_resume()
    server.add_library("Movies", "movies", "/testmedia/movies", ["Movie"])
    server.add_library(
        "Shows", "tvshows", "/testmedia/shows", ["Series", "Season", "Episode"]
    )
    server.scan({"Movie": 314, "Series": 1, "Season": 2, "Episode": 6})
