"""Loopback services for Home Assistant: one listener per Echo, and project commands."""
import argparse
from contextlib import closing, ExitStack
import json
import os
import socketserver
import sqlite3
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from satellite.laptop import Laptop, Handover
from stock.desk import VoiceDesk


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


def route(laptop,store,room,config,phrase):
    """This computer first, then GitHub and cloud projects."""
    answer=laptop.handle(store,room,phrase)
    if isinstance(answer,Handover):
        phrase=str(answer)
    elif answer is not None:
        return {"answer":answer,"briefing":answer if phrase.startswith("brief me on ") else None}
    phrase=phrase.replace(" in the cloud to "," to ",1)
    if phrase.startswith("work on "):
        store.put("laptop",{})  # only one task can wait for a yes
    desk=VoiceDesk(store,room,config)
    return {"answer":desk.run(phrase),"briefing":desk.briefing}


class WakeServer(socketserver.ThreadingTCPServer):
    allow_reuse_address=True
    daemon_threads=True


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--model",required=True)
    parser.add_argument("--db",default="voice.sqlite")
    parser.add_argument("--config",required=True,help="Private JSON outside the repository")
    args=parser.parse_args()
    os.umask(0o077)
    config=json.loads(Path(args.config).read_text())
    from vosk import Model,KaldiRecognizer,SetLogLevel
    SetLogLevel(-1)
    model=Model(args.model)
    store=LocalStore(args.db,"wake")
    laptop=Laptop(config)

    def dispatch(room,phrase):
        if room not in config.get("rooms",[]):
            return "This room is not registered."
        return route(laptop,LocalStore(args.db,room),room,config,phrase)

    from satellite.continuous import start, spotter, NAMES
    with ExitStack() as stack, ThreadingHTTPServer(("127.0.0.1",10421),Commands) as http:
        http.dispatch=dispatch
        start(stack,config,lambda:KaldiRecognizer(model,16000),
              lambda:list(NAMES)+store.get("aliases",[]),WakeServer,read_event,frame,spotter(KaldiRecognizer,model))
        print("Listening and command services ready on loopback.",flush=True)
        http.serve_forever()


if __name__=="__main__":
    main()
