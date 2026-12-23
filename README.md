# Project for Echo Dot 3, 4 and 5

[Try a name and question in one sentence](Wake.md) on an existing streaming satellite. This experimental mode uses paired wake detection and speech recognition on the Assist host. The stock skill still requires Amazon’s wake word.

**Claude writes the answer. Alexa speaks it.** The same private English (UK) skill targets Echo Dot generations 3, 4 and 5. A standard Dot uses its existing Amazon wake word. After opening the skill, say “Claude, explain the difference between a branch and a fork” or “Jarvis, how can I test that?”. The skill sends the recognised question to Anthropic and returns Claude’s text for Alexa to read. If Claude is unavailable, the skill reports the error.

| What to say inside Project Jarvis | What happens |
| --- | --- |
| “Claude, why does this happen?” | Claude answers with recent conversation context. |
| “Brief me on demo” | Claude summarises the latest GitHub commit date and shortened subject. |
| “Update on demo” | The skill reads the GitHub observation without a model call. |
| “Work on demo to add tests” | The skill reads back the task. “Confirm work” starts the configured Claude Code routine. |

The controls, failure messages and task receipts use fixed wording. A project briefing starts a fresh conversation. It does not send a GitHub token, diff, commit body or previous conversation to Claude. The subject can itself be sensitive. Use the direct update command if the subject should stay out of Anthropic chat.

Open **Start.html** locally. No installation or account is needed to use the configurator.
This project contains two integrations, with no replacement electronics. No firmware image,
device unlock, Raspberry Pi, Bluetooth relay or desktop microphone is included.

[Open the model-by-model setup guide](Setup.md) for speaker pairing, deployment and first tests.

## Start Claude Code from a speaker

See [Cloud.md](Cloud.md) for the cloud setup, read-only GitHub updates and the optional streaming wake service. The stock skill runs with the phone and laptop off once deployed. Say “Alexa, open Project Jarvis”, then “work on demo to add a regression test”. Check the read-back and say “confirm work”. Ask “progress on demo” for a matching draft PR.

Jarvis and Claude are permanent names inside the skill. “Add name Nova” enables “hey Nova” while the skill is open. Only a compatible streaming satellite with the experimental bridge can use those names before a session. No stock Echo wake word is replaced.

## Test before deploying

Run `python3 -B -m stock.preview` for a local typed walkthrough. Try “open project jarvis”, “what is a stack” and “give me an example”. Replies show how the request is routed. This preview has no network or account dependencies.

For the stock skill, [Setup.md](Setup.md) includes an AWS CloudFormation option with a skill-scoped trigger, plus the manual Lambda path below. The optional DynamoDB feature remembers one shared project title. It defaults to off. For an existing Assist satellite, the setup page accepts per-room calendar and music player links. These calls do not use Claude.

## Pick your route

| What you already have | What you get | What you say |
| --- | --- | --- |
| Standard UK Echo Dot 3, 4 or 5 | Private custom skill. Alexa handles speech, Claude handles questions. Works without a PC once hosted. | “Alexa, open Project Jarvis” then “Question, why is the sky blue?” |
| Dot already functioning as a Home Assistant Assist satellite | Local speech pipeline with optional Claude, individual room controls and focus timers. Requires a running Home Assistant host. | Your configured wake phrase, then “Ask Claude why the sky is blue” |

For the closest experience to a direct replacement, use the satellite route **only if the device already supports it**. The package does not install software on the Dot. Stock Alexa cannot use “Jarvis” as a custom wake word. The optional streaming detector accepts “Jarvis” and “Claude” by default. Physical recognition is unverified.

### Hardware evidence, checked 23 December 2026

| Echo Dot | Profile | Community satellite evidence |
| --- | --- | --- |
| Third generation | D9N29T | Working report. C78MP8 and clock model 36EBT3 excluded. |
| Fourth generation | B7W64E | Experimental. One setup reported, voice unverified in the upstream table. |
| Fifth generation | C2N6L4 | Experimental. Independent reports exist, upstream flags its current route as unverified. |

These are configuration profiles. Only the hardware label differs because the API is shared. They are not three tested firmware builds. Other variants, including the larger Echo 4, have different electronics. Don't buy or open a device based on this table. Evidence comes from the Echo Dot Assist project's device status table and Jason Madigan's December 2026 field report. Nothing here establishes compatibility with a particular firmware version.

## A · Unmodified Echo

1. In the [Alexa developer console](https://developer.amazon.com/alexa/console/ask) create a private Custom skill in English (UK). Choose your own backend. Import stock/en-GB.json in the interaction model JSON editor. Save and build. Copy the skill ID.
2. Create an AWS Lambda function in Europe (Ireland), eu-west-1, using Python 3.12, default architecture and a basic execution role. For persistent aliases and cloud work use the template in Cloud.md instead. Upload stock/lambda.zip. The handler must be handler.lambda_handler. Set the Lambda timeout to 8 seconds. No function URL or public endpoint is required.
3. Add the Alexa Skills Kit trigger, enable skill ID verification and supply the exact skill ID. Set Lambda environment variables SKILL_ID and ANTHROPIC_API_KEY. CLAUDE_MODEL is optional and defaults to claude-haiku-4-5. Do not put keys in the ZIP, interaction model or test events. Restrict access to the Lambda configuration. Use a separate key and spending limits.
4. Copy the Lambda ARN into the skill's AWS Lambda endpoint for the default and European region if shown. Save. Enable development testing. Use the UK simulator before trying a Dot registered to the same developer account in the same locale. Keep the skill unpublished.
5. First test “Alexa, open Project Jarvis”, “help” and “stop”. These require no Claude request. Reopen it and try the following in quick succession. Each new request needs one of the supported phrases.

| Say | Expected behaviour |
| --- | --- |
| Quiz me on computer networks | One question |
| My answer is TCP | Feedback and the next question |
| Brainstorm about C plus plus | New topic and a small first experiment |
| Question, how could I test that | Follow-up with session context |
| Shorter | Another Claude request |
| Repeat | Replay without a Claude request |
| Clear history | Discard skill session context |
| Stop | End the skill session |

Amazon processes audio. AWS receives skill requests. Anthropic receives the question and up to three recent pairs. Clearing context does not delete provider records. The handler does not print prompts or keys. The active session is shared by nearby speakers. API and AWS charges can apply. Alexa has a short response window. The handler stops waiting after at most 5.8 seconds. An in-flight request can still incur cost. A timeout or rate limit keeps the previous context. Do not enable retries that could duplicate charges.

If Alexa cannot find the skill, check the marketplace, language, account and development toggle. A configuration error usually means the application ID and SKILL_ID differ. For service errors check Lambda permissions, Anthropic API credit, model and outbound HTTPS. A Claude chat subscription alone does not provide an API key.

## B · Already working Assist satellite

1. Use a running Home Assistant instance, for example on your Arch machine. Under Developer tools → Template, paste satellite/check.jinja. This read-only check lists satellite and conversation entities and the relevant helper states. Do not paste credentials. If no assist_satellite entity is available, stay on route A. A media_player entity alone cannot supply a voice trigger.
2. Create a dedicated Assist pipeline with **Home Assistant** as the conversation agent. Configure local Whisper speech recognition and Piper speech synthesis through Wyoming. Use an English voice. Select this pipeline on the Dot. Check a local time query before proceeding. Test assist_satellite.announce from Developer tools → Actions with a short message addressed only to this speaker. Focus alerts depend on announcement support.
3. Add the [Anthropic integration](https://www.home-assistant.io/integrations/anthropic/). Create a dedicated Claude conversation agent, disable home control, tools and web access, and paste satellite/voice.txt as instructions. Keep the pipeline's default agent set to Home Assistant so unmatched speech is not automatically forwarded to Claude. Check other automations and exposed entities separately.
4. Generate one combined jarvis.yaml using Start.html. For more than one Dot of a generation use the CLI and repeat --device for every room. Substitute the real entity IDs. Python 3.10+ requires no extra libraries.

~~~sh
python3 satellite/build.py --agent conversation.claude \
  --device D9N29T assist_satellite.study \
  --device B7W64E assist_satellite.kitchen \
  --device C2N6L4 assist_satellite.bedroom
~~~

5. Back up your configuration. If you use Home Assistant named packages, place jarvis.yaml in the packages directory. Otherwise merge the following into configuration.yaml, preserving existing homeassistant settings. The generator writes JSON, a YAML-compatible format. Avoid duplicate package entries. Check configuration before restarting.

~~~yaml
homeassistant:
  packages: !include_dir_named packages
~~~

6. On each speaker try “system check”, “start focus mode”, “focus status” and “cancel focus mode”. A full session lasts 25 minutes. Timers are independent, and a restart can interrupt them. A rejected source means the reported trigger.satellite_id is missing or different. Inspect the automation trace locally. The text chat interface may lack a satellite ID.
7. With access off, “ask Claude what is recursion” should receive a local refusal. Switch on **Allow Claude** in the desired room's input_boolean helper from the Home Assistant UI. Keep these switches unexposed to voice assistants. Try “quiz me on binary trees”, “my answer is two”, “make that shorter”, “brainstorm about robotics” or “question what is a pointer”. Use the wake word before each command. Recheck isolation with another room still switched off.
8. “Clear Jarvis history” drops the current conversation ID. Switching off also clears the ID. Access starts off after restart. Context reuse is limited to about four minutes from a changed ID. Queries are queued across rooms. A slow Claude request can delay another command. A request already sent cannot be recalled. Local traces, recorder history and provider logs may retain data. Use synthetic examples for tests.

Sentence triggers apply across the Home Assistant instance and can shadow existing commands even on unregistered devices. Check for conflicts, particularly the time query, before enabling the package. To remove it, remove only the generated package, validate configuration and restart. Revoke dedicated keys and remove unused cloud resources when finished.

## Offline verification and maintenance

Run from the extracted jarvis-v2 directory. Use Python 3.10+, Node.js 18+ and Jinja2 3.x for full offline validation. The typed preview needs Python only. Tests use fake credentials, simulated Alexa requests, mock Anthropic responses and generated configuration. They never contact a Dot or cloud service.

~~~sh
python3 -B verify.py
~~~

After editing source, run `python3 -B release.py` and repeat verification. The release builder regenerates the page, stack and both ZIPs from an explicit file list. It overwrites generated files. Never put personal values in source templates.

The page comparison checks all seven nonempty combinations of generations plus a linked three-room scenario. Jinja2 tests render the actual templates against simulated states. They do not validate the full Home Assistant schema. AWS deployment, DynamoDB persistence and provider integrations still need live tests. Real Alexa model validation, account linking to the test device, live speech recognition, Jinja rendering inside Home Assistant, timing, wake-word accuracy and physical buttons remain hardware or service acceptance tests. Verify mute, volume, LED indication, timeout recovery and a full focus alert on each device. Avoid relying on this project for critical reminders.

## References

- [AWS SAM Alexa skill event](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-property-function-alexaskill.html)
- [Home Assistant calendar events](https://www.home-assistant.io/actions/calendar.get_events/)
- [Home Assistant media players](https://www.home-assistant.io/integrations/media_player/)

- [Custom skill hosting and ID validation](https://developer.amazon.com/en-US/docs/alexa/custom-skills/host-a-custom-skill-as-an-aws-lambda-function.html)
- [Alexa phrase slots](https://developer.amazon.com/en-GB/docs/alexa/custom-skills/slot-type-reference.html)
- [Home Assistant speech services](https://www.home-assistant.io/integrations/wyoming/)
- [Sentence triggers](https://www.home-assistant.io/triggers/conversation/)
- [Conversation processing](https://www.home-assistant.io/actions/conversation.process/)
- [Assist satellite announcements](https://www.home-assistant.io/integrations/assist_satellite/)
- [Home Assistant packages](https://www.home-assistant.io/docs/configuration/packages/)
