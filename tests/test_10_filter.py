import time
import unittest
import urllib.parse

from test_03_home import POSTER, difference_at, outlined_at, reference, settled
from test_04_pages import LEFT, grid_place, pill_outlined
from environment import Client, proxy, server

SORT, GENRE, DECADE, UNPLAYED, RESET = range(5)
FILTER_TOP = 116
LONG_GENRE = "Science Fiction Adventure for the Whole Family"


def films():
    return next(
        view["Id"]
        for view in server.call("GET", "/UserViews", userId=server.user_id)["Items"]
        if view.get("CollectionType") == "movies"
    )


def listed(sort="SortName", order="Ascending", **query):
    return server.call(
        "GET",
        "/Items",
        userId=server.user_id,
        parentId=films(),
        includeItemTypes="Movie",
        recursive="true",
        sortBy=sort,
        sortOrder=order,
        limit=60,
        **query,
    )


def shows():
    return next(
        view["Id"]
        for view in server.call("GET", "/UserViews", userId=server.user_id)["Items"]
        if view.get("CollectionType") == "tvshows"
    )


def series(**query):
    return server.call(
        "GET",
        "/Items",
        userId=server.user_id,
        parentId=shows(),
        includeItemTypes="Series",
        recursive="true",
        **query,
    )


def names(result):
    return [item["Name"] for item in result["Items"]]


def pages():
    out = []
    for entry in list(proxy.requests):
        split = urllib.parse.urlsplit(entry["url"])
        if split.path == "/Items" and "startIndex" in split.query:
            out.append(urllib.parse.parse_qs(split.query))
    return out


class Filter(unittest.TestCase):
    def setUp(self):
        proxy.requests.clear()
        self.client = Client()
        self.addCleanup(self.client.stop)
        self.client.sign_in()
        self.screen = self.client.screen
        settled(self.screen)
        self.press("Up", "Up", "Up", "Up")
        self.grid = self.press("Return")
        self.button = SORT

    def press(self, *keys):
        for key in keys:
            self.screen.key(key)
            time.sleep(0.05)
        return settled(self.screen)

    def bar(self, button):
        move = "Right" if button > self.button else "Left"
        image = self.press(*[move] * abs(button - self.button))
        self.button = button
        return image

    def choose(self, button, index, current=0):
        self.bar(button)
        self.press("Return")
        move = "Down" if index > current else "Up"
        self.press(*[move] * abs(index - current))
        return self.press("Return")

    def first_card(self, image, result, what):
        item = result["Items"][0]["Id"]
        expected = reference(item, "Primary", POSTER)
        self.assertLess(
            difference_at(image, expected, *grid_place(0)), 14, f"{what}: first tile"
        )

    def shows(self, result, what, **terms):
        sent = pages()[-1]
        for key, value in terms.items():
            self.assertEqual(sent.get(key), [value], f"{what}: {key}")
        self.assertEqual(sent["startIndex"], ["0"], what)
        image = settled(self.screen)
        self.first_card(image, result, what)
        return image

    def test_1_choices(self):
        facets = server.call(
            "GET", "/Items/Filters", parentId=films(), includeItemTypes="Movie"
        )
        self.assertEqual(
            sorted(facets["Genres"]), ["Comedy", "Crime", "Drama", LONG_GENRE]
        )
        decades = sorted({year // 10 * 10 for year in facets["Years"]}, reverse=True)
        self.assertEqual(decades, [2020, 2010, 2000, 1990, 1980, 1970])
        image = self.press("Up")
        self.screen.save("10-bar")
        self.assertTrue(pill_outlined(image, LEFT - 16, FILTER_TOP))
        self.bar(GENRE)
        self.press("Return")
        self.screen.save("10-genres")
        self.press("BackSpace")
        self.bar(DECADE)
        self.press("Return")
        self.screen.save("10-decades")
        self.press("Escape")
        self.assertEqual(len(pages()), 1, "list without a choice reloaded")

    def test_2_sort_orders(self):
        self.press("Up")
        cases = [
            (1, "DateCreated,SortName", "Descending,Ascending"),
            (2, "ProductionYear,SortName", "Descending,Ascending"),
            (3, "CommunityRating,SortName", "Descending,Ascending"),
            (0, "SortName", "Ascending"),
        ]
        current = 0
        for index, sort, order in cases:
            self.choose(SORT, index, current)
            current = index
            result = listed(sort, order)
            self.shows(result, sort, sortBy=sort, sortOrder=order)
            self.screen.save(f"10-sort-{index}")

    def test_3_filter_and_reset(self):
        self.press("Up")
        self.choose(GENRE, 3)
        result = listed(genres="Drama")
        self.assertEqual(names(result), ["Alpha", "Charlie", "Müller & Söhne"])
        self.shows(result, "Drama", genres="Drama")
        self.screen.save("10-drama")

        self.choose(DECADE, 1)
        self.assertEqual(pages()[-1]["years"][0].split(",")[0], "2020")
        self.screen.save("10-empty")
        image = self.press("Down")
        self.assertTrue(pill_outlined_somewhere(image), "focus left the row")

        self.bar(RESET)
        self.press("Return")
        self.button = SORT
        self.shows(listed(), "reset", sortBy="SortName")
        self.assertNotIn("genres", pages()[-1])
        self.assertNotIn("years", pages()[-1])

        self.choose(DECADE, 5)
        years = ",".join(str(year) for year in range(1980, 1990))
        result = listed(years=years)
        self.assertEqual(names(result), ["Charlie"])
        self.shows(result, "1980er", years=years)
        self.screen.save("10-decade")

        self.choose(DECADE, 0, 5)
        self.choose(GENRE, 4)
        result = listed(genres=LONG_GENRE)
        self.assertEqual(names(result), ["Echo"])
        self.shows(result, "long genre", genres=LONG_GENRE)
        self.screen.save("10-long-genre")

        self.choose(DECADE, 3)
        self.choose(SORT, 2)
        image = self.bar(RESET)
        self.screen.save("10-bar-full")
        bar = (0, FILTER_TOP - 12, 1920, FILTER_TOP + 68)
        accent = (0xE8, 0xA3, 0x3D)
        self.assertGreater(image.count(accent, *bar), 100)
        self.assertEqual(image.count(accent, 1890, bar[1], 1920, bar[3]), 0)

    def test_4_unwatched_and_back(self):
        alpha = listed()["Items"][0]["Id"]
        server.call("POST", f"/UserPlayedItems/{alpha}", userId=server.user_id)
        self.addCleanup(
            server.call, "DELETE", f"/UserPlayedItems/{alpha}", userId=server.user_id
        )
        self.press("Up")
        self.bar(UNPLAYED)
        self.press("Return")
        result = listed(filters="IsUnplayed")
        self.assertNotIn(alpha, [item["Id"] for item in result["Items"]])
        self.shows(result, "unwatched", filters="IsUnplayed")
        image = self.press("Down", "Right", "Right")
        self.screen.save("10-unwatched")
        self.assertTrue(outlined_at(image, *grid_place(2), POSTER))
        third = result["Items"][2]["Id"]
        self.addCleanup(
            server.call, "DELETE", f"/UserPlayedItems/{third}", userId=server.user_id
        )
        self.press("Return")
        self.assertTrue(proxy.seen(f"/Items/{third}"), "title page missing")
        server.call("POST", f"/UserPlayedItems/{third}", userId=server.user_id)
        loaded = len(pages())
        back = self.press("BackSpace")
        self.assertEqual(back.data, image.data, "filter or position lost")
        self.assertEqual(len(pages()), loaded)

        self.press("BackSpace")
        image = self.press("Return")
        self.assertNotIn("filters", pages()[-1])
        self.first_card(image, listed(), "defaults on the next opening")

    def test_5_many_watched_meanwhile(self):
        everything = listed(filters="IsUnplayed")
        total = everything["TotalRecordCount"]
        last = listed(order="Descending", filters="IsUnplayed")["Items"][0]["Id"]
        self.press("Up")
        self.bar(UNPLAYED)
        self.press("Return")
        for item in everything["Items"][1:13]:
            path = f"/UserPlayedItems/{item['Id']}"
            self.addCleanup(server.call, "DELETE", path, userId=server.user_id)
            server.call("POST", path, userId=server.user_id)
        self.press("Down")
        rows = (total - 1) // 7
        for start in range(0, rows, 4):
            self.press(*["Down"] * min(4, rows - start))
        image = self.press(*["Right"] * 6)
        self.screen.save("10-unwatched-end")
        self.assertEqual(pages()[-1]["startIndex"], ["0"])
        self.assertGreater(int(pages()[-1]["limit"][0]), 300)
        place = grid_place(7 + (total - 1) % 7)
        self.assertTrue(outlined_at(image, *place, POSTER), "titles missing at the end")
        expected = reference(last, "Primary", POSTER)
        self.assertLess(difference_at(image, expected, *place), 20)

    def test_6_shows(self):
        show = series()["Items"][0]["Id"]
        episodes = server.call("GET", f"/Shows/{show}/Episodes", userId=server.user_id)
        path = f"/UserPlayedItems/{show}"
        self.addCleanup(server.call, "DELETE", path, userId=server.user_id)
        server.call(
            "POST",
            f"/UserPlayedItems/{episodes['Items'][0]['Id']}",
            userId=server.user_id,
        )
        self.press("BackSpace")
        self.press("Right", "Return")
        self.button = SORT
        self.press("Up")
        self.choose(GENRE, 1)
        self.assertEqual(pages()[-1]["genres"], ["Documentary"])
        self.bar(UNPLAYED)
        image = self.press("Return")
        self.assertEqual(pages()[-1]["filters"], ["IsUnplayed"])
        started = series(genres="Documentary", filters="IsUnplayed")
        self.assertEqual([item["Id"] for item in started["Items"]], [show])
        self.first_card(image, started, "started show")
        self.screen.save("10-shows-started")

        server.call("POST", path, userId=server.user_id)
        self.assertEqual(series(filters="IsUnplayed")["Items"], [])
        self.press("Return")
        image = self.press("Return")
        self.screen.save("10-shows-watched")
        self.assertEqual(pages()[-1]["filters"], ["IsUnplayed"])
        expected = reference(show, "Primary", POSTER)
        self.assertGreater(difference_at(image, expected, *grid_place(0)), 14)


def pill_outlined_somewhere(image):
    return (
        image.count((0xE8, 0xA3, 0x3D), 0, FILTER_TOP - 12, 1920, FILTER_TOP + 68) > 100
    )
