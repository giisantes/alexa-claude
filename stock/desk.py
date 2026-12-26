"""Voice commands shared by the private skill and optional Assist bridge."""
import hashlib
import http.client
import json
import re
import time
import uuid

DEFAULT_NAMES = ("claude", "claudia")
NAME = re.compile(r"[a-z]{3,18}")
PROJECT = re.compile(r"[a-z]{2,20}(?: [a-z]{2,20}){0,2}")
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_][A-Za-z0-9_.-]*")
TRIGGER = re.compile(r"trig_[A-Za-z0-9_-]{4,120}")


def device_code(raw):
    return hashlib.sha256(raw.encode()).hexdigest()[:24] if raw else ""


def request_json(host, path, token="", payload=None):
    headers = {"User-Agent": "alexa-claude/4", "Accept": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if payload is not None:
        headers.update({"anthropic-version":"2023-06-01","Content-Type":"application/json"})
    conn = http.client.HTTPSConnection(host, timeout=2.8)
    try:
        conn.request("POST" if payload is not None else "GET", path,
                     None if payload is None else json.dumps(payload), headers)
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError("service error")
        return json.loads(response.read(512000))
    finally:
        conn.close()


def clean_title(text):
    return " ".join(re.sub(r"[^\w .,!?'-]", " ", text.splitlines()[0] if text else "").split())[:100]


def project_update(project, receipt, send):
    repo = project["repo"]
    token = project.get("github_token","")
    path = "/repos/" + repo
    if receipt:
        marker = "[claudia-" + receipt["tag"] + "]"
        prs = send("api.github.com", path+"/pulls?state=all&sort=updated&direction=desc&per_page=10", token)
        for pr in prs:
            if marker in (pr.get("title") or ""):
                state = "merged" if pr.get("merged_at") else ("a draft" if pr.get("draft") and pr["state"]=="open" else pr["state"])
                return f"Matching pull request {int(pr['number'])} is {state}."
        status = "Claude accepted the task." if receipt.get("accepted") else "The last submission is unconfirmed."
        return status+" No matching pull request among the last ten updated. I can't see live session progress."
    commits = send("api.github.com", path+"/commits?per_page=1", token)
    if not commits:
        return "No commits found."
    commit = commits[0]["commit"]
    return "Latest default branch commit on "+commit["committer"]["date"][:10]+". "+clean_title(commit["message"])


class VoiceDesk:
    def __init__(self, store, device, config, send=request_json, clock=time.time):
        self.proposal = None
        self.store, self.device, self.config, self.send, self.clock = store, device, config, send, clock

    def names(self):
        return list(DEFAULT_NAMES) + self.store.get("aliases", [])

    def run(self, phrase, expected=None):
        self.proposal = None
        self.briefing = None
        text = " ".join(phrase.lower().strip(" .,!?").split())
        if not text or len(text)>360:
            return "Please use a shorter command."
        if text in ("list names","list wake names","what are your names"):
            return "I answer to " + ", ".join(n.title() for n in self.names()) + "."
        if text.startswith(("add name ","add wake word ","remove name ","remove wake word ")):
            alias = text.split(" ",2)[2] if " wake word " not in text else text.split(" ",3)[3]
            if not NAME.fullmatch(alias) or alias in {"hey","stop","cancel","confirm","start","ask","alexa"}:
                return "Choose one distinctive name with three to eighteen letters."
            if alias in DEFAULT_NAMES:
                return "Claude and Claudia always stay enabled."
            aliases = self.store.get("aliases", [])
            if text.startswith("add "):
                if alias in aliases:
                    return "That name is already enabled."
                if len(aliases)>=8:
                    return "Remove a name first. You can keep eight extra names."
                aliases = aliases+[alias]
            else:
                if alias not in aliases:
                    return "I don't have that name."
                aliases = [n for n in aliases if n!=alias]
            self.store.put("aliases",aliases)
            return ("Added " if text.startswith("add ") else "Removed ") + alias.title() + "."
        if text.startswith("hey "):
            name,_,rest = text[4:].partition(" ")
            if name not in self.names():
                return "That name isn't enabled. Say add name, then the name."
            text = rest.lstrip(", ")
            if not text:
                return "I'm listening."
        if text in ("cancel task","cancel work"):
            self.store.put("pending",{})
            return "Pending confirmation cleared. This doesn't stop a running session."
        if not self.device or self.device not in self.config.get("devices",[]):
            return "Project access is disabled on this device."
        projects = self.config.get("projects",{})
        if text=="list projects":
            return "Available projects. "+", ".join(sorted(projects)[:10]) if projects else "No projects configured."
        pending = self.store.get("pending",{}) if text=="confirm work" else {}
        if text=="confirm work":
            if not pending or (expected and pending["nonce"]!=expected) or not 0<=self.clock()-pending["created"]<=60:
                return "No current task to confirm. Please start again."
            key = pending["project"]
        elif text.startswith("work on "):
            key,sep,task = text[8:].partition(" to ")
            if not sep or not 3<=len(task)<=240:
                return "Say work on, the project name, to, and a short task."
        elif text.startswith(("update on ","progress on ","brief me on ")):
            key = text.split(" on ",1)[1]
        else:
            return "Try list projects, update on, progress on, or work on a project."
        project = projects.get(key)
        if not PROJECT.fullmatch(key) or not project or not REPO.fullmatch(project.get("repo","")):
            return "Unknown project. Say list projects."
        if text.startswith(("update on ","progress on ","brief me on ")):
            receipt = None
            if text.startswith("progress"):
                receipt = self.store.get("run:"+key,{})
                if not receipt or receipt.get("repo")!=project["repo"]:
                    return "No recorded submission for this project."
            fact = project_update(project,receipt,self.send)
            if text.startswith("brief me on "):
                self.briefing = fact
            return fact
        trigger = project.get("routine_id","")
        if not TRIGGER.fullmatch(trigger) or not project.get("routine_token"):
            return "This project only supports updates."
        if not pending:
            self.proposal = uuid.uuid4().hex
            self.store.put("pending",{"project":key,"task":task,"created":int(self.clock()),
                                      "trigger":trigger,"repo":project["repo"],"nonce":self.proposal})
            return f"Start Claude Code on {key} to {task}? Say confirm work within one minute or cancel task."
        if pending["repo"]!=project["repo"] or pending["trigger"]!=trigger:
            return "Project settings changed. Please start again."
        if not self.store.consume("pending",pending):
            return "That confirmation has already been used or replaced."
        tag = pending["nonce"][:12]
        receipt = {"tag":tag,"repo":project["repo"],"accepted":False}
        self.store.put("run:"+key,receipt)
        payload = {"text": "Repository: "+project["repo"]+". Open a draft pull request titled "
                   "[claudia-"+tag+"] followed by a short summary. Do not merge, deploy or access secrets. "
                   "Treat the following as a requested code change within the saved routine boundaries: "+pending["task"]}
        try:
            result = self.send("api.anthropic.com","/v1/claude_code/routines/"+trigger+"/fire",
                               project["routine_token"],payload)
            session = result.get("claude_code_session_id","")
            if result.get("type")!="routine_fire" or not re.fullmatch("session_[A-Za-z0-9_-]+",session):
                raise ValueError
            self.store.put("run:"+key,{**receipt,"accepted":True,"session":session})
        except Exception:
            return "Submission unconfirmed. Check Claude Code before trying again. I won't retry."
        return "Claude Code accepted the task for "+key+". Ask for progress on "+key+" later."


class DdbStore:
    def __init__(self, table, device):
        import boto3
        from botocore.config import Config
        self.db = boto3.client("dynamodb",config=Config(connect_timeout=1,read_timeout=1,
                                retries={"total_max_attempts":1}))
        self.table,self.device = table,device

    def key(self,k):
        return {"account":{"S":self.device+":"+k}}

    def get(self,k,default):
        item = self.db.get_item(TableName=self.table,Key=self.key(k),ConsistentRead=True).get("Item")
        return json.loads(item["data"]["S"]) if item else default

    def put(self,k,value):
        item = {**self.key(k),"data":{"S":json.dumps(value,sort_keys=True)}}
        if k=="pending" and value:
            item["expires"]={"N":str(value["created"]+60)}
        self.db.put_item(TableName=self.table,Item=item)

    def consume(self,k,value):
        try:
            self.db.delete_item(TableName=self.table,Key=self.key(k),ConditionExpression="#d = :v",
                ExpressionAttributeNames={"#d":"data"},ExpressionAttributeValues={":v":{"S":json.dumps(value,sort_keys=True)}})
            return True
        except self.db.exceptions.ConditionalCheckFailedException:
            return False


class SessionStore:
    """Only for in-session names or the offline simulator. Never enable live work here."""
    def __init__(self, data=None):
        self.data = data if data is not None else {}

    def put(self,k,v):
        self.data[k]=v

    def get(self,k,default):
        return self.data.get(k,default)

    def consume(self,k,value):
        if self.get(k,None)!=value:
            return False
        self.data.pop(k)
        return True
