"""Simulated ASK Lambda requests and Anthropic HTTP replies. No network."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock
from zipfile import ZipFile

from satellite.build import build, MODELS
from stock.desk import SessionStore, VoiceDesk, device_code
from stock.preview import match
from tests.test_project import SKILL, event, speech


class ClaudeReplies(TestCase):
    def setUp(self):
        with ZipFile("stock/lambda.zip") as z:
            code=z.read("handler.py")
        self.assertEqual(code.decode(),json.loads(Path("stock/stack.json").read_text())
                         ["Resources"]["Claudia"]["Properties"]["InlineCode"])
        self.handler={}
        exec(compile(code,"handler.py","exec"),self.handler)
        self.addCleanup(self.handler["POOL"].shutdown)
        self.api=Mock()
        self.handler["http"]=Mock()
        self.handler["http"].client.HTTPSConnection.return_value=self.api
        import http.client
        self.handler["http"].client.HTTPException=http.client.HTTPException
        self.response=self.api.getresponse.return_value
        self.response.status=200
        self.answer("This answer came from the simulated Claude API.")
        self.ctx=Mock()
        self.ctx.get_remaining_time_in_millis.return_value=7500
        self.store=SessionStore()
        self.github=Mock(return_value=[{"commit":{"message":"Fix the volume control\nSECRET BODY",
                                  "committer":{"date":"2026-12-23T00:00:00Z"}}}])
        self.handler["DdbStore"]=lambda *_:self.store
        self.handler["VoiceDesk"]=lambda store,code,config: VoiceDesk(store,code,config,self.github)
        self.handler["os"]=Mock(environ={"SKILL_ID":SKILL,"ANTHROPIC_API_KEY":"fake",
                    "DESK_TABLE":"demo","DESK_CONFIG":json.dumps({
                        "devices":[device_code(m) for m in MODELS],
                        "projects":{"demo":{"repo":"example/private","github_token":"SECRET TOKEN"}}})})
        self.state={}

    def answer(self,text):
        self.response.read.return_value=json.dumps({"content":[{"type":"text","text":text}]}).encode()

    def say(self,text,model="D9N29T"):
        name,query=match(text)
        e=event(name,query,self.state)
        e["context"]["System"]["device"]={"deviceId":model}
        result=self.handler["lambda_handler"](e,self.ctx)
        self.state=result["sessionAttributes"]
        self.assertEqual(result["response"]["outputSpeech"]["type"],"PlainText")
        return speech(result)

    def payload(self):
        args=self.api.request.call_args.args
        self.assertEqual(args[:2],("POST","/v1/messages"))
        return json.loads(args[2])

    def test_three_simulated_device_ids(self):
        for model in MODELS:
            for prefix in ["claude","claudia","ask claude","ask claudia","hey claude"]:
                with self.subTest(model=model,prefix=prefix):
                    self.state={}
                    self.assertIn("simulated Claude",self.say(prefix+" What is C++",model))
                    self.assertEqual(self.payload()["messages"],[{"role":"user","content":"What is C++"}])
        self.assertEqual(self.api.request.call_count,5*len(MODELS))

    def test_custom_name_and_followup(self):
        self.say("add name nova")
        self.say("hey nova explain gravity")
        self.answer("Here is an example.")
        self.assertEqual(self.say("give me an example"),"Here is an example.")
        self.assertIn("simulated Claude",self.payload()["messages"][1]["content"])
        self.assertEqual(self.say("repeat"),"Here is an example.")
        self.assertEqual(self.api.request.call_count,2)

    def test_brief(self):
        self.say("question prior private question")
        self.answer("The latest change fixes volume control.")
        self.assertEqual(self.say("claude brief me on demo"),"The latest change fixes volume control.")
        msgs=self.payload()["messages"]
        self.assertEqual(len(msgs),1)
        self.assertIn("Fix the volume control",str(msgs))
        for private in ["private","SECRET","example/","fake"]:
            self.assertNotIn(private,str(msgs))
        self.assertNotIn("2026-12-23",str(self.state))
        self.assertEqual(self.say("repeat"),"The latest change fixes volume control.")

    def test_controls_do_not_request_claude(self):
        self.assertIn("volume",self.say("update on demo"))
        self.assertIn("Unknown",self.say("brief me on missing"))
        self.assertIn("disabled",self.say("brief me on demo","unknown"))
        self.say("confirm work")
        self.api.request.assert_not_called()

    def test_failure_does_not_swap_provider(self):
        self.response.status=429
        self.assertIn("couldn't reach Claude",self.say("claude explain queues"))
        self.assertEqual(self.state["turns"],[])
        self.assertEqual(self.api.request.call_count,1)
        self.github.assert_not_called()

    def test_assist_agent_selection(self):
        for model in MODELS:
            router=build([(model,"assist_satellite.room")],"conversation.claude")["automation"][-1]
            self.assertEqual(router["actions"][0]["variables"]["agent"],"conversation.claude")
            self.assertTrue(any(t["id"]=="brief" for t in router["triggers"]))
            self.assertEqual(str(router).count("conversation.process"),1)
