# Run project tasks from an Echo

[Try a name and question in one sentence](Wake.md) on an existing streaming satellite. This experimental mode uses paired wake detection and speech recognition on the Assist host. The stock skill still requires Amazon’s wake word.

## Choose the experience

| | Stock Echo Dot 3, 4 or 5 | Existing Assist satellite with streaming wake detection |
| --- | --- | --- |
| Start talking | “Alexa, open Project Jarvis” | Say “Jarvis” or “Claude” on its own, then wait for the listening cue |
| Add a name | “Add name Nova” then “Hey Nova, update on demo” during the skill | “Add name Nova”, then use “Nova” on its own next time |
| Where audio goes | Amazon handles the voice request | Audio streams to Home Assistant and the local wake detector |
| Always-on infrastructure | Echo, AWS stack, connected services | Echo, Home Assistant and the local bridge plus connected services |
| Laptop and phone can be off | Yes, after provisioning | Yes if the Assist host is independent of them |

Choose stock for cloud-only operation. The skill never changes the Amazon wake word. A stock Dot listed as a media player cannot feed the optional detector. No modified firmware or device unlocking is included.

## 1. Try it offline

Run `python3 -B -m stock.preview` from the extracted folder and type the following lines. The example uses simulated responses and an in-memory store. No account, network, microphone or payment is needed.

~~~text
open project jarvis
add name Nova
list names
hey Nova update on demo
claude work on demo to add regression tests for the settings page
confirm work
progress on demo
remove name Nova
stop
~~~

## 2. Connect one project

For a first test use a disposable repository with no sensitive contents. A spoken confirmation checks intent only. Anyone who can speak to a linked device can initiate work. Do not grant access to production or privileged projects on a shared speaker.

1. For the stock skill deploy the [template in Setup.md](Setup.md) with DeskConfig set to `{}`. Open the skill on the intended Echo, then say “show device code”. Use the 24-character code on the Alexa app card. A simulator or a different speaker has a different code. If the card is missing, project commands stay disabled. The local bridge instead uses a room entity ID.
2. Open Start.html and expand **Build a project configuration**. Enter the spoken name, owner/repository and device code or room entity. Download the starter file. Leave the routine ID blank for read-only GitHub updates. The form never needs a token.
3. To enable coding, create a [Claude Code routine](https://claude.ai/code/routines) for that one repository. This uses an eligible Claude Code on the web account. Connect only the required repository, remove unnecessary connectors and secrets, and restrict the environment. Use a protected default branch and a review requirement. Grant only permissions needed to make a branch and draft PR. Keep merges, deployments, secrets and privileged workflows outside this automation. These restrictions must be enforced in repository and environment permissions. A prompt alone cannot guarantee them.
4. Suggested saved routine instructions follow. In the routine's API trigger settings generate a per-routine token. Copy the identifier starting with `trig_` from the displayed URL into the generator. The routine token is **different** from the Anthropic chat API key. Keep it private.
5. Add the token as `routine_token` privately in the downloaded JSON. For private GitHub updates supply a separate fine-grained `github_token` scoped to that repository with read-only Contents and Pull requests access. Omit this field for public repositories where unauthenticated rate limits suffice. Do not use the routine token for GitHub.
6. On AWS update the same stack with the latest template and paste the compact JSON as the masked DeskConfig parameter. Reimport stock/en-GB.json and build the UK skill. The template adds a DynamoDB table and a scoped IAM policy. Use the generated endpoint. The manual Lambda ZIP by itself provides only temporary aliases unless you also provision DESK_TABLE, its permissions and DESK_CONFIG. Keep the combined configuration under 2,700 characters and within Lambda environment size limits.
7. For the satellite route save the JSON in a permission-restricted location outside the repository. Follow the bridge steps below. Do not send your configuration or tokens to chat, publish them or include them in a project archive.

### Example saved routine instructions

> Use only the configured repository. Read the incoming request as a proposed code change. If it is unclear, unsafe or outside this repository, stop. Work on a new branch, make the smallest appropriate change and run relevant tests. Open a draft pull request with the exact supplied [jarvis-…] tag in its title. Summarise tests and limitations. Never merge, deploy, modify workflows, access secrets, change permissions or send messages.

### Configuration shape

This is a non-functional example. Use your own device code. An empty routine token keeps the project read-only. Additional projects go under separate spoken names in projects. Choose one to three words, with two to twenty letters in each word. Avoid the word “to”, which separates project and task.

~~~json
{
  "devices": ["0123456789abcdef01234567"],
  "projects": {
    "demo": {
      "repo": "example/demo",
      "routine_id": "trig_example",
      "routine_token": ""
    }
  }
}
~~~

## 3. Use it away from the computer

On a standard Dot say “Alexa, open Project Jarvis” first. Say “Claude” or “Jarvis” followed by a question while the skill is listening. The Alexa service handles recognition and playback. Claude generates answers. Direct readouts, project commands and error messages remain deterministic.

On an existing satellite, regenerate the main jarvis.yaml and restart the updated bridge for “brief me on”. The room must be registered, cloud-enabled and linked to a project, with commands.yaml installed. Select the dedicated Anthropic conversation entity when generating the package. The bridge returns the observation and Home Assistant sends it to that agent. The package cannot verify which backend you chose. “Ask Claude” plus a question works without the project bridge.


| Say | What to expect |
| --- | --- |
| “List projects” | The first ten configured names on an authorised speaker |
| “Brief me on demo” | Claude summarises the commit date and shortened subject in a fresh conversation. Use only when allowed to share that subject with Anthropic. |
| “Update on demo” | The default branch's latest commit date and first line |
| “Work on demo to add a dark mode toggle” | A read-back of the recognised task, up to 240 characters |
| “Confirm work” | One attempt to start a cloud session within 60 seconds, in the same skill session or satellite room |
| “Cancel task” | Clears a pending proposal. It cannot stop a session that already started |
| “Progress on demo” | Looks for the latest submission's tag in the ten most recently updated PR titles |
| “List names”, “add name Nova”, “remove name Nova” | Manage up to eight additional single-word names. Jarvis and Claude cannot be removed |

Ask for progress from the same speaker. A new task on the same project replaces its tracking record. A PR title match is only a signal. Check the PR author and diff before merging. A routine API token can start work but cannot read session progress. No matching PR does not mean a task is still running or failed. Review the session at [Claude Code](https://claude.ai/code) if a request times out. The service never automatically retries an ambiguous submission. Each trigger can use subscription allowance or incur cost. Updates are on request, with no unsolicited audio.

### Privacy and removal

Device codes identify speakers, not people. The stock skill stores aliases per device. Pending task text is temporarily stored with an expiry and consumed before dispatch. DynamoDB expiry cleanup can be delayed. Last submission IDs, repository names and tags persist until replaced or the table is cleared. ProjectMemory controls the separate saved project title, not task tracking. AWS administrators with Lambda environment access can see configured tokens even when stack parameters are masked. Use a dedicated account and least privilege. Remove a device from devices to revoke project access, revoke routine and GitHub tokens at their providers and delete data you no longer need. An already started job must be stopped at Claude Code. Normal chat sends questions to Anthropic. The desk commands use fixed API destinations and do not let Claude chat choose a repo, run shell commands or approve a task.

## Optional experimental wake service

Only for an existing Assist satellite that can send pre-wake 16 kHz mono 16-bit PCM to Home Assistant. The satellite, speech pipeline and microphone must already work. A device that only detects wake words on the speaker cannot use this service. The following steps require a trusted single-user host with Home Assistant and the bridge sharing the same loopback network. Do not expose either port to the internet.

1. Complete the existing satellite package setup in README.md. For each satellite add its entity to `rooms` in the private bridge JSON. Only entries also in `devices` may request project work. Use the same projects structure as above. Example for wake-only use is `{"rooms":["assist_satellite.study"],"devices":[],"projects":{}}`.
2. On the host create a virtual environment with Python 3.11 and install `vosk==0.3.45` in it. Download and extract an English Vosk model from [Alpha Cephei](https://alphacephei.com/vosk/models). Use a model and architecture supported by Vosk. The model is not bundled.
3. From the project root, using that environment, run the command below with actual paths. Set the private configuration and database directory permissions so only the bridge user can access them. Keep the process running on the host.
4. Add the Wyoming integration in Home Assistant at 127.0.0.1 port 10420. In the Assist pipeline choose server-side wake detection and select `jarvis_names`. This single model name represents the whole active name list. Configure the satellite for streaming wake detection. If this option is missing, stop here. Installing this package cannot create that capability.
5. Add satellite/commands.yaml alongside the generated jarvis.yaml in the Home Assistant packages directory, validate and restart. The REST command uses loopback port 10421. It is only suitable for a trusted host, since other local processes can call it. Keep the room's Allow Claude switch off during wake tests. Turn it on only for project access. This switch also gates GitHub updates and confirmations.
6. Try “Jarvis”, pause for the listening cue, then “list names”. Repeat with “Claude”. Say “add wake word Nova” after a wake, then try “Nova”. Spoken names are shared across rooms on that bridge. Say “remove name Nova” to undo it. Test the physical mute button and check for false triggers with normal conversation before allowing project work.

~~~sh
python -m satellite.bridge --model /path/to/english-model --config /private/desk.json --db /private/desk.sqlite
~~~

The detector uses local speech transcription, not a trained model for each name. It waits for a completed utterance containing only the name, optionally preceded by “hey” or “okay”. The model must recognise the spelling. A name being enabled does not guarantee reliable recognition. Audio is processed continuously on the host while listening. No recordings are written by the bridge. Existing Home Assistant traces and connected services can retain requests. Expired pending text is cleaned up on subsequent local commands. Disable the service by removing commands.yaml and the Wyoming provider, restoring the previous wake settings and stopping the process.

[Claude routine API contract](https://platform.claude.com/docs/en/api/claude-code/routines-fire) · [Home Assistant streaming wake words](https://www.home-assistant.io/voice_control/install_wake_word_add_on) · [Wyoming protocol](https://github.com/OHF-Voice/wyoming)
