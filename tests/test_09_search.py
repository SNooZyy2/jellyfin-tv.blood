import time
import unittest
import urllib.parse

from test_03_home import ACCENT, outlined_at, settled
from environment import Client, proxy, server

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZÄÖÜß0123456789"
SPACE, DELETE, CLEAR = 40, 41, 42
COLUMNS = 6
RESULTS_LEFT = 720
RESULTS_TOP = 188
POSTER = (220, 330)


def searched():
    terms = []
    for entry in list(proxy.requests):
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(entry["url"]).query)
        terms += query.get("searchTerm", [])
    return terms


def expected(term):
    return server.call(
        "GET",
        "/Items",
        userId=server.user_id,
        searchTerm=term,
        recursive="true",
        includeItemTypes="Movie,Series",
        limit=48,
    )["Items"]


class Search(unittest.TestCase):
    def setUp(self):
        proxy.requests.clear()
        self.client = Client()
        self.addCleanup(self.client.stop)
        self.client.sign_in()
        self.screen = self.client.screen
        self.home = settled(self.screen)
        self.press("Up", "Up", "Up", "Up", "Right", "Right")
        self.empty = self.press("Return")
        self.key = 0

    def press(self, *keys):
        for key in keys:
            self.screen.key(key)
            time.sleep(0.05)
        return settled(self.screen)

    def go(self, target):
        row, column = divmod(self.key, COLUMNS)
        wanted_row, wanted_column = divmod(target, COLUMNS)
        keys = []
        if self.key >= SPACE:
            keys += ["Up"] * (self.key - SPACE + 1)
            row, column = divmod(36, COLUMNS)
        if target >= SPACE:
            wanted_row, wanted_column = 6, column
        sideways = ["Right" if wanted_column > column else "Left"] * abs(
            wanted_column - column
        )
        upright = ["Down" if wanted_row > row else "Up"] * abs(wanted_row - row)
        keys += upright + sideways if row == 6 else sideways + upright
        if target >= SPACE:
            keys += ["Down"] * (target - SPACE + 1)
        for key in keys:
            self.screen.key(key)
            time.sleep(0.03)
        self.key = target

    def type(self, text):
        for character in text:
            self.go(SPACE if character == " " else LETTERS.index(character))
            self.screen.key("Return")
            time.sleep(0.05)

    def results(self, text, term=None):
        term = term or text
        self.type(text)
        self.screen.wait(lambda: term in searched(), f"search for {term}", 10)
        return settled(self.screen)

    def into_results(self):
        self.go(5)
        return self.press("Right")

    def opened(self, item):
        return proxy.seen(f"/Items/{item}")

    def first_outlined(self, image):
        return outlined_at(image, RESULTS_LEFT, RESULTS_TOP, POSTER)

    def test_1_umlaut_and_back(self):
        self.screen.save("09-search-empty")
        self.type("M")
        time.sleep(1)
        self.assertEqual(searched(), [], "query after a single character")
        self.results("Ü", "MÜ")
        found = expected("MÜ")
        self.assertEqual([item["Name"] for item in found], ["Müller & Söhne"])
        self.screen.save("09-search-umlaut")
        image = self.into_results()
        self.screen.save("09-search-selected")
        self.assertTrue(self.first_outlined(image), "result not selected")
        self.press("Return")
        self.assertTrue(self.opened(found[0]["Id"]), "title page missing")
        back = self.press("BackSpace")
        self.assertEqual(back.data, image.data, "search is not as before")
        asked = len(searched())
        self.press("Left")
        home = self.press("BackSpace")
        self.assertEqual(len(searched()), asked, "back deleted a character")
        self.assertFalse(self.first_outlined(home))
        self.assertIsNone(self.screen.process.poll())

    def test_2_movies_and_shows(self):
        image = self.results("TEST")
        found = expected("TEST")
        self.assertEqual(
            sorted(item["Type"] for item in found), ["Movie", "Series"], found
        )
        self.screen.save("09-search-mixed")
        image = self.into_results()
        for index, item in enumerate(found):
            if index:
                image = self.press("Right")
            proxy.requests.clear()
            self.press("Return")
            self.assertTrue(self.opened(item["Id"]), item["Name"])
            back = self.press("BackSpace")
            self.assertEqual(back.data, image.data, f"position lost: {item['Name']}")

    def test_3_space_nothing_and_delete(self):
        image = self.results("DUKE O")
        found = expected("DUKE O")
        self.assertTrue(found[0]["Name"].startswith("Duke Overmorrow"), found)
        self.into_results()
        self.screen.save("09-search-long-title")
        self.press("Left")
        self.go(CLEAR)
        cleared = self.press("Return")
        self.screen.save("09-search-cleared")
        self.assertEqual(cleared.count(ACCENT, 700, 160, 1920, 1080), 0)
        self.results("QQ")
        self.assertEqual(expected("QQ"), [])
        image = self.into_results()
        self.screen.save("09-search-nothing")
        self.assertEqual(image.count(ACCENT, 700, 160, 1920, 1080), 0)
        self.go(DELETE)
        self.press("Return")
        self.assertEqual(searched()[-1], "QQ")
