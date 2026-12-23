# Set up Project Jarvis on your Echo Dot

For a standard Dot, deploy once, then follow the matching generation below. No USB cable, replacement board or firmware change is required for the skill. It still uses Alexa.

## Deploy the UK skill once

1. Extract the whole ZIP first. Create a Custom skill in the Alexa developer console, choose English (UK) and your own backend. In the interaction model JSON editor import stock/en-GB.json, save and build. Copy the skill ID.
2. In AWS Lambda choose Europe (Ireland), create a Python 3.12 function and upload stock/lambda.zip. Set the handler to handler.lambda_handler and the timeout to 8 seconds. Add the Alexa Skills Kit trigger with skill ID verification enabled for your skill ID.
3. Set SKILL_ID and ANTHROPIC_API_KEY in the Lambda environment settings. Use an Anthropic API key with credit. Keep it out of the setup page and model file. Copy the function ARN to the skill’s Lambda endpoint, including the European field if displayed. Save.
4. In the Alexa console select Test → Development and English (UK). Try “open project jarvis”, “help”, then “stop” in the simulator. Keep the skill unpublished. Use this same deployment for all three Dots on the account. Amazon processes speech and Claude requests can incur charges.

## Echo Dot 3 · D9N29T

Fabric-covered puck with a light ring along the top edge. The model code matters for the satellite profile only.

1. If this Dot already answers Alexa, skip Wi-Fi setup. Otherwise plug it in, open the Alexa app and select Devices → + → Add Device → Amazon Echo → Echo Dot (or the grouped Echo option). Follow the prompts. If asked for setup mode, hold the button marked with a dot until the light turns orange, then release. Do not factory reset a working Dot.
2. In the Alexa app, select this Dot under Devices. Open its settings and confirm English (United Kingdom). The Amazon account that registered it must match the developer account for this private test. Give each Dot a distinct room name.
3. Complete the one-time deployment below. Test one Dot at a time with its microphone unmuted. If another Dot answers, mute the others temporarily.
4. Say “Alexa, open Project Jarvis”, then “help”. Hearing the skill instructions verifies the skill connection without calling Claude. Replace “Alexa” with your configured Amazon wake word if different.
5. Say “question why does ice float”, then “repeat”. Expect a relevant reply and a replay. Say “stop” to close. This test sends a question to Claude. If the skill has closed, reopen it first.

**Existing Assist satellite** — A working satellite has been reported for D9N29T. The C78MP8 and 36EBT3 clock variants are outside this profile. Use the stock route for those variants. In the Dot 3 row use your actual entity, for example assist_satellite.study.

## Echo Dot 4 · B7W64E

Fabric sphere with a light ring at the base. Check the label because the Dot 5 looks similar. The larger Echo 4 is a different device. The model code matters for the satellite profile only.

1. If this Dot already answers Alexa, skip Wi-Fi setup. Otherwise plug it in, open the Alexa app and select Devices → + → Add Device → Amazon Echo → Echo Dot (or the grouped Echo option). Follow the prompts. If asked for setup mode, hold the button marked with a dot until the light turns orange, then release. Do not factory reset a working Dot.
2. In the Alexa app, select this Dot under Devices. Open its settings and confirm English (United Kingdom). The Amazon account that registered it must match the developer account for this private test. Give each Dot a distinct room name.
3. Complete the one-time deployment below. Test one Dot at a time with its microphone unmuted. If another Dot answers, mute the others temporarily.
4. Say “Alexa, open Project Jarvis”, then “help”. Hearing the skill instructions verifies the skill connection without calling Claude. Replace “Alexa” with your configured Amazon wake word if different.
5. Say “question why does bread rise”, then “repeat”. Expect a relevant reply and a replay. Say “stop” to close. This test sends a question to Claude. If the skill has closed, reopen it first.

**Existing Assist satellite** — Experimental. The community reports a connection to Home Assistant, but voice operation is unconfirmed for this profile. Verify both microphone input and a spoken response before continuing. In the Dot 4 row use your actual entity, for example assist_satellite.kitchen.

## Echo Dot 5 · C2N6L4

Fabric sphere with a light ring at the base. Confirm the model on the underside. Do not assume a clock variant has the same model. The model code matters for the satellite profile only.

1. If this Dot already answers Alexa, skip Wi-Fi setup. Otherwise plug it in, open the Alexa app and select Devices → + → Add Device → Amazon Echo → Echo Dot (or the grouped Echo option). Follow the prompts. If asked for setup mode, hold the button marked with a dot until the light turns orange, then release. Do not factory reset a working Dot.
2. In the Alexa app, select this Dot under Devices. Open its settings and confirm English (United Kingdom). The Amazon account that registered it must match the developer account for this private test. Give each Dot a distinct room name.
3. Complete the one-time deployment below. Test one Dot at a time with its microphone unmuted. If another Dot answers, mute the others temporarily.
4. Say “Alexa, open Project Jarvis”, then “help”. Hearing the skill instructions verifies the skill connection without calling Claude. Replace “Alexa” with your configured Amazon wake word if different.
5. Say “question why is the sky blue”, then “repeat”. Expect a relevant reply and a replay. Say “stop” to close. This test sends a question to Claude. If the skill has closed, reopen it first.

**Existing Assist satellite** — Experimental. Individual successes do not establish support for every unit. Confirm that a spoken command reaches Assist and that the answer plays on this Dot. In the Dot 5 row use your actual entity, for example assist_satellite.bedroom.

## Existing Assist satellites only

1. Use only if this Dot is already a working Home Assistant Assist satellite. A stock Echo listed as a media player cannot use this route. The package does not convert or flash the device.
2. Paste satellite/check.jinja into Home Assistant → Developer tools → Template. Copy the actual assist_satellite entity for this Dot. Verify a local spoken time query and a test announcement using assist_satellite.announce. Stop if either fails.
3. Follow README section B for the local pipeline and dedicated Claude agent. In Start.html choose Home Assistant satellite and enter the actual entity IDs. Generate one combined package for all your rooms. Validate the Home Assistant configuration before restarting.
4. Say “system check” using the configured wake phrase. Expect the correct generation and Claude access off. Enable Allow Claude for this room only. Try “ask Claude why snow is white”. Confirm other rooms remain off. “Hey Jarvis” requires an independently configured wake model.

## If a test fails

| Symptom | Check |
| --- | --- |
| Simulator cannot open the skill | Build the UK model, save the endpoint, enable Development and check the invocation name. |
| Simulator works but the Dot cannot find it | Verify the account and UK language on that specific speaker. |
| The skill says it is not configured | Match the Lambda SKILL_ID and trigger verification ID to the development skill. |
| Help works but questions fail | Check API credit, key, model availability and response time. Keep questions short. |
| Assist says the speaker is unregistered | Match the trigger satellite ID to the generated package. A media player alone is insufficient. |

To stop the development skill, set testing to Off in the developer console. Remove the Lambda trigger and revoke the dedicated API key if retiring the deployment. Do not reset the speaker.

[Alexa developer console](https://developer.amazon.com/alexa/console/ask) · [Amazon device testing](https://developer.amazon.com/en-US/docs/alexa/test/test-your-skill-overview.html) · [Lambda setup](https://developer.amazon.com/en-US/docs/alexa/custom-skills/host-a-custom-skill-as-an-aws-lambda-function.html)
