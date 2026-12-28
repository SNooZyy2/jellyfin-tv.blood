<div align="center">

<img src="docs/benchmarks.png" alt="jellyfin-tv.blood compared with Kodi 21.2 on the same box and TV, both at 4K. Movie start 0.78 s against 2.34 s, idle CPU 0.3 % against 9.8 % of one core, idle memory 141 MB against 481 MB, playback CPU 10.9 % against 6.8 % of one core." width="960">

</div>

# jellyfin-tv.blood

**A native Jellyfin client for the television, written in [Blood](https://github.com/anomalyco/blood).**

| Same box, same TV, both at 4K | jellyfin-tv | Kodi 21.2 | |
|---|---:|---:|---|
| Movie start, first frame | **0.78 s** | 2.34 s | **3.0× faster** |
| CPU when idle, share of one core | **0.3 %** | 9.8 % | **32× less** |
| Memory when idle (PSS) | **141 MB** | 481 MB | **3.4× less** |
| CPU during playback, share of one core | 10.9 % | **6.8 %** | 1.6× more |

Medians of 10 runs on an Intel i5-12400T.
Kodi also switches the TV to 24 Hz at movie start, which takes part of that time.
[How it was measured](#measurements).

> [!WARNING]
> This is a prototype, and Blood itself is early pre-alpha.

mpv plays the video, and the app runs inside the cage Wayland compositor.
Arrow keys, OK and back are enough, so a simple remote control will do.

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

This is a prototype.

- Linux with Wayland, x86-64 only.
- So far tested with Intel graphics only.
- Blood is pre-alpha, and the build is pinned to Blood 0.0.22.

## Quick start

You need Docker, a Wayland session and a Jellyfin server with Quick Connect enabled.
The tests run against Jellyfin 12.1.

```bash
JELLYFIN_TV_SERVER=http://jellyfin.local:8096 ./run.sh
```

The script builds the container image and the app, then opens a window in which cage runs jellyfin-tv and mpv.
On the first start the window shows a six-digit code.
Enter it in Jellyfin under Quick Connect in the user menu.
The sign-in is kept in the Docker volume `jellyfin-tv-state`, and `docker volume rm jellyfin-tv-state` discards it.

The container runs with your user ID, without capabilities, with `no-new-privileges` and without `--privileged`.
From the host it gets `/dev/dri`, the Wayland socket, the PulseAudio socket folder, and the app and script files read-only.

## Settings

| Variable | Meaning |
|---|---|
| `JELLYFIN_TV_SERVER` | Address of the Jellyfin server. Required, there is no default. |
| `JELLYFIN_TV_LANG` | Interface language: `de` for German. Anything else, or unset, means English. |
| `JELLYFIN_TV_AUDIO` | Preferred audio language as a two-letter code such as `en`, `de` or `fr`. Defaults to the interface language. |
| `JELLYFIN_TV_MPV_OPTIONS` | Additional mpv options, separated by spaces, for example `--mute=yes`. |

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

On a television, run cage with jellyfin-tv directly on the video output of a small Linux machine, without a desktop.
A remote control that sends ordinary keyboard keys (arrows, Enter, Backspace, Space) is enough to operate it.
This repository contains only the desktop start script, not a television setup.

## Measurements

Taken in the night from 2026-12-27 to 2026-12-28 on one machine with an Intel i5-12400T and its integrated graphics, connected to one 4K television.
Both programs ran in containers, played the same H.264 film (1216x544) from the same Jellyfin library by direct play, and decoded it in hardware through VA-API.
Kodi was version 21.2 from Debian with its default skin Estuary, freshly started.
The order of the programs changed from block to block, and every value is the median of 10 measurements in 5 blocks.

| Value | jellyfin-tv at 1080p | jellyfin-tv at 4K | Kodi at 4K |
|---|---:|---:|---:|
| Movie start, first frame | 0.75 s | 0.78 s | 2.34 s |
| CPU when idle | 0.3 % | 0.3 % | 9.8 % |
| Memory when idle (PSS) | 141 MB | 141 MB | 481 MB |
| CPU during playback | 10.7 % | 10.9 % | 6.8 % |
| Memory during playback (PSS) | 472 MB | 473 MB | 560 MB |
| Frames per second while scrolling the movie grid | 59.7 | 49.7 | 57.9 |

- CPU values are shares of one core and cover the whole program: app, cage and mpv on one side, Kodi on the other.
- Movie start runs from the key press to the moment the player itself reports the first frame.
- Kodi was set to match the frame rate of the film and switched the television from 60 to 24 Hz.
  This app cannot do that and stays at 60 Hz.
- Kodi draws its interface at 1080p and has the hardware scale it to 4K, while jellyfin-tv puts out a full 4K picture.
  That is probably why Kodi scrolls more smoothly at 4K.
- For the measurement, cage ran with `WLR_DRM_NO_MODIFIERS=1`, because the screen capture could not read its compressed buffers otherwise.
- Times for opening screens are left out, because the capture of Kodi's 10-bit picture was noisy and may have made Kodi look slower than it is.
- The measured version still had the project's former name.
  The renaming changed no logic.

The program is 4.5 MB, plus 9.3 MB for `libwgpu_native.so`.
The container image is 2.39 GB because it includes the compiler and the test tools.

Hardware decoding through VA-API worked in the container for H.264, 10-bit HEVC and AV1 at 1080p, checked on an i5-1135G7.
The image uses `intel-media-va-driver-non-free` from Debian's `non-free` component for this, because the free driver offered no AV1 profile on that chip.

## Known limitations

- An earlier version was used by hand on a television, with a remote control and an Intel i5-12400T.
  The current one has run there only in the measurements, with simulated key presses.
- In a desktop window only the sign-in code screen has been verified by hand; playback, audible sound, maximizing and full screen there have not.
- cage uses the US keyboard layout.
- Holding OK has been verified only with simulated key presses (`wtype`).
- The build needs a workaround, `clang-wrap`, for [Blood issue 229](https://github.com/anomalyco/blood/issues/229).
  The same script patches Blood's UI package at build time so that releasing OK can be detected and OK does not repeat.
  If the patch no longer applies, the build stops.
- Blood 0.0.22 is a pre-release; Blood, wgpu-native and the base image are pinned, and moving to newer versions may require code changes.
- Debian packages are not pinned, so a rebuild may bring other versions of mpv, cage or FFmpeg.
- If your Jellyfin server redirects a video address to another server, mpv follows and sends the authorization header along.
  jellyfin-tv itself follows no redirects.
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

This project is not affiliated with the Jellyfin project, with Kodi or with Anomaly, the makers of Blood.

Built with Claude Code.
