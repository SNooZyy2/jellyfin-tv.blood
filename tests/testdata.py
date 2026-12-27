import os
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape

FILM_SECONDS = 200
EPISODE_SECONDS = 185
LARGE_SECONDS = 90
ARCHIVE_COUNT = 300
ARCHIVE_TIME = 946684800
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
LONG_PLOT = (
    "Above the rooftops of the city a search begins that soon runs out of control: "
    "a clockmaker, his sister and a silent harbour pilot follow an old map "
    "through ports, archives and snowed-in passes until nobody knows any more who "
    "is leading whom and what is really meant to be found in the end."
)
MORE_FILMS = [
    ("Charlie", 1987, ("orangered", "purple", "black")),
    ("Delta", 1994, ("teal", "khaki", "maroon")),
    ("Echo", 2003, ("indigo", "hotpink", "navy")),
    ("Foxtrot", 2008, ("olive", "wheat", "darkred")),
    ("Golf", 2015, ("steelblue", "black", "orange")),
    ("Hotel", 2018, ("brown", "pink", "darkslategray")),
    ("Indigo", 2021, ("blue", "cyan", "black")),
    (
        "Duke Overmorrow and the Extraordinarily Long Journey",
        2023,
        ("gray", "crimson", "black"),
    ),
]
FOUND_FILMS = [
    ("Müller & Söhne", 1999, ("darkred", "khaki", "navy")),
    ("Testament", 1978, ("darkolivegreen", "bisque", "black")),
]
LONG_GENRE = "Science Fiction Adventure for the Whole Family"
GENRES = {
    "Alpha": ["Drama"],
    "Bravo": ["Comedy"],
    "Charlie": ["Drama", "Crime"],
    "Delta": ["Comedy"],
    "Echo": [LONG_GENRE],
    "Müller & Söhne": ["Drama"],
    "Testament": ["Crime"],
}
EPISODE_COLORS = [
    ("sienna", "tan", "black"),
    ("darkslateblue", "salmon", "black"),
    ("seagreen", "gold", "navy"),
    ("firebrick", "plum", "black"),
    ("midnightblue", "turquoise", "black"),
    ("chocolate", "lavender", "darkgreen"),
]


EXTERNAL_SUBTITLES = [
    "en",
    "en.sdh",
    "fr",
    "es",
    "it",
    "nl",
    "sv",
    "pl",
    "pt",
    "da",
]


def age(folder, stamp):
    for path in [*folder.iterdir(), folder]:
        os.utime(path, (stamp, stamp))


def subtitle(path, text, seconds):
    path.write_text(
        f"1\n00:00:01,000 --> 00:{seconds // 60:02d}:{seconds % 60:02d},000\n{text}\n"
    )


def scenery(label):
    seed = sum(label.encode())
    far = f"H*0.58+H*0.04*sin(X/W*5+{seed % 7})+H*0.02*sin(X/W*13+{seed % 5})"
    near = f"H*0.90+H*0.03*sin(X/W*4+{seed % 11})+H*0.01*sin(X/W*17+{seed % 3})"
    sun = f"hypot(X-W*0.50,Y-H*{0.24 + 0.02 * (seed % 4):.2f})"
    shade = f"if(gt(Y,{near}),0.22,if(gt(Y,{far}),0.45,0.9))"
    glow = f"70*clip((min(W,H)*0.17-{sun})/4,0,1)*lt(Y,{far})"
    return "format=rgb24,geq=" + ":".join(
        f"{channel}='clip({channel}(X,Y)*{shade}+{glow},0,255)'" for channel in "rgb"
    )


def image(path, size, colors, label, scale=10, titled=True):
    width, height = (int(value) for value in size.split("x"))
    text = path.parent / "label.txt"
    text.write_text(label)
    filters = [scenery(label)]
    if titled:
        filters.append(
            f"drawtext=fontfile={FONT}:textfile={text}:fontcolor=white:fontsize={min(width // scale, height // 10)}"
            ":x=(w-text_w)/2:y=(h-text_h)/2"
        )
    end = width if width > height else width // 3
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            f"gradients=size={size}:c0={colors[0]}:c1={colors[1]}:x0=0:y0=0:x1={end}:y1={height}:speed=0.00001",
            "-vf",
            ",".join(filters),
            "-frames:v",
            "1",
            str(path),
        ],
        check=True,
    )
    text.unlink()


def video(path, seconds, audio, subtitles, size="320x180"):
    command = [
        "ffmpeg",
        "-y",
        "-loglevel",
        "error",
        "-f",
        "lavfi",
        "-i",
        f"testsrc2=size={size}:rate=25:duration={seconds}",
    ]
    for index in range(len(audio)):
        command += [
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={440 * (index + 1)}:duration={seconds}",
        ]
    for index, (language, forced) in enumerate(subtitles):
        source = path.parent / f"source-{index}.srt"
        subtitle(
            source,
            f"{language.upper()} {'FORCED' if forced else 'SUBTITLE'}",
            seconds - 5,
        )
        command += ["-i", str(source)]
    command += ["-map", "0:v"]
    for index in range(len(audio)):
        command += ["-map", f"{index + 1}:a"]
    for index in range(len(subtitles)):
        command += ["-map", f"{len(audio) + 1 + index}:s"]
    command += [
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-g",
        "50",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-c:s",
        "srt",
    ]
    for index, language in enumerate(audio):
        command += [f"-metadata:s:a:{index}", f"language={language}"]
    for index, (language, forced) in enumerate(subtitles):
        command += [
            f"-metadata:s:s:{index}",
            f"language={language}",
            f"-disposition:s:{index}",
            "forced" if forced else "0",
        ]
    subprocess.run([*command, str(path)], check=True)
    for index in range(len(subtitles)):
        (path.parent / f"source-{index}.srt").unlink()


def nfo(path, root, fields):
    body = "".join(
        f"  <{key}>{escape(str(item))}</{key}>\n"
        for key, value in fields.items()
        for item in (value if isinstance(value, list) else [value])
    )
    path.write_text(
        f'<?xml version="1.0" encoding="utf-8"?>\n<{root}>\n{body}</{root}>\n'
    )


def artwork(folder, title, colors):
    label = title if len(title) <= 12 else title.split()[0]
    image(folder / "poster.jpg", "400x600", colors, label)
    image(
        folder / "fanart.jpg", "1280x720", (colors[1], colors[0], colors[2]), label, titled=False
    )


def film(
    base,
    title,
    year,
    rating,
    plot,
    colors,
    audio,
    subtitles,
    template=None,
    seconds=FILM_SECONDS,
    size="320x180",
):
    folder = base / "movies" / f"{title} ({year})"
    folder.mkdir(parents=True)
    path = folder / f"{title} ({year}).mkv"
    if template:
        shutil.copyfile(template, path)
    else:
        video(path, seconds, audio, subtitles, size)
    nfo(
        folder / "movie.nfo",
        "movie",
        {
            "title": title,
            "year": year,
            "rating": rating,
            "mpaa": "PG-13",
            "plot": plot,
            "genre": GENRES.get(title, []),
            "lockdata": "true",
        },
    )
    artwork(folder, title, colors)
    return path


def archive(base, count):
    source = base / "archive"
    source.mkdir()
    video(source / "short.mkv", 2, [], [])
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "gradients=size=200x300:c0=darkslateblue:c1=orange:x0=0:y0=0:x1=200:y1=300:speed=0.00001",
            "-vf",
            f"hue=h=n*47,drawtext=fontfile={FONT}:text='%{{eif\\:n+1\\:d\\:3}}':fontcolor=white:fontsize=56"
            ":x=(w-text_w)/2:y=(h-text_h)/2",
            "-frames:v",
            str(count),
            str(source / "%03d.jpg"),
        ],
        check=True,
    )
    for number in range(1, count + 1):
        title = f"Archive film {number:03d}"
        folder = base / "movies" / f"{title} (1970)"
        folder.mkdir(parents=True)
        files = [
            folder / f"{title} (1970).mkv",
            folder / "poster.jpg",
            folder / "movie.nfo",
        ]
        os.link(source / "short.mkv", files[0])
        shutil.move(source / f"{number:03d}.jpg", files[1])
        nfo(files[2], "movie", {"title": title, "year": 1970, "lockdata": "true"})
        for path in [*files, folder]:
            os.utime(path, (ARCHIVE_TIME, ARCHIVE_TIME))
    shutil.rmtree(source)


def series(base):
    folder = base / "shows" / "Test Show (2020)"
    folder.mkdir(parents=True)
    nfo(
        folder / "tvshow.nfo",
        "tvshow",
        {
            "title": "Test Show",
            "year": 2020,
            "rating": 8.1,
            "plot": "A show for testing.",
            "genre": "Documentary",
            "lockdata": "true",
        },
    )
    artwork(folder, "Test Show", ("navy", "teal", "goldenrod"))
    template = None
    for season in (1, 2):
        season_folder = folder / f"Season {season:02d}"
        season_folder.mkdir()
        nfo(
            season_folder / "season.nfo",
            "season",
            {"title": f"Season {season}", "seasonnumber": season},
        )
        image(
            season_folder / "poster.jpg",
            "400x600",
            ("purple", "orange", "black"),
            f"Season {season}",
        )
        for episode in (1, 2, 3):
            path = season_folder / f"Test Show S{season:02d}E{episode:02d}.mkv"
            if template is None:
                video(path, EPISODE_SECONDS, ["ger", "eng"], [("eng", False)])
                template = path
            else:
                shutil.copyfile(template, path)
            image(
                path.parent / f"{path.stem}-thumb.jpg",
                "640x360",
                EPISODE_COLORS[(season - 1) * 3 + episode - 1],
                f"Season {season} · Episode {episode}",
                14,
            )
            nfo(
                path.with_suffix(".nfo"),
                "episodedetails",
                {
                    "title": f"Episode {episode} of season {season}",
                    "season": season,
                    "episode": episode,
                    "rating": 7.5,
                    "plot": f"What happens in season {season}, episode {episode}.",
                    "year": 2020,
                },
            )


def main(base):
    template = film(
        base,
        "Alpha",
        2001,
        7.4,
        "A film with German and English audio, made to test the player.",
        ("maroon", "gold", "black"),
        ["ger", "eng"],
        [("eng", False), ("ger", True)],
    )
    film(
        base,
        "Bravo",
        2012,
        6.2,
        "A film with English audio only.",
        ("darkgreen", "skyblue", "navy"),
        ["eng"],
        [("eng", False)],
    )
    for title, year, colors in MORE_FILMS:
        film(
            base,
            title,
            year,
            6.8,
            f"A film for testing the rows. {LONG_PLOT}",
            colors,
            [],
            [],
            template,
        )
    duo = film(
        base,
        "Alpha Duo",
        2002,
        6.0,
        "A film in two languages with sidecar subtitles.",
        ("navy", "orange", "black"),
        ["ger", "eng"],
        [],
    )
    for suffix in EXTERNAL_SUBTITLES:
        subtitle(
            duo.with_name(f"{duo.stem}.{suffix}.srt"),
            f"SIDECAR {suffix.upper()}",
            FILM_SECONDS - 5,
        )
    age(duo.parent, ARCHIVE_TIME - 1000)
    large = film(
        base,
        "Alpha Large",
        2003,
        6.0,
        "A film with 1080 lines.",
        ("black", "teal", "gold"),
        ["ger", "eng"],
        [("eng", False)],
        seconds=LARGE_SECONDS,
        size="1920x1080",
    )
    age(large.parent, ARCHIVE_TIME - 1000)
    for title, year, colors in FOUND_FILMS:
        found = film(
            base,
            title,
            year,
            5.5,
            "A film to search for.",
            colors,
            [],
            [],
            template,
        )
        age(found.parent, ARCHIVE_TIME - 1000)
    series(base)
    archive(base, ARCHIVE_COUNT)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
