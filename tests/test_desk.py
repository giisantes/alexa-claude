import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
from stock.desk import VoiceDesk,SessionStore,device_code
from stock.handler import handle
from stock.preview import simulate
from stock.stack import bundled
from satellite.bridge import LocalStore,MODEL,frame,serve_stream,heard,read_event
from satellite.commands import package
from tests.test_project import event,speech,SKILL


class DeskTests(unittest.TestCase):
    def setUp(self):
        self.send=Mock(return_value={"type":"routine_fire","claude_code_session_id":"session_sample"})
        self.clock=Mock(return_value=1000)
        self.config={"devices":["study"],"projects":{"demo":{"repo":"example/demo",
            "routine_id":"trig_demo","routine_token":"mocksecret"}}}
        self.store=SessionStore()
        self.desk=VoiceDesk(self.store,"study",self.config,self.send,self.clock)
        self.run_voice=self.desk.run

    def test_names(self):
        self.assertIn("Jarvis",self.run_voice("list names"))
        for name in ["claude","jarvis"]:
            self.assertIn("always",self.run_voice("remove name "+name))
        self.run_voice("add name nova")
        self.run_voice("add name Nova")
        self.assertEqual(self.desk.names(),["jarvis","claude","nova"])
        self.assertIn("demo",self.run_voice("Hey Nova list projects"))
        self.run_voice("remove wake word Nova")
        self.assertNotIn("nova",self.desk.names())

    def test_only_explicitly_configured(self):
        for phrase in ["work on other to fix features","update on ../../secret","confirm work","work on demo"]:
            self.run_voice(phrase)
        other=VoiceDesk(self.store,"bedroom",self.config,self.send)
        self.assertIn("disabled",other.run("work on demo to run tests"))
        self.send.assert_not_called()

    def test_confirmed_once(self):
        self.assertIn("confirm work",self.run_voice("work on demo to improve the tests"))
        self.send.assert_not_called()
        self.assertIn("accepted",self.run_voice("confirm work"))
        self.run_voice("confirm work")
        self.send.assert_called_once()
        args=self.send.call_args.args
        self.assertEqual(args[:2],("api.anthropic.com","/v1/claude_code/routines/trig_demo/fire"))
        self.assertIn("improve the tests",args[3]["text"])
        self.assertNotIn("mocksecret",str(self.store.data))

    def test_expire_cancel_replace(self):
        self.run_voice("work on demo to write tests")
        self.clock.return_value=1061
        self.run_voice("confirm work")
        self.run_voice("work on demo to write tests")
        self.run_voice("cancel task")
        self.run_voice("confirm work")
        self.run_voice("work on demo to update docs")
        self.config["projects"]["demo"]["repo"]="other/demo"
        self.run_voice("confirm work")
        self.send.assert_not_called()

    def test_no_duplicate_on_timeout(self):
        self.send.side_effect=TimeoutError()
        self.run_voice("work on demo to add fixtures")
        self.assertIn("unconfirmed",self.run_voice("confirm work"))
        self.run_voice("confirm work")
        self.send.assert_called_once()

    def test_summary(self):
        self.send.return_value=[{"commit":{"committer":{"date":"2026-12-23T00:00:00Z"},
                                          "message":"Add fixtures\nnot spoken"}}]
        result=self.run_voice("update on demo")
        self.assertIn("Add fixtures",result)
        self.assertNotIn("not spoken",result)
        self.assertEqual(self.send.call_args.args[0],"api.github.com")

    def test_pr_tracking(self):
        self.run_voice("work on demo to add tests")
        self.run_voice("confirm work")
        tag=self.store.data["run:demo"]["tag"]
        self.send.return_value=[{"title":"irrelevant"}]
        self.assertIn("can't see live",self.run_voice("progress on demo"))
        self.send.return_value=[{"title":"[jarvis-"+tag+"] test","number":8,"draft":True,"state":"open"}]
        self.assertIn("8 is a draft", self.run_voice("progress on demo"))
        self.send.return_value[0]["merged_at"]="2026-12-23"
        self.assertIn("merged",self.run_voice("progress on demo"))

    def test_input_errors(self):
        for name in ("x","../../tmp","nov4","two words","hello!there"):
            self.run_voice("add name "+name)
        self.assertEqual(len(self.desk.names()),2)
        self.config["projects"]["demo"].pop("routine_id")
        self.assertIn("only supports updates",self.run_voice("work on demo to create a test"))
        self.send.assert_not_called()

    def test_skill_binding(self):
        def speak(intent,value="",attrs=None):
            req=event(intent,value,attrs)
            req["context"]["System"]["device"]={"deviceId":"study"}
            return handle(req,SKILL,Mock(),desk_factory=lambda _:self.desk)
        first=speak("WorkIntent","demo to build docs")["sessionAttributes"]
        second=speak("ClaudeIntent","work on demo to improve tests")["sessionAttributes"]
        speak("ConfirmIntent",attrs=first)
        speak("ConfirmIntent")
        self.send.assert_not_called()
        self.assertIn("accepted",speech(speak("ConfirmIntent",attrs=second)))
        self.send.assert_called_once()

    def test_inline_lambda_and_alias(self):
        mod={}
        exec(compile(bundled(),"index.py","exec"),mod)
        add=mod["handle"](event("AddNameIntent","nova"),SKILL,Mock())
        ask=Mock(return_value="A test")
        mod["handle"](event("HeyIntent","nova explain latency",add["sessionAttributes"]),SKILL,ask)
        self.assertEqual(ask.call_args.args[0][-1]["content"],"explain latency")

    def test_demo(self):
        result=list(simulate(["open project jarvis","add name Nova","hey nova update on demo",
            "jarvis work on demo to check docs","confirm work","progress on demo"]))
        self.assertIn("Simulated",result[2])
        self.assertIn("accepted",result[4])

    def test_device_code(self):
        e=event("DeviceCodeIntent")
        e["context"]["System"]["device"]={"deviceId":"private-id"}
        result=handle(e,SKILL,Mock())
        self.assertNotIn("private-id",str(result))
        self.assertEqual(result["response"]["card"]["content"],device_code("private-id"))


class WakeTests(unittest.TestCase):
    def test_names_in_stream(self):
        meta={"rate":16000,"width":2,"channels":1}
        for word in ("jarvis","claude","hey nova","a jarvis","nova test"):
            src=io.BytesIO(frame("describe")+frame("detect",{"names":[MODEL]})+
                (json.dumps({"type":"audio-chunk","data":meta,"payload_length":2})+"\n").encode()
                +b"00"+frame("audio-stop"))
            dst=io.BytesIO()
            engine=Mock()
            engine.AcceptWaveform.return_value=True
            engine.Result.return_value=json.dumps({"text":word})
            engine.FinalResult.return_value='{"text":""}'
            serve_stream(src,dst,lambda:engine,lambda:["jarvis","claude","nova"])
            dst.seek(0)
            self.assertEqual(read_event(dst)[0],"info")
            self.assertEqual(read_event(dst)[0],"detection" if word in ("jarvis","claude","hey nova") else "not-detected")

    def test_format(self):
        for data in (b'{"type":"detect","data_length":-1}\n',b'{"type":"audio-chunk","payload_length":8}\n12'):
            with self.assertRaises(ValueError):
                read_event(io.BytesIO(data))
        data=b'{"names":["jarvis_names"]}'
        header=json.dumps({"type":"detect","data_length":len(data)}).encode()
        self.assertEqual(read_event(io.BytesIO(header+b"\n"+data))[1]["names"],[MODEL])

    def test_persistence(self):
        with tempfile.TemporaryDirectory(dir=".") as d:
            path=Path(d)/"demo.db"
            first=LocalStore(path,"study")
            first.put("aliases",["nova"])
            pending={"nonce":"ABC","created":4102444800}
            first.put("pending",pending)
            second=LocalStore(path,"bedroom")
            self.assertTrue(heard("hey nova",second.get("aliases",[])))
            self.assertFalse(second.get("pending",{}))
            self.assertTrue(first.consume("pending",pending))
            self.assertFalse(first.consume("pending",pending))

    def test_package(self):
        self.assertEqual(package(),json.loads(Path("satellite/commands.yaml").read_text()))
        self.assertEqual(package()["rest_command"]["jarvis_voice_desk"]["url"],"http://127.0.0.1:10421/command")

class TransportTests(unittest.TestCase):
    def test_routine_wire_format(self):
        from unittest.mock import patch
        from stock.desk import request_json
        with patch("stock.desk.http.client.HTTPSConnection") as https:
            conn=https.return_value
            response=conn.getresponse.return_value
            response.status=200
            response.read.return_value=b'{"type":"routine_fire","claude_code_session_id":"session_mock"}'
            result=request_json("api.anthropic.com","/v1/claude_code/routines/trig_demo/fire","synthetic",{"text":"example"})
            self.assertEqual(result["type"],"routine_fire")
            method,path,body,headers=conn.request.call_args.args
            self.assertEqual(method,"POST")
            self.assertEqual(headers["Authorization"],"Bearer synthetic")
            self.assertEqual(json.loads(body),{"text":"example"})
            conn.close.assert_called_once()

    def test_lambda_package_lifecycle(self):
        from unittest.mock import patch
        from zipfile import ZipFile
        with ZipFile("stock/lambda.zip") as package_zip:
            source=package_zip.read("handler.py")
        self.assertEqual(source,bundled().encode())
        mod={}
        exec(compile(source,"handler.py","exec"),mod)
        ctx=Mock()
        ctx.get_remaining_time_in_millis.return_value=8000
        store=SessionStore()
        code=device_code("demo")
        config={"devices":[code],"projects":{"demo":{"repo":"example/demo","routine_id":"trig_test","routine_token":"dummy"}}}
        mock=Mock(return_value={"type":"routine_fire","claude_code_session_id":"session_test"})
        mod["os"]=Mock(environ={"SKILL_ID":SKILL,"DESK_TABLE":"fake","DESK_CONFIG":json.dumps(config)})
        mod["DdbStore"]=lambda *_:store
        mod["VoiceDesk"]=lambda db,dev,cfg:VoiceDesk(db,dev,cfg,mock)
        state={}
        for name,slot in [("AddNameIntent","Nova"),("HeyIntent","nova work on demo to improve tests"),("ConfirmIntent","")]:
            e=event(name,slot,state)
            e["context"]["System"]["device"]={"deviceId":"demo"}
            out=mod["lambda_handler"](e,ctx)
            state=out["sessionAttributes"]
        self.assertIn("accepted",speech(out))
        self.assertNotIn("dummy",json.dumps(out))
        mock.assert_called_once()
        mod["POOL"].shutdown()
