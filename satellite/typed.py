"""Type what you would say to Claudia. Uses the real laptop and project settings, with no Echo,
microphone or Home Assistant:  python -m satellite.typed --config /private/voice-wake.json --db voice.sqlite
"""
import argparse
import json
import os
from pathlib import Path

from satellite.build import COMMANDS
from satellite.bridge import LocalStore, route
from satellite.continuous import HOME, NAMES, command, split_wake
from satellite.laptop import Laptop


ASKS = ("question", "explain", "how", "why", "quiz", "answer", "build", "short")
LOCAL = {phrase for key, group in COMMANDS.items() if key not in (*ASKS, "brief", "clear") for phrase in group}
OPENINGS = tuple(phrase.removesuffix("{query}") for key in ASKS for phrase in COMMANDS[key])


def reply(line, laptop, store, room, config):
    """What the speaker would say back. The name is optional here."""
    heard = split_wake(line, (*NAMES, *store.get("aliases", [])))
    if heard and heard[0]==HOME:
        return "(Home Assistant would answer this one.)"
    text = command(heard[1] if heard else line)
    if not text:
        return "I'm listening."
    if text in LOCAL:
        return "(Home Assistant would answer this one.)"
    if text in COMMANDS["clear"]:
        text = "new chat"
    # Home Assistant normally does this step
    if text.startswith(OPENINGS) and not text.startswith("question "):
        text = "question " + text.removeprefix("ask claude ").removeprefix("claude ")
    return route(laptop, store, room, config, text)["answer"]


def main():
    parser = argparse.ArgumentParser(description="Type commands instead of speaking them")
    parser.add_argument("--config", required=True, help="Your private voice-wake.json")
    parser.add_argument("--db", default="voice.sqlite")
    args = parser.parse_args()
    os.umask(0o077)
    config = json.loads(Path(args.config).read_text())
    if not config.get("rooms"):
        raise SystemExit("Add a room to the settings file first.")
    room = config["rooms"][0]
    laptop = Laptop(config)
    store = LocalStore(args.db, room)
    print("Type what you would say to Claudia. Ctrl+D ends.")
    while True:
        try:
            line = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if line:
            print("Claudia:", reply(line, laptop, store, room, config), flush=True)


if __name__=="__main__":
    main()
