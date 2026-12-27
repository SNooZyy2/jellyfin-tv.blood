import os
import subprocess
import tempfile
import time
from pathlib import Path

WIDTH = 1920
HEIGHT = 1080


class Image:
    def __init__(self, ppm):
        magic, size, maximum, self.data = ppm.split(b"\n", 3)
        if magic != b"P6" or maximum != b"255":
            raise ValueError("unexpected image format")
        self.width, self.height = (int(value) for value in size.split())

    def pixel(self, x, y):
        offset = 3 * (y * self.width + x)
        return tuple(self.data[offset : offset + 3])

    def ink_count(self, left, top, right, bottom):
        return sum(
            self.data[3 * (y * self.width + x)] > 150
            for y in range(top, bottom)
            for x in range(left, right)
        )

    def count(self, color, left, top, right, bottom):
        return sum(
            near(self.pixel(x, y), color)
            for y in range(top, bottom)
            for x in range(left, right)
        )


def near(actual, expected, tolerance=3):
    return all(abs(a - b) <= tolerance for a, b in zip(actual, expected))


class Screen:
    def __init__(self, binary, output, settings, log="app.log"):
        self.output = output
        self.log = output / log
        runtime = tempfile.mkdtemp(prefix="xdg-")
        self.environment = dict(
            os.environ,
            **settings,
            XDG_RUNTIME_DIR=runtime,
            WLR_BACKENDS="headless",
            WLR_RENDERER="pixman",
            WLR_LIBINPUT_NO_DEVICES="1",
        )
        display = Path(runtime) / "display"
        script = (
            f'echo "$WAYLAND_DISPLAY" > {display}; '
            f"wlr-randr --output HEADLESS-1 --custom-mode {WIDTH}x{HEIGHT}; "
            'sleep 0.5; unset DISPLAY; exec "$1"'
        )
        with self.log.open("wb") as log:
            self.process = subprocess.Popen(
                ["cage", "--", "sh", "-c", script, "sh", str(binary)],
                env=self.environment,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        self.environment["WAYLAND_DISPLAY"] = self.wait(
            lambda: display.exists() and display.read_text().strip(), "compositor"
        )
        self.keyboard = subprocess.Popen(
            ["wtype", "-s", "3600000"], env=self.environment
        )

    def wait(self, check, what, seconds=30):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            result = check()
            if result:
                return result
            if self.process.poll() is not None:
                raise RuntimeError(
                    f"{what}: cage exited with {self.process.returncode}, see {self.log}"
                )
            time.sleep(0.2)
        raise TimeoutError(f"{what}: not reached after {seconds} s, see {self.log}")

    def key(self, name):
        subprocess.run(["wtype", "-k", name], env=self.environment, check=True)

    def capture(self):
        result = subprocess.run(
            ["grim", "-t", "ppm", "-"],
            env=self.environment,
            check=True,
            capture_output=True,
        )
        return Image(result.stdout)

    def save(self, name):
        subprocess.run(
            ["grim", str(self.output / f"{name}.png")], env=self.environment, check=True
        )

    def close(self):
        self.keyboard.kill()
        self.keyboard.wait()
        if self.process.poll() is None:
            self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait()
