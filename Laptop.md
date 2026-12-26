# Claude Code on your laptop, by voice

The [listener](Listening.md) can use Claude Code on the computer it runs on. That gives you three things on a converted Echo:

- **Answers** from Claude Code, with your skills and MCP servers.
- **Tasks** in folders you list.
- **Chats you can see.** Each one is a normal Claude Code session, so you can read it and carry on in the Claude app or a terminal.

The laptop has to be on and awake. For work while it is off, use a [cloud project](Projects.md).

> **Status.** Typed into a signed-in Claude Code on 26 December 2026, a question was answered and a fixed-phrase task was started. Talking normally, follow-ups and opening chats have only been tested against a stand-in. None of it has been tried through a real Echo.

## Set it up

1. Install [Claude Code](https://code.claude.com/docs/en/setup) 2.1.285 or later and sign in. Open it once in each folder you will use and accept the trust question.
2. Make an empty folder for spoken questions, such as `~/voice-chats`, and open Claude Code there once too.
3. Add this to your private `voice-wake.json`. The names are what you will say.

   ~~~json
   {
     "devices": ["assist_satellite.study"],
     "laptop": {
       "chats": "/home/you/voice-chats",
       "folders": {"demo": "/home/you/projects/demo"},
       "terminal": ["kitty"]
     }
   }
   ~~~

4. For spoken questions, enter `laptop` as who answers in `Start.html`, or use `--agent laptop` with `satellite/build.py`. Install the new `voice.yaml` and `satellite/commands.yaml`.
5. Start the listener from your desktop session, not as a system service, so that it can open windows. Turn on **Allow Claude** for the room.

| Setting | What it does |
| --- | --- |
| `folders` | The only folders tasks can start in. Your whole home folder is refused |
| `chats` | Where spoken questions are asked. Leave it out to keep questions with Home Assistant's agent |
| `open` | `"desktop"` (normal) opens chats in the Claude app, `"terminal"` in your terminal |
| `terminal` | Your terminal's command. Needed to open a task that is still running |
| `permission_mode` | `"acceptEdits"` (normal), `"auto"`, `"manual"` or `"plan"`. Skipping all permission checks is not allowed here |

## What to say

**Talk normally.** With `laptop` as who answers, Claude works out what you mean and remembers what you were just talking about:

> “Hey Claudia, what's next on demo?”
> “Could you do those tests for me?”
> *She reads the task back.* “Yeah, go ahead.”
> “How's it going?”

She can read the projects you listed to answer, which can take most of a minute. She can't start anything herself: she only suggests a task, and it starts when you say yes within a minute. If she got it wrong, say no.

These exact phrases also work. They are quicker, because Claude doesn't have to work them out:

| Say | What happens |
| --- | --- |
| “Claudia, why does ice float?” | An answer. Questions within half an hour share one chat |
| “Claudia, new chat” | The next question starts fresh |
| “Claudia, open chat” | Opens your latest questions in the Claude app |
| “Claudia, work on demo to add tests” | Reads the task back. “Claudia, yes” or “confirm work” starts it |
| “Claudia, progress on demo” | Working, finished or waiting for you |
| “Claudia, carry on with demo to fix the failing one” | Continues the last chat on demo, after a “confirm work” |
| “Claudia, open chat on demo” | Opens that chat on your screen |
| “Claudia, work on demo in the cloud to add tests” | Uses the cloud project, if demo has one too |

To see every spoken chat, or open one by its number:

~~~sh
python -m satellite.laptop --db /private/voice.sqlite
python -m satellite.laptop --db /private/voice.sqlite --open 2
~~~

## Try it by typing

This needs no Echo, microphone or Home Assistant. It uses your real settings, so answers and tasks are real too.

~~~sh
python -m satellite.typed --config /private/voice-wake.json --db /private/voice.sqlite
~~~

## What it can and can't touch

- **Questions only look things up.** They can read the folders you listed, so keep secrets out of them: anyone in an allowed room can ask what is in there. They run straight away, so they get no tools for running commands or changing files. An MCP tool works only if you have already allowed it in your Claude Code settings. Remember that anyone in the room can then use it.
- **Tasks can change files** in the folder you named. They need a spoken yes, but a voice isn't a password.
- If a task needs a permission it doesn't have, it stops and waits. Ask for progress, then open the chat to answer.
- In a Git folder, Claude Code usually works on a separate copy (a worktree) and may push a branch or open a draft pull request.
- Ordinary chats and projects from the Claude app can't be controlled from here. Only Claude Code sessions can.
