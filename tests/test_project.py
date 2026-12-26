import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
from stock import handler as h
from satellite.build import build, MODELS, COMMANDS

SKILL = "test.skill"
AGENT = "conversation.test_claude"
DEVICES = [(m, "assist_satellite.dot_" + str(g)) for m, g in MODELS.items()]


def event(name, text="graphs", attrs=None):
    app = {"applicationId": SKILL}
    return {"session": {"application": app, "attributes": attrs or {}},
            "context": {"System": {"application": app}},
            "request": {"type": "IntentRequest", "intent": {"name": name,
                        "slots": {"query": {"value": text}}}}}


def speech(result):
    return result["response"]["outputSpeech"]["text"]


class Stock(TestCase):
    def setUp(self):
        self.ask = Mock(return_value="**Hello** there.")

    def send(self, name, **kwargs):
        return h.handle(event(name, **kwargs), SKILL, self.ask)

    def test_skill_id(self):
        for skill in ("", "wrong", None):
            self.assertTrue(h.handle(event("QuestionIntent"), skill, self.ask)["response"]["shouldEndSession"])
        self.ask.assert_not_called()

    def test_launch_end(self):
        e = event("QuestionIntent")
        e["request"] = {"type": "LaunchRequest"}
        self.assertIn("Claudia", speech(h.handle(e, SKILL, self.ask)))
        e["request"]["type"] = "SessionEndedRequest"
        self.assertEqual(h.handle(e, SKILL, self.ask)["response"], {})
        self.ask.assert_not_called()

    def test_commands(self):
        for name in ("AMAZON.HelpIntent", "AMAZON.CancelIntent", "AMAZON.StopIntent",
                     "AMAZON.FallbackIntent", "AMAZON.RepeatIntent", "ClearIntent",
                     "AnswerIntent", "ShortIntent"):
            self.assertTrue(speech(self.send(name)))
        self.ask.assert_not_called()

    def test_query_limit(self):
        for text in ("", " ", "a"*321):
            self.send("QuestionIntent", text=text)
        self.ask.assert_not_called()

    def test_quiz(self):
        state = self.send("QuizIntent")["sessionAttributes"]
        self.send("AnswerIntent", text="trees", attrs=state)
        messages, mode = self.ask.call_args.args
        self.assertEqual(mode, "quiz")
        self.assertEqual([x["content"] for x in messages], ["graphs","Hello there.","trees"])
        self.assertEqual(self.send("ClearIntent", attrs=state)["sessionAttributes"], {})

    def test_repeat(self):
        state = self.send("BuildIntent")["sessionAttributes"]
        self.assertEqual(speech(self.send("AMAZON.RepeatIntent", attrs=state)), "Hello there.")
        self.assertEqual(self.ask.call_count, 1)
        self.send("ShortIntent", attrs=state)
        self.assertIn("Summarise", self.ask.call_args.args[0][-1]["content"])

    def test_bound(self):
        attrs = {}
        for _ in range(10):
            attrs = self.send("QuestionIntent", attrs=attrs)["sessionAttributes"]
        self.assertEqual(len(attrs["turns"]), 3)
        self.ask.return_value = "🌟"*600
        result = self.send("QuestionIntent", attrs=attrs)
        self.assertLessEqual(len(json.dumps(result["sessionAttributes"])), 6000)

    def test_deadline(self):
        ctx = Mock()
        ctx.get_remaining_time_in_millis.return_value = 200
        with patch.object(h, "os", Mock(environ={"SKILL_ID": SKILL})), patch.object(h,"claude") as api:
            self.assertIn("too long", speech(h.lambda_handler(event("QuestionIntent"),ctx)))
            api.assert_not_called()

    def test_errors(self):
        for error in (TimeoutError, RuntimeError, KeyError, ValueError, OSError):
            self.ask.side_effect = error("SECRET")
            result = self.send("QuestionIntent")
            self.assertNotIn("SECRET", speech(result))
            self.assertFalse(result["sessionAttributes"]["turns"])

    def test_mock_http(self):
        with patch.object(h, "os", Mock(environ={"ANTHROPIC_API_KEY":"fake"})), \
             patch.object(h.http.client,"HTTPSConnection") as client:
            r = client.return_value.getresponse.return_value
            r.status = 200
            r.read.return_value = b'{"content":[{"type":"text","text":"Spoken answer"}]}'
            result = h.handle(event("BuildIntent"), SKILL, lambda m,s:h.claude(m,s,3))
            self.assertEqual(speech(result),"Spoken answer")
            self.assertIn("project",json.loads(client.return_value.request.call_args.args[2])["system"])
            r.status = 429
            self.assertRaises(RuntimeError,h.claude, [],"chat",3)

    def test_model(self):
        config = json.loads(Path("stock/en-GB.json").read_text())["interactionModel"]["languageModel"]
        for intent in config["intents"]:
            for sample in intent["samples"]:
                self.assertFalse(sample.startswith("{"))
                self.assertEqual(sample.count("{query}"), len(intent.get("slots", [])))


class Satellite(TestCase):
    def test_models(self):
        for device in DEVICES:
            package = build([device],AGENT)
            self.assertEqual(len(package["timer"]),1)
            self.assertFalse(next(iter(package["input_boolean"].values()))["initial"])
            self.assertEqual(package["automation"][0]["actions"][0]["target"]["entity_id"],device[1])

    def test_reject(self):
        for devices in ([],[DEVICES[0]]*2,[("C78MP8","assist_satellite.dot")],
                        [("D9N29T","assist_satellite.a\nmalformed")]):
            self.assertRaises(ValueError,build,devices,AGENT)
        self.assertRaises(ValueError,build,DEVICES,"conversation.home_assistant")

    def test_isolation(self):
        package = build(DEVICES,AGENT)
        autos = package["automation"]
        self.assertEqual(len({a["id"] for a in autos}),2*len(DEVICES)+1)
        for a in autos[:-1:2]:
            timer = a["triggers"][0]["event_data"]["entity_id"]
            target = a["actions"][0]["target"]["entity_id"]
            self.assertEqual(timer.split("voice_")[1], target.split(".")[1])

    def test_routes(self):
        router = build(DEVICES, AGENT)["automation"][-1]
        routes = router["actions"][-1]
        local = {b["conditions"][0]["id"] for b in routes["choose"]}
        prompts = router["actions"][2]["variables"]["prompts"]
        self.assertEqual(set(COMMANDS),local | set(prompts))
        self.assertNotIn("conversation.process",json.dumps(routes["choose"]))
        self.assertIn("not is_state(cloud",routes["default"][0]["if"][0]["value_template"])
        self.assertEqual(json.dumps(router).count("conversation.process"),1)
