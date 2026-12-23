"""Optional loopback Wyoming wake service and Assist command endpoint."""
import argparse
from contextlib import closing, ExitStack
import json
import os
import socketserver
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from stock.desk import VoiceDesk, DEFAULT_NAMES

MODEL = "jarvis_names"
ATTR = {"name":"Project Jarvis","url":"https://github.com/giisantes/alexa-claude"}
META = {"name":MODEL,"description":"Jarvis, Claude and saved names","installed":True,
        "attribution":ATTR,"version":"1"}
INFO = {"wake":[{**META,"models":[{**META,"languages":["en"]}]}]}


class LocalStore:
    def __init__(self,db,room):
        self.db,self.room=db,room
        with closing(sqlite3.connect(db)) as conn, conn:
            conn.execute("create table if not exists desk (k text primary key, data text)")
            for key,raw in conn.execute("select k,data from desk where k like '%:pending'").fetchall():
                if json.loads(raw).get("created",0)+60 < time.time():
                    conn.execute("delete from desk where k=? and data=?",(key,raw))

    def key(self,k):
        return "aliases" if k=="aliases" else self.room+":"+k

    def get(self,k,default):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            row=conn.execute("select data from desk where k=?",(self.key(k),)).fetchone()
        return json.loads(row[0]) if row else default

    def put(self,k,value):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("insert or replace into desk values (?,?)",(self.key(k),json.dumps(value,sort_keys=True)))

    def consume(self,k,value):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            return conn.execute("delete from desk where k=? and data=?",
                                (self.key(k),json.dumps(value,sort_keys=True))).rowcount==1


def frame(kind,data=None):
    return (json.dumps({"type":kind,"data":data or {}})+"\n").encode()


def read_event(f):
    line=f.readline(8193)
    if not line:
        return None
    if len(line)>8192:
        raise ValueError("Oversized header")
    header=json.loads(line)
    data=header.get("data") or {}
    parts=[]
    for field,limit in [("data_length",16384),("payload_length",128000)]:
        size=header.get(field) or 0
        if type(size) is not int or not 0<=size<=limit:
            raise ValueError("Invalid event size")
        part=f.read(size)
        if len(part)!=size:
            raise ValueError("Truncated event")
        parts.append(part)
    if parts[0]:
        data.update(json.loads(parts[0]))
    return header["type"],data,parts[1]


def heard(text,names):
    # Require the name as its own utterance. Wait for acknowledgement before speaking.
    words=text.lower().split()
    if words and words[0] in ("hey","okay"):
        words=words[1:]
    return len(words)==1 and words[0] in names


def serve_stream(src,dst,recognizer,names):
    engine=None
    while True:
        event=read_event(src)
        if event is None:
            return
        kind,data,pcm=event
        if kind=="describe":
            dst.write(frame("info",INFO))
        elif kind=="detect":
            if data.get("names") and MODEL not in data["names"]:
                dst.write(frame("not-detected"))
                return
            engine=recognizer()
        elif kind=="audio-chunk" and engine is not None:
            if (data.get("rate"),data.get("width"),data.get("channels"))!=(16000,2,1) or len(pcm)%2:
                dst.write(frame("not-detected"))
                return
            if engine.AcceptWaveform(pcm) and heard(json.loads(engine.Result()).get("text",""),names()):
                dst.write(frame("detection",{"name":MODEL}))
                return
        elif kind=="audio-stop":
            hit=engine is not None and heard(json.loads(engine.FinalResult()).get("text",""),names())
            dst.write(frame("detection",{"name":MODEL}) if hit else frame("not-detected"))
            return


class Wake(socketserver.StreamRequestHandler):
    timeout=60
    def handle(self):
        try:
            serve_stream(self.rfile,self.wfile,self.server.engine,self.server.names)
        except (ValueError,KeyError,OSError,TypeError,AttributeError):
            return


class Commands(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        try:
            size=int(self.headers.get("Content-Length","0"))
            if (self.path!="/command" or not 0<size<=4096 or self.headers.get("Origin")
                    or self.headers.get_content_type()!="application/json"
                    or self.headers.get("Host")!="127.0.0.1:10421"):
                return self.send_error(400)
            payload=json.loads(self.rfile.read(size))
            result=self.server.dispatch(payload["room"],payload["phrase"])
        except Exception:
            result="Command unconfirmed. Check Claude Code before submitting again."
        body=json.dumps(result if isinstance(result,dict) else {"answer":result}).encode()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class WakeServer(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",required=True)
    parser.add_argument("--db",default="jarvis-local.sqlite")
    parser.add_argument("--config",required=True,help="Private JSON outside the repository")
    args=parser.parse_args()
    os.umask(0o077)
    config=json.loads(Path(args.config).read_text())
    from vosk import Model,KaldiRecognizer,SetLogLevel
    SetLogLevel(-1)
    model=Model(args.model)
    store=LocalStore(args.db,"wake")

    def dispatch(room,phrase):
        if room not in config.get("rooms",[]):
            return "This room is not registered."
        desk=VoiceDesk(LocalStore(args.db,room),room,config)
        answer=desk.run(phrase)
        return {"answer":answer,"briefing":desk.briefing}

    from satellite.continuous import start
    with ExitStack() as stack, WakeServer(("127.0.0.1",10420),Wake) as wake, ThreadingHTTPServer(("127.0.0.1",10421),Commands) as http:
        wake.engine=lambda:KaldiRecognizer(model,16000)
        wake.names=lambda:list(DEFAULT_NAMES)+store.get("aliases",[])
        http.dispatch=dispatch
        start(stack,config,wake.engine,wake.names,WakeServer,read_event,frame)
        threading.Thread(target=http.serve_forever,daemon=True).start()
        print("Wake and command services ready on loopback.",flush=True)
        try:
            wake.serve_forever()
        finally:
            http.shutdown()


if __name__=="__main__":
    main()
