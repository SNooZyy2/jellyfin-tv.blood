import os
import signal
import time
from pathlib import Path

from mpv import crash, players, processes
from playback_case import PlaybackCase
from test_03_home import ACCENT, WIDE, outlined_at, settled
from test_04_pages import EPISODES_TOP, LEFT, WIDE_PITCH, badge
from environment import BINARY, proxy, server

TICKS = 10_000_000
SESSION_SCRIPT = Path(__file__).parent.parent / "session.sh"


def bar(image):
    return image.count(ACCENT, 96, 977, 1824, 983)


def user_data(item):
    return server.call("GET", f"/Items/{item}", userId=server.user_id)["UserData"]


def saved(item):
    return user_data(item)["PlaybackPositionTicks"] / TICKS


class Playback(PlaybackCase):
    def test_1_play_seek_resume(self):
        item = self.alpha()
        self.screen.key("Return")
        player = self.player()
        start = player.get("time-pos")
        self.assertLess(start, 10)
        self.screen.wait(lambda: player.get("time-pos") > start + 1, "mpv running")
        self.screen.wait(
            lambda: player.get("vo-configured") and player.get("focused"),
            "mpv has picture and keyboard",
        )
        self.screen.wait(
            lambda: self.screen.capture().ink_count(0, 200, 1920, 500) > 100_000,
            "film is visible",
            10,
        )
        self.assertIn(f"/Videos/{item}/stream", player.get("path"))
        streams = [e for e in list(proxy.requests) if "/stream" in e["url"]]
        self.assertIn("Token=", streams[0]["headers"]["Authorization"])
        self.assertEqual(self.socket().parent.stat().st_mode & 0o777, 0o700)
        self.secret_stays_secret()

        self.screen.key("Right")
        self.near_position(player, 32, "seek forward")
        self.screen.key("Right")
        self.near_position(player, 63, "second seek forward")
        self.screen.key("Left")
        self.near_position(player, 54, "seek back")

        self.screen.key("space")
        self.screen.wait(lambda: player.get("pause"), "Pause")
        self.screen.wait(
            lambda: bar(self.screen.capture()) > 500, "overlay while paused", 5
        )
        time.sleep(4)
        self.screen.save("05-pause")
        self.assertGreater(bar(self.screen.capture()), 500, "overlay stays while paused")
        self.screen.key("Return")
        self.screen.wait(lambda: not player.get("pause"), "resume")
        self.screen.wait(
            lambda: bar(self.screen.capture()) == 0, "overlay disappears", 6
        )
        self.screen.save("05-no-overlay")
        self.screen.key("Up")
        self.screen.wait(
            lambda: bar(self.screen.capture()) > 500, "time on key press", 3
        )
        self.screen.save("05-time")
        time.sleep(11)
        self.assertTrue(proxy.seen("/Sessions/Playing"), "start not reported")
        self.assertGreaterEqual(len(proxy.seen("/Sessions/Playing/Progress")), 4)

        position = player.get("time-pos")
        self.screen.key("Escape")
        self.gone()
        self.stopped()
        self.assertLessEqual(abs(saved(item) - position), 5)
        self.title_page()
        self.screen.save("05-resume")
        self.secret_stays_secret()

        self.screen.key("Return")
        player = self.player()
        self.near_position(player, saved(item), "resume position")
        self.screen.key("BackSpace")
        self.gone()
        self.title_page()

        self.press("Right")
        self.screen.key("Return")
        player = self.player()
        self.assertLess(player.get("time-pos"), 10)
        self.screen.key("Escape")
        self.gone()

    def test_2_crash(self):
        item = self.alpha()
        self.screen.key("Return")
        player = self.player()
        self.screen.key("Right")
        self.near_position(player, 32, "seek")
        time.sleep(1)
        crash()
        self.stopped()
        self.assertLessEqual(abs(saved(item) - 32), 5)
        self.title_page()
        self.screen.key("Return")
        player = self.player()
        self.near_position(player, saved(item), "resume after a crash")
        self.screen.key("Escape")
        self.gone()

    def test_8_app_crash(self):
        self.client.stop()
        wrapper = self.client.state / "session-wrapper"
        wrapper.write_text(f"#!/bin/sh\nexec sh {SESSION_SCRIPT}\n")
        wrapper.chmod(0o700)
        self.screen = self.client.start(wrapper)
        settled(self.screen)
        self.alpha()
        self.screen.key("Return")
        self.player()
        app = [
            pid
            for pid, arguments in processes()
            if os.fsdecode(arguments[0]) == str(BINARY)
        ]
        self.assertEqual(len(app), 1)
        os.kill(app[0], signal.SIGKILL)
        status = self.screen.process.wait(timeout=10)
        self.assertFalse(players(), "mpv outlives the app")
        self.assertEqual(status, 128 + signal.SIGKILL)

    def test_3_end_of_a_film(self):
        item = self.alpha()
        before = self.title_page()
        self.screen.key("Return")
        player = self.player()
        player.command("seek", 197, "absolute+exact")
        self.gone()
        self.stopped()
        self.assertTrue(user_data(item)["Played"])
        self.assertEqual(self.title_page().data, before.data)
        self.press("Escape")

    def test_5_network_failure(self):
        item = self.alpha()
        proxy.pace = 200_000
        self.addCleanup(proxy.restore)
        self.screen.key("Return")
        player = self.player()
        self.screen.wait(lambda: player.get("time-pos") > 8, "film playing", 30)
        proxy.down = True
        seen = [player.get("time-pos")]

        def ended():
            try:
                position = player.get("time-pos")
                if position is not None:
                    seen.append(position)
            except (OSError, ValueError):
                pass
            return not players()

        self.screen.wait(ended, "mpv ends without a server", 90)
        position = seen[-1]
        self.assertTrue(8 < position < 100, f"interrupted at {position}")
        self.title_page()
        self.screen.save("05-interrupted")
        time.sleep(4)
        proxy.restore()
        self.stopped()
        self.assertFalse(user_data(item)["Played"])
        self.assertLessEqual(abs(saved(item) - position), 6)

    def test_6_sign_in_failure(self):
        self.alpha()
        self.screen.key("Return")
        self.player()
        time.sleep(1)
        self.addCleanup(setattr, proxy, "rejecting", False)
        proxy.rejecting = True
        self.screen.key("space")
        self.screen.wait(
            lambda: [
                e
                for e in proxy.seen("/Sessions/Playing/Progress")
                if e["status"] == 401
            ],
            "report is rejected",
            20,
        )
        start = time.monotonic()
        self.gone()
        self.assertLess(time.monotonic() - start, 1.2, "interface waits for mpv")
        self.screen.wait(
            lambda: proxy.seen("/QuickConnect/Initiate"), "new sign-in code"
        )

    def test_7_end_report_failure(self):
        item = self.alpha()
        self.screen.key("Return")
        player = self.player()
        self.screen.key("Right")
        self.near_position(player, 32, "seek")
        time.sleep(1)
        self.addCleanup(proxy.failing.clear)
        proxy.failing["/Sessions/Playing/Stopped"] = 500
        self.screen.key("Escape")
        self.gone()
        self.stopped()
        self.assertLessEqual(abs(saved(item) - 32), 5)

    def test_4_end_of_an_episode(self):
        episodes = {
            (e["ParentIndexNumber"], e["IndexNumber"]): e["Id"]
            for e in server.items("Episode")
        }
        self.press("Up", "Up", "Up", "Up", "Right", "Return")
        self.press("Return")
        self.press("Return")
        self.screen.key("Return")
        player = self.player()
        self.assertIn(episodes[1, 1], player.get("path"))
        player.command("seek", 182, "absolute+exact")
        self.gone()
        self.stopped()

        def next_selected():
            image = self.screen.capture()
            return (
                outlined_at(image, LEFT + WIDE_PITCH, EPISODES_TOP, WIDE)
                and badge(image, 0)
                and image
            )

        self.screen.wait(next_selected, "next episode preselected")
        self.screen.save("05-next-episode")
        time.sleep(2)
        self.assertFalse(players(), "next episode starts by itself")
        self.press("Return")
        self.screen.key("Return")
        player = self.player()
        self.assertIn(episodes[1, 2], player.get("path"))
        self.screen.key("Escape")
        self.gone()
