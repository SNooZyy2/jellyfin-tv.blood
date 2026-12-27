import json
import time
import unittest

from screen import WIDTH, near
from test_03_home import ACCENT, settled
from environment import Client, proxy, server

INK = (0xF2, 0xED, 0xE6)
PLACEHOLDER = (0x2A, 0x26, 0x22)
SEASONS = [f"Season {number}" for number in range(1, 24)]
SEASONS[9] = "The extraordinarily long interlude season"
SEASONS.append("Extras")
UNSEEN = 19
STRIP_TOP = 381
STRIP_BOTTOM = 455
START = 63
END = WIDTH - START


def ring(image):
    columns = [
        x
        for x in range(WIDTH)
        if any(near(image.pixel(x, y), ACCENT) for y in range(STRIP_TOP, STRIP_BOTTOM))
    ]
    return (columns[0], columns[-1] + 1) if columns else None


def filled(image):
    best, run = (0, 0), 0
    for x in range(WIDTH):
        run = run + 1 if near(image.pixel(x, 398), PLACEHOLDER, 1) else 0
        if run > best[1] - best[0]:
            best = (x + 1 - run, x + 1)
    return best


def beyond(image, left):
    return image.count(INK, left, 400, WIDTH, 436)


def episodes():
    series = server.items("Series")[0]["Id"]
    path = f"/Shows/{series}/Episodes"
    template = server.call("GET", path, userId=server.user_id)["Items"][0]
    items = [
        {
            **template,
            "Id": f"{number:032x}",
            "SeasonName": name,
            "ParentIndexNumber": number + 1,
            "IndexNumber": 1,
            "UserData": {
                **template["UserData"],
                "Played": number < UNSEEN,
                "PlaybackPositionTicks": 0,
                "PlayedPercentage": 0,
            },
        }
        for number, name in enumerate(SEASONS)
    ]
    return path, json.dumps({"Items": items}).encode()


class Seasons(unittest.TestCase):
    def setUp(self):
        proxy.requests.clear()
        path, body = episodes()
        proxy.replaced[path] = body
        self.addCleanup(proxy.replaced.clear)
        self.client = Client()
        self.addCleanup(self.client.stop)

    def press(self, key, times=1):
        for _ in range(times):
            self.screen.key(key)
            time.sleep(0.05)
        return settled(self.screen)

    def chosen(self, image, what):
        found = ring(image)
        self.assertIsNotNone(found, f"ring not on screen: {what}")
        left, right = found
        self.assertGreaterEqual(left, START - 1, what)
        self.assertLessEqual(right, END + 1, what)
        self.assertGreater(right - left, 100, f"ring cut off: {what}")
        return left, right

    def test_many_seasons(self):
        self.client.sign_in()
        self.screen = self.client.screen
        settled(self.screen)
        self.press("Up", 4)
        self.press("Right")
        self.press("Return")
        self.press("Return")
        self.screen.save("12-open")
        image = self.press("Up")
        self.screen.save("12-middle")
        _, right = self.chosen(image, "on opening")
        self.assertGreater(beyond(image, right), 30, "next season not visible")

        image = self.press("Right", len(SEASONS))
        self.screen.save("12-end")
        _, right = self.chosen(image, "last season")
        self.assertAlmostEqual(right, END, delta=2, msg="empty space at the end")
        self.assertEqual(beyond(image, right), 0)

        below = self.press("Down")
        self.screen.save("12-end-episodes")
        left, right = filled(below)
        self.assertGreater(right - left, 100, "current season not on screen")
        self.assertLessEqual(right, END + 1)
        image = self.press("Up")
        self.chosen(image, "back from the episodes")

        for step in range(len(SEASONS) - 1):
            image = self.press("Left")
            self.chosen(image, f"{step + 1} to the left")
        self.screen.save("12-start")
        left, right = self.chosen(image, "first season")
        self.assertAlmostEqual(left, START, delta=2, msg="start is shifted")
        self.assertGreater(beyond(image, right), 30, "next season not visible")

        for step in range(len(SEASONS) - 1):
            image = self.press("Right")
            _, right = self.chosen(image, f"{step + 1} to the right")
            if step < len(SEASONS) - 2:
                self.assertGreater(beyond(image, right), 30, f"{SEASONS[step + 1]}")
