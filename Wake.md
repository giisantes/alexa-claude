# Say “Jarvis” and the question together

**Experimental.** Start here only if an Echo already works as an Assist satellite that streams microphone audio *before* wake detection. Stock Echo firmware does not expose this stream to the skill. Connecting Bluetooth or changing the Alexa skill invocation name cannot supply it. This software does not modify the Echo, unlock firmware or disable Amazon services.

The paired service listens on the Home Assistant host. It can detect “Jarvis” or “Claude” at the beginning of a sentence, keep the recogniser active and pass the rest to Assist. No Amazon wake word is involved in this path. It requires an always-on host even if Claude and coding tasks run in the cloud. Alexa's voice is only used in the standard skill. For the satellite route use the speech synthesiser in your Assist pipeline.

## Check compatibility before setup

| Profile | Suggested local port | What still needs testing |
| --- | --- | --- |
| Echo Dot 3, D9N29T | 10430 | Confirm pre-wake streaming and return audio on the actual unit. |
| Echo Dot 4, B7W64E | 10431 | Experimental device support. Confirm working microphone input and speaker playback first. |
| Echo Dot 5, C2N6L4 | 10432 | Experimental device support. Confirm that the actual firmware and satellite can stream before activation. |

These are profile identifiers and suggested ports. Each profile uses the same Wyoming protocol. No physical model has passed an acceptance test yet. If the satellite demands an Amazon wake word before it sends audio, this path cannot replace it.

## Set up a trusted local host

1. Complete the satellite setup in [README.md](README.md) and the bridge prerequisites in [Cloud.md](Cloud.md). Home Assistant and this bridge must share loopback. A separately networked container normally has its own loopback. Keep both services private. Do not forward ports.
2. In Start.html choose **Home Assistant satellite**, enter the real entity IDs and Claude conversation entity. Download jarvis.yaml. Under **Say a name and question together**, download jarvis-wake.json. Save it in a private directory outside this repository. The starter has no credentials or project access.
3. Install jarvis.yaml and satellite/commands.yaml as named Home Assistant packages. Validate configuration before restarting. For existing deployments merge only the rooms and continuous entries into the existing private JSON. Preserve your configured devices and projects. One room requires its own unique port in the range 10430–10499. Use different pipelines and ports even when the models are identical.
4. Start the bridge with Vosk and an extracted English model. Use the same private database on subsequent starts to retain saved names.

~~~sh
python -m satellite.bridge --model /path/to/english-model --config /private/jarvis-wake.json --db /private/desk.sqlite
~~~

5. Add a Wyoming integration at 127.0.0.1 for each selected port. Choose **both** the wake provider and speech-to-text provider from the same port for that room, for example jarvis_dot3_10430. Keep the Home Assistant conversation agent for the pipeline and the dedicated Claude entity in jarvis.yaml. Set the speaker to use server-side wake detection. Leave local hardware wake detection off only where the satellite supports this. Keep an existing working Assist pipeline available for rollback.
6. With cloud access off, try “Jarvis, system check”, “Claude, list names”, “Jarvis, add name Nova” and “Nova, system check”. The system check should name the right generation. “Nova, remove name Nova” removes the alias. Jarvis and Claude are permanent. Only use distinctive names the recogniser transcribes correctly.
7. Enable Allow Claude for this room to try “Claude, what is a linked list?” Unmatched questions are deliberately prefixed with “question” for the existing cloud-gated route. Local controls stay local. For project access, configure the room ID under devices and a project in the same private JSON as described in Cloud.md. “Jarvis, what's the latest on demo?” reads a direct GitHub update. “Claude, brief me on demo” sends the shortened update to Claude. “Jarvis, work on demo to add tests” requires a separate “Jarvis, confirm work” within 60 seconds. A voice is not authentication.
8. Test mute, background speech, false activations and room isolation before using real projects. To roll back, switch to the previous pipeline, remove the paired Wyoming entry and delete the matching continuous entry from the private config. The original wake-only service at 10420 still expects a pause after the name.

### Example for one room

~~~json
{
  "rooms": ["assist_satellite.study"],
  "continuous": [
    {"room": "assist_satellite.study", "model": "D9N29T", "port": 10430}
  ],
  "devices": [],
  "projects": {}
}
~~~

## Try your own recording without an Echo

Using the same Vosk environment, supply a short 16 kHz mono 16-bit PCM WAV of yourself saying “Jarvis, what's the latest on demo?”. The check runs locally, prints the recognised routing text and never calls a model API, project service or speaker. It does not read your microphone.

~~~sh
python -m satellite.check_wake --dot D9N29T --model /path/to/english-model /private/example.wav
~~~

Expected routing text if recognised correctly is `update on demo`. Add `--alias nova` to test a custom name. The model ID selects a simulated profile only. It cannot reproduce a real Dot's microphone processing.

## What is verified

The automated tests exercise Wyoming frames, synthetic PCM chunks, scripted recogniser results, a WAV reader, aliases, duplicate chunks, revised partial words, one-use handoffs and independent rooms. They do not measure acoustic accuracy or validate a real Home Assistant connection.

An initial partial recognition can be wrong. If the final name changes, the service drops the command. An unclaimed recognition expires after four seconds. The service does not retain recordings on disk. It can briefly hold up to two seconds of preceding PCM for matching repeated chunks, plus the recogniser's working memory. It cannot reliably remove pre-roll that has been re-encoded or re-chunked. If words repeat, minimise any additional client pre-roll. If you get empty transcripts, verify that the wake and ASR providers use the same port and no second speaker uses that port. This ASR service is for paired wake requests only. Use your normal STT service for push-to-talk.

[Wyoming protocol](https://github.com/OHF-Voice/wyoming) · [Home Assistant server-side wake words](https://www.home-assistant.io/voice_control/install_wake_word_add_on)
