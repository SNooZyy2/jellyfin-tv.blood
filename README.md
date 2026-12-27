# Hemogoblin

Hemogoblin is a Jellyfin client for the television, written in the [Blood](https://github.com/anomalyco/blood) programming language.
It plays video with mpv and runs inside the cage Wayland compositor.
It is made to be operated with arrow keys, OK and back, so a simple remote control is enough.

![Home screen with generated test data](docs/home.png)

![Movie grid with sorting and filters, generated test data](docs/grid.png)

## Features

- Sign-in with Jellyfin Quick Connect, so no password is typed on the television.
- Home screen with "Continue watching", "Next up", three recommendation rows and recently added movies and shows.
- Recommendations come from your own Jellyfin server and apply to the whole household.
- Search with an on-screen keyboard.
- Movie and show grids with sorting and filters for genre, decade and unwatched titles.
- Title pages, and show pages with seasons, episodes, progress and watched marks.
- Playback with mpv: direct play where possible, Jellyfin transcoding otherwise, with progress reported back to the server.
- Menu during playback for audio track, subtitles and quality (Original, 1080p, 720p, 480p).
- Automatic choice of audio and subtitles based on your language.
- Entries can be removed from "Continue watching" and "Next up".
- English and German user interface.

## Status

Hemogoblin is a prototype.

- Linux with Wayland, x86-64 only.
- So far tested with Intel graphics only.
- Blood is pre-alpha, and the build is pinned to Blood 0.0.22.

## Quick start

You need Docker, a Wayland session and a Jellyfin server with Quick Connect enabled.
The tests run against Jellyfin 12.1.

```bash
HEMOGOBLIN_JELLYFIN=http://jellyfin.local:8096 ./run.sh
```

The script builds the container image and the app, then opens a window in which cage runs Hemogoblin and mpv.
On the first start the window shows a six-digit code.
Enter it in Jellyfin under Quick Connect in the user menu.
The sign-in is kept in the Docker volume `hemogoblin-state`, and `docker volume rm hemogoblin-state` discards it.

The container runs with your user ID, without capabilities, with `no-new-privileges` and without `--privileged`.
From the host it gets `/dev/dri`, the Wayland socket, the PulseAudio socket folder, and the app and script files read-only.

## Settings

| Variable | Meaning |
|---|---|
| `HEMOGOBLIN_JELLYFIN` | Address of the Jellyfin server. Required, there is no default. |
| `HEMOGOBLIN_LANG` | Interface language: `de` for German. Anything else, or unset, means English. |
| `HEMOGOBLIN_AUDIO` | Preferred audio language as a two-letter code such as `en`, `de` or `fr`. Defaults to the interface language. |
| `HEMOGOBLIN_MPV_OPTIONS` | Additional mpv options, separated by spaces, for example `--mute=yes`. |

### Audio and subtitles

The table describes what happens with a preferred language of English or German.

| Situation | Audio | Subtitles |
|---|---|---|
| Start, a track in the preferred language exists | preferred language | only forced subtitles in that language, otherwise off |
| Start, no track in the preferred language | Jellyfin's default | full English subtitles, otherwise off |
| Switching from the preferred language to another one | as chosen | English subtitles are turned on |
| Switching back to the preferred language | as chosen | off, except forced subtitles |

Subtitles chosen or turned off by hand stay that way until the next switch between the preferred language and another one.
Subtitles without the SDH mark are chosen over SDH subtitles.
Audio description tracks are used only if there is no other track in the preferred language.

## Keys

| Key | Browsing | During playback |
|---|---|---|
| Arrow keys | move the selection | left: 10 s back, right: 30 s forward, up: show time, down: menu |
| OK (Enter) | open | pause and resume |
| Space | | pause and resume |
| Back (Backspace) | one level back | stop playback, or close the menu |
| Esc | one level back, quits on the home and sign-in screens | stop playback, or close the menu |
| `c` (menu key) or holding OK | card menu in "Continue watching" and "Next up" | |

Backspace never quits the app.

## On a television

On a television, run cage with Hemogoblin directly on the video output of a small Linux machine, without a desktop.
A remote control that sends ordinary keyboard keys (arrows, Enter, Backspace, Space) is enough to operate it.
This repository contains only the desktop start script, not a television setup.

## Measurements

Taken on 2026-12-25, one run each, on an i5-1135G7 with Iris Xe graphics.
Percentages are shares of one CPU core over 30 s.
The values were measured before the program was renamed from its working title to Hemogoblin, and before the interface became bilingual.

| Value | Result |
|---|---|
| CPU when idle | app 0.00 %, cage 0.00 % |
| Memory when idle (RSS / PSS) | app 118 / 79 MB, cage 75 / 42 MB |
| CPU during 1080p H.264 playback | app 0.9 %, cage 1.5 %, mpv 10.5 % |
| Memory during playback (RSS / PSS) | app 122 / 72 MB, cage 75 / 39 MB, mpv 327 / 288 MB |
| Program size | 4.5 MB, plus 9.3 MB `libwgpu_native.so` |

The measurements used a real graphics card but no screen: an outer headless cage stood in for the desktop compositor, so the desktop's own cost is missing.
The film was a generated test picture from a fresh test Jellyfin, audio ran muted through PulseAudio, and no frames were dropped.
The container image is 2.39 GB because it includes the compiler and the test tools.

Hardware decoding through VA-API worked in the container for H.264, 10-bit HEVC and AV1 at 1080p.
The image uses `intel-media-va-driver-non-free` from Debian's `non-free` component for this, because the free driver offered no AV1 profile on that chip.

## Known limitations

- The version before the renaming was used by hand on a television, with a remote control and an Intel i5-12400T.
  This version has so far passed only the automated tests.
- In a desktop window only the sign-in code screen has been verified by hand; playback, audible sound, maximizing and full screen there have not.
- cage uses the US keyboard layout.
- Holding OK has been verified only with simulated key presses (`wtype`).
- The build needs a workaround, `clang-wrap`, for [Blood issue 229](https://github.com/anomalyco/blood/issues/229).
  The same script patches Blood's UI package at build time so that releasing OK can be detected and OK does not repeat.
  If the patch no longer applies, the build stops.
- Blood 0.0.22 is a pre-release; Blood, wgpu-native and the base image are pinned, and moving to newer versions may require code changes.
- Debian packages are not pinned, so a rebuild may bring other versions of mpv, cage or FFmpeg.
- If your Jellyfin server redirects a video address to another server, mpv follows and sends the authorization header along.
  Hemogoblin itself follows no redirects.
- No HDR and no frame rate matching.
- The search keyboard has the letters A to Z, Ä, Ö, Ü, ß and digits in both interface languages.
- A language can only be guessed from a track title for German and English, when the file itself names no language.
- Only common languages are recognized by their three-letter codes and shown by name.

## Code layout

| Path | Content |
|---|---|
| `app/src/` | the app in Blood; pure state transitions have tests in `*_tests.blood` |
| `tests/` | end-to-end tests in Python without third-party packages |
| `Containerfile` | Debian 13 with compiler, compositor, and Blood and wgpu-native pinned by SHA-256 |
| `run.sh`, `session.sh` | start on the desktop and window scaling |
| `check.sh` | the full test run |
| `clang-wrap` | compiler wrapper for the workaround described above |

Important files in `app/src/`:

| File | Content |
|---|---|
| `main`, `runtime` | settings, window, main loop, background tasks |
| `state`, `messages` | application state and transitions, jobs and events |
| `texts` | every visible text in English and German, and number formats |
| `jellyfin`, `library`, `playback` | Jellyfin API calls, parsing and playback reports |
| `home`, `recommend`, `pages`, `search`, `filter`, `options` | logic of the individual screens and menus |
| `player`, `mpv`, `tracks`, `menu`, `quality` | playback, mpv control, audio and subtitle rules |
| `view`, `page_*`, `widgets`, `theme` | drawing |

The access token is stored in `session.json` (mode 0600) in the state folder and is sent only in the `Authorization` header, never in a URL, a log or a command line.
mpv receives the header through its control socket.

## Tests

```bash
./check.sh            # full run, needs only Docker
./check.sh Tracks     # only the Python tests whose name matches the pattern
```

The script builds the image and the app, runs the Blood tests, generates test videos and images, starts a fresh Jellyfin and drives the app in a headless cage at 1920x1080.
It opens no window and plays no sound.
A full run takes about half an hour.
Screenshots and logs are written to `results/`.

## License

MIT, see [LICENSE](LICENSE).

Hemogoblin is not affiliated with the Jellyfin project or with Anomaly, the makers of Blood.

Built with Claude Code.
