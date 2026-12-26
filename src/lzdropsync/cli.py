import argparse
import getpass
import hashlib
import math
import json
import string
import time
import sys

from pathlib import Path
from platformdirs import user_config_dir
from mutagen import File
from datetime import datetime, timedelta

# include <stdio.h>

import pygame


def main() -> None:
    VERSION = "0.1.1"

    config_path = Path(user_config_dir()) / "lzdropsync" / "config.json"
    config_path.parent.mkdir(parents=True, exist_ok=True)

    ε = 0.05

    BLACK = 0
    RED = 1
    GREEN = 2
    YELLOW = 3
    BLUE = 4
    MAGENTA = 5
    CYAN = 6
    WHITE = 7
    DEFAULT_COLOR = 9

    def fore(string, color: int | list[int] | tuple[int, int, int]) -> str:
        if isinstance(color, int):
            processed = str(string)
            if (color > 7 and color != 9 and color < 60) or (color > 67):
                raise Exception("Unsupported default terminal color.")
            try:
                return f"\033[{(30 + color)}m{processed}\033[39m"
            except ValueError:
                raise Exception("Unsupported default terminal color.")
        else:
            processed = str(string)
            r, g, b = color
            return f"\033[38;2;{r};{g};{b}m{processed}\033[39m"

    def configure(args):
        while True:
            print("please enter a path to your desired audio file")
            raw_audio_path = input("> ").strip()

            try:
                audio_path = Path(raw_audio_path).expanduser()

                if not audio_path.is_file():
                    raise FileNotFoundError("couldn't find provided audio file")

                audio = File(audio_path)

                if audio is None:
                    raise Exception("not a supported audio file")

                duration = audio.info.length

                print(f"audio length: {duration}")

                break
            except Exception as err:
                print(fore(f"failed to parse path: {err}", RED))

        print("testing playback functionality & volume in 2 seconds...")

        time.sleep(2)

        pygame.mixer.init()
        pygame.mixer.music.load(str(audio_path))
        pygame.mixer.music.play()

        input("press ENTER to stop playback...")
        pygame.mixer.music.stop()
        pygame.mixer.quit()

        while True:
            print("please enter the desired moment in audio (format: HH:MM:SS.MS)")
            raw_moment = input("> ").strip()

            try:
                parsed = datetime.strptime(raw_moment, "%H:%M:%S.%f")
                moment = timedelta(
                    hours=parsed.hour,
                    minutes=parsed.minute,
                    seconds=parsed.second,
                    microseconds=parsed.microsecond,
                )

                if moment.total_seconds() > duration:
                    raise Exception("audio moment exceeds audio duration!")
                break
            except ValueError:
                print(
                    fore(
                        "failed to parse timestamp: invalid format, format must be in HH:MM:SS.MS",
                        RED,
                    )
                )
            except Exception as err:
                print(fore(f"failed to parse timestamp: {err}", RED))

        while True:
            print(
                "please enter the target timestamp\n(ISO 8601 format, e.g. 2027-01-01T00:00:00.500+09:00)"
            )
            raw_target = input("> ").strip()

            try:
                target = datetime.fromisoformat(raw_target)

                if target.tzinfo is None:
                    raise ValueError("timestamp must include a timezone")

                target = target.astimezone()
                break
            except ValueError as err:
                print(f"invalid timestamp: {err}")

        print(f"saving object to: {fore(config_path, CYAN)}")

        configobj = {
            "path": str(audio_path),
            "moment": moment.total_seconds(),
            "target": target.isoformat(),
        }

        try:
            with open(config_path, "w") as file:
                json.dump(configobj, file, indent=4)
        except Exception as err:
            print(fore(f"failed to save object: {err}", RED))

        print("done! please do not modify the object file.")
        sys.exit(0)

    def play(args):
        print(f"loading object file: {config_path, CYAN}")

        configobj = {}

        try:
            with open(config_path, "r") as file:
                configobj = json.load(file)

            if not isinstance(configobj, dict):
                raise ValueError("configuration must be a JSON object")

            if not all(key in configobj for key in ("path", "moment", "target")):
                raise ValueError("configuration is complete")

        except Exception as err:
            print(fore(f"failed to load object: {err}", RED))
            print(f"please use {fore("lzdropsync configure", CYAN)} first")

        M = timedelta(seconds=configobj["moment"])
        T = datetime.fromisoformat(configobj["target"])

        S = T - M
        W = (S - datetime.now().astimezone()).total_seconds()

        pygame.mixer.init()
        pygame.mixer.music.load(str(configobj["path"]))

        print(f"T={T} M={M}\nS={S} C={datetime.now().astimezone()}\nW={W}")

        if W >= 0:
            print(fore("W >= 0, normal start triggered", GREEN))
            print(f"audio will play in {W} seconds.")

            d = time.monotonic() + W

            while True:
                w = d - time.monotonic()

                if w <= ε:
                    pygame.mixer.music.play()
                    hang()

                    break
                else:
                    time.sleep(max(0, w - ε))
        else:
            if W < 0 and abs(W) >= M.total_seconds():
                print(fore("scheduled moment has already passed.", RED))
                sys.exit(1)

            print(fore("W < 0, late-start triggered", YELLOW))
            now = datetime.now().astimezone()
            position = M.total_seconds() - (T - now).total_seconds()

            pygame.mixer.music.play(start=position)
            hang()

        sys.exit(0)

    def hang():
        try:
            print("playing audio, ^C to exit")
            while pygame.mixer.music.get_busy():
                time.sleep(0.1)

        except KeyboardInterrupt:
            print("\nplayback interrupted.")

        finally:
            pygame.mixer.music.stop()
            pygame.mixer.quit()

    parser = argparse.ArgumentParser(
        description="an audio player CLI that syncs specific moments in audio to a precise timestamp."
    )

    parser.add_argument(
        "-v", "--version", action="version", version=f"lzdropsync {VERSION}"
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    configure_parser = subparsers.add_parser(
        "configure", help="Configure audio synchronization"
    )
    configure_parser.set_defaults(func=configure)

    play_parser = subparsers.add_parser("play", help="Play synchronized audio")
    play_parser.set_defaults(func=play)

    args = parser.parse_args()
    args.func(args)
