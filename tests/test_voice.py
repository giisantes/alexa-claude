import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
from stock import handler as h
from stock.stack import template
from tests.test_project import SKILL, event, speech


class Voice(TestCase):
    def setUp(self):
        self.rows = {}
        self.ask = Mock(return_value="Works.")
        self.state = {}

    def store(self, user, action, value):
        if action == "SaveProjectIntent":
            self.rows[user] = value
        if action == "ForgetProjectIntent":
            self.rows.pop(user, None)
        return self.rows.get(user)

    def issue(self, name, text="", account="A", enabled=True):
        e = event(name,text,self.state)
        e["session"]["user"] = {"userId":account}
        out = h.handle(e, SKILL, self.ask, self.store if enabled else None)
        self.state = out["sessionAttributes"]
        return speech(out)

    def test_roundtrip(self):
        self.issue("SaveProjectIntent","audio engine")
        self.issue("AMAZON.StopIntent")
        self.assertIn("audio engine",self.issue("ReadProjectIntent"))
        self.assertNotIn("audio engine",self.issue("ReadProjectIntent",account="B"))
        self.issue("ForgetProjectIntent")
        self.assertEqual(self.rows,{})
        self.ask.assert_not_called()

    def test_no_memory_by_default(self):
        self.assertIn("disabled",self.issue("SaveProjectIntent","title",enabled=False))
        self.issue("SaveProjectIntent","secret",account="")
        self.issue("SaveProjectIntent","x"*101)
        self.assertFalse(self.rows)
        self.ask.assert_not_called()

    def test_no_memory_in_cloud_query(self):
        self.issue("SaveProjectIntent","secret")
        self.issue("ReadProjectIntent")
        self.issue("HowIntent","sort numbers")
        self.assertNotIn("secret",str(self.ask.call_args))
        self.assertNotIn("secret",str(self.state))

    def test_followups(self):
        self.issue("WhatIntent","a pointer")
        self.issue("ExampleIntent")
        msgs = self.ask.call_args.args[0]
        self.assertEqual(msgs[0]["content"],"What is a pointer")
        self.assertIn("example",msgs[-1]["content"])
        self.issue("QuizIntent","pointers")
        self.issue("HintIntent")
        self.assertEqual(self.ask.call_args.args[1],"quiz")
        self.issue("HowDoesIntent","sorting work")
        self.assertEqual(self.ask.call_args.args[1],"chat")

    def test_model_covers_routes(self):
        intents=json.loads(Path("stock/en-GB.json").read_text())["interactionModel"]["languageModel"]["intents"]
        names=[i["name"] for i in intents]
        self.assertEqual(len(names),len(set(names)))
        self.assertTrue((set(h.PREFIXES)|set(h.FOLLOW))<=set(names))
        samples=[s.lower() for i in intents for s in i["samples"]]
        self.assertEqual(len(samples),len(set(samples)))

    def test_template(self):
        t=template()
        self.assertTrue(t["Parameters"]["ApiKey"]["NoEcho"])
        self.assertEqual(t["Parameters"]["ProjectMemory"]["Default"],"off")
        f=t["Resources"]["Jarvis"]["Properties"]
        self.assertEqual(f["Events"]["Voice"]["Properties"]["SkillId"],{"Ref":"SkillId"})
        self.assertNotIn("ApiKey",str(t["Outputs"]))
        self.assertEqual(f["InlineCode"],Path("stock/handler.py").read_text())
        self.assertEqual(t,json.loads(Path("stock/stack.json").read_text()))
        compile(f["InlineCode"],"index.py","exec")

    def test_lambda_with_mock_transport(self):
        context = Mock()
        context.get_remaining_time_in_millis.return_value = 7500
        with patch.object(h,"os",Mock(environ={"SKILL_ID": SKILL})), patch.object(h,"claude",return_value="demo") as mock:
            result = h.lambda_handler(event("HowDoesIntent","sound work"),context)
            self.assertEqual(speech(result),"demo")
            self.assertEqual(mock.call_args.args[0][-1]["content"],"How does sound work")
            self.assertLessEqual(mock.call_args.args[2],5.8)

    def test_missing_slot(self):
        self.issue("WhatIntent",None)
        self.ask.assert_not_called()

    def test_preview(self):
        from stock.preview import simulate
        result=list(simulate(["open project jarvis","what is a stack","give me an example",
                              "remember my project is dot","stop","open project jarvis","read my project"]))
        self.assertIn("What is a stack",result[1])
        self.assertIn("1 prior turns",result[2])
        self.assertIn("dot",result[-1])

    def test_preview_model(self):
        from stock.preview import match, phrases
        for sample, name in phrases():
            self.assertEqual(match(sample.replace("{query}","test query"))[0],name)
