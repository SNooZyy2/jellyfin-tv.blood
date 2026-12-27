import time
import unittest

from screen import HEIGHT, WIDTH, near
from environment import Client, proxy, server

GROUND = (0x12, 0x10, 0x0E)
INK = (0xF2, 0xED, 0xE6)
ACCENT = (0xE8, 0xA3, 0x3D)


def languages(item, kind):
    return [
        (stream["Language"], stream["IsForced"])
        for stream in item["MediaStreams"]
        if stream["Type"] == kind
    ]


class Library(unittest.TestCase):
    def test_movies(self):
        films = {item["Name"]: item for item in server.items("Movie")}
        self.assertEqual(len(films), 314)
        self.assertLessEqual({"Alpha", "Bravo"}, set(films))
        self.assertEqual(
            languages(films["Alpha"], "Audio"), [("deu", False), ("eng", False)]
        )
        self.assertEqual(
            sorted(languages(films["Alpha"], "Subtitle")),
            [("deu", True), ("eng", False)],
        )
        self.assertEqual(languages(films["Bravo"], "Audio"), [("eng", False)])
        self.assertEqual(languages(films["Bravo"], "Subtitle"), [("eng", False)])
        for film in (films["Alpha"], films["Bravo"]):
            self.assertGreaterEqual(film["RunTimeTicks"], 180 * 10_000_000)
            self.assertTrue(film["Overview"].startswith("A film"))
            self.assertIn("Primary", film["ImageTags"])
            self.assertTrue(film["BackdropImageTags"])

    def test_show(self):
        self.assertEqual(
            [item["Name"] for item in server.items("Series")], ["Test Show"]
        )
        seasons = server.items("Season")
        self.assertEqual(sorted(item["IndexNumber"] for item in seasons), [1, 2])
        numbers = sorted(
            (item["ParentIndexNumber"], item["IndexNumber"])
            for item in server.items("Episode")
        )
        self.assertEqual(
            numbers, [(season, episode) for season in (1, 2) for episode in (1, 2, 3)]
        )


class Window(unittest.TestCase):
    def test_window_and_quit(self):
        proxy.requests.clear()
        client = Client()
        self.addCleanup(client.stop)
        screen = client.start()

        def drawn():
            image = screen.capture()
            return near(image.pixel(WIDTH - 1, HEIGHT - 1), GROUND) and image

        image = screen.wait(drawn, "window background colour")
        screen.save("01-window")
        self.assertEqual((image.width, image.height), (WIDTH, HEIGHT))
        self.assertGreater(
            image.count(INK, 96, 96, 700, 210), 500, "title lettering missing"
        )
        self.assertGreater(
            image.count(ACCENT, 96, 150, 300, 260), 1000, "accent bar missing"
        )

        screen.key("Escape")
        self.assertEqual(screen.process.wait(timeout=10), 0)

    def test_backspace_does_not_quit(self):
        client = Client()
        self.addCleanup(client.stop)
        screen = client.start()
        screen.wait(
            lambda: screen.capture().count(ACCENT, 96, 150, 300, 260) > 1000,
            "title lettering",
        )
        for _ in range(3):
            screen.key("BackSpace")
        time.sleep(2)
        self.assertIsNone(screen.process.poll(), "backspace quit the app")
        self.assertGreater(
            screen.capture().count(ACCENT, 96, 150, 300, 260), 1000, "page missing"
        )
        screen.key("Escape")
        self.assertEqual(screen.process.wait(timeout=10), 0)
