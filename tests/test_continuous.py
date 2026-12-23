"""Synthetic Wyoming event and recognizer tests, without hardware or live services."""
import io
import json
import unittest
from unittest.mock import patch
from satellite.bridge import frame, read_event
from satellite.continuous import Room, serve, endpoints, split_wake, command
from satellite.build import MODELS
from stock.desk import DEFAULT_NAMES, VoiceDesk, SessionStore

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
    def room(self,*engines,model="D9N29T",port=10430,names=lambda:DEFAULT_NAMES):
        stream=iter(engines)
        r=Room(model,port,lambda:next(stream),names)
        self.addCleanup(r.reset)
        return r

    def test_three_generations_two_names(self):
        for model in MODELS:
            for name in DEFAULT_NAMES:
                with self.subTest(model=model,name=name):
                    engine=Engine([(False,name+" what"),(True,name+" what is the latest on avenor")])
                    room=self.room(engine,model=model)
                    info=exchange(room,frame("describe"))[1]
                    self.assertEqual(info["wake"][0]["models"][0]["name"],room.label)
                    self.assertFalse(info["asr"][0]["requires_external_vad"])
                    self.assertEqual(wake(room,chunk(1)),"detection")
                    self.assertEqual(transcript(room,chunk(2)),"update on avenor")
                    self.assertEqual(engine.audio,[1,2])

    def test_no_false_trigger_in_middle(self):
        room=self.room(Engine([(False,"please ask jarvis"),(True,"a claude question")]))
        self.assertEqual(wake(room,chunk(1),chunk(2)),"not-detected")
        self.assertIsNone(split_wake("jarvison",DEFAULT_NAMES))

    def test_partial_revised_to_non_wake(self):
        room=self.room(Engine([(False,"claude"),(True,"cloud confirm work")]))
        wake(room,chunk(1))
        self.assertEqual(transcript(room,chunk(2)),"")

    def test_room_isolation_and_no_replay(self):
        a=self.room(Engine([(True,"jarvis work on demo to write tests")]))
        b=self.room(Engine([(True,"claude list projects")]),port=10431)
        wake(a,chunk(1))
        self.assertEqual(transcript(b),"")
        wake(b,chunk(1))
        self.assertEqual(transcript(a),"work on demo to write tests")
        self.assertEqual(transcript(a),"")
        self.assertEqual(transcript(b),"list projects")

    def test_name_alone_then_question(self):
        room=self.room(Engine([(True,"hey jarvis")]),Engine([(True,"what is a pointer")]))
        wake(room,chunk(1))
        self.assertEqual(transcript(room,chunk(2)),"question what is a pointer")

    def test_name_only_partial_then_question(self):
        room=self.room(Engine([(False,"jarvis"),(True,"jarvis"),(True,"confirm work")]))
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
        room=self.room(Engine([(True,"jarvis confirm work")]),Engine([(True,"no wake word")]))
        wake(room,chunk(1))
        with patch("satellite.continuous.time.monotonic",return_value=1e18):
            self.assertEqual(transcript(room),"")
        self.assertEqual(wake(room,chunk(2)),"not-detected")
        self.assertEqual(transcript(room),"")

    def test_duplicate_pre_roll(self):
        engine=Engine([(False,""),(False,"jarvis tell"),(True,"jarvis tell me more")])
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
                    self.assertRaises(ValueError,check,f,factory,"D9N29T",DEFAULT_NAMES)
                else:
                    self.assertEqual(check(f,factory,"D9N29T",DEFAULT_NAMES),"question what is a queue")

    def test_two_live_local_transport_connections(self):
        import socket
        import threading
        room=self.room(Engine([(False,"jarvis what"),(True,"jarvis what is recursion")]))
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
