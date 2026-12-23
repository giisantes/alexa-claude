"""One loopback Wyoming wake + ASR endpoint per streaming satellite.

The wake connection hands its recognizer to the ASR connection. No recordings
are written and a pending handoff expires after four seconds.
"""
import json
import re
import socketserver
import threading
import time
from collections import deque

from satellite.build import MODELS, COMMANDS
from satellite.commands import PHRASES

AUDIO = (16000, 2, 1)
RATE_BYTES = 32000
PATTERNS = tuple(
    re.compile(re.escape(pattern).replace(r"\{query\}", ".+").replace(r"\{value\}", ".+"))
    for group in list(COMMANDS.values()) + [v[0] for v in PHRASES.values()]
    for pattern in group
)


def split_wake(text, names):
    words = text.lower().replace(",", " ").strip(" .!?").split()
    if words and words[0] in ("hey", "okay", "ok"):
        words.pop(0)
    if not words or words[0] not in names:
        return None
    return words[0], " ".join(words[1:])


def command(text):
    """Keep controls deterministic. Other speech goes to the gated Claude route."""
    text = " ".join(text.lower().strip(" .,!?").split())
    if not text or len(text)>400:
        return ""
    for start in ("what's the latest on ", "what is the latest on ", "whats the latest on ",
                  "what s the latest on ", "give me an update on "):
        if text.startswith(start):
            return "update on " + text[len(start):]
    if any(p.fullmatch(text) for p in PATTERNS):
        return text
    return "question " + text


class Handoff:
    def __init__(self, name, engine=None, ready="", tail=()):
        self.name = name
        self.engine = engine
        self.ready = ready
        self.tail = tail


class Room:
    def __init__(self, model, port, factory, names, ttl=4):
        self.factory, self.names, self.ttl = factory, names, ttl
        self.label = f"jarvis_dot{MODELS[model]}_{port}"
        self.lock = threading.Lock()
        self.generation = 0
        self.pending = self.timer = None
        meta = {"name":self.label, "description":f"Dot {MODELS[model]} / Jarvis + Claude / {port}",
                "attribution":{"name":"Project Jarvis","url":"https://github.com/giisantes/alexa-claude"},
                "installed":True, "version":"1"}
        program = {**meta, "models":[{**meta,"languages":["en"]}]}
        self.info = {"wake":[program],"asr":[{**program,"requires_external_vad":False}]}

    def reset(self):
        with self.lock:
            self.generation += 1
            if self.timer:
                self.timer.cancel()
            self.timer = self.pending = None
            return self.generation

    def expire(self, generation):
        with self.lock:
            if self.generation==generation:
                self.pending = self.timer = None

    def offer(self, generation, handoff):
        with self.lock:
            if generation!=self.generation:
                return False
            self.pending = (time.monotonic()+self.ttl, handoff)
            self.timer = threading.Timer(self.ttl,self.expire,args=(generation,))
            self.timer.daemon = True
            self.timer.start()
            return True

    def take(self):
        with self.lock:
            current = self.pending
            self.pending = None
            if self.timer:
                self.timer.cancel()
                self.timer = None
            if current and current[0]>time.monotonic():
                return current[1]
            return None


def events(source, read):
    while True:
        event=read(source)
        if event is None:
            return
        yield event


def audio(data,pcm):
    if tuple(data.get(k) for k in ("rate","width","channels"))!=AUDIO or len(pcm)%2:
        raise ValueError("16 kHz mono signed 16-bit PCM required")
    return pcm


def detect(room,stream):
    generation=room.reset()
    engine=room.factory()
    tail=deque()
    size=0
    for kind,data,pcm in stream:
        if kind=="audio-stop":
            result=json.loads(engine.FinalResult()).get("text","")
            final=True
        elif kind=="audio-chunk":
            audio(data,pcm)
            tail.append(pcm)
            size+=len(pcm)
            while size>RATE_BYTES*2 or len(tail)>300:
                size-=len(tail.popleft())
            final=engine.AcceptWaveform(pcm)
            if final:
                result=json.loads(engine.Result()).get("text","")
            else:
                result=json.loads(engine.PartialResult()).get("partial","")
        else:
            continue
        if result:
            hit=split_wake(result,room.names())
            if hit:
                name, rest=hit
                ticket=Handoff(name, None if final else engine,
                               rest if final else "",tuple(tail))
                return room.offer(generation,ticket)
        if kind=="audio-stop":
            return False
        if final:
            tail.clear()
            size=0
    return False


def transcribe(room,stream):
    handoff=room.take()
    if handoff is None or handoff.name not in room.names():
        return ""
    if handoff.ready:
        return command(handoff.ready)
    continuing=handoff.engine is not None
    engine=handoff.engine if continuing else room.factory()
    # Some clients replay their own pre-roll. Skip a matching suffix once.
    tail=handoff.tail
    replay=None
    total=0
    for kind,data,pcm in stream:
        if kind=="audio-stop":
            final=True
            text=json.loads(engine.FinalResult()).get("text","")
        elif kind=="audio-chunk":
            audio(data,pcm)
            total+=len(pcm)
            if total>RATE_BYTES*18:
                return ""
            if replay is None:
                replay=()
                if pcm and any(pcm) and pcm in tail:
                    replay=tail[tail.index(pcm):]
            if replay and pcm==replay[0]:
                replay=replay[1:]
                continue
            replay=()
            final=engine.AcceptWaveform(pcm)
            if not final:
                continue
            text=json.loads(engine.Result()).get("text","")
        else:
            continue
        if not text and kind!="audio-stop":
            continue
        if continuing:
            matched=split_wake(text,[handoff.name])
            if not matched:
                return ""
            text=matched[1]
            continuing=False
        if text or kind=="audio-stop":
            return command(text)
    return ""


def serve(room,src,dst,read,frame):
    stream=events(src,read)
    for kind,data,_ in stream:
        if kind=="describe":
            dst.write(frame("info",room.info))
        elif kind=="detect":
            selected=data.get("names")
            if (not selected or room.label in selected) and detect(room,stream):
                dst.write(frame("detection",{"name":room.label}))
            else:
                dst.write(frame("not-detected"))
            return
        elif kind=="transcribe":
            message=transcribe(room,stream)
            dst.write(frame("transcript",{"text":message,"language":"en"}))
            return


def endpoints(config):
    rooms=set()
    ports=set()
    for row in config.get("continuous",[]):
        room,model,port=row["room"],row["model"],row["port"]
        if (room not in config.get("rooms",[]) or model not in MODELS or
                not re.fullmatch(r"assist_satellite\.[a-z0-9_]+",room) or
                type(port) is not int or not 10430<=port<=10499 or room in rooms or port in ports):
            raise ValueError("Check continuous room, model and unique loopback port (10430–10499)")
        rooms.add(room)
        ports.add(port)
        yield room,model,port


def start(stack,config,factory,names,server_class,read,frame):
    class Client(socketserver.StreamRequestHandler):
        timeout=25
        def handle(self):
            try:
                serve(self.server.room,self.rfile,self.wfile,read,frame)
            except (ValueError,KeyError,TypeError,AttributeError,OSError):
                return

    for _,model,port in endpoints(config):
        server=stack.enter_context(server_class(("127.0.0.1",port),Client))
        server.room=Room(model,port,factory,names)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        stack.callback(server.room.reset)
        stack.callback(server.shutdown)
        print(f"Paired wake and speech service {server.room.label} on loopback {port}",flush=True)
