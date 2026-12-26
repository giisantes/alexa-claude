"""Generate the optional, separate HA package for the loopback voice bridge."""
import json
from satellite.build import guard,say

PHRASES={
    "add": (["add name {value}","add wake word {value}"],"add name "),
    "remove": (["remove name {value}","remove wake word {value}"],"remove name "),
    "names": (["list names","list wake names"],"list names"),
    "update": (["update on {value}","get an update on {value}"],"update on "),
    "progress": (["progress on {value}"],"progress on "),
    "projects": (["list projects"],"list projects"),
    "work": (["work on {value}"],"work on "),
    "carry": (["carry on with {value}"],"carry on with "),
    "open": (["open chat"],"open chat"),
    "opened": (["open chat on {value}"],"open chat on "),
    "fresh": (["new chat","start a new chat"],"new chat"),
    "confirm": (["confirm work"],"confirm work"),
    "cancel": (["cancel task"],"cancel task"),
}


def package():
    # Starting Claude Code takes a few seconds, and an answer can take most of a minute
    return {"rest_command":{"voice_desk":{
        "url":"http://127.0.0.1:10421/command","method":"post","content_type":"application/json",
        "timeout":60,"payload":"{{ dict(room=room, phrase=phrase) | to_json }}"}},
        "automation":[{"id":"voice_desk","alias":"Voice / Names and project commands",
            "mode":"parallel","max":4,
            "triggers":[{"trigger":"conversation","id":k,"command":v[0]} for k,v in PHRASES.items()],
            "actions":[
                {"variables":{"prefixes":{k:v[1] for k,v in PHRASES.items()},
                              "source":"{{ trigger.satellite_id | default('',true) }}"}},
                guard("{{ not source }}","No satellite identified."),
                guard("{{ trigger.id in ['work','carry','open','opened','fresh','confirm','progress','update','projects'] and "
                      "not is_state('input_boolean.voice_' ~ source.split('.')[-1] ~ '_cloud', 'on') }}",
                      "Cloud access is off for this Dot."),
                {"action":"rest_command.voice_desk","continue_on_error":True,
                 "data":{"room":"{{ source }}","phrase":"{{ prefixes[trigger.id] ~ (trigger.slots | default({})).get('value','') }}"},
                 "response_variable":"desk"},
                guard("{{ desk is not defined or desk.status != 200 or desk.content is not mapping or not desk.content.answer | default('') }}",
                      "Voice service unavailable. Check Claude Code before repeating work."),
                say("{{ desk.content.answer }}")]}]}


if __name__=="__main__":
    print(json.dumps(package(),indent=2))
