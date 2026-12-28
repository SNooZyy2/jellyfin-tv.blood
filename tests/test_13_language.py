import time
import unittest

from playback_case import PlaybackCase
from environment import proxy


class Heard(PlaybackCase):
    def play_alpha(self):
        self.alpha()
        self.screen.key("Return")
        return self.player()

    def hears(self, player, audio, subtitle):
        def matches():
            track = player.get("current-tracks/sub")
            found = None if track is None else (track["lang"][:2], track["forced"])
            return (player.get("current-tracks/audio/lang") or "")[:2] in audio and (
                found == subtitle
            )

        self.screen.wait(matches, f"audio {audio}, subtitles {subtitle}", 10)

    def device(self):
        return proxy.seen("/Users/Me") or proxy.seen("/UserViews")

    def introduced_as(self, name):
        header = self.device()[0]["headers"]["Authorization"]
        self.assertIn('Client="jellyfin-tv.blood"', header)
        self.assertIn(f'Device="{name}"', header)


class EnglishDefault(Heard):
    audio = ""

    def test_english_interface_prefers_english_audio(self):
        self.introduced_as("TV")
        player = self.play_alpha()
        self.hears(player, ("en",), None)
        self.screen.key("Escape")
        self.gone()


class GermanInterface(Heard):
    language = "de"
    audio = ""

    def test_german_interface_prefers_german_audio(self):
        self.introduced_as("Fernseher")
        self.screen.save("13-german-home")
        self.alpha()
        self.screen.save("13-german-title")
        self.screen.key("Return")
        player = self.player()
        self.hears(player, ("ge", "de"), ("ge", True))
        self.screen.key("Down")
        time.sleep(1)
        self.screen.save("13-german-menu")
        self.screen.key("BackSpace")
        self.screen.key("Escape")
        self.gone()


class GermanInterfaceEnglishAudio(Heard):
    language = "de"
    audio = "en"

    def test_audio_setting_wins_over_the_interface_language(self):
        self.introduced_as("Fernseher")
        player = self.play_alpha()
        self.hears(player, ("en",), None)
        self.screen.key("Escape")
        self.gone()
