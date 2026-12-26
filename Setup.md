# Set up Project Claudia on your Echo Dot

This is the skill for an unmodified Echo Dot, and the route for the Dot 4 and 5. Alexa still does the listening and speaking, and Claude writes the answers. For “Hey Claudia” with no Alexa in between, see [README.md](README.md).

For a standard Dot, deploy once, then follow the matching generation below. No USB cable, replacement board or firmware change is required for the skill. It still uses Alexa.

## Alexa voice with Claude answers on a standard Dot

Use the same skill for all three generations. Keep the Dot on stock software. If upgrading, replace **both** the Lambda code (or update the CloudFormation stack) and the UK interaction model, then save and rebuild the model. No custom voice or streaming service is needed.

1. Say “Alexa, open Project Claudia”. Substitute the configured Amazon wake word if different. Wait for the greeting.
2. Say “Claude, give me three ideas for a C plus plus project”. The model’s reply is returned as plain speech text. If the skill closes, reopen it before continuing.
3. Say “Claudia, which one is easiest?” or “give me an example”. Say “repeat” to replay the previous model answer without another call. “Stop” ends the skill session.
4. With a linked project, say “brief me on demo” for Claude’s summary, or “update on demo” for a direct readout. The summary sends the commit date and up to 100 cleaned characters of its subject to Anthropic. This can include private information. Only use it where permitted.
5. In the Alexa developer simulator, compare the response's outputSpeech.text with what the speaker reads. A recognised request outside this skill can still be answered by Amazon. If Alexa's normal assistant replies, check that the skill is open and the latest en-GB model has been built.

Charges may apply to live requests. The offline test uses fabricated device identifiers and fake Anthropic responses and cannot validate microphones, Amazon's recogniser, physical playback or account setup.

## Use Claude Code and voice names

Follow [Projects.md](Projects.md) for project access and the device-code step. Use the template for persistent names and project dispatch. Stock Echo invocation still requires the Amazon wake word. The template creates a voice desk table even with ProjectMemory off. Leave DeskConfig at its default until your speaker is identified.

## Try the voice commands without an Echo

From the extracted folder run `python3 -B -m stock.preview`. Type one line at a time.

~~~text
open project claudia
how does a compiler work
give me an example
quiz me on networking
give me a hint
stop
~~~

The preview runs the real request handler with a simple text matcher, simulated Claude responses and temporary project memory. It prints the question it would send. It does not simulate Alexa speech recognition. Press Ctrl+D to finish.

## Deploy the UK skill once

Choose the template or the manual method. Both require the Alexa interaction model. A real deployment can incur AWS and Anthropic charges.

### Template method

1. Create a private English (UK) custom skill in the [developer console](https://developer.amazon.com/alexa/console/ask). Choose your own backend. Import `stock/en-GB.json`, save and build, then copy the skill ID.
2. Open CloudFormation in Europe (Ireland), eu-west-1. Create a new stack by uploading `stock/stack.json`. The template embeds the handler and uses the AWS SAM transform. No separate Lambda ZIP upload is needed.
3. Enter the skill ID as SkillId and a dedicated Anthropic API key as ApiKey in the AWS console only. NoEcho masks the parameter, but authorised Lambda administrators can access the function environment. Never commit a filled-in template. Leave ProjectMemory off unless everyone sharing this speaker agrees.
4. Review the generated IAM role and skill-restricted Lambda permission before creating the stack. With memory enabled, the template adds a DynamoDB table and grants the function read, write and delete access to individual items there. After creation succeeds, copy the Endpoint output into the skill's Lambda endpoint settings, including Europe if shown.
5. Enable Development testing and try “open project claudia”, “help” and “stop” before sending paid questions. If updating an existing stack, update both the template and interaction model. Switching memory off or deleting the stack can delete the table and its titles. Retiring a stack also requires removing the skill endpoint and revoking the dedicated API key.

### Manual method

1. Create a Custom skill in the Alexa developer console, choose English (UK) and your own backend. In the interaction model JSON editor import stock/en-GB.json, save and build. Copy the skill ID.
2. In AWS Lambda choose Europe (Ireland), create a Python 3.12 function and upload stock/lambda.zip. Set the handler to handler.lambda_handler and the timeout to 8 seconds. Add the Alexa Skills Kit trigger with skill ID verification enabled for your skill ID.
3. Set SKILL_ID and ANTHROPIC_API_KEY in the Lambda environment settings. Use an Anthropic API key with credit. Keep it out of the setup page and model file. Copy the function ARN to the skill’s Lambda endpoint, including the European field if displayed. Save.
4. In the Alexa console select Test → Development and English (UK). Try “open project claudia”, “help”, then “stop” in the simulator. Keep the skill unpublished. Use this same deployment for all three Dots on the account. Amazon processes speech and Claude requests can incur charges.

## Echo Dot 3 · D9N29T

Fabric-covered puck with a light ring along the top edge.

1. If this Dot already answers Alexa, skip Wi-Fi setup. Otherwise plug it in, open the Alexa app and select Devices → + → Add Device → Amazon Echo → Echo Dot (or the grouped Echo option). Follow the prompts. If asked for setup mode, hold the button marked with a dot until the light turns orange, then release. Do not factory reset a working Dot.
2. In the Alexa app, select this Dot under Devices. Open its settings and confirm English (United Kingdom). The Amazon account that registered it must match the developer account for this private test. Give each Dot a distinct room name.
3. Complete the one-time deployment above. Test one Dot at a time with its microphone unmuted. If another Dot answers, mute the others temporarily.
4. Say “Alexa, open Project Claudia”, then “help”. Hearing the skill instructions verifies the skill connection without calling Claude. Replace “Alexa” with your configured Amazon wake word if different.
5. Say “question why does ice float”, then “repeat”. Expect a relevant reply and a replay. Say “stop” to close. This test sends a question to Claude. If the skill has closed, reopen it first.

## Echo Dot 4 · B7W64E

Fabric sphere with a light ring at the base. Check the label because the Dot 5 looks similar. The larger Echo 4 is a different device.

1. If this Dot already answers Alexa, skip Wi-Fi setup. Otherwise plug it in, open the Alexa app and select Devices → + → Add Device → Amazon Echo → Echo Dot (or the grouped Echo option). Follow the prompts. If asked for setup mode, hold the button marked with a dot until the light turns orange, then release. Do not factory reset a working Dot.
2. In the Alexa app, select this Dot under Devices. Open its settings and confirm English (United Kingdom). The Amazon account that registered it must match the developer account for this private test. Give each Dot a distinct room name.
3. Complete the one-time deployment above. Test one Dot at a time with its microphone unmuted. If another Dot answers, mute the others temporarily.
4. Say “Alexa, open Project Claudia”, then “help”. Hearing the skill instructions verifies the skill connection without calling Claude. Replace “Alexa” with your configured Amazon wake word if different.
5. Say “question why does bread rise”, then “repeat”. Expect a relevant reply and a replay. Say “stop” to close. This test sends a question to Claude. If the skill has closed, reopen it first.

## Echo Dot 5 · C2N6L4

Fabric sphere with a light ring at the base. Confirm the model on the underside. Do not assume a clock variant has the same model.

1. If this Dot already answers Alexa, skip Wi-Fi setup. Otherwise plug it in, open the Alexa app and select Devices → + → Add Device → Amazon Echo → Echo Dot (or the grouped Echo option). Follow the prompts. If asked for setup mode, hold the button marked with a dot until the light turns orange, then release. Do not factory reset a working Dot.
2. In the Alexa app, select this Dot under Devices. Open its settings and confirm English (United Kingdom). The Amazon account that registered it must match the developer account for this private test. Give each Dot a distinct room name.
3. Complete the one-time deployment above. Test one Dot at a time with its microphone unmuted. If another Dot answers, mute the others temporarily.
4. Say “Alexa, open Project Claudia”, then “help”. Hearing the skill instructions verifies the skill connection without calling Claude. Replace “Alexa” with your configured Amazon wake word if different.
5. Say “question why is the sky blue”, then “repeat”. Expect a relevant reply and a replay. Say “stop” to close. This test sends a question to Claude. If the skill has closed, reopen it first.

## If a test fails

| Symptom | Check |
| --- | --- |
| Simulator cannot open the skill | Build the UK model, save the endpoint, enable Development and check the invocation name. |
| Simulator works but the Dot cannot find it | Verify the account and UK language on that specific speaker. |
| The skill says it is not configured | Match the Lambda SKILL_ID and trigger verification ID to the development skill. |
| Help works but questions fail | Check API credit, key, model availability and response time. Keep questions short. |

To stop the development skill, set testing to Off in the developer console. Remove the Lambda trigger and revoke the dedicated API key if retiring the deployment. Do not reset the speaker.

[Alexa developer console](https://developer.amazon.com/alexa/console/ask) · [Amazon device testing](https://developer.amazon.com/en-US/docs/alexa/test/test-your-skill-overview.html) · [Lambda setup](https://developer.amazon.com/en-US/docs/alexa/custom-skills/host-a-custom-skill-as-an-aws-lambda-function.html)

## Optional features after setup

**Stock skill.** Start with “how does a compiler work”, then “give me an example”, “go deeper” or “shorter”. Each requests a new response. “Repeat” replays the last answer. The template's optional shared memory supports “remember my project is audio engine”, “read my project” and “forget my project”. It keeps one title per skill account, up to 100 characters. Titles are not automatically attached to Claude prompts. “Clear history” only clears the current conversation. Do not use sensitive titles. A manual Lambda deployment has this feature off by default.

**Converted Echos.** In Start.html expand Optional room links beneath the relevant model. Enter the actual calendar and music player entity IDs from Home Assistant. Leave either empty to disable that feature. For a command-line setup add these arguments to the device command in README.md.

~~~sh
--calendar assist_satellite.study calendar.study \
--player assist_satellite.study media_player.study
~~~

Try “read my agenda”, “pause room music”, “resume room music” and “skip this track”. The agenda reads up to three titles from events overlapping the remainder of today. A music command requests playback on an existing compatible player. It does not start a new Spotify session. These commands run through Home Assistant even when Claude access is off. Linked calendar and music providers may use their own cloud services. Anyone in the room can use them. Do not prefix them with “ask Claude”.

## Hardware acceptance record

Run the applicable checks separately for each physical device. The initial status is untested in every column. Use non-sensitive examples and record failures by model, firmware version and route.

| Test | Dot 3 | Dot 4 | Dot 5 |
| --- | --- | --- | --- |
| Microphone mute prevents pickup, buttons and volume work | Pending | Pending | Pending |
| Stock skill opens, help and stop work | Pending | Pending | Pending |
| Live answer, repeat and second turn within timeout | Pending | Pending | Pending |
| Cloud switch off blocks Claude, room links stay isolated | Pending | Pending | Pending |
| Timer announces on the right speaker after 25 minutes | Pending | Pending | Pending |

The skill does not change the wake word.
