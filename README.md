# Claudia

Talk to Claude through an Amazon Echo, and start Claude Code jobs by voice.

There are two ways to run it, depending on the Echo:

| | Converted Echo | Alexa skill |
| --- | --- | --- |
| Say | “Hey Claudia, why is the sky blue?” | “Alexa, open Project Claudia”, then your question |
| Amazon in the middle | No | Yes, Alexa handles the wake word and the voice |
| Echo changes | Unlocked and converted with [echo-dot-assist](https://github.com/Gamer92000/echo-dot-assist) | None |
| Needs | Home Assistant on a computer that stays on | An AWS account and an Anthropic API key |
| Good for | Echo Dot 2 and 3 | Echo Dot 4 and 5, or any Echo you don't want to open |

On a converted Echo two assistants share the speaker, and the name you say picks which one answers:

- **“Claude” or “Claudia”** (with or without “hey”) goes to Claude.
- **“Alexa”** goes to Home Assistant: lights, timers, the time. Amazon's own Alexa is gone once an Echo is converted.

> **Status.** The code passes its offline tests, and the listener has been run on computer-generated voices. It has not been tried on a real Echo, with a live Home Assistant or with a deployed skill.

## What you can say

| Say | What happens |
| --- | --- |
| “Claudia, what is a linked list?” | Claude answers, with a few minutes of context for follow-ups |
| “Claudia, update on demo” | Reads the latest GitHub commit, without a model call |
| “Claudia, brief me on demo” | Claude sums up that commit |
| “Claudia, work on demo to add tests” | Reads the task back. “Claudia, confirm work” starts a Claude Code job |
| “Claudia, progress on demo” | Looks for the job's pull request |
| “Claudia, work on demo to add tests”, with demo a folder on your laptop | The same, but Claude Code works in that folder. Converted Echo only |
| “Hey Claudia, what's next on demo? Could you do that for me?” | On your laptop you can just talk. She reads the task back and waits for a yes. Converted Echo only |
| “Claudia, open chat” | Opens what you said and what Claude answered in the Claude app, to read or carry on. Converted Echo only |
| “Claudia, add name Nova” | “Nova” now reaches Claude too |
| “Alexa, turn off the kitchen lights” | Home Assistant does it |

In the skill, open it first and leave out “Alexa”. Everything else in the table works there too.

## Set up a converted Echo

You need Home Assistant 2026.8 or later and Python 3.10 or later on the same computer.

1. **Convert the Echo** by following [echo-dot-assist](https://github.com/Gamer92000/echo-dot-assist). It wipes the Echo and can brick it. Keep the Echo off Wi-Fi and out of the Alexa app until it is unlocked, because updates close the holes the unlock needs.

   | Echo | Model | State of the port, 26 December 2026 |
   | --- | --- | --- |
   | Dot 2 | RS03QR | Unlocks over micro-USB, no soldering. The easiest one |
   | Dot 3 | D9N29T | Supported. Case open, wires on test pads |
   | Dot 4 | B7W64E | Experimental. Soldering, and voice not tried there yet |
   | Dot 5 | C2N6L4 | Experimental. Soldering, installed by hand |

   Dot 4 and 5 models with a clock, and the C78MP8 Dot 3, have no known unlock.
2. **Let Home Assistant hear the wake word.** On the Echo's settings page, under **Wake word**, set the engine to **Home Assistant**. The Echo then streams its microphone to your Home Assistant all the time. Nothing goes to the cloud for this step.
3. **Add Claude.** Either let Claude Code on this computer answer, which keeps your chats and can use your skills and MCP servers: see [Laptop.md](Laptop.md). Or install Home Assistant's [Anthropic integration](https://www.home-assistant.io/integrations/anthropic/) and paste `satellite/voice.txt` as its instructions. To let Claude use lights or cameras, turn on control in that integration and expose only what it should reach. Tools from [MCP servers](https://www.home-assistant.io/integrations/mcp/) you add to Home Assistant can be enabled for it in the same place.
4. **Make your files.** Open `Start.html`, enter your Echos and who answers (`laptop`, or Claude's entity), and download `voice.yaml` and `voice-wake.json`. Put `voice.yaml` and `satellite/commands.yaml` in Home Assistant's packages folder, check the configuration, then restart.
5. **Start the listener** and make a pipeline for each Echo: see [Listening.md](Listening.md).
6. Say “Alexa, system check”. Then turn on **Allow Claude** for the room and say “Claudia, why is the sky blue?”. Claude starts off in every room, and is off again after a restart.

If you don't use packages yet, add this to `configuration.yaml`:

~~~yaml
homeassistant:
  packages: !include_dir_named packages
~~~

For several Echos of one model, use the command line instead of the page:

~~~sh
python3 satellite/build.py --agent conversation.claude \
  --device RS03QR assist_satellite.study \
  --device RS03QR assist_satellite.kitchen
~~~

## Set up the skill

Follow [Setup.md](Setup.md). You can try it first with no accounts: run `python3 -B -m stock.preview` and type “open project claudia”.

## Start Claude Code by voice

Follow [Projects.md](Projects.md). It works on both routes. The jobs run in the cloud, so your laptop can be off, and they use whatever skills and connectors you give that Claude Code routine.

## Use Claude Code on your laptop

Follow [Laptop.md](Laptop.md) for tasks in your own folders and for chats you can read and continue in the Claude app.

## Privacy

- Anyone in the room can use the speaker. A spoken confirmation is not a password, so don't link projects that can deploy or merge.
- On a converted Echo, speech is turned into text on your computer. Only questions for Claude are sent to Anthropic.
- With the skill, Amazon hears the audio, AWS gets the text and Anthropic gets the question.
- Keep keys and tokens in your private files, never in this repository.

## Checks

~~~sh
python3 -B release.py   # regenerate the built files after an edit
python3 -B verify.py    # needs Node.js and Jinja2
~~~

`satellite/check_wake.py` runs a recording of your own voice through the listener.

## Credits

The converted route stands on [echo-dot-assist](https://github.com/Gamer92000/echo-dot-assist) by Julian Imhof (MIT), which unlocks the Echo and connects it to Home Assistant. None of its code is included here.

Not affiliated with Amazon, Anthropic or Home Assistant.
