import time

from playback_case import PlaybackCase, films
from test_03_home import ACCENT, settled
from environment import proxy, server

AUDIO = "current-tracks/audio/lang"
SUBTITLE = "current-tracks/sub"


class Tracks(PlaybackCase):
    def play(self, *keys):
        self.press(*keys)
        self.press("Return")
        self.screen.key("Return")
        self.player_now = self.player()
        return self.player_now

    def duo(self):
        self.press("Up", "Up", "Up", "Up", "Return")
        return self.play("Right")

    def track(self):
        return self.player_now.get(SUBTITLE)

    def shows(self, audio, subtitle, forced=False):
        def matches():
            track = self.track()
            found = None if track is None else (track.get("lang"), track["forced"])
            expected = None if subtitle is None else (subtitle, forced)
            heard = self.player_now.get(AUDIO)
            if heard not in audio:
                return False
            if expected is None:
                return track is None
            return found is not None and found[0] in subtitle and found[1] == forced

        try:
            self.screen.wait(matches, f"audio {audio}, subtitles {subtitle}", 10)
        except TimeoutError:
            print(self.player_now.get("path"), self.player_now.get("track-list"))
            raise
        time.sleep(1)
        self.assertTrue(matches(), f"not stable: {audio}, {subtitle}, {self.track()}")

    def stream_of(self, track):
        number = int(track["external-filename"].split("/Subtitles/")[1].split("/")[0])
        item = next(e for e in server.items("Movie") if e["Name"] == "Alpha Duo")
        return next(s for s in item["MediaStreams"] if s["Index"] == number)

    def picture(self, name, words):
        self.player_now.command("seek", 0, "absolute+exact")
        self.screen.wait(
            lambda: (self.player_now.get("time-pos") or 0) > 2
            and self.screen.capture().count(ACCENT, 96, 977, 1824, 983) == 0,
            "film without overlay",
        )
        self.assertEqual(self.player_now.get("sub-text") or "", words)
        self.screen.save(name)

    def menu_shown(self):
        return self.screen.capture().count(ACCENT, 60, 500, 1800, 960) > 200

    def menu(self, *keys):
        for key in keys:
            self.screen.key(key)
            time.sleep(0.3)

    def open_menu(self):
        self.menu("Down")
        self.screen.wait(self.menu_shown, "menu", 5)

    def close_menu(self):
        self.menu("BackSpace")
        self.screen.wait(lambda: not self.menu_shown(), "menu closed", 5)
        self.assertFalse(self.player_now.get("pause"))

    def test_1_german_with_forced(self):
        self.play("Up", "Up", "Up", "Up", "Return")
        german, english = ("ger", "deu"), ("eng",)
        self.shows(german, german, forced=True)
        self.open_menu()
        self.screen.save("06-menu-alpha")
        self.menu("Down", "Return")
        self.shows(english, english)
        self.assertTrue(self.menu_shown(), "menu stays open after the choice")
        self.menu("Up", "Return")
        self.shows(german, german, forced=True)
        self.close_menu()
        self.screen.key("Escape")
        self.gone()

    def test_2_sidecar_subtitles(self):
        german, english = ("ger", "deu"), ("eng",)
        self.duo()
        self.shows(german, None)
        self.picture("06-german-none", "")
        self.open_menu()
        self.menu("Down", "Return")
        self.shows(english, english)
        first = self.track()
        self.assertTrue(first["external"])
        self.assertFalse(self.stream_of(first)["IsHearingImpaired"])
        self.menu("Up", "Return")
        self.shows(german, None)
        self.menu("Down", "Return")
        self.shows(english, english)

        self.menu("Right", *["Up"] * 12, "Return")
        self.shows(english, None)
        self.screen.save("06-off-by-hand")
        self.close_menu()
        self.screen.key("Right")
        self.screen.key("space")
        self.screen.key("space")
        time.sleep(2)
        self.shows(english, None)

        asked = [e for e in list(proxy.requests) if "/Subtitles/" in e["url"]]
        self.assertGreaterEqual(len(asked), 10)
        for entry in asked:
            self.assertIn("Token=", entry["headers"]["Authorization"])
            self.assertEqual(entry["status"], 200)
            self.assertNotIn("api_key", entry["url"].lower())
            self.assertNotIn("apikey", entry["url"].lower())
        self.secret_stays_secret()

        self.open_menu()
        self.menu("Right", *["Down"] * 12)
        self.screen.save("06-menu-bottom")
        self.menu("Return")
        self.screen.wait(lambda: self.track(), "last subtitle")
        entries = [t for t in self.player_now.get("track-list") if t["type"] == "sub"]
        self.assertEqual(self.track()["id"], entries[-1]["id"])
        self.menu("Left", "Up", "Return")
        self.shows(german, None)
        self.close_menu()
        self.screen.key("Escape")
        self.gone()

    def test_3_english_only(self):
        bravo = films()["Bravo"]
        server.call(
            "POST",
            f"/UserItems/{bravo}/UserData",
            {"PlaybackPositionTicks": 40 * 10_000_000},
            userId=server.user_id,
        )
        self.client.stop()
        self.client.start()
        self.screen = self.client.screen
        settled(self.screen)
        self.play()
        self.shows(("eng",), ("eng",))
        self.picture("06-english-with", "ENG SUBTITLE")
        self.screen.key("Escape")
        self.gone()
