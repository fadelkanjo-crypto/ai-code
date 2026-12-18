"""AI Code local service state. Synthetic lab only; no production data."""
import contextlib
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat

FIXTURES={"citizen-a":("applicant","office-a"),"peer-a":("applicant","office-a"),
          "review-a":("reviewer","office-a"),"review-b":("reviewer","office-b")}
ZERO="0"*64
MAX_RECORDS=200
MAX_EVENTS=2500
FORMAT=6

class AuditFailure(Exception):
    pass

def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode("utf-8")

def regular_private(path):
    st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or stat.S_IMODE(st.st_mode)&0o077:
        raise AuditFailure("LAB_STATE_PERMISSIONS")
    return st

def file_key(state):
    p=Path(state)
    p.mkdir(mode=0o700,exist_ok=True)
    st=p.lstat()
    if not stat.S_ISDIR(st.st_mode) or stat.S_IMODE(st.st_mode)&0o077:
        raise AuditFailure("LAB_STATE_PERMISSIONS")
    db,key=p/"service.sqlite3",p/"audit.key"
    if db.exists() != key.exists():
        raise AuditFailure("LAB_STATE_INCOMPLETE")
    if db.exists():
        regular_private(db)
        if regular_private(key).st_size!=32: raise AuditFailure("LAB_KEY_SIZE")
        with key.open("rb") as f: return str(db),f.read(32),False
    if db.is_symlink() or key.is_symlink(): raise AuditFailure("LAB_STATE_PERMISSIONS")
    material=secrets.token_bytes(32)
    for path,b in ((key,material),(db,b"")):
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"wb") as f:
            f.write(b);f.flush();os.fsync(f.fileno())
    return str(db),material,True

class Store:
    def __init__(self,state=None,anchor=None):
        location,self.key,fresh=(":memory:",secrets.token_bytes(32),True) if state is None else file_key(state)
        self.db=sqlite3.connect(location,timeout=2,isolation_level=None,check_same_thread=False)
        self.db.row_factory=sqlite3.Row
        try:
            self.db.execute("PRAGMA trusted_schema=OFF")
            self.db.execute("PRAGMA synchronous=FULL")
            if fresh:
                self.db.executescript("""
                  BEGIN IMMEDIATE;
                  CREATE TABLE requests(id TEXT PRIMARY KEY, tenant TEXT NOT NULL, owner TEXT NOT NULL,
                    title TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('pending','approved')),
                    nonce TEXT NOT NULL, UNIQUE(tenant,owner,nonce));
                  CREATE TABLE audit(id INTEGER PRIMARY KEY, actor TEXT NOT NULL, action TEXT NOT NULL,
                    request_id TEXT NOT NULL, utc TEXT NOT NULL, record_hash TEXT NOT NULL,
                    prev TEXT NOT NULL, tag TEXT NOT NULL);
                  PRAGMA user_version=6;
                  COMMIT;
                """)
            elif self.db.execute("PRAGMA user_version").fetchone()[0]!=FORMAT:
                raise AuditFailure("LAB_STATE_VERSION")
            with self.transaction(False):
                self.verify(anchor)
        except Exception:
            self.db.close()
            raise

    @contextlib.contextmanager
    def transaction(self,write=True):
        self.db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    @staticmethod
    def digest(row):
        cols=("id","tenant","owner","title","state","nonce")
        return hashlib.sha256(canonical([row[c] for c in cols])).hexdigest()

    def tag(self,event):
        cols=("id","actor","action","request_id","utc","record_hash","prev")
        return hmac.digest(self.key,canonical([event[k] for k in cols]),"sha256").hex()

    def verify(self,anchor=None):
        try:
            return self.verify_rows(anchor)
        except (TypeError,ValueError) as e:
            raise AuditFailure("AUDIT_ENCODING") from e

    def verify_rows(self,anchor=None):
        previous=ZERO
        latest={}
        creators={}
        events=self.db.execute("SELECT * FROM audit ORDER BY id LIMIT ?",(MAX_EVENTS+1,)).fetchall()
        if len(events)>MAX_EVENTS: raise AuditFailure("AUDIT_LIMIT")
        for idx,event in enumerate(events,1):
            actor=FIXTURES.get(event["actor"])
            rid=event["request_id"]
            prior=latest.get(rid)
            action=event["action"]
            if not actor or event["id"]!=idx or event["prev"]!=previous or not hmac.compare_digest(self.tag(event),event["tag"]):
                raise AuditFailure("AUDIT_CHAIN")
            if action=="submitted" and actor[0]=="applicant" and prior is None:
                creators[rid]=(event["actor"],actor[1])
                latest[rid]=event
            elif action=="approved" and actor[0]=="reviewer" and prior is not None and prior["action"]=="submitted" and creators[rid][1]==actor[1]:
                latest[rid]=event
            elif action=="viewed" and prior is not None and creators[rid][1]==actor[1] and (actor[0]=="reviewer" or creators[rid][0]==event["actor"]) and hmac.compare_digest(prior["record_hash"],event["record_hash"]):
                pass
            else:
                raise AuditFailure("AUDIT_POLICY")
            previous=event["tag"]
        rows=self.db.execute("SELECT * FROM requests LIMIT ?",(MAX_RECORDS+1,)).fetchall()
        if len(rows)>MAX_RECORDS or set(latest)!={r["id"] for r in rows}:
            raise AuditFailure("AUDIT_RECORD_SET")
        for row in rows:
            last=latest[row["id"]]
            actor=FIXTURES[last["actor"]]
            owner=FIXTURES.get(row["owner"])
            if not owner or owner!=("applicant",row["tenant"]) or creators[row["id"]]!=(row["owner"],row["tenant"]) or actor[1]!=row["tenant"] or (
                last["action"]=="submitted" and row["owner"]!=last["actor"]
            ) or row["state"]!=("approved" if last["action"]=="approved" else "pending") or not hmac.compare_digest(self.digest(row),last["record_hash"]):
                raise AuditFailure("AUDIT_RECORD")
        if anchor is not None:
            if not isinstance(anchor,dict) or set(anchor)!={"version","events","head"} or anchor["version"]!=FORMAT or type(anchor["events"]) is not int:
                raise AuditFailure("AUDIT_CHECKPOINT")
            n=anchor["events"]
            head=anchor["head"]
            if not isinstance(head,str) or not re.fullmatch(r"[0-9a-f]{64}",head) or not 0<=n<=len(events):
                raise AuditFailure("AUDIT_CHECKPOINT")
            actual=events[n-1]["tag"] if n else ZERO
            if not hmac.compare_digest(actual,head): raise AuditFailure("AUDIT_CHECKPOINT")
        return {"version":FORMAT,"events":len(events),"head":previous}

    def checkpoint(self):
        with self.transaction(False): return self.verify()

    def append(self,who,action,rid):
        row=self.db.execute("SELECT * FROM requests WHERE id=?",(rid,)).fetchone()
        last=self.db.execute("SELECT id,tag FROM audit ORDER BY id DESC LIMIT 1").fetchone()
        if last and last["id"]>=MAX_EVENTS: raise AuditFailure("AUDIT_LIMIT")
        event={"id":last["id"]+1 if last else 1,"prev":last["tag"] if last else ZERO,
               "actor":who,"action":action,"request_id":rid,"record_hash":self.digest(row),
               "utc":datetime.now(timezone.utc).isoformat(timespec="seconds")}
        event["tag"]=self.tag(event)
        self.db.execute("INSERT INTO audit VALUES(:id,:actor,:action,:request_id,:utc,:record_hash,:prev,:tag)",event)

    def visible(self,who):
        role,tenant=FIXTURES[who]
        with self.transaction():
            self.verify()
            if role=="reviewer":
                rows=self.db.execute("SELECT id,title,state FROM requests WHERE tenant=? ORDER BY rowid DESC LIMIT 50",(tenant,)).fetchall()
            else:
                rows=self.db.execute("SELECT id,title,state FROM requests WHERE tenant=? AND owner=? ORDER BY rowid DESC LIMIT 50",(tenant,who)).fetchall()
            for row in rows:
                self.append(who,"viewed",row["id"])
            return rows

    def submit(self,who,title,nonce):
        role,tenant=FIXTURES[who]
        if role!="applicant": return 403
        if not re.fullmatch(r"[0-9a-f]{32}",nonce) or not 1<=len(title)<=120 or any(ord(c)<32 or 127<=ord(c)<160 for c in title): return 400
        with self.transaction():
            self.verify()
            old=self.db.execute("SELECT title FROM requests WHERE tenant=? AND owner=? AND nonce=?",(tenant,who,nonce)).fetchone()
            if old is not None: return 303 if old["title"]==title else 409
            if self.db.execute("SELECT count(*) FROM requests").fetchone()[0]>=MAX_RECORDS: return 409
            rid=secrets.token_hex(12)
            self.db.execute("INSERT INTO requests VALUES(?,?,?,?,?,?)",(rid,tenant,who,title,"pending",nonce))
            self.append(who,"submitted",rid)
        return 303

    def approve(self,who,rid):
        role,tenant=FIXTURES[who]
        if role!="reviewer": return 403
        with self.transaction():
            self.verify()
            old=self.db.execute("SELECT state FROM requests WHERE id=? AND tenant=?",(rid,tenant)).fetchone()
            if old is None: return 404
            if old["state"]=="approved": return 303
            changed=self.db.execute("UPDATE requests SET state='approved' WHERE id=? AND tenant=? AND state='pending'",(rid,tenant))
            if changed.rowcount!=1: return 409
            self.append(who,"approved",rid)
        return 303
