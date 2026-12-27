import os
import subprocess
import time
import unittest
from pathlib import Path

from screen import Image, near
from environment import BINARY, OUTPUT, Client, proxy, server

GROUND = (0x12, 0x10, 0x0E)
ACCENT = (0xE8, 0xA3, 0x3D)
LEFT = 96
CARD_TOP = 524
GAP = 32
SPAN = 1728
ZOOM = 0.06
WIDE = (400, 225)
POSTER = (220, 330)
SAMPLES = [(x, y) for x in (0.12, 0.3, 0.7, 0.88) for y in (0.1, 0.25, 0.7, 0.82)]


def position(count, column, shape):
    pitch = shape[0] + GAP
    most = max(0, count * pitch - GAP - SPAN)
    return LEFT + column * pitch - min(column * pitch, most)


def reference(item, kind, shape):
    size = [int(side * (1 + ZOOM) + 0.5) for side in shape]
    url = f"{server.base}/Items/{item}/Images/{kind}?fillWidth={size[0]}&fillHeight={size[1]}&quality=90&format=Jpg"
    result = subprocess.run(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-i",
            url,
            "-vf",
            f"scale={size[0]}:{size[1]}:force_original_aspect_ratio=increase,crop={size[0]}:{size[1]}",
            "-f",
            "image2pipe",
            "-c:v",
            "ppm",
            "-",
        ],
        check=True,
        capture_output=True,
    )
    return Image(result.stdout)


def difference(image, expected, left):
    return difference_at(image, expected, left, CARD_TOP)


def difference_at(image, expected, left, top):
    top = top - (expected.height - expected.height / (1 + ZOOM)) / 2
    start = left - (expected.width - expected.width / (1 + ZOOM)) / 2
    total = 0
    for x, y in SAMPLES:
        px, py = int(x * expected.width), int(y * expected.height)
        shown = image.pixel(int(start) + px, int(top) + py)
        total += sum(abs(a - b) for a, b in zip(shown, expected.pixel(px, py)))
    return total / (3 * len(SAMPLES))


def outlined(image, left, shape):
    return outlined_at(image, left, CARD_TOP, shape)


def outlined_at(image, left, top, shape):
    x = int(left - shape[0] * ZOOM / 2) - 7
    return image.count(ACCENT, x - 1, top + 60, x + 2, top + 160) >= 90


def next_episodes(resume):
    continuing = {item["SeriesId"] for item in resume if "SeriesId" in item}
    items = server.call(
        "GET",
        "/Shows/NextUp",
        userId=server.user_id,
        limit=20,
        enableResumable="false",
    )["Items"]
    return [
        item
        for item in items
        if item["SeriesId"] not in continuing
        and (item["ParentIndexNumber"], item["IndexNumber"]) != (1, 1)
    ]


def rows():
    query = {"userId": server.user_id}
    views = server.call("GET", "/UserViews", **query)["Items"]
    libraries = {view["CollectionType"]: view["Id"] for view in views}
    resume = server.call(
        "GET", "/UserItems/Resume", mediaTypes="Video", limit=20, **query
    )["Items"]
    delivered = [
        ("Continue watching", resume, WIDE),
        ("Next up", next_episodes(resume), WIDE),
        (
            "Recently added movies",
            server.call(
                "GET", "/Items/Latest", parentId=libraries["movies"], limit=20, **query
            ),
            POSTER,
        ),
        (
            "Recently added shows",
            server.call(
                "GET", "/Items/Latest", parentId=libraries["tvshows"], limit=20, **query
            ),
            POSTER,
        ),
    ]
    return [row for row in delivered if row[1]]


def picture_of(item, shape):
    if shape == POSTER:
        return item.get("SeriesId", item["Id"]), "Primary"
    if item["Type"] == "Episode":
        return item["Id"], "Primary"
    return item["Id"], "Backdrop"


def settled(screen, seconds=30):
    last = [None]

    def same():
        image = screen.capture()
        done = (
            last[0] == image.data
            and proxy.requests
            and all(e["status"] for e in list(proxy.requests))
        )
        last[0] = image.data
        time.sleep(0.5)
        return done and image

    return screen.wait(same, "settled picture", seconds)


def app_process():
    for process in Path("/proc").iterdir():
        if process.name.isdigit():
            try:
                if (process / "cmdline").read_bytes().split(b"\0")[0] == str(
                    BINARY
                ).encode():
                    return process
            except OSError:
                pass
    raise RuntimeError("app process not found")


def processor_seconds(process):
    fields = (process / "stat").read_text().rsplit(")", 1)[1].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


class HomePage(unittest.TestCase):
    def setUp(self):
        proxy.requests.clear()
        proxy.rejecting = False
        proxy.image_delay = 0.0
        self.client = Client()
        self.addCleanup(self.client.stop)
        self.addCleanup(setattr, proxy, "image_delay", 0.0)
        self.addCleanup(setattr, proxy, "rejecting", False)

    def home(self):
        self.client.sign_in()
        return settled(self.client.screen)

    def walk(self, delivered):
        screen = self.client.screen
        for number, (title, items, shape) in enumerate(delivered):
            if number:
                screen.key("Down")
            for column, item in enumerate(items):
                if column:
                    screen.key("Right")
                image = settled(screen)
                left = position(len(items), column, shape)
                expected = reference(*picture_of(item, shape), shape)
                where = f"{title}, position {column + 1}: {item['Name']}"
                self.assertLess(difference(image, expected, left), 14, where)
                self.assertTrue(
                    outlined(image, left, shape), f"ring missing, {where}"
                )
            screen.save(f"03-row-{len(delivered)}-{number + 1}")
            before = settled(screen).data
            screen.key("Right")
            time.sleep(0.6)
            self.assertEqual(
                settled(screen).data, before, f"{title} goes past the end"
            )

    def test_1_empty_rows_are_absent(self):
        delivered = rows()
        self.assertEqual(
            [row[0] for row in delivered],
            ["Recently added movies", "Recently added shows"],
        )
        image = self.home()
        self.client.screen.save("03-nothing-started")
        next_left = LEFT + POSTER[0] + GAP
        self.assertFalse(outlined(image, next_left, POSTER))
        self.assertTrue(
            near(image.pixel(next_left - 4, CARD_TOP + 100), GROUND),
            "neighbour is enlarged",
        )
        self.walk(delivered)

    def test_2_rows_and_selection(self):
        self.seed_started()
        delivered = rows()
        self.assertEqual(
            [row[0] for row in delivered],
            [
                "Continue watching",
                "Next up",
                "Recently added movies",
                "Recently added shows",
            ],
        )
        self.home()
        self.client.screen.save("03-home")
        self.walk(delivered)
        screen = self.client.screen
        for _ in range(3):
            screen.key("Up")
        image = settled(screen)
        title, items, shape = delivered[0]
        left = position(len(items), len(items) - 1, shape)
        self.assertTrue(outlined(image, left, shape), "row forgot its position")

    def test_3_keys_while_pictures_load(self):
        proxy.image_delay = 6.0
        screen = self.client.start()
        self.client.sign_in()
        first = position(2, 0, WIDE)
        second = position(2, 1, WIDE)
        screen.wait(
            lambda: outlined(screen.capture(), first, WIDE), "rows without pictures"
        )
        screen.wait(lambda: self.images(), "image request")
        started = time.monotonic()
        screen.key("Right")
        screen.wait(
            lambda: outlined(screen.capture(), second, WIDE), "selection while loading", 3
        )
        self.assertLess(time.monotonic() - started, 2)
        self.assertFalse(
            [e for e in self.images() if e["status"]], "pictures had already arrived"
        )
        screen.save("03-loading")

    def test_4_idle(self):
        self.home()
        process = app_process()
        time.sleep(2)
        before = processor_seconds(process)
        time.sleep(30)
        used = processor_seconds(process) - before
        status = dict(
            line.split(":", 1) for line in (process / "status").read_text().splitlines()
        )
        report = f"CPU {used:.2f} s in 30 s = {used / 30 * 100:.2f} %, RSS {status['VmRSS'].strip()}, peak {status['VmHWM'].strip()}"
        (OUTPUT / "idle.txt").write_text(report + "\n")
        print(report)
        self.assertLess(used, 0.3)

    def test_5_rejected_while_running(self):
        self.home()
        proxy.requests.clear()
        proxy.rejecting = True
        screen = self.client.screen
        screen.key("Right")
        screen.wait(proxy.code, "new code after a 401 while running")
        self.assertEqual(self.client.token(), "")
        screen.wait(
            lambda: screen.capture().count(ACCENT, 96, 150, 300, 260) > 1000,
            "page with code",
        )

    def heads(self, delivered):
        screen = self.client.screen
        for number, (title, items, shape) in enumerate(delivered):
            if number:
                screen.key("Down")
            image = settled(screen)
            left = position(len(items), 0, shape)
            expected = reference(*picture_of(items[0], shape), shape)
            self.assertLess(difference(image, expected, left), 14, title)
            self.assertTrue(outlined(image, left, shape), f"ring missing, {title}")

    def test_6_no_duplicate_and_no_barely_started_show(self):
        episodes = {
            (e["ParentIndexNumber"], e["IndexNumber"]): e["Id"]
            for e in server.items("Episode")
        }

        def forget():
            for item in episodes.values():
                server.call("DELETE", f"/UserPlayedItems/{item}", userId=server.user_id)

        def restore():
            forget()
            server.call(
                "POST", f"/UserPlayedItems/{episodes[1, 1]}", userId=server.user_id
            )

        self.addCleanup(restore)
        restore()
        server.call(
            "POST",
            f"/UserItems/{episodes[1, 2]}/UserData",
            {"PlaybackPositionTicks": 60 * 10_000_000},
            userId=server.user_id,
        )
        delivered = rows()
        self.assertEqual(delivered[0][0], "Continue watching")
        self.assertIn(episodes[1, 2], [item["Id"] for item in delivered[0][1]])
        self.assertNotIn("Next up", [row[0] for row in delivered])
        self.home()
        self.client.screen.save("03-no-duplicates")
        self.heads(delivered)
        self.client.stop()

        forget()
        report = {"ItemId": episodes[1, 1], "PositionTicks": 0}
        server.call("POST", "/Sessions/Playing", report)
        server.call("POST", "/Sessions/Playing/Stopped", report)
        listed = server.call("GET", "/Shows/NextUp", userId=server.user_id)["Items"]
        self.assertIn(
            episodes[1, 1],
            [item["Id"] for item in listed],
            "Jellyfin no longer lists the barely started show in NextUp",
        )
        delivered = rows()
        self.assertNotIn("Next up", [row[0] for row in delivered])
        proxy.requests.clear()
        self.client = Client()
        self.addCleanup(self.client.stop)
        self.home()
        self.client.screen.save("03-barely-started")
        self.heads(delivered)

    def test_7_backspace_leaves_the_home_page(self):
        delivered = rows()
        self.home()
        screen = self.client.screen
        title, items, shape = delivered[0]
        screen.key("Right")
        before = settled(screen)
        second = position(len(items), 1, shape)
        self.assertTrue(outlined(before, second, shape), f"selection missing, {title}")
        for _ in range(3):
            screen.key("BackSpace")
        time.sleep(2)
        self.assertIsNone(screen.process.poll(), "backspace quit the app")
        self.assertEqual(settled(screen).data, before.data, "home page changed")
        screen.key("Left")
        first = position(len(items), 0, shape)
        self.assertTrue(
            outlined(settled(screen), first, shape), "arrow keys no longer work"
        )
        screen.key("Escape")
        self.assertEqual(screen.process.wait(timeout=10), 0)

    def images(self):
        return [e for e in list(proxy.requests) if "/Images/" in e["url"]]

    def seed_started(self):
        items = {item["Name"]: item["Id"] for item in server.items("Movie")}
        for name, seconds in (("Alpha", 80), ("Bravo", 140)):
            server.call(
                "POST",
                f"/UserItems/{items[name]}/UserData",
                {"PlaybackPositionTicks": seconds * 10_000_000},
                userId=server.user_id,
            )
        episodes = server.items("Episode")
        first = next(
            e for e in episodes if (e["ParentIndexNumber"], e["IndexNumber"]) == (1, 1)
        )
        server.call("POST", f"/UserPlayedItems/{first['Id']}", userId=server.user_id)
