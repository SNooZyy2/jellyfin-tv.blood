import time
import unittest

from screen import near
from test_03_home import (
    ACCENT,
    POSTER,
    WIDE,
    difference_at,
    outlined_at,
    reference,
    settled,
)
from environment import Client, proxy, server

INK = (0xF2, 0xED, 0xE6)
LEFT = 96
COLUMNS = 7
POSTER_PITCH = 252
WIDE_PITCH = 432
ROW_PITCH = 370
GRID_FIRST = 252
EPISODES_TOP = 494
BUTTONS_TOP = 720
SEASONS_TOP = 390


def grid_place(index):
    row = index // COLUMNS
    return LEFT + index % COLUMNS * POSTER_PITCH, GRID_FIRST + min(row, 1) * ROW_PITCH


def pill_outlined(image, left, top):
    return image.count(ACCENT, left - 10, top + 20, left - 4, top + 36) >= 40


def badge(image, column):
    left = LEFT + column * WIDE_PITCH + WIDE[0] - 50
    top = EPISODES_TOP + 10
    return image.count(INK, left, top, left + 40, top + 40) > 700


def paths(fragment):
    return [entry for entry in list(proxy.requests) if fragment in entry["url"]]


class Pages(unittest.TestCase):
    def setUp(self):
        proxy.requests.clear()
        self.client = Client()
        self.addCleanup(self.client.stop)

    def home(self):
        self.client.sign_in()
        self.screen = self.client.screen
        return settled(self.screen)

    def press(self, *keys):
        for key in keys:
            self.screen.key(key)
            time.sleep(0.05)
        return settled(self.screen)

    def shows_card(self, image, item, kind, shape, place, what):
        left, top = place
        expected = reference(item, kind, shape)
        self.assertLess(difference_at(image, expected, left, top), 14, what)
        self.assertTrue(
            outlined_at(image, left, top, shape), f"ring missing: {what}"
        )

    def unchanged(self, before, what):
        image = settled(self.screen)
        self.assertEqual(image.data, before.data, what)

    def test_1_grid_with_loading_more(self):
        films = server.items("Movie")
        self.assertGreater(len(films), 300)
        start = self.home()
        menu = self.press("Up", "Up", "Up", "Up")
        self.assertNotEqual(menu.data, start.data)
        image = self.press("Return")
        self.screen.save("04-grid")
        self.shows_card(
            image, films[0]["Id"], "Primary", POSTER, grid_place(0), "first tile"
        )
        for row in range(1, (len(films) - 1) // COLUMNS + 1):
            image = self.press("Down")
            if row % 9 == 0:
                index = row * COLUMNS
                self.shows_card(
                    image,
                    films[index]["Id"],
                    "Primary",
                    POSTER,
                    grid_place(index),
                    f"row {row}",
                )
        for _ in range((len(films) - 1) % COLUMNS):
            image = self.press("Right")
        last = len(films) - 1
        self.screen.save("04-grid-end")
        self.shows_card(
            image,
            films[last]["Id"],
            "Primary",
            POSTER,
            grid_place(last),
            "last tile",
        )
        batches = paths("startIndex=")
        self.assertEqual(
            len(batches), (len(films) + 59) // 60, [e["url"] for e in batches]
        )
        pictures = {e["url"] for e in paths("/Images/Primary")}
        self.assertGreater(len(pictures), 256)
        self.assertLessEqual(len(pictures), len(films) + 40)

        title = self.press("Return")
        self.screen.save("04-title-film")
        self.assertNotEqual(title.data, image.data)
        self.press("Escape")
        self.unchanged(image, "grid lost the selection")
        self.press("BackSpace")
        self.unchanged(menu, "home page lost the selection")
        self.assertIsNone(self.screen.process.poll())

    def test_2_title_page(self):
        films = {item["Name"]: item for item in server.items("Movie")}
        server.call(
            "POST",
            f"/UserItems/{films['Alpha']['Id']}/UserData",
            {"PlaybackPositionTicks": 80 * 10_000_000},
            userId=server.user_id,
        )
        episodes = {
            (e["ParentIndexNumber"], e["IndexNumber"]): e["Id"]
            for e in server.items("Episode")
        }
        server.call("POST", f"/UserPlayedItems/{episodes[1, 1]}", userId=server.user_id)
        start = self.home()
        image = self.press("Return")
        self.screen.save("04-title-resume")
        self.assertTrue(paths(f"/Items/{films['Alpha']['Id']}"))
        self.assertTrue(
            pill_outlined(image, LEFT, BUTTONS_TOP), "resume not selected"
        )
        other = self.press("Right")
        self.assertFalse(
            pill_outlined(other, LEFT, BUTTONS_TOP), "start over cannot be selected"
        )
        self.press("Escape")
        self.unchanged(start, "home page lost the selection")

        nextup = server.call("GET", "/Shows/NextUp", userId=server.user_id)["Items"][0][
            "Id"
        ]
        row = self.press("Down")
        image = self.press("Return")
        self.assertTrue(paths(f"/Items/{nextup}"), "next episode has no title page")
        self.assertTrue(
            pill_outlined(image, LEFT, BUTTONS_TOP), "play not selected"
        )
        self.press("BackSpace")
        self.unchanged(row, "home page lost the row")

    def test_3_show_and_episodes(self):
        episodes = {
            (e["ParentIndexNumber"], e["IndexNumber"]): e["Id"]
            for e in server.items("Episode")
        }
        for key, item in episodes.items():
            method = "POST" if key <= (2, 1) else "DELETE"
            server.call(method, f"/UserPlayedItems/{item}", userId=server.user_id)
        self.home()
        menu = self.press("Up", "Up", "Up", "Up", "Right")
        self.press("Return")
        image = self.press("Return")
        self.screen.save("04-show")
        second = (LEFT + WIDE_PITCH, EPISODES_TOP)
        self.shows_card(
            image, episodes[2, 2], "Primary", WIDE, second, "next unwatched episode"
        )
        self.assertTrue(badge(image, 0), "check mark missing on a watched episode")
        self.assertFalse(badge(image, 2), "check mark on an unwatched episode")

        seasons = self.press("Up")
        self.assertFalse(outlined_at(seasons, *second, WIDE))
        image = self.press("Left", "Down")
        self.screen.save("04-show-season-1")
        first = (LEFT, EPISODES_TOP)
        self.shows_card(
            image, episodes[1, 1], "Primary", WIDE, first, "first episode of season 1"
        )
        self.assertTrue(
            badge(image, 1) and badge(image, 2), "season 1 is fully watched"
        )

        title = self.press("Right", "Return")
        self.screen.save("04-episode")
        self.assertTrue(paths(f"/Items/{episodes[1, 2]}"))
        self.assertNotEqual(title.data, image.data)
        image = self.press("BackSpace")
        self.shows_card(
            image, episodes[1, 2], "Primary", WIDE, second, "episode after going back"
        )
        image = self.press("Escape")
        self.assertTrue(near(image.pixel(1919, 1079), (0x12, 0x10, 0x0E)))
        self.press("Escape")
        self.unchanged(menu, "home page lost the selection")
