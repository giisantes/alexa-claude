"""Synthetic Wyoming event and recognizer tests, without hardware or live services."""
import io
import json
import unittest
from unittest.mock import patch
from satellite.bridge import frame, read_event
from satellite.continuous import Room, serve, endpoints, split_wake, command, route, NAMES
from satellite.build import MODELS
from stock.desk import VoiceDesk, SessionStore

PCM={"rate":16000,"width":2,"channels":1}


def chunk(index,rate=16000):
    return (json.dumps({"type":"audio-chunk","data":{**PCM,"rate":rate},
                        "payload_length":320})+"\n").encode()+bytes([index])*320


class Engine:
    def __init__(self,results):
        self.results=iter(results)
        self.audio=[]

    def AcceptWaveform(self,pcm):
        self.audio.append(pcm[0])
        final,self.text=next(self.results)
        return final

    def PartialResult(self):
        return json.dumps({"partial":self.text})

    def Result(self):
        return json.dumps({"text":self.text})

    def FinalResult(self):
        return json.dumps({"text":""})


def exchange(room,wire):
    reply=io.BytesIO()
    serve(room,io.BytesIO(wire),reply,read_event,frame)
    reply.seek(0)
    kind,data,_=read_event(reply)
    return kind,data


def wake(room,*frames):
    return exchange(room,frame("detect",{"names":[room.label]})+frame("audio-start",PCM)+b"".join(frames)+frame("audio-stop"))[0]


def transcript(room,*frames):
    return exchange(room,frame("transcribe",{"language":"en"})+frame("audio-start",PCM)+b"".join(frames)+frame("audio-stop"))[1]["text"]


class Continuous(unittest.TestCase):
    def room(self,*engines,model="D9N29T",port=10430,names=lambda:NAMES):
        stream=iter(engines)
        r=Room(model,port,lambda:next(stream),names)
        self.addCleanup(r.reset)
        return r

    def test_every_echo_and_both_names(self):
        for model in MODELS:
            for name in NAMES:
                with self.subTest(model=model,name=name):
                    engine=Engine([(False,name+" what"),(True,name+" what is the latest on avenor")])
                    room=self.room(engine,model=model)
                    info=exchange(room,frame("describe"))[1]
                    self.assertEqual(info["wake"][0]["models"][0]["name"],room.label)
                    self.assertFalse(info["asr"][0]["requires_external_vad"])
                    self.assertEqual(wake(room,chunk(1)),"detection")
                    self.assertEqual(transcript(room,chunk(2)),"update on avenor" if name!="alexa" else "what is the latest on avenor")
                    self.assertEqual(engine.audio,[1,2])

    def test_no_false_trigger_in_middle(self):
        room=self.room(Engine([(False,"please ask claude"),(True,"a claude question")]))
        self.assertEqual(wake(room,chunk(1),chunk(2)),"not-detected")
        self.assertIsNone(split_wake("claudette",NAMES))

    def test_partial_revised_to_non_wake(self):
        room=self.room(Engine([(False,"claude"),(True,"cloud confirm work")]))
        wake(room,chunk(1))
        self.assertEqual(transcript(room,chunk(2)),"")

    def test_room_isolation_and_no_replay(self):
        a=self.room(Engine([(True,"claude work on demo to write tests")]))
        b=self.room(Engine([(True,"claude list projects")]),port=10431)
        wake(a,chunk(1))
        self.assertEqual(transcript(b),"")
        wake(b,chunk(1))
        self.assertEqual(transcript(a),"work on demo to write tests")
        self.assertEqual(transcript(a),"")
        self.assertEqual(transcript(b),"list projects")

    def test_name_alone_then_question(self):
        room=self.room(Engine([(True,"hey claude")]),Engine([(True,"what is a pointer")]))
        wake(room,chunk(1))
        self.assertEqual(transcript(room,chunk(2)),"question what is a pointer")

    def test_name_only_partial_then_question(self):
        room=self.room(Engine([(False,"claude"),(True,"claude"),(True,"confirm work")]))
        wake(room,chunk(1))
        self.assertEqual(transcript(room,chunk(2),chunk(3)),"confirm work")

    def test_spoken_alias(self):
        desk=VoiceDesk(SessionStore(),"",{})
        room=self.room(Engine([(True,"claude add name nova")]),Engine([(True,"hey nova explain python")]),
                       Engine([(True,"nova confirm work")]),names=desk.names)
        wake(room,chunk(1))
        desk.run(transcript(room))
        wake(room,chunk(2))
        self.assertEqual(transcript(room),"explain python")
        wake(room,chunk(3))
        desk.run("remove name nova")
        self.assertEqual(transcript(room),"")

    def test_expiry_and_restart(self):
        room=self.room(Engine([(True,"claude confirm work")]),Engine([(True,"no wake word")]))
        wake(room,chunk(1))
        with patch("satellite.continuous.time.monotonic",return_value=1e18):
            self.assertEqual(transcript(room),"")
        self.assertEqual(wake(room,chunk(2)),"not-detected")
        self.assertEqual(transcript(room),"")

    def test_duplicate_pre_roll(self):
        engine=Engine([(False,""),(False,"claude tell"),(True,"claude tell me more")])
        room=self.room(engine)
        wake(room,chunk(1),chunk(2))
        self.assertEqual(transcript(room,chunk(1),chunk(2),chunk(3)),"question tell me more")
        self.assertEqual(engine.audio,[1,2,3])

    def test_wrong_rate(self):
        with self.assertRaises(ValueError):
            wake(self.room(Engine([])),chunk(1,48000))

    def test_reject_ambiguous_configuration(self):
        row={"room":"assist_satellite.study","model":"D9N29T","port":10430}
        for invalid in [row,{**row,"port":10421},{**row,"model":"unknown"},{**row,"room":"other"}]:
            with self.assertRaises(ValueError):
                list(endpoints({"rooms":[row["room"]],"continuous":[row,invalid]}))

    def test_alexa_goes_to_home_assistant(self):
        said="turn off the kitchen lights"
        for name,expected in (("alexa",said),("hey alexa",said),("claude","question "+said),("hey claude","question "+said)):
            with self.subTest(name=name):
                room=self.room(Engine([(True,name+" "+said)]))
                self.assertEqual(wake(room,chunk(1)),"detection")
                self.assertEqual(transcript(room),expected)
        # The same when the name is said alone and the request follows
        room=self.room(Engine([(True,"alexa")]),Engine([(True,said)]))
        wake(room,chunk(1))
        self.assertEqual(transcript(room,chunk(2)),said)

    def test_names_do_not_swap_midway(self):
        room=self.room(Engine([(False,"alexa"),(True,"claude turn it off")]))
        wake(room,chunk(1))
        self.assertEqual(transcript(room,chunk(2)),"")

    def test_claude_can_firm_up_into_claudia(self):
        room=self.room(Engine([(False,"claude"),(True,"claudia what is a queue")]))
        wake(room,chunk(1))
        self.assertEqual(transcript(room,chunk(2)),"question what is a queue")

    def test_spotted_name_is_left_out_of_the_transcript(self):
        class Spotter(Engine):
            def Result(self):
                raise AssertionError("not final")
            def PartialResult(self):
                return json.dumps({"partial":self.text,"partial_result":[{"word":self.text,"end":0.015}]})
        for name,expected in (("claudia","question what is a queue"),("alexa","what is a queue")):
            fed=[]
            full=Engine([(False,""),(False,""),(True,"what is a queue")])
            accept=full.AcceptWaveform
            full.AcceptWaveform=lambda pcm:(fed.append(pcm),accept(pcm))[1]
            room=self.room(full)
            room.spot=lambda names:Spotter([(False,"[unk]"),(False,name)])
            # The third chunk was already on its way when the name was spotted
            self.assertEqual(wake(room,chunk(1),chunk(2),chunk(3)),"detection")
            # A client that repeats it must not have it transcribed twice
            self.assertEqual(transcript(room,chunk(3),chunk(4)),expected)
            # Two 10 ms chunks heard, the name ended at 15 ms: 5 ms of the second go on
            self.assertEqual(fed,[bytes([2])*160,bytes([3])*320,bytes([4])*320])

    def test_grammar_never_rules_out_a_saved_name(self):
        from satellite.continuous import grammar
        words=json.loads(grammar(["claude","clyde"]))
        self.assertEqual(words.count("clyde"),1)
        self.assertIn("hey clyde",words)
        self.assertEqual(words[-1],"[unk]")

    def test_added_names_reach_claude(self):
        self.assertEqual(route("nova","what is a stack"),"question what is a stack")
        self.assertEqual(route("alexa","What is a stack?"),"what is a stack")
        self.assertEqual(route("alexa","a"*401),"")

    def test_deterministic_controls(self):
        for cmd in ("add name nova","confirm work","cancel task","progress on demo",
                    "brief me on demo","read my agenda","start focus mode","list names"):
            self.assertEqual(command(cmd),cmd)
        self.assertEqual(command("could you please confirm work"),"question could you please confirm work")

    def test_wav_replay(self):
        import wave
        from satellite.check_wake import check
        for rate in (8000,16000):
            memory=io.BytesIO()
            with wave.open(memory,"wb") as f:
                f.setparams((1,2,rate,0,"NONE","NONE"))
                f.writeframes(b"1"*2560+b"2"*2560)
            memory.seek(0)
            factory=lambda:Engine([(False,"claude"),(True,"claude what is a queue")])
            with wave.open(memory,"rb") as f:
                if rate==8000:
                    self.assertRaises(ValueError,check,f,factory,"D9N29T",NAMES)
                else:
                    self.assertEqual(check(f,factory,"D9N29T",NAMES),"question what is a queue")

    def test_two_live_local_transport_connections(self):
        import socket
        import threading
        room=self.room(Engine([(False,"claude what"),(True,"claude what is recursion")]))
        def over_socket(wire):
            client,server=socket.socketpair()
            with client,server:
                server.settimeout(2)
                client.settimeout(2)
                with server.makefile("rb") as src,server.makefile("wb",buffering=0) as dst:
                    worker=threading.Thread(target=serve,args=(room,src,dst,read_event,frame))
                    worker.start()
                    client.sendall(wire)
                    with client.makefile("rb") as f:
                        answer=read_event(f)
                    worker.join(2)
                    self.assertFalse(worker.is_alive())
                    return answer
        self.assertEqual(over_socket(frame("detect")+chunk(7))[0],"detection")
        self.assertEqual(over_socket(frame("transcribe")+chunk(8))[1]["text"],"question what is recursion")
