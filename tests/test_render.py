"""Exercise the generated actions with synthetic states. No HA server or network."""
from datetime import datetime,timedelta,timezone
from types import SimpleNamespace
from unittest import TestCase,skipUnless
from satellite.build import build
from tests.test_project import DEVICES, AGENT
try:
    from jinja2 import StrictUndefined
    from jinja2.nativetypes import NativeEnvironment
except ImportError:
    NativeEnvironment=None

NOW=datetime(2026,12,23,12,15,tzinfo=timezone.utc)
ROOM=DEVICES[0][1]


class States(dict):
    def __call__(self, entity):
        return self.get(entity,'unknown')

    def __getitem__(self, entity):
        return SimpleNamespace(last_changed=NOW-timedelta(seconds=10))


@skipUnless(NativeEnvironment,"Install Jinja2 to run the renderer simulation")
class Render(TestCase):
    def setUp(self):
        self.states=States({"input_boolean.voice_dot_3_cloud":"off","calendar.study":"on",
                            "media_player.study":"playing","timer.voice_dot_3":"idle"})
        self.env=NativeEnvironment(undefined=StrictUndefined)
        self.env.globals.update(now=lambda:NOW,states=self.states,
            is_state=lambda ent,state:self.states(ent)==state,as_timestamp=lambda d,*_:d.timestamp(),
            state_attr=lambda *_:NOW+timedelta(minutes=4,seconds=15),
            today_at=lambda _:NOW.replace(hour=0,minute=0),timedelta=timedelta,
            as_local=lambda d:d.astimezone(timezone.utc),as_datetime=datetime.fromisoformat)
        self.router=build(DEVICES,AGENT,{ROOM:"calendar.study"},{ROOM:"media_player.study"})["automation"][-1]
        self.calls=[]
        self.responses={}
        self.disable=False

    def render(self,x):
        if isinstance(x,dict):
            return {k:self.render(v) for k,v in x.items()}
        if isinstance(x,str) and "{" in x:
            return self.env.from_string(x).render(**self.ctx)
        return x

    def execute(self,actions):
        for action in actions:
            if "variables" in action:
                self.ctx.update(self.render(action["variables"]))
            elif "if" in action:
                if self.render(action["if"][0]["value_template"]):
                    result=self.execute(action["then"])
                    if result is not None:
                        return result
            elif "choose" in action:
                for route in action["choose"]:
                    if route["conditions"][0]["id"]==self.ctx["trigger"]["id"]:
                        return self.execute(route["sequence"])
                return self.execute(action["default"])
            elif "set_conversation_response" in action:
                return self.render(action["set_conversation_response"])
            elif "action" in action:
                self.calls.append(self.render(action))
                var=action.get("response_variable")
                if var in self.responses:
                    self.ctx[var]=self.responses[var]
                if self.disable and var=="result":
                    self.states[self.ctx["cloud"]]="off"
            else:
                self.fail(str(action))

    def say(self,command,room=ROOM,query=""):
        self.ctx={"trigger":{"satellite_id":room,"id":command,"slots":{"query":query}}}
        return self.execute(self.router["actions"])

    def test_room_gates(self):
        self.assertIn("not set up",self.say("question","assist_satellite.unknown"))
        for model,room in DEVICES:
            self.assertIn("off",self.say("question",room,"secret"))
        self.assertIn("No calendar",self.say("agenda",DEVICES[1][1]))
        self.assertIn("No music",self.say("play",DEVICES[2][1]))
        self.assertFalse(self.calls)

    def test_calendar(self):
        self.responses["agenda"]={"calendar.study":{"events":[
            {"start":"2026-12-23T14:00:00+00:00","summary":"Lab"},
            {"start":"2026-12-23","summary":"Holiday"},
            {"start":"2026-12-23T13:00:00+00:00","summary":"Lunch"},
            {"start":"2026-12-23T18:00:00+00:00","summary":"Basketball"}]}}
        answer=self.say("agenda")
        self.assertLess(answer.index("Holiday"),answer.index("Lunch"))
        self.assertIn("14:00",answer)
        self.assertNotIn("Basketball",answer)
        self.assertIn("1 more",answer)
        self.assertEqual(self.calls[0]["data"]["end_date_time"],"2026-12-24T00:00:00+00:00")
        self.assertEqual(len(self.calls),1)

    def test_calendar_error(self):
        self.assertIn("couldn't",self.say("agenda"))
        self.states["calendar.study"]="unavailable"
        self.assertIn("unavailable",self.say("agenda"))

    def test_media(self):
        for command in ("play","pause","skip"):
            self.say(command,query="media_player.attacker")
            self.assertEqual(self.calls[-1]["target"]["entity_id"],"media_player.study")

    def test_timer(self):
        self.assertIn("12:15",self.say("clock"))
        self.assertIn("Twenty",self.say("start"))
        self.states["timer.voice_dot_3"]="active"
        self.assertIn("already",self.say("start"))
        self.assertIn("5 minutes",self.say("remaining"))
        self.say("cancel")
        self.assertEqual([c["action"] for c in self.calls],["timer.start","timer.cancel"])

    def test_failure_and_success(self):
        self.states["input_boolean.voice_dot_3_cloud"]="on"
        self.assertIn("couldn't",self.say("question",query="Hello"))
        self.assertNotIn("conversation_id",self.calls[0]["data"])
        self.responses["result"]={"conversation_id":"abc","response":{"response_type":"action_done",
                                  "speech":{"plain":{"speech":"Hello again"}}}}
        self.states["input_text.voice_dot_3_session"]="abc"
        self.assertEqual(self.say("short"),"Hello again")
        self.assertEqual(self.calls[-2]["data"]["conversation_id"],"abc")
        self.disable=True
        self.assertIn("off",self.say("question",query="Now?"))
        self.assertEqual(self.calls[-1]["action"],"conversation.process")

    def test_laptop_answers_instead_of_an_agent(self):
        self.router=build(DEVICES,"laptop")["automation"][-1]
        self.assertIn("off",self.say("question",query="Hello"))
        self.states["input_boolean.voice_dot_3_cloud"]="on"
        self.assertIn("couldn't reach",self.say("why",query="ice float"))
        self.responses["chat"]={"status":200,"content":{"answer":"It is less dense."}}
        self.assertEqual(self.say("why",query="ice float"),"It is less dense.")
        self.assertEqual(self.calls[-1]["data"],{"room":ROOM,"phrase":"question Why does ice float"})
        self.assertEqual(self.say("short"),"It is less dense.")
        self.say("clear")
        self.assertIn({"room":ROOM,"phrase":"new chat"},[c.get("data") for c in self.calls])
        self.assertNotIn("conversation.process",[c["action"] for c in self.calls])

    def test_brief_only_shares_observation(self):
        self.assertIn("off",self.say("brief",query="demo"))
        self.assertEqual(self.calls,[])
        self.states["input_boolean.voice_dot_3_cloud"]="on"
        self.assertIn("couldn't",self.say("brief",query="demo"))
        self.responses["report"]={"status":200,"content":{"briefing":"Fix audio", "extra":"PRIVATE"}}
        self.responses["result"]={"conversation_id":"new","response":{"response_type":"action_done",
                                  "speech":{"plain":{"speech":"Claude summary"}}}}
        self.states["input_text.voice_dot_3_session"]="previous"
        self.assertEqual(self.say("brief",query="demo"),"Claude summary")
        data=self.calls[-2]["data"]
        self.assertEqual(data["agent_id"],AGENT)
        self.assertNotIn("conversation_id",data)
        self.assertIn("Fix audio",data["text"])
        self.assertNotIn("PRIVATE",str(data))
