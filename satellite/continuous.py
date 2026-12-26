"""One loopback Wyoming wake + ASR endpoint per streaming satellite.

A small recognizer that knows only the names hears the wake word. The speech after
it goes to a full recognizer, which the wake connection hands to the ASR connection. No recordings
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
from stock.desk import DEFAULT_NAMES

HOME = "alexa"  # answered by Home Assistant, every other name by Claude
NAMES = (*DEFAULT_NAMES, HOME)
AUDIO = (16000, 2, 1)
RATE_BYTES = 32000
# Everyday sound-alikes. Without them the name spotter hears "cloud" as "claude".
DECOYS = ("cloud clouds close clothes clock clear claire clyde claws called could cord chord alex alexis "
          "relax electric lecture like allowed look hey okay lexi cool crude code collide").split()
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


def route(name, text):
    """Alexa is Home Assistant's own assistant. Every other name goes to Claude."""
    if name==HOME:
        text = " ".join(text.lower().strip(" .,!?").split())
        return text if len(text)<=400 else ""
    return command(text)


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


def grammar(names):
    """The only phrases the name spotter can hear, as Vosk grammar JSON."""
    phrases = [lead+name for name in names for lead in ("", "hey ", "okay ")]
    return json.dumps(phrases + [d for d in DECOYS if d not in names] + ["[unk]"])


def spotter(recognizer, model):
    """Return a factory for name spotters that report when each word ended."""
    def make(names):
        engine = recognizer(model, 16000, grammar(names))
        engine.SetWords(True)
        engine.SetPartialWords(True)
        return engine
    return make


def spotted(engine, final, names):
    """The name that opens the utterance and the second at which it ended."""
    result = json.loads(engine.Result() if final else engine.PartialResult())
    hit = split_wake(result.get("text" if final else "partial", ""), names)
    if hit:
        for word in result.get("result" if final else "partial_result", []):
            if word["word"]==hit[0]:
                return hit[0], word["end"]
    return None


class Handoff:
    def __init__(self, name, engine=None, ready="", tail=(), audio=None):
        self.name = name
        self.engine = engine
        self.ready = ready
        self.tail = tail
        self.audio = audio  # speech after a spotted name, still to be transcribed
        self.complete = threading.Event()
        self.closed = False


class Room:
    def __init__(self, model, port, factory, names, ttl=4, spot=None):
        self.spot = spot
        self.factory, self.names, self.ttl = factory, names, ttl
        self.label = f"echo_dot{MODELS[model]}_{port}"
        self.lock = threading.Lock()
        self.generation = 0
        self.pending = self.timer = None
        meta = {"name":self.label, "description":f"Dot {MODELS[model]} / Claude + Alexa / {port}",
                "attribution":{"name":"alexa-claude","url":"https://github.com/giisantes/alexa-claude"},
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


def spot(room,stream,found):
    """Wake on a spotted name, then transcribe only what follows it."""
    generation=room.reset()
    names=room.names()
    engine=room.spot(names)
    kept=deque()
    size=heard=0
    for kind,data,pcm in stream:
        if kind=="audio-stop":
            return False
        if kind!="audio-chunk":
            continue
        kept.append(audio(data,pcm))
        size+=len(pcm)
        heard+=len(pcm)
        while size>RATE_BYTES*2 or len(kept)>300:
            size-=len(kept.popleft())
        hit=spotted(engine,engine.AcceptWaveform(pcm),names)
        if hit:
            name,end=hit
            pcm=b"".join(kept)
            # Bytes after the name, on a sample boundary. The end can be a little ahead of the audio.
            after=min(max(heard-int(end*16000)*2,0),len(pcm))
            handoff=Handoff(name,tail=tuple(kept),audio=[pcm[-after:]] if after else [])
            if not room.offer(generation,handoff):
                return False
            found()
            # Speech sent before the client saw the detection would otherwise be lost.
            try:
                for kind,data,pcm in stream:
                    if kind=="audio-stop":
                        break
                    if kind=="audio-chunk" and not handoff.closed:
                        handoff.audio.append(audio(data,pcm))
            except OSError:
                pass
            handoff.complete.set()
            return True
    return False


def listen(room,handoff,stream):
    """Transcribe a request whose name was already cut away."""
    handoff.complete.wait(0.3)
    handoff.closed=True
    engine=room.factory()
    total=0

    def pieces():
        yield from handoff.audio
        # Some clients replay their own pre-roll. Skip a matching suffix once.
        sent=[*handoff.tail,*handoff.audio[1:]]
        replay=None
        for kind,data,pcm in stream:
            if kind=="audio-stop":
                return
            if kind!="audio-chunk":
                continue
            audio(data,pcm)
            if replay is None:
                replay=sent[sent.index(pcm):] if any(pcm) and pcm in sent else []
            if replay and pcm==replay[0]:
                replay=replay[1:]
                continue
            replay=[]
            yield pcm

    for pcm in pieces():
        total+=len(pcm)
        if total>RATE_BYTES*18:
            return ""
        if engine.AcceptWaveform(pcm):
            text=json.loads(engine.Result()).get("text","")
            if text:
                return route(handoff.name,text)
    return route(handoff.name,json.loads(engine.FinalResult()).get("text",""))


def detect(room,stream,found=lambda:None):
    if room.spot:
        return spot(room,stream,found)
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
                if not room.offer(generation,ticket):
                    return False
                found()
                return True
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
    if handoff.audio is not None:
        return listen(room,handoff,stream)
    if handoff.ready:
        return route(handoff.name,handoff.ready)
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
            # "claude" often firms up into "claudia". Only a change of assistant drops it.
            same=[n for n in room.names() if (n==HOME)==(handoff.name==HOME)]
            matched=split_wake(text,same)
            if not matched:
                return ""
            text=matched[1]
            continuing=False
        if text or kind=="audio-stop":
            return route(handoff.name,text)
    return ""


def serve(room,src,dst,read,frame):
    stream=events(src,read)
    for kind,data,_ in stream:
        if kind=="describe":
            dst.write(frame("info",room.info))
        elif kind=="detect":
            selected=data.get("names")
            def found():
                dst.write(frame("detection",{"name":room.label}))
                dst.flush()
            if (selected and room.label not in selected) or not detect(room,stream,found):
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


def start(stack,config,factory,names,server_class,read,frame,spot=None):
    class Client(socketserver.StreamRequestHandler):
        timeout=25
        def handle(self):
            try:
                serve(self.server.room,self.rfile,self.wfile,read,frame)
            except (ValueError,KeyError,TypeError,AttributeError,OSError):
                return

    for _,model,port in endpoints(config):
        server=stack.enter_context(server_class(("127.0.0.1",port),Client))
        server.room=Room(model,port,factory,names,spot=spot)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        stack.callback(server.room.reset)
        stack.callback(server.shutdown)
        print(f"Paired wake and speech service {server.room.label} on loopback {port}",flush=True)
