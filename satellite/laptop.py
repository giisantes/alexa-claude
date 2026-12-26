"""Claude Code on this computer, by voice: answers, tasks in listed folders, and the chats they leave.

Every chat is an ordinary Claude Code session, so it can be read and continued in the
Claude app or a terminal. Run this module to list them:  python -m satellite.laptop --db voice.sqlite
"""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import pty
import re
import select
import sqlite3
import subprocess
import time
import uuid

from stock.desk import PROJECT, clean_title

SPOKEN = ("Answer out loud in at most 60 words of plain speech. No markdown, lists, code or links. "
          "The words came from speech recognition, so allow for mishearing. "
          "You can read and search but not change anything here. ")
# Questions are not confirmed first, so these can only look things up. MCP tools still need
# an allow rule in the user's own Claude Code settings.
READ_ONLY = "Read,Glob,Grep,WebSearch,Skill"
MODES = ("acceptEdits", "auto", "manual", "plan")
IDLE = 1800  # a question after half an hour starts a new chat
SESSION = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")
LIVE = {"working": "still working", "blocked": "waiting for you"}


def claude(args, folder, timeout):
    done = subprocess.run(["claude", *args], cwd=folder, stdin=subprocess.DEVNULL, timeout=timeout,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    return done.returncode, done.stdout


def on_a_terminal(args, folder, timeout):
    """claude --desktop refuses to run unless its output is a terminal, so give it one."""
    ours, theirs = pty.openpty()
    out, end = b"", time.monotonic()+timeout
    try:
        child = subprocess.Popen(["claude", *args], cwd=folder, stdin=theirs, stdout=theirs, stderr=theirs,
                                 start_new_session=True)
        os.close(theirs)
        while time.monotonic()<end:
            if select.select([ours], [], [], 0.2)[0]:
                try:
                    out += os.read(ours, 4096)
                except OSError:
                    break  # the child closed its side
            elif child.poll() is not None:
                break
        try:
            return child.wait(max(0.1, end-time.monotonic())), out.decode(errors="replace")
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
            raise
    finally:
        os.close(ours)


def launch(args, folder):
    subprocess.Popen(args, cwd=folder, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def folder(path):
    """An existing folder that is not the whole home folder or disk."""
    place = Path(path).expanduser()
    if not place.is_absolute() or not place.is_dir():
        raise ValueError("Not an existing full folder path: " + str(path))
    place = place.resolve()
    home = Path.home().resolve()
    if place==home or place in home.parents:
        raise ValueError("Choose a folder inside your home, not all of it: " + str(path))
    return place


class Laptop:
    def __init__(self, config, run=claude, launch=launch, clock=time.time, desktop=on_a_terminal):
        self.run_claude, self.launch, self.clock, self.desktop = run, launch, clock, desktop
        settings = config.get("laptop") or {}
        self.folders = {name: folder(path) for name, path in (settings.get("folders") or {}).items()}
        if any(not PROJECT.fullmatch(name) or " to " in f" {name} " for name in self.folders):
            raise ValueError("Laptop project names are one to three words, without the word to")
        self.chats = folder(settings["chats"]) if settings.get("chats") else None
        self.mode = settings.get("permission_mode", "acceptEdits")
        if self.mode not in MODES:
            raise ValueError("permission_mode must be one of " + ", ".join(MODES))
        self.open_in = settings.get("open", "desktop")
        self.terminal = settings.get("terminal") or []
        if self.open_in not in ("desktop", "terminal") or (self.open_in=="terminal" and not self.terminal):
            raise ValueError('open is "desktop", or "terminal" with a terminal command such as ["kitty"]')
        self.cloud = sorted(config.get("projects") or {})
        self.devices = config.get("devices", [])

    # Chats are remembered per room, newest first
    def remember(self, store, kind, session, title, where):
        chats = [c for c in store.get("chats", []) if c["session"]!=session]
        entry = {"kind": kind, "session": session, "title": title[:100], "folder": str(where), "at": int(self.clock())}
        store.put("chats", [entry, *chats][:50])

    @staticmethod
    def latest(store, kind):
        return next((c for c in store.get("chats", []) if c["kind"]==kind), None)

    def agents(self, where):
        code, out = self.run_claude(["agents", "--json", "--all"], where, 15)
        rows = json.loads(out) if code==0 else []
        return [r for r in rows if isinstance(r, dict)]

    def state(self, chat):
        return next((r for r in self.agents(chat["folder"]) if r.get("sessionId")==chat["session"]), {})

    def handle(self, store, room, phrase):
        """The spoken answer, or None when this is not a laptop command."""
        text = " ".join(phrase.strip(" .,!?").split())
        low = text.lower()
        cloud = re.fullmatch(r"work on (.+?) in the cloud (to .+)", low)
        if cloud:
            return None
        verb = next((v for v in ("question ", "work on ", "carry on with ", "progress on ", "update on ",
                                 "brief me on ", "open chat on ") if low.startswith(v)), low)
        rest = low[len(verb):]
        name, _, task = rest.partition(" to ")
        asks_chat = verb in ("question ", "new chat", "open chat")
        known = name in self.folders
        waiting = store.get("laptop", {})
        if not (asks_chat or known or verb in ("carry on with ", "open chat on ") or low=="list projects"
                or (low in ("confirm work", "cancel task", "cancel work") and waiting)):
            return None
        if room not in self.devices and verb not in ("question ", "new chat"):
            return "Laptop access is off for this room."
        if low=="list projects":
            if not self.folders:
                return None
            return "On this laptop: " + ", ".join(sorted(self.folders)) + "." + (
                " In the cloud: " + ", ".join(self.cloud[:10]) + "." if self.cloud else "")
        if low in ("cancel task", "cancel work"):
            store.put("laptop", {})
            return "Cancelled. Nothing was started."
        if low=="confirm work":
            return self.confirm(store, waiting)
        if asks_chat:
            if not self.chats:
                return "Laptop chats aren't set up."
            if verb=="question ":
                return self.ask(store, text[len(verb):])
            if low=="open chat":
                return self.open(store, self.latest(store, "chat"))
            store.put("chat", {})
            return "The next question will start a new chat."
        if not known:
            return "I don't have that laptop project. Say list projects."
        where = self.folders[name]
        if verb=="open chat on ":
            return self.open(store, self.latest(store, name))
        if verb=="progress on ":
            chat = self.latest(store, name)
            return self.progress(name, chat) if chat else "I haven't started anything on " + name + " yet."
        if verb in ("update on ", "brief me on "):
            return self.update(where)
        if not 3<=len(task)<=240:
            return "Say " + verb + "the project name, to, and a short task."
        follow = verb=="carry on with "
        if follow:
            chat = self.latest(store, name)
            if not chat:
                return "There's no chat on " + name + " yet. Say work on " + name + ", to, and a task."
            state = self.state(chat).get("state")
            if state in LIVE:
                return "It's " + LIVE[state] + " on the last task. Say open chat on " + name + "."
        store.put("pending", {})  # only one task can wait for a yes
        store.put("laptop", {"name": name, "task": task, "follow": follow, "nonce": uuid.uuid4().hex,
                             "created": int(self.clock())})
        return f"{'Carry on' if follow else 'Start Claude Code'} on this laptop, on {name}, to {task}? " \
               "Say confirm work within one minute or cancel task."

    def confirm(self, store, waiting):
        fresh = 0<=self.clock()-waiting["created"]<=60
        if not store.consume("laptop", waiting) or not fresh or waiting["name"] not in self.folders:
            return "No current task to confirm. Please start again."
        name, task = waiting["name"], waiting["task"]
        where = self.folders[name]
        before = {r.get("sessionId") for r in self.agents(where)}
        prompt = "Asked for by voice, so allow for mishearing. If it is unclear, ask before changing anything. Task: " + task
        if waiting["follow"]:
            args = ["--resume", self.latest(store, name)["session"], "--bg", prompt]
        else:
            args = ["--bg", "--name", clean_title(name + " " + task)[:60], "--permission-mode", self.mode, prompt]
        try:
            code, out = self.run_claude(args, where, 30)
            short = re.search(r"backgrounded\W+([0-9a-f]{6,12})\b", out)
            if code or not short:
                return ("Claude Code didn't start. Open " + name + " once in Claude Code on the laptop, "
                        "check you're signed in and trust the folder, then try again.")
            rows = self.agents(where)
        except subprocess.TimeoutExpired:
            return "I couldn't confirm that it started. Check Claude Code on the laptop before trying again."
        row = next((r for r in rows if r.get("id")==short[1]), None) or next(
            (r for r in rows if r.get("sessionId") not in before and r.get("kind")=="background"), {})
        session = row.get("sessionId", "")
        if not SESSION.fullmatch(session):
            return "It started, but I can't follow it from here. Run claude agents on the laptop to see it."
        self.remember(store, name, session, task, where)
        return "Claude is on it. Ask for progress on " + name + ", or say open chat on " + name + "."

    def progress(self, name, chat):
        row = self.state(chat)
        state = row.get("state")
        if state=="blocked" or row.get("status")=="waiting":
            return "Claude needs you before it can go on. Say open chat on " + name + "."
        return {"working": "Claude is still working on it.", "failed": "The last task failed.",
                "stopped": "The last task was stopped."}.get(state, "Claude has finished.") + (
                "" if state=="working" else " Say open chat on " + name + " to read it.")

    @staticmethod
    def update(where):
        done = subprocess.run(["git", "log", "-1", "--format=%cs%n%s"], cwd=where, timeout=5,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        day, _, title = done.stdout.partition("\n")
        return f"Last commit on {day}. {clean_title(title)}" if day else "There are no commits there yet."

    def ask(self, store, question):
        current = store.get("chat", {})
        going = SESSION.fullmatch(current.get("session", "")) and self.clock()-current["at"] < IDLE
        session = current["session"] if going else str(uuid.uuid4())
        args = ["-p", "--output-format", "json", "--permission-mode", "manual", "--permission-prompts", "none",
                "--tools", READ_ONLY, "--allowedTools", "WebSearch", "Skill", "--append-system-prompt", SPOKEN,
                "--resume" if going else "--session-id", session, "--", question]
        try:
            code, out = self.run_claude(args, self.chats, 50)
            result = json.loads(out)
            answer = result.get("result", "")
            if code or result.get("is_error") or not isinstance(answer, str) or not answer.strip():
                raise ValueError
        except subprocess.TimeoutExpired:
            return "Claude took too long. Please try a shorter question."
        except (ValueError, AttributeError):
            store.put("chat", {})
            return "I couldn't get an answer. Check that Claude Code is signed in on the laptop."
        session = result.get("session_id", session)
        title = current.get("title") if going else question
        store.put("chat", {"session": session, "at": int(self.clock()), "title": title})
        self.remember(store, "chat", session, title or question, self.chats)
        return " ".join(re.sub(r"[`*_#]", "", answer).split())[:900]

    def open(self, store, chat):
        if not chat:
            return "There's no chat to open yet."
        try:
            message = open_chat(chat, self.state(chat), self.open_in, self.terminal, self.desktop, self.launch)
        except (OSError, subprocess.TimeoutExpired):
            return "I couldn't open it on the screen. You can still find it in Claude Code."
        if chat["kind"]=="chat":
            store.put("chat", {})  # two places writing to one chat can lose messages
        return message


def open_chat(chat, row, open_in, terminal, run=on_a_terminal, start=launch):
    session, where = chat["session"], chat["folder"]
    if not SESSION.fullmatch(session):
        raise OSError("Unexpected session")
    if row.get("state") in LIVE and row.get("id"):
        # A running task can only be answered where it runs
        if not terminal:
            return "That task is " + LIVE[row["state"]] + ". In a terminal, run claude attach " + row["id"] + "."
        start([*terminal, "claude", "attach", row["id"]], where)
        return "It's on your laptop screen."
    if open_in=="terminal":
        start([*terminal, "claude", "--resume", session], where)
        return "It's on your laptop screen."
    code, _ = run(["--desktop", "--resume", session], where, 30)
    if code:
        raise OSError("The app did not open")
    return "It's open in the Claude app on your laptop. You can carry on there."


def history(db):
    with closing(sqlite3.connect(Path(db).resolve().as_uri()+"?mode=ro", uri=True)) as conn:
        rows = [json.loads(raw) for raw, in conn.execute("select data from desk where k like '%:chats'")]
    return sorted((c for chats in rows for c in chats), key=lambda c: -c["at"])


def main():
    parser = argparse.ArgumentParser(description="List the chats started by voice, or open one")
    parser.add_argument("--db", default="voice.sqlite")
    parser.add_argument("--open", type=int, metavar="NUMBER", help="Open that chat in this terminal")
    args = parser.parse_args()
    chats = history(args.db)
    if args.open:
        if not 0<args.open<=len(chats):
            raise SystemExit("No chat with that number.")
        chat = chats[args.open-1]
        raise SystemExit(subprocess.run(["claude", "--resume", chat["session"]], cwd=chat["folder"]).returncode)
    for number, chat in enumerate(chats, 1):
        when = time.strftime("%d %b %H:%M", time.localtime(chat["at"]))
        print(f"{number:3}  {when}  {'question' if chat['kind']=='chat' else chat['kind']}: {chat['title']}")
    if not chats:
        print("No chats yet.")


if __name__=="__main__":
    main()
