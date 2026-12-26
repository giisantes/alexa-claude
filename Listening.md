# The listener

The listener runs on the Home Assistant computer. It hears the name, works out what you said after it, and sends the request to the right assistant. Each Echo gets its own port.

## Start it

1. Make a Python environment and install `vosk==0.3.45`. Download and unpack an English model from [Vosk](https://alphacephei.com/vosk/models). `vosk-model-small-en-us-0.15` (40 MB) is the one tried so far.
2. Keep `voice-wake.json` from `Start.html` in a private folder outside this repository. It looks like this:

   ~~~json
   {
     "rooms": ["assist_satellite.study"],
     "continuous": [{"room": "assist_satellite.study", "model": "RS03QR", "port": 10433}],
     "devices": [],
     "projects": {}
   }
   ~~~

3. Start the listener, and keep it running:

   ~~~sh
   python -m satellite.bridge --model /path/to/model --config /private/voice-wake.json --db /private/voice.sqlite
   ~~~

4. In Home Assistant add a **Wyoming** integration for `127.0.0.1` and each port. The listener only accepts connections from the same computer, so a Home Assistant container needs host networking.
5. Make an Assist pipeline for each Echo. Choose the service from that Echo's port, such as `echo_dot2_10433`, for **both** the wake word and speech-to-text. Leave **Home Assistant** as the conversation agent. Pick the pipeline on the Echo.

## How it picks the assistant

A small recogniser that knows only the names, plus common sound-alikes such as “cloud” and “clock”, listens for the name at the start of a sentence. What follows goes to a full recogniser. “Alexa” passes the words to Home Assistant as you said them. Any other name sends project commands to the listener and everything else to Claude, if the room allows it.

## What to expect

Tried on 26 December 2026 with computer-generated voices in a quiet recording, through the listener but without an Echo or Home Assistant:

- Three British and American voices that were not used for tuning said 90 requests. “Claudia”, “Hey Claudia”, “Hey Claude”, “Alexa” and “Hey Alexa” were heard every time (15 of 15 each). Plain “Claude” was heard 10 times out of 15, so **“Claudia” or “Hey Claude” is the better habit**.
- About three quarters of the requests were transcribed word for word.
- 60 sentences chosen to sound like the names set it off 5 times, for example “Glad you could make it”. Ordinary talk should do so less, but this has not been measured.

A real room, with echo, music and your own accent, will be harder.

Limits:

- English only for now.
- It answers only after a name. The Echo's action button and follow-up questions without a name need a normal speech-to-text service.
- Extra names work only if they are words the model knows.

## Try your own voice

Record a 16 kHz, 16-bit mono WAV of yourself saying “Claudia, what's the latest on demo?”. Nothing is sent anywhere.

~~~sh
python -m satellite.check_wake --dot RS03QR --model /path/to/model /private/example.wav
~~~

It should print `update on demo`. Add `--alias nova` to test an extra name.

## If it goes wrong

| Problem | Check |
| --- | --- |
| It never wakes | The Echo's wake word engine is set to Home Assistant, and the pipeline uses this listener for the wake word |
| It wakes but hears nothing | Wake word and speech-to-text use the same port, and no other Echo uses it |
| “This room is not set up yet” | The Echo's entity in `voice.yaml` matches the real one |
| “I couldn't reach your laptop” | The listener is running, and `satellite/commands.yaml` is the current one |
| Claude is off | Turn on **Allow Claude** for that room |
