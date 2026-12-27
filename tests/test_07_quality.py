import json
import time
import unittest

from playback_case import PlaybackCase, films
from test_03_home import ACCENT, settled
from environment import proxy, server

ORIGINAL, FULL, HALF, SMALL = range(4)
TICKS = 10_000_000


class Quality(PlaybackCase):
    def large(self):
        self.press("Up", "Up", "Up", "Up", "Return")
        self.press("Right", "Right")
        self.press("Return")
        self.screen.key("Return")
        self.player_now = self.player()
        self.running()
        return self.player_now

    def running(self):
        self.screen.wait(
            lambda: (self.player_now.get("time-pos") or 0) > 1
            and self.player_now.get("focused")
            and self.player_now.get("current-tracks/audio"),
            "playback running",
            30,
        )

    def keys(self, *keys):
        for key in keys:
            self.screen.key(key)
            time.sleep(0.3)

    def choose_level(self, level):
        self.keys("Down")
        self.screen.wait(
            lambda: self.screen.capture().count(ACCENT, 60, 500, 1800, 960) > 200,
            "menu",
            5,
        )
        self.keys("Right", "Right", *["Up"] * 3, *["Down"] * level, "Return")

    def close_menu(self):
        self.keys("BackSpace")
        self.screen.wait(
            lambda: self.screen.capture().count(ACCENT, 60, 500, 1800, 960) < 200,
            "menu closed",
            5,
        )

    def plays(self, lines, converted):
        def there():
            path = self.player_now.get("path") or ""
            return (
                ("m3u8" in path) == converted
                and self.player_now.get("video-params/h") == lines
                and self.player_now.get("time-pos") is not None
            )

        self.screen.wait(there, f"{lines} lines, transcoded {converted}", 60)

    def address(self):
        return self.player_now.get("path")

    def subtitle(self):
        track = self.player_now.get("current-tracks/sub")
        return None if track is None else track.get("lang")

    def reports(self, ending):
        return [
            json.loads(entry["body"])
            for entry in proxy.seen("/Sessions/Playing" + ending)
            if entry["status"]
        ]

    def no_key_in_addresses(self):
        for entry in list(proxy.requests):
            self.assertNotIn("apikey=", entry["url"].lower())
            self.assertNotIn("api_key=", entry["url"].lower())
        self.secret_stays_secret()

    def test_1_change_level(self):
        item = films()["Alpha Large"]
        player = self.large()
        self.plays(1080, False)
        self.assertIn(f"/Videos/{item}/stream", self.address())
        self.assertFalse([e for e in list(proxy.requests) if "m3u8" in e["url"]])

        player.command("seek", 40, "absolute+exact")
        self.screen.wait(lambda: player.get("time-pos") >= 40, "seek")
        self.screen.key("space")
        self.screen.wait(lambda: player.get("pause"), "Pause")
        before = player.get("time-pos")
        first_session = self.reports("")[0]["PlaySessionId"]

        self.choose_level(SMALL)
        self.plays(480, True)
        self.assertLessEqual(abs(player.get("time-pos") - before), 5)
        self.screen.wait(lambda: self.reports("/Stopped"), "old stream ended", 10)
        stopped = self.reports("/Stopped")[-1]
        self.assertEqual(stopped["PlaySessionId"], first_session)
        self.assertLessEqual(abs(stopped["PositionTicks"] / TICKS - before), 5)
        self.assertIn("AudioStreamIndex=1", self.address())
        self.assertIsNone(self.subtitle())
        self.screen.wait(
            lambda: any(r["PlayMethod"] == "Transcode" for r in self.reports("")),
            "transcoding reported",
            10,
        )
        self.screen.key("space")
        self.screen.wait(lambda: player.get("time-pos") > before + 3, "keeps playing")
        self.screen.wait(
            lambda: self.screen.capture().count(ACCENT, 96, 977, 1824, 983) == 0,
            "film without overlay",
        )
        self.screen.save("07-480p")
        self.no_key_in_addresses()

        self.screen.key("space")
        self.screen.wait(lambda: player.get("pause"), "Pause")
        before = player.get("time-pos")
        self.keys("Down", "Down", "Return")
        self.screen.wait(
            lambda: "AudioStreamIndex=2" in (self.address() or "")
            and self.subtitle() == "eng",
            "English audio with English subtitles",
            60,
        )
        self.plays(480, True)
        self.assertLessEqual(abs(player.get("time-pos") - before), 5)

        self.choose_level(HALF)
        self.plays(720, True)
        self.assertLessEqual(abs(player.get("time-pos") - before), 5)
        self.screen.wait(lambda: self.subtitle() == "eng", "subtitles kept")
        self.assertIn("AudioStreamIndex=2", self.address())
        self.keys("Down")
        self.screen.save("07-menu")
        self.close_menu()

        self.choose_level(ORIGINAL)
        self.plays(1080, False)
        self.assertLessEqual(abs(player.get("time-pos") - before), 5)
        self.screen.wait(
            lambda: player.get("current-tracks/audio/lang") == "eng"
            and self.subtitle() == "eng",
            "audio and subtitles kept",
        )
        self.keys("BackSpace", "Escape")
        self.gone()
        self.screen.wait(
            lambda: abs(self.saved(item) - before) <= 5, "position saved", 15
        )
        self.no_key_in_addresses()

    def saved(self, item):
        data = server.call("GET", f"/Items/{item}", userId=server.user_id)
        return data["UserData"]["PlaybackPositionTicks"] / TICKS

    def test_2_level_stays(self):
        player = self.large()
        self.choose_level(SMALL)
        self.plays(480, True)
        player.command("seek", 40, "absolute+exact")
        self.screen.wait(lambda: (player.get("time-pos") or 0) >= 40, "seek", 30)
        self.keys("BackSpace", "Escape")
        self.gone()
        self.assertEqual(json.loads(self.client.session.read_text())["quality"], 480)

        self.client.stop()
        self.client.start()
        self.screen = self.client.screen
        settled(self.screen)
        proxy.requests.clear()
        self.screen.key("Return")
        self.title_page()
        self.screen.key("Return")
        self.player_now = player = self.player()
        self.plays(480, True)
        self.running()
        self.keys("Escape")
        self.gone()

        self.press("Escape", "Up", "Up", "Up", "Up", "Return")
        self.press("Return")
        self.screen.key("Return")
        self.player_now = player = self.player()
        self.plays(180, False)
        self.running()
        self.assertIn("/stream", player.get("path"))
        self.choose_level(ORIGINAL)
        self.keys("BackSpace", "Escape")
        self.gone()


if __name__ == "__main__":
    unittest.main()
