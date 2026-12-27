import datetime
import json
import time
import urllib.parse

from playback_case import PlaybackCase
from test_03_home import (
    POSTER,
    difference,
    outlined,
    position,
    reference,
    settled,
)
from test_04_pages import BUTTONS_TOP, LEFT, pill_outlined
from environment import Client, proxy, server

TAGS = [
    "neo-noir",
    "based on true story",
    "martial arts",
    "time travel",
    "dystopia",
    "coming of age",
    "gangster",
    "dark comedy",
    "spy",
    "space opera",
    "psychological thriller",
    "whodunit",
    "biography",
    "survival",
    "black and white",
    "robot",
]
LONG = "Duke Overmorrow and the Extraordinarily Long Journey"
LONG_TAGLINE = (
    "Whoever sets out once will never quite come back again, "
    "because the map ends exactly where the real questions begin."
)
SIMILAR = ["Golf", "Hotel", "Indigo", "Foxtrot", "Delta"]
THEMED = ["Alpha", "Bravo", "Charlie", LONG]
RATED = {
    "Echo": {"CommunityRating": 8.4, "CriticRating": 50},
    "Alpha Large": {
        "CommunityRating": 8.2,
        "CriticRating": 94,
        "Taglines": ["It has never been bigger."],
    },
    "Alpha Duo": {"CommunityRating": 7.9},
    "Müller & Söhne": {
        "CommunityRating": 8.0,
        "CriticRating": 85,
        "ProviderIds": {"TmdbCollection": "777"},
    },
    "Testament": {"CommunityRating": 8.0, "ProviderIds": {"TmdbCollection": "777"}},
}
RECOMMENDATIONS = "/Movies/Recommendations"
ROW_HEADING = (96, 436, 600, 458)
TAGLINE_STRIP = (96, 204, 600, 244)
INK = (0xF2, 0xED, 0xE6)


def films():
    return {item["Name"]: item["Id"] for item in server.items("Movie")}


def details(item):
    return server.call("GET", f"/Items/{item}", userId=server.user_id)


def changes():
    out = {name: dict(fields) for name, fields in RATED.items()}
    for name in SIMILAR:
        out[name] = {"Genres": ["Test genre"]}
    out["Hotel"]["Taglines"] = ["A room that nobody leaves."]
    out["Hotel"]["CriticRating"] = 94
    for name in THEMED:
        out[name] = {
            "Tags": TAGS,
            "CommunityRating": 7.0,
            "Taglines": [LONG_TAGLINE if name == LONG else f"A tagline for {name}."],
        }
    return out


def forget():
    for item in [*films().values(), *(e["Id"] for e in server.items("Episode"))]:
        server.call("DELETE", f"/UserPlayedItems/{item}", userId=server.user_id)


def answers(path, fragment=""):
    return [
        json.loads(entry["answer"])
        for entry in proxy.seen(path)
        if entry["status"] == 200
        and fragment in urllib.parse.unquote_plus(entry["url"])
    ]


def tidy(items, taken, critics=False):
    kept, collections = [], set()
    for item in items:
        data = item.get("UserData", {})
        collection = item.get("ProviderIds", {}).get("TmdbCollection")
        if (
            data.get("Played")
            or data.get("PlaybackPositionTicks")
            or data.get("PlayedPercentage")
            or item["Id"] in taken
            or collection in collections
            or item["Id"] in [other["Id"] for other in kept]
        ):
            continue
        if critics and item["Type"] == "Movie" and item.get("CriticRating", 100) < 80:
            continue
        if collection:
            collections.add(collection)
        kept.append(item)
        if len(kept) == 20:
            break
    return kept if len(kept) >= 3 else []


def suggestions():
    occasions = answers(RECOMMENDATIONS)[0]
    because = tidy(occasions[0]["Items"], set())
    taken = {item["Id"] for item in because}
    rated = tidy(answers("/Items", "sortBy=Random&limit=60")[0]["Items"], taken, True)
    taken |= {item["Id"] for item in rated}
    themed = tidy(answers("/Items", "sortBy=Random&limit=40")[0]["Items"], taken)
    return because, rated, themed


def names(items):
    return [item["Name"] for item in items]


class Recommendations(PlaybackCase):
    @classmethod
    def setUpClass(cls):
        ids = films()
        originals = [(ids[name], details(ids[name])) for name in changes()]
        for item, original in originals:
            cls.addClassCleanup(server.call, "POST", f"/Items/{item}", original)
        cls.addClassCleanup(forget)
        for name, fields in changes().items():
            server.call("POST", f"/Items/{ids[name]}", {**details(ids[name]), **fields})

    def setUp(self):
        forget()
        server.call(
            "POST", f"/UserPlayedItems/{films()['Golf']}", userId=server.user_id
        )
        self.addCleanup(proxy.delays.clear)
        self.addCleanup(proxy.failing.clear)
        if self._testMethodName.startswith("test_1"):
            super().setUp()
        else:
            proxy.requests.clear()
            self.client = Client()
            self.addCleanup(self.client.stop)

    def shows(self, items, column, what):
        image = settled(self.screen)
        left = position(len(items), column, POSTER)
        expected = reference(items[column]["Id"], "Primary", POSTER)
        self.assertLess(difference(image, expected, left), 14, what)
        self.assertTrue(outlined(image, left, POSTER), f"ring missing: {what}")
        if image.ink_count(*ROW_HEADING):
            self.screen.save("11-error")
        self.assertEqual(image.ink_count(*ROW_HEADING), 0, f"header overflows: {what}")
        return image

    def walk(self, items, name):
        for column, item in enumerate(items):
            if column:
                self.screen.key("Right")
            self.shows(items, column, f"{name}: {item['Name']}")
        for _ in range(len(items) - 1):
            self.screen.key("Left")

    def tagline_ink(self, items, name):
        column = names(items).index(name)
        self.press(*["Right"] * column)
        image = self.shows(items, column, f"tagline: {name}")
        self.press(*["Left"] * column)
        return image.count(INK, *TAGLINE_STRIP)

    def test_1_three_rows_header_and_start(self):
        because, rated, themed = suggestions()
        self.assertEqual(len(answers(RECOMMENDATIONS)), 1)
        self.assertGreaterEqual(len(because), 3)
        self.assertIn("Test Show", names(rated))
        self.assertNotIn("Echo", names(rated))
        self.assertEqual(
            len({"Müller & Söhne", "Testament"} & set(names(rated))), 1, names(rated)
        )
        self.assertIn(LONG, names(themed))
        self.shows(because, 0, "occasion")
        self.screen.save("11-because")
        self.walk(because, "occasion")
        self.assertGreater(self.tagline_ink(because, "Hotel"), 100, "tagline missing")
        self.assertEqual(self.tagline_ink(because, "Indigo"), 0)
        self.press("Down")
        self.screen.save("11-rated")
        self.walk(rated, "rating")
        if "Alpha Large" in names(rated):
            column = names(rated).index("Alpha Large")
            self.press(*["Right"] * column)
            self.screen.save("11-rated-tagline")
            self.press(*["Left"] * column)
        self.press("Down")
        self.screen.save("11-theme")
        self.walk(themed, "theme")
        column = names(themed).index(LONG)
        self.press(*["Right"] * column)
        self.screen.save("11-header-two-lines")
        self.shows(themed, column, "two-line title")
        self.press(*["Left"] * column)
        self.press("Up", "Up")

        starts = self.client.directory / "starts.jsonl"
        self.assertFalse(starts.exists())
        self.screen.key("Return")
        self.title_page()
        self.screen.save("11-title-page")
        self.screen.key("Return")
        self.player()
        self.screen.wait(starts.exists, "count file")
        self.screen.key("Escape")
        self.gone()
        self.stopped()
        self.title_page()
        self.press("Escape")
        self.assertEqual(
            [json.loads(line) for line in starts.read_text().splitlines()],
            [
                {
                    "date": datetime.date.today().isoformat(),
                    "origin": "recommended-because",
                }
            ],
        )
        self.assertEqual(starts.stat().st_mode & 0o777, 0o600)
        self.screen.save("11-after-start")
        self.shows(because[1:], 0, "started title has left the row")
        self.assertEqual(len(answers(RECOMMENDATIONS)), 1, "asked again")

    def test_2_slow_recommendation(self):
        proxy.delays[RECOMMENDATIONS] = 12
        self.client.sign_in()
        self.screen = self.client.screen
        latest = self.screen.wait(
            lambda: answers("/Items/Latest", "Overview,Taglines"), "new films"
        )[0]
        self.screen.wait(
            lambda: outlined(
                self.screen.capture(), position(len(latest), 0, POSTER), POSTER
            ),
            "row of new films",
        )
        self.screen.key("Right")
        self.screen.wait(
            lambda: outlined(
                self.screen.capture(), position(len(latest), 1, POSTER), POSTER
            ),
            "selection",
            3,
        )
        started = time.monotonic()
        self.screen.key("Return")
        self.screen.wait(
            lambda: pill_outlined(self.screen.capture(), LEFT, BUTTONS_TOP),
            "title page",
            5,
        )
        self.assertLess(time.monotonic() - started, 5)
        self.assertTrue(proxy.seen(f"/Items/{latest[1]['Id']}"))
        self.assertEqual(answers(RECOMMENDATIONS), [], "recommendation had already arrived")
        self.screen.key("Escape")
        self.screen.wait(lambda: answers("/Items", "sortBy=Random&limit=40"), "theme")
        self.shows(latest, 1, "selection does not jump")
        self.screen.save("11-loaded-later")
        self.press("Up")
        self.screen.save("11-row-above")

    def test_3_failed_recommendation(self):
        proxy.failing[RECOMMENDATIONS] = 500
        self.client.sign_in()
        self.screen = self.client.screen
        settled(self.screen)
        rated = tidy(
            answers("/Items", "sortBy=Random&limit=60")[0]["Items"], set(), True
        )
        self.shows(rated, 0, "rated row moves up")
        self.screen.save("11-without-because")

    def latest_row(self):
        latest = self.screen.wait(
            lambda: answers("/Items/Latest", "Overview,Taglines"), "new films"
        )[0]
        left = position(len(latest), 0, POSTER)
        return lambda: outlined(self.screen.capture(), left, POSTER)

    def title_shown(self):
        self.screen.wait(
            lambda: pill_outlined(self.screen.capture(), LEFT, BUTTONS_TOP),
            "title page",
        )

    def test_3_hanging_recommendation_stays_online(self):
        proxy.failing[RECOMMENDATIONS] = 504
        self.client.sign_in()
        self.screen = self.client.screen
        settled(self.screen)
        time.sleep(8)
        self.assertEqual(len(proxy.seen("/UserViews")), 1, "app thinks it is offline")

    def test_4_tagline_in_continue_watching(self):
        server.call(
            "POST",
            f"/UserItems/{films()['Hotel']}/UserData",
            {"PlaybackPositionTicks": 60 * 10_000_000},
            userId=server.user_id,
        )
        self.client.sign_in()
        self.screen = self.client.screen
        resumed = self.screen.wait(
            lambda: answers("/UserItems/Resume"), "Continue watching"
        )[0]["Items"]
        self.assertEqual(names(resumed), ["Hotel"])
        image = settled(self.screen)
        self.screen.save("11-continue-watching")
        self.assertGreater(image.count(INK, *TAGLINE_STRIP), 100, "tagline missing")

    def test_5_quit_does_not_wait_for_recommendations(self):
        for path in (RECOMMENDATIONS, "/Items"):
            proxy.delays[path] = 20
        self.client.sign_in()
        self.screen = self.client.screen
        self.screen.wait(self.latest_row(), "row of new films")
        self.screen.wait(lambda: proxy.seen(RECOMMENDATIONS), "recommendation in flight")
        started = time.monotonic()
        self.screen.key("Escape")
        self.assertEqual(self.screen.process.wait(timeout=90), 0)
        elapsed = time.monotonic() - started
        print(f"quit with hanging recommendations: {elapsed:.2f} s", flush=True)
        self.assertLess(elapsed, 5)

    def test_6_quit_after_the_film_reports_the_end(self):
        for path in (RECOMMENDATIONS, "/Items"):
            proxy.delays[path] = 20
        proxy.delays["/Sessions/Playing/Stopped"] = 2
        self.client.sign_in()
        self.screen = self.client.screen
        chosen = self.latest_row()
        self.screen.wait(chosen, "row of new films")
        self.screen.key("Return")
        self.title_shown()
        self.screen.key("Return")
        self.player()
        starts = self.client.directory / "starts.jsonl"
        self.screen.wait(starts.exists, "count file")
        self.screen.key("Escape")
        self.gone()
        self.title_shown()
        self.screen.key("Escape")
        self.screen.wait(chosen, "home page")
        self.screen.key("Escape")
        self.assertEqual(self.screen.process.wait(timeout=90), 0)
        ended = proxy.seen("/Sessions/Playing/Stopped")
        self.assertEqual([entry["status"] for entry in ended], [204])
        self.assertEqual(len(starts.read_text().splitlines()), 1)
        self.assertNotEqual(self.client.token(), "")
