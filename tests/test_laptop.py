"""Laptop chats and tasks against a stand-in for the claude command. Nothing real is started."""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from satellite.bridge import LocalStore, route
from satellite.laptop import Laptop, READ_ONLY, history
from satellite.typed import reply

ROOM="assist_satellite.study"
FAKE="""#!{python}
import json,os,sys
from pathlib import Path
home=Path({home!r}); args=sys.argv[1:]
with (home/"calls").open("a") as f: f.write(json.dumps([os.getcwd(),args])+"\\n")
rows=json.loads((home/"agents").read_text())
if args[0]=="agents": print(json.dumps(rows))
elif "--desktop" in args:
    if not sys.stdout.isatty(): sys.exit("--desktop can't run with redirected output")
elif "-p" in args:
    form=dict(do="answer",project="",task="",say="Ice is **less dense**.")
    if (home/"form").exists(): form.update(json.loads((home/"form").read_text()))
    print(json.dumps(dict(is_error=(home/"signed-out").exists(),result="",structured_output=form,
        session_id=args[[i for i,a in enumerate(args) if a in("--session-id","--resume")][0]+1])))
elif "--bg" in args:
    if (home/"untrusted").exists(): sys.exit("Workspace not trusted")
    old=args[args.index("--resume")+1] if "--resume" in args else None
    rows=[r for r in rows if r["sessionId"]!=old]
    n=len(rows)+1
    rows.append(dict(id="7c5dcf5%d"%n,kind="background",state="working",cwd=os.getcwd(),
        sessionId=old or "00000000-0000-4000-8000-00000000000%d"%n))
    (home/"agents").write_text(json.dumps(rows)); print("Starting background service…\\nbackgrounded · 7c5dcf5%d · demo"%n)
"""


class LaptopTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home=Path(tmp.name).resolve()
        for name in ("bin","demo","chats"):
            (self.home/name).mkdir()
        (self.home/"agents").write_text("[]")
        fake=self.home/"bin"/"claude"
        fake.write_text(FAKE.format(python=sys.executable,home=str(self.home)))
        fake.chmod(stat.S_IRWXU)
        env=patch.dict(os.environ,PATH=str(self.home/"bin")+os.pathsep+os.environ["PATH"])
        env.start()
        self.addCleanup(env.stop)
        self.config={"rooms":[ROOM],"devices":[ROOM],"projects":{"site":{"repo":"example/site"}},
                     "laptop":{"folders":{"demo":str(self.home/"demo")},"chats":str(self.home/"chats")}}
        self.now=1000
        self.launch=Mock()
        self.make()

    def make(self,**laptop):
        self.config["laptop"].update(laptop)
        self.laptop=Laptop(self.config,launch=self.launch,clock=lambda:self.now)
        self.store=LocalStore(self.home/"voice.sqlite",ROOM)

    def say(self,phrase,room=ROOM):
        return route(self.laptop,self.store,room,self.config,phrase)["answer"]

    def calls(self,flag=None):
        path=self.home/"calls"
        rows=[json.loads(l) for l in path.read_text().splitlines()] if path.exists() else []
        return [r for r in rows if flag is None or flag in r[1]]

    def finish(self,state="done"):
        rows=json.loads((self.home/"agents").read_text())
        for r in rows: r["state"]=state
        (self.home/"agents").write_text(json.dumps(rows))

    def test_question_can_only_look_things_up(self):
        self.assertEqual(self.say("question Why does ice float"),"Ice is less dense.")
        where,args=self.calls("-p")[0]
        self.assertEqual(where,str(self.home/"chats"))
        self.assertEqual(args[args.index("--tools")+1],READ_ONLY)
        for word in ("Bash","Edit","Write"):
            self.assertNotIn(word,READ_ONLY)
        self.assertEqual(args[args.index("--permission-prompts")+1],"none")
        self.assertEqual(args[-2:],["--","Why does ice float"])

    def test_questions_share_a_chat_until_a_new_one(self):
        def session():
            args=self.calls("-p")[-1][1]
            return next((a,args[args.index(a)+1]) for a in ("--session-id","--resume") if a in args)
        self.say("question one"); first=session()
        self.say("question two"); self.assertEqual(session(),("--resume",first[1]))
        self.say("new chat"); self.say("question three")
        self.assertEqual(session()[0],"--session-id")
        self.now+=1801; self.say("question four")
        self.assertEqual(session()[0],"--session-id")
        self.assertEqual([c["title"] for c in history(self.home/"voice.sqlite")],["four","three","one"])
        self.make(folders={"demo":str(self.home/"demo"),"other":str(self.home/"chats")})
        self.say("question five")  # she has to be told about the new folder
        self.assertEqual(session()[0],"--session-id")

    def test_task_needs_a_yes_and_starts_once(self):
        self.assertIn("Yes or no",self.say("work on demo to add tests"))
        self.assertFalse(self.calls("--bg"))
        self.assertIn("on it",self.say("confirm work"))
        self.say("confirm work")
        (where,args),=self.calls("--bg")
        self.assertEqual(where,str(self.home/"demo"))
        self.assertEqual(args[args.index("--permission-mode")+1],"acceptEdits")
        self.assertTrue(args[-1].endswith("Task: add tests"))

    def test_cancelled_late_and_replaced(self):
        self.say("work on demo to add tests"); self.say("cancel task"); self.say("confirm work")
        self.say("work on demo to add tests"); self.now+=61; self.say("confirm work")
        self.say("work on demo to add tests")
        self.config["projects"]["site"].update(routine_id="trig_demo",routine_token="x")
        self.say("work on site to add a page")
        self.assertFalse(self.store.get("laptop",{}))
        self.say("work on demo to add tests")
        self.assertFalse(self.store.get("pending",{}))
        self.assertFalse(self.calls("--bg"))

    def test_progress_and_carry_on(self):
        self.assertIn("haven't started",self.say("progress on demo"))
        self.say("work on demo to add tests"); self.say("confirm work")
        self.assertIn("still working",self.say("progress on demo"))
        self.assertIn("still working",self.say("carry on with demo to fix them"))
        self.finish("blocked")
        self.assertIn("needs you",self.say("progress on demo"))
        self.finish()
        self.assertIn("finished",self.say("progress on demo"))
        self.say("carry on with demo to fix them"); self.assertIn("on it",self.say("confirm work"))
        args=self.calls("--bg")[-1][1]
        self.assertEqual(args[:2],["--resume","00000000-0000-4000-8000-000000000001"])

    def test_open_in_the_app(self):
        self.assertIn("no chat",self.say("open chat"))
        self.say("question one")
        self.assertIn("Claude app",self.say("open chat"))
        self.assertEqual(self.calls("--desktop")[0][1][:2],["--desktop","--resume"])
        self.say("question two")  # the app has the first chat now
        self.assertIn("--session-id",self.calls("-p")[-1][1])

    def test_open_in_a_terminal(self):
        self.make(open="terminal",terminal=["kitty"])
        self.say("work on demo to add tests"); self.say("confirm work")
        self.say("open chat on demo")
        self.assertEqual(self.launch.call_args.args[0],["kitty","claude","attach","7c5dcf51"])
        self.finish(); self.say("open chat on demo")
        self.assertEqual(self.launch.call_args.args[0][:3],["kitty","claude","--resume"])

    def test_failures_are_said(self):
        (self.home/"untrusted").touch()
        self.say("work on demo to add tests")
        self.assertIn("didn't start",self.say("confirm work"))
        (self.home/"signed-out").touch()
        self.assertIn("signed in",self.say("question one"))
        self.assertEqual(self.store.get("chats",[]),[])

    def test_rooms_and_names(self):
        self.config["devices"].clear()
        for phrase in ("work on demo to add tests","open chat","open chat on demo","progress on demo"):
            self.assertIn("off",self.say(phrase))
        self.assertIn("less dense",self.say("question one"))
        self.config["devices"].append(ROOM)
        self.assertIn("don't have",self.say("carry on with other to add tests"))
        self.assertIn("Unknown",self.say("work on other to add tests"))
        self.assertEqual(self.say("list projects"),"On this laptop: demo. In the cloud: site.")

    def test_folders_and_modes(self):
        for path in ("/",str(Path.home()),"demo",str(self.home/"missing")):
            with self.assertRaises(ValueError): self.make(folders={"demo":path})
        with self.assertRaises(ValueError): self.make(folders={},permission_mode="bypassPermissions")

    def means(self,**form):
        (self.home/"form").write_text(json.dumps(form))

    def test_talking_normally_still_needs_a_yes(self):
        self.means(do="start",project="Demo",task="Add tests for the scores file.")
        said=self.say("question could you do those tests for me")
        self.assertIn("on demo: Add tests for the scores file. Yes or no?",said)
        self.assertFalse(self.calls("--bg"))
        self.assertIn("on it",self.say("question yeah, go ahead"))
        self.assertTrue(self.calls("--bg")[0][1][-1].endswith("Task: Add tests for the scores file"))
        self.assertIn("still working",self.say("progress on demo"))
        # With nothing waiting, yes is only conversation
        self.means(); self.say("question yes")
        self.assertEqual(len(self.calls("--bg")),1)

    def test_no_and_anything_unclear_start_nothing(self):
        self.means(do="start",project="demo",task="Add tests")
        self.say("question add tests"); self.assertIn("Nothing was started",self.say("question no thanks"))
        self.say("question yes")
        self.say("question add tests"); self.now+=61; self.say("question yes")
        for form in (dict(do="start",project="secret",task="Add tests"),dict(do="start",project="demo",task=""),
                     dict(do="delete",project="demo",task="Add tests"),dict(do="start",project="demo",task="x"*300)):
            self.store.put("laptop",{}); self.means(**form); self.say("question do it all")
            self.assertFalse(self.store.get("laptop",{}),form)
        self.assertFalse(self.calls("--bg"))

    def test_cloud_projects_by_talking(self):
        self.config["projects"]["site"].update(routine_id="trig_demo",routine_token="x")
        self.means(do="start",project="site",task="Add a page")
        self.assertIn("Start Claude Code on site",self.say("question put a page on the site"))
        with patch("satellite.bridge.VoiceDesk.briefing",None,create=True), \
             patch("satellite.bridge.VoiceDesk.run",return_value="sent") as run:
            self.assertEqual(self.say("question yes"),"sent")
        run.assert_called_once_with("confirm work")

    def test_projects_stay_private_to_allowed_rooms(self):
        self.say("question what's next on demo")
        args=self.calls("-p")[-1][1]
        self.assertEqual(args[args.index("--add-dir")+1],str(self.home/"demo"))
        self.config["devices"].clear(); self.say("new chat")
        self.means(do="start",project="demo",task="Add tests")
        self.assertIn("off",self.say("question what's next on demo"))
        args=self.calls("-p")[-1][1]
        self.assertNotIn("--add-dir",args)
        self.assertNotIn(str(self.home/"demo")," ".join(args))

    def test_typing_instead_of_speaking(self):
        say=lambda line: reply(line,self.laptop,self.store,ROOM,self.config)
        self.assertIn("less dense",say("Hey Claudia, why does ice float?"))
        self.assertIn("less dense",say("what is ice"))
        self.assertEqual(self.calls("-p")[0][1][-1],"why does ice float")
        self.assertIn("Home Assistant",say("Claudia, what time is it"))
        self.assertIn("Home Assistant",say("Alexa, turn off the lights"))
        self.assertIn("Yes or no",say("Claudia, work on demo to add tests"))
        self.assertIn("on it",say("confirm work"))
        self.assertIn("still working",say("Claudia, progress on demo"))
        self.assertIn("new chat",say("Claudia, new chat"))

    def test_without_laptop_nothing_changes(self):
        laptop=Laptop({"devices":[ROOM]})
        for phrase in ("work on demo to add tests","confirm work","cancel task","list projects","progress on demo"):
            self.assertIsNone(laptop.handle(self.store,ROOM,phrase))

    def test_update_reads_the_folder(self):
        demo=self.home/"demo"
        self.assertIn("no commits",self.say("update on demo"))
        git=["git","-c","user.name=t","-c","user.email=t@example.com","-C",str(demo)]
        subprocess.run([*git,"init","-q"],check=True)
        subprocess.run([*git,"commit","-q","--allow-empty","-m","Add fixtures"],check=True)
        self.assertIn("Add fixtures",self.say("update on demo"))


if __name__=="__main__":
    unittest.main()
