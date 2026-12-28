import time
import unittest
from pathlib import Path

from mpv import Mpv, crash, players, processes
from test_03_home import settled
from test_04_pages import BUTTONS_TOP, LEFT, pill_outlined
from environment import OUTPUT, Client, proxy, server


def films():
    return {item["Name"]: item["Id"] for item in server.items("Movie")}


def forget(item):
    server.call("DELETE", f"/UserPlayedItems/{item}", userId=server.user_id)


class PlaybackCase(unittest.TestCase):
    language = ""
    audio = "de"

    def setUp(self):
        for name in "Alpha", "Alpha Duo", "Alpha Large", "Bravo":
            forget(films()[name])
        for episode in server.items("Episode"):
            forget(episode["Id"])
        proxy.requests.clear()
        self.client = Client(self.language, self.audio)
        self.addCleanup(self.client.stop)
        self.addCleanup(crash)
        self.client.sign_in()
        self.screen = self.client.screen
        settled(self.screen)

    def press(self, *keys):
        for key in keys:
            self.screen.key(key)
            time.sleep(0.05)
        return settled(self.screen)

    def alpha(self):
        self.press("Up", "Up", "Up", "Up", "Return")
        self.press("Return")
        return films()["Alpha"]

    def socket(self):
        return (
            Path(self.screen.environment["XDG_RUNTIME_DIR"]) / "jellyfin-tv" / "mpv.sock"
        )

    def player(self):
        def connected():
            try:
                player = Mpv(self.socket())
                if player.get("time-pos") is not None and player.get("focused"):
                    return player
                player.close()
            except OSError:
                return None

        player = self.screen.wait(connected, "mpv playing")
        self.addCleanup(player.close)
        return player

    def near_position(self, player, expected, what):
        def there():
            position = player.get("time-pos")
            return position is not None and expected - 2 <= position <= expected + 6

        self.screen.wait(there, f"{what}: position {expected}", 10)

    def gone(self):
        self.screen.wait(lambda: not players(), "mpv has exited", 15)

    def stopped(self):
        return self.screen.wait(
            lambda: [
                e
                for e in proxy.seen("/Sessions/Playing/Stopped")
                if 200 <= (e["status"] or 0) < 300
            ],
            "stop report",
            15,
        )

    def title_page(self):
        def shown():
            image = self.screen.capture()
            return pill_outlined(image, LEFT, BUTTONS_TOP) and image

        self.screen.wait(shown, "title page")
        return settled(self.screen)

    def secret_stays_secret(self):
        token = self.client.token().encode()
        self.assertGreater(len(token), 10)
        for pid, arguments in processes():
            self.assertNotIn(token, b" ".join(arguments), f"token in argv of {pid}")
        runtime = Path(self.screen.environment["XDG_RUNTIME_DIR"])
        for path in [*OUTPUT.iterdir(), *runtime.rglob("*")]:
            if path.is_file():
                self.assertNotIn(token, path.read_bytes(), f"Token in {path.name}")
        for entry in list(proxy.requests):
            self.assertNotIn(token.decode(), entry["url"], "token in an address")
