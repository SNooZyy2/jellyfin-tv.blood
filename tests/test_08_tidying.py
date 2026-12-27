import json
import subprocess
import time
import unittest

from test_03_home import (
    ACCENT,
    WIDE,
    difference,
    outlined,
    picture_of,
    position,
    reference,
    rows,
    settled,
)
from environment import Client, proxy, server

TICKS = 10_000_000
FIRST_OPTION = (120, 438, 180, 446)
SECOND_OPTION = (120, 526, 180, 534)


def episodes():
    return {
        (e["ParentIndexNumber"], e["IndexNumber"]): e for e in server.items("Episode")
    }


def films():
    return {item["Name"]: item["Id"] for item in server.items("Movie")}


def user_data(item):
    return server.call("GET", f"/Items/{item}", userId=server.user_id)["UserData"]


def save(item, **data):
    server.call("POST", f"/UserItems/{item}/UserData", data, userId=server.user_id)


def forget():
    for item in [*films().values(), *(e["Id"] for e in episodes().values())]:
        server.call("DELETE", f"/UserPlayedItems/{item}", userId=server.user_id)


def names(delivered):
    return [row[0] for row in delivered]


class Tidying(unittest.TestCase):
    def setUp(self):
        self.addCleanup(self.restore)
        forget()
        for name, seconds in (("Alpha", 80), ("Bravo", 140)):
            save(
                films()[name],
                PlaybackPositionTicks=seconds * TICKS,
                PlayCount=2,
                Played=False,
            )
        server.call(
            "POST",
            f"/UserPlayedItems/{episodes()[1, 1]['Id']}",
            userId=server.user_id,
        )
        proxy.requests.clear()
        self.client = Client()
        self.addCleanup(self.client.stop)
        self.client.sign_in()
        self.screen = self.client.screen
        settled(self.screen)

    def restore(self):
        forget()
        server.call(
            "POST",
            f"/UserPlayedItems/{episodes()[1, 1]['Id']}",
            userId=server.user_id,
        )

    def press(self, *keys):
        for key in keys:
            self.screen.key(key)
            time.sleep(0.05)
        return settled(self.screen)

    def type(self, text):
        subprocess.run(["wtype", text], env=self.screen.environment, check=True)
        return settled(self.screen)

    def hold(self, milliseconds):
        subprocess.run(
            ["wtype", "-P", "Return", "-s", str(milliseconds), "-p", "Return"],
            env=self.screen.environment,
            check=True,
        )
        time.sleep(0.3)
        return settled(self.screen)

    def chosen(self, image, area):
        return image.count(ACCENT, *area) > 20

    def positions(self, item):
        return [
            json.loads(entry["body"])["PlaybackPositionTicks"]
            for entry in proxy.seen(f"/UserItems/{item}/UserData")
            if entry["status"] == 200
        ]

    def opened(self, item):
        return proxy.seen(f"/Items/{item}")

    def hidden(self):
        return json.loads(self.client.session.read_text()).get("hidden") or []

    def restart(self):
        self.client.stop()
        proxy.requests.clear()
        self.screen = self.client.start()
        settled(self.screen)

    def waiting(self, check, what):
        self.screen.wait(check, what, 10)

    def shown(self, item):
        expected = reference(*picture_of(item, WIDE), WIDE)
        image = settled(self.screen)
        return difference(image, expected, position(1, 0, WIDE))

    def test_1_menu_key_removes(self):
        delivered = rows()
        first, second = delivered[0][1][:2]
        before = user_data(first["Id"])
        image = self.type("c")
        self.assertTrue(self.chosen(image, FIRST_OPTION), "menu missing")
        self.assertFalse(self.chosen(image, SECOND_OPTION))
        image = self.press("Down")
        self.assertTrue(self.chosen(image, SECOND_OPTION))
        self.screen.save("08-menu")
        image = self.press("Escape")
        self.assertFalse(self.chosen(image, SECOND_OPTION), "menu stays open")
        self.assertEqual(self.positions(first["Id"]), [])
        self.screen.save("08-before-removing")

        self.type("c")
        self.press("Down", "Return")
        self.waiting(lambda: self.positions(first["Id"]) == [0], "position set to zero")
        after = user_data(first["Id"])
        self.assertEqual(after["PlaybackPositionTicks"], 0)
        self.assertEqual(
            (after["Played"], after["PlayCount"]),
            (before["Played"], before["PlayCount"]),
        )
        self.assertLess(self.shown(second), 14, "next card moves up")
        image = settled(self.screen)
        self.assertTrue(outlined(image, position(1, 0, WIDE), WIDE))
        self.screen.save("08-removed")

        self.press("Return")
        self.waiting(lambda: self.opened(second["Id"]), "OK opens the card that moved up")
        self.assertEqual(len(self.positions(first["Id"])), 1)
        self.press("Escape")

        self.type("c")
        self.press("Down", "Return")
        self.waiting(lambda: self.positions(second["Id"]) == [0], "row emptied")
        self.screen.save("08-row-empty")
        following = episodes()[1, 2]["Id"]
        proxy.requests.clear()
        self.press("Return")
        self.waiting(lambda: self.opened(following), "focus on next up")

        self.restart()
        listed = [item["Id"] for item in rows()[0][1]]
        self.assertNotIn(first["Id"], listed)
        self.assertNotIn(second["Id"], listed)
        self.type("c")
        self.press("Return")
        self.waiting(lambda: self.opened(listed[0]), "open from the menu")

    def test_5_failure_brings_the_card_back(self):
        first = rows()[0][1][0]
        proxy.failing[f"/UserItems/{first['Id']}/UserData"] = 500
        self.type("c")
        self.press("Down", "Return")
        self.waiting(lambda: proxy.seen(f"/UserItems/{first['Id']}/UserData"), "call")
        self.press("Left")
        self.assertLess(self.shown(first), 14, "card is back")
        self.screen.save("08-failure")

    def test_2_short_and_long(self):
        delivered = rows()
        first = delivered[0][1][0]["Id"]
        image = self.hold(1200)
        self.assertTrue(self.chosen(image, FIRST_OPTION), "menu after a long press")
        self.screen.save("08-long-press")
        self.assertEqual(self.opened(first), [], "title page after a long press")
        self.press("Escape")

        self.hold(150)
        self.waiting(lambda: self.opened(first), "short press opens")
        self.press("Escape")

        proxy.requests.clear()
        self.press("Return")
        self.waiting(lambda: self.opened(first), "key press opens")
        self.press("Escape")

        image = self.press("Down", "Down")
        movie = rows()[2][1][0]["Id"]
        proxy.requests.clear()
        image = self.hold(1200)
        self.assertFalse(self.chosen(image, FIRST_OPTION), "menu outside the rows")
        self.assertTrue(self.opened(movie), "OK acts at once there")

    def test_3_next_up(self):
        episode = episodes()[1, 2]
        before = user_data(episode["Id"])
        self.assertEqual(names(rows())[1], "Next up")
        self.press("Down")
        self.type("c")
        self.press("Down", "Return")
        self.waiting(lambda: self.hidden() == [episode["Id"]], "episode remembered")
        self.screen.save("08-next-removed")
        movie = rows()[2][1][0]["Id"]
        self.press("Return")
        self.waiting(
            lambda: proxy.seen(f"/Items/{movie}"), "focus on the new films"
        )
        self.press("Escape")
        self.assertEqual(proxy.seen(f"/UserItems/{episode['Id']}/UserData"), [])
        self.assertEqual(user_data(episode["Id"]), before)

        self.restart()
        self.assertEqual(self.hidden(), [episode["Id"]])
        proxy.requests.clear()
        self.press("Down")
        self.screen.save("08-without-next-up")
        self.press("Return")
        self.waiting(
            lambda: proxy.seen(f"/Items/{movie}"),
            "the films follow continue watching",
        )
        self.assertEqual(proxy.seen(f"/Items/{episode['Id']}"), [])

        save(episode["Id"], PlaybackPositionTicks=60 * TICKS)
        self.restart()
        self.waiting(lambda: self.hidden() == [], "started again")

    def test_4_next_episode_appears(self):
        episode = episodes()[1, 2]
        following = episodes()[1, 3]["Id"]
        self.press("Down")
        self.type("c")
        self.press("Down", "Return")
        self.waiting(lambda: self.hidden() == [episode["Id"]], "episode remembered")
        server.call("POST", f"/UserPlayedItems/{episode['Id']}", userId=server.user_id)
        self.restart()
        self.press("Down", "Return")
        self.waiting(
            lambda: proxy.seen(f"/Items/{following}"), "next episode appears"
        )
