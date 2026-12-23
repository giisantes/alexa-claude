"""Private UK Alexa skill. Deploy the generated lambda.zip."""
from stock.desk import VoiceDesk, DdbStore, SessionStore, device_code
import concurrent.futures as futures
import http.client
import json
import os
import re
import time

DESK = {
    "NamesIntent":"list names", "AddNameIntent":"add name ", "RemoveNameIntent":"remove name ",
    "UpdateIntent":"update on ", "ProgressIntent":"progress on ", "WorkIntent":"work on ",
    "ConfirmIntent":"confirm work", "CancelTaskIntent":"cancel task", "ProjectsIntent":"list projects",
    "JarvisIntent":"hey jarvis ", "ClaudeIntent":"hey claude ", "HeyIntent":"hey "
}

HELP = ("Try what is a compiler, quiz me on physics, or brainstorm about games. "
        "Say list names, add name Nova, list projects, update on a project, or stop.")
PREFIXES = {
    "WhatIntent": "What is ",
    "HowIntent": "How do I ",
    "WhyIntent": "Why does ",
    "CompareIntent": "Compare ",
    "CanIntent": "Can you ",
    "FollowIntent": "What about ",
    "ExplainIntent": "Explain ",
    "HowDoesIntent": "How does "
}
FOLLOW = {"ExampleIntent": "Give one concrete example of that.",
          "DeeperIntent": "Go one level deeper on the previous answer.",
          "ShortIntent": "Summarise your last reply in one short sentence.",
          "HintIntent": "Give a small hint without revealing the answer."}
MODES = {
    "chat": "Lead with a direct answer, then one useful detail.",
    "quiz": "Tutor the listener. Ask one short question at a time. Wait before revealing the answer. "
            "Give brief feedback on each answer, then ask one new question.",
    "build": "Suggest one achievable software project, its most interesting feature "
             "and a tiny first experiment. Help refine it on later turns."
}
SYSTEM = ("You are Jarvis, a British English voice assistant. Use at most 45 spoken words. "
          "No headings, markdown, URLs, code blocks or stage directions. "
          "You cannot control equipment, run commands or retrieve live data. ")
POOL = futures.ThreadPoolExecutor(max_workers=2)


def reply(text, state=None, end=False):
    response = {"outputSpeech": {"type": "PlainText", "text": text}, "shouldEndSession": end}
    if not end:
        response["reprompt"] = {"outputSpeech": {"type": "PlainText",
                                 "text": "Say question, followed by your question, or say stop."}}
    return {"version": "1.0", "sessionAttributes": {} if end else state or {}, "response": response}


def speakable(value):
    text = re.sub(r'https?://\S+|[`*_#]', '', value)
    text = ' '.join(''.join(c if c.isprintable() else ' ' for c in text).split())
    if len(text) > 480:
        text = text[:477].rsplit(' ', 1)[0] + '…'
    if not text:
        raise ValueError("empty")
    return text


def claude(messages, mode, timeout):
    conn = http.client.HTTPSConnection("api.anthropic.com", timeout=timeout)
    try:
        payload = {"model": os.environ.get("CLAUDE_MODEL", "claude-haiku-4-5"),
                   "max_tokens": 160, "messages": messages, "system": SYSTEM + MODES[mode]}
        conn.request("POST", "/v1/messages", json.dumps(payload), {
            "x-api-key": os.environ["ANTHROPIC_API_KEY"],
            "anthropic-version": "2023-06-01", "content-type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError("service unavailable")
        result = json.loads(response.read(65536))
        return ' '.join(b["text"] for b in result["content"] if b["type"] == "text")
    finally:
        conn.close()


def trusted(event, skill):
    session = event.get("session", {})
    ctx = event.get("context", {}).get("System", {})
    app = session.get("application", {}).get("applicationId")
    return bool(skill and app == skill and ctx.get("application", {}).get("applicationId") == skill)


def history(attrs):
    pairs = attrs.get("turns", [])
    if not isinstance(pairs, list):
        return []
    return [pair for pair in pairs[-3:] if isinstance(pair, list) and len(pair) == 2
            and all(isinstance(t, str) and 0 < len(t) <= 480 for t in pair)]


def project_store(user, action, title):
    """One opt-in title per Alexa skill account. No chat transcripts."""
    import boto3
    from botocore.config import Config
    from botocore.exceptions import BotoCoreError, ClientError
    try:
        db = boto3.client("dynamodb", config=Config(connect_timeout=1, read_timeout=1,
                          retries={"total_max_attempts": 1}))
        args = {"TableName": os.environ["PROJECT_TABLE"]}
        key = {"account": {"S": user}}
        if action == "SaveProjectIntent":
            db.put_item(**args, Item={**key, "title": {"S": title}})
        elif action == "ForgetProjectIntent":
            db.delete_item(**args, Key=key)
        else:
            record = db.get_item(**args, Key=key, ConsistentRead=True)
            return record.get("Item", {}).get("title", {}).get("S")
    except (BotoCoreError, ClientError) as exc:
        raise RuntimeError("Storage unavailable") from exc


def handle(event, skill, ask, storage=None, desk_factory=None):
    req = event.get("request", {})
    if req.get("type") == "SessionEndedRequest":
        return {"version": "1.0", "response": {}}
    if not trusted(event, skill):
        return reply("This skill is not configured.", end=True)
    if req.get("type") == "LaunchRequest":
        return reply("Jarvis here. Try a question starting with what is, or say quiz me on a topic.")
    if req.get("type") != "IntentRequest":
        return reply("Unsupported request.", end=True)
    intent = req.get("intent", {})
    name = intent.get("name")
    attrs = event["session"].get("attributes") or {}
    turns = history(attrs)
    mode = attrs.get("mode", "chat")
    if not isinstance(mode, str) or mode not in MODES:
        mode = "chat"
    state = {"turns": turns, "mode": mode}
    if attrs.get("aliases"):
        state["aliases"] = attrs["aliases"]
    if attrs.get("confirmation"):
        state["confirmation"] = attrs["confirmation"]
    if name in ("AMAZON.StopIntent", "AMAZON.CancelIntent"):
        return reply("Goodbye.", end=True)
    if name == "ClearIntent":
        return reply("Session memory cleared.")
    if name == "AMAZON.RepeatIntent":
        return reply(turns[-1][1] if turns else "Nothing to repeat yet.", state)
    raw = (intent.get("slots") or {}).get("query") or {}
    value = raw.get("value")
    query = " ".join(value.split()) if isinstance(value, str) else ""
    if name=="DeviceCodeIntent":
        code = device_code(event["context"]["System"].get("device",{}).get("deviceId"))
        if not code:
            return reply("No device identifier was provided.",state)
        result = reply("I sent your device code to the Alexa app.",state)
        result["response"]["card"]={"type":"Simple","title":"Jarvis device code","content":code}
        return result
    if name in DESK:
        device = device_code(event["context"]["System"].get("device",{}).get("deviceId"))
        try:
            desk = desk_factory(device) if desk_factory and device else VoiceDesk(SessionStore(state),"",{})
            phrase = DESK[name] + query
            if phrase.startswith("hey "):
                alias,_,command = phrase[4:].lower().partition(" ")
                if alias.strip(",") not in desk.names():
                    return reply("Say add name followed by the name first.",state)
                phrase = command.strip(" .,!?")
                if not phrase:
                    return reply("Yes?",state)
                if phrase.startswith("hey "):
                    return reply("Please use only one name.",state)
                if not phrase.startswith(tuple(DESK.values())+("add wake word ","remove wake word ")):
                    name,query = "QuestionIntent",phrase
            if name in DESK:
                if phrase=="confirm work":
                    nonce = state.pop("confirmation",None)
                    if not nonce:
                        return reply("Please request a task in this session first.",state)
                    answer = desk.run(phrase,expected=nonce)
                else:
                    answer = desk.run(phrase)
                    if desk.proposal:
                        state["confirmation"] = desk.proposal
                    elif phrase=="cancel task":
                        state.pop("confirmation",None)
                if name=="AddNameIntent" and isinstance(desk.store,SessionStore) and not desk.device:
                    answer+=" Session only."
                return reply(answer,state)
        except Exception:
            return reply("Project service unavailable. Check Claude Code before resubmitting work.",state)
    if name in ("SaveProjectIntent", "ReadProjectIntent", "ForgetProjectIntent"):
        account = (event["session"].get("user") or {}).get("userId")
        if not storage or not account:
            return reply("Project memory is disabled. Session chat still works.", state)
        if name == "SaveProjectIntent" and not 1 <= len(query) <= 100:
            return reply("Please use a short project title.", state)
        try:
            saved = storage(account, name, query)
        except (RuntimeError, KeyError, OSError, ImportError):
            return reply("I couldn't access project memory.", state)
        if name == "SaveProjectIntent":
            return reply("Saved for this shared account. Say forget my project to delete it.", state)
        if name == "ForgetProjectIntent":
            return reply("Project memory cleared.", state)
        return reply("Your saved project is " + saved if saved else "No project saved.", state)
    if name in FOLLOW:
        if not turns:
            return reply("Ask a question first.", state)
        question = FOLLOW[name]
    elif name in PREFIXES or name in ("QuestionIntent", "QuizIntent", "BuildIntent", "AnswerIntent"):
        question = query
        if not question or len(question) > 320:
            return reply("Please say question, then a short question.", state)
        question = PREFIXES.get(name, "") + question
        if name in ("BuildIntent", "QuizIntent"):
            mode = "build" if name == "BuildIntent" else "quiz"
            turns = []
        elif (name in PREFIXES or name == "QuestionIntent") and mode == "quiz":
            mode = "chat"
        elif name == "AnswerIntent" and mode != "quiz":
            return reply("Start with quiz me on, then a topic.", state)
    else:
        return reply(HELP, state)
    messages = [{"role": role, "content": text} for pair in turns
                for role, text in zip(("user", "assistant"), pair)]
    messages.append({"role": "user", "content": question})
    try:
        text = speakable(ask(messages, mode))
    except TimeoutError:
        return reply("Claude took too long. Please try a shorter question.", state)
    except (OSError, http.client.HTTPException, RuntimeError, KeyError, TypeError, ValueError):
        return reply("I couldn't reach Claude. Check the service, API key and credit.", state)
    pairs = (turns + [[question, text]])[-3:]
    while pairs and len(json.dumps(pairs)) > 5500:
        pairs.pop(0)
    return reply(text, {**state, "mode": mode, "turns": pairs})


def lambda_handler(event, context):
    deadline = time.monotonic() + min(5.8, context.get_remaining_time_in_millis()/1000 - 0.6)

    def ask(messages, mode):
        left = deadline - time.monotonic()
        if left <= 0.1:
            raise TimeoutError
        job = POOL.submit(claude, messages, mode, left)
        try:
            return job.result(timeout=left)
        finally:
            job.cancel()

    storage = project_store if os.environ.get("PROJECT_TABLE") else None
    def factory(code):
        store = DdbStore(os.environ["DESK_TABLE"],code)
        config = json.loads(os.environ.get("DESK_CONFIG") or "{}")
        return VoiceDesk(store,code,config)

    enabled = factory if os.environ.get("DESK_TABLE") else None
    if event.get("request",{}).get("intent",{}).get("name") in DESK and enabled:
        job = POOL.submit(handle,event,os.environ.get("SKILL_ID"),ask,storage,enabled)
        try:
            return job.result(timeout=max(0,deadline-time.monotonic()))
        except TimeoutError:
            job.cancel()
            return reply("Request timed out. Check Claude Code before repeating a task.",end=True)
    return handle(event, os.environ.get("SKILL_ID"), ask, storage, enabled)
