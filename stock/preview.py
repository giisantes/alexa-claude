"""Exercise the UK skill with typed requests. No SDK, network, account or microphone."""
import json
from pathlib import Path
import re
from stock.handler import handle


def phrases():
    model = json.loads(Path(__file__).with_name("en-GB.json").read_text())
    for intent in model["interactionModel"]["languageModel"]["intents"]:
        for sample in intent["samples"]:
            yield sample, intent["name"]
    for command in ("help", "stop", "cancel", "repeat"):
        yield command, "AMAZON." + command.title() + "Intent"


def match(text):
    for sample, name in phrases():
        pattern = re.escape(sample).replace(re.escape("{query}"), "(.+)")
        m = re.fullmatch(pattern, text, re.I)
        if m:
            return name, m.group(1) if m.groups() else ""
    return "AMAZON.FallbackIntent", ""


def simulate(lines):
    state = {}
    skill = "offline.test"
    app = {"applicationId": skill}
    saved = {}

    def storage(user, action, title):
        if action == "SaveProjectIntent":
            saved[user] = title
        if action == "ForgetProjectIntent":
            saved.pop(user, None)
        return saved.get(user)

    def mock(messages, mode):
        return f"Preview [{mode}, {len(messages)//2} prior turns]. Claude would receive: " + messages[-1]["content"]

    for line in lines:
        text = " ".join(line.strip().split())
        if not text:
            continue
        name, query = match(text)
        req = {"type": "IntentRequest", "intent": {"name": name, "slots": {"query": {"value": query}}}}
        if text.lower() == "open project jarvis":
            req = {"type": "LaunchRequest"}
        event = {"request": req, "session": {"application": app,"attributes":state,"user":{"userId":"demo"}},
                 "context":{"System":{"application":app}}}
        response = handle(event, skill, mock, storage)
        state = response["sessionAttributes"]
        yield response["response"]["outputSpeech"]["text"]


if __name__ == "__main__":
    import sys
    print("OFFLINE • No Claude or Alexa calls. Type open project jarvis. Ctrl+D exits.")
    for line in simulate(sys.stdin):
        print(line, flush=True)
