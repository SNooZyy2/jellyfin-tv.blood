import json
import stat
import time
import unittest
from pathlib import Path

from environment import Client, proxy

CODE_AREA = (96, 360, 960, 540)
ACCENT = (0xE8, 0xA3, 0x3D)


def process_texts():
    texts = []
    for process in Path("/proc").iterdir():
        if process.name.isdigit():
            for name in ("cmdline", "environ"):
                try:
                    texts.append((process / name).read_bytes())
                except OSError:
                    pass
    return b"\0".join(texts)


class SignIn(unittest.TestCase):
    def setUp(self):
        proxy.requests.clear()
        proxy.rejecting = False
        self.client = Client()
        self.addCleanup(self.client.stop)

    def code_shown(self, screen):
        image = screen.capture()
        brand = image.count(ACCENT, 96, 150, 300, 260) > 1000
        return brand and image.ink_count(*CODE_AREA) > 5000

    def test_confirm_code_and_remember(self):
        screen = self.client.start()
        screen.wait(proxy.code, "Quick Connect code")
        screen.wait(lambda: self.code_shown(screen), "code on screen")
        screen.save("02-code")
        self.client.sign_in()
        screen.wait(lambda: not self.code_shown(screen), "home page without code")
        screen.save("02-signed-in")

        token = self.client.token()
        self.assertEqual(stat.S_IMODE(self.client.session.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(self.client.directory.stat().st_mode), 0o700)
        self.assertEqual(
            [path.name for path in self.client.directory.iterdir()], ["session.json"]
        )
        self.assertNotIn(
            token.encode(), process_texts(), "token in a process list"
        )
        self.assertNotIn(
            token, screen.log.read_text(errors="replace"), "token in the log"
        )
        self.assertFalse(
            [entry for entry in proxy.requests if token in entry["url"]],
            "token in a URL",
        )

        device = json.loads(self.client.session.read_text())["device"]
        self.client.stop()
        proxy.requests.clear()
        screen = self.client.start()
        screen.wait(
            lambda: [e for e in proxy.seen("/Users/Me") if e["status"] == 200],
            "start with the stored token",
        )
        time.sleep(1)
        self.assertFalse(
            proxy.seen("/QuickConnect/Initiate"), "second start asks for a code"
        )
        authorization = proxy.seen("/Users/Me")[0]["headers"]["Authorization"]
        self.assertIn(f'Token="{token}"', authorization)
        self.assertIn(f'DeviceId="{device}"', authorization)
        self.assertFalse(self.code_shown(screen))
        self.client.stop()

        self.client.session.write_text(
            json.dumps({"device": device, "token": "invalid"})
        )
        proxy.requests.clear()
        screen = self.client.start()
        screen.wait(proxy.code, "new code after an invalid token")
        screen.wait(lambda: self.code_shown(screen), "code on screen")
        self.assertEqual(proxy.seen("/Users/Me")[0]["status"], 401)
        self.assertEqual(self.client.token(), "")

    def test_expired_code_is_replaced(self):
        screen = self.client.start()
        screen.wait(proxy.code, "Quick Connect code")
        proxy.expire_next_code = True
        screen.wait(
            lambda: len(proxy.seen("/QuickConnect/Initiate")) == 2, "second code"
        )

    def test_without_jellyfin(self):
        proxy.stop()
        self.addCleanup(lambda: proxy.server or proxy.start())
        screen = self.client.start()
        screen.wait(
            lambda: screen.capture().ink_count(96, 250, 1200, 450) > 2000,
            "message without Jellyfin",
        )
        time.sleep(4)
        screen.save("02-without-jellyfin")
        self.assertIsNone(screen.process.poll(), "app has exited")
        self.assertFalse(self.code_shown(screen))
        proxy.start()
        screen.wait(proxy.code, "code as soon as Jellyfin is there")
        screen.wait(lambda: self.code_shown(screen), "code on screen")
