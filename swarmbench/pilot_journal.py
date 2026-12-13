"""Local durable pilot rehearsal ledger. No hardware admission or billing.

Hash chaining detects ordinary corruption and inconsistent replay, not a rewrite
by an attacker with access to the database and all of its checkpoints.
"""
import hashlib
import json
import math
import sqlite3
from pathlib import Path
from .gates import DOMAINS, finite, ident, require
from .swarm_link import canonical

SCOPE="synthetic_host_loopback"
ZERO="0"*64
FIELDS=set("scope case_id domain fault sent_datagrams received_datagrams received_bytes transport_missing intentionally_withheld expected_accepted accepted_observations host_round_ms audio_policy native_alert pass".split())

def record(row):
    require(type(row) is dict and FIELDS<=set(row),"missing evidence fields")
    r={k:row[k] for k in FIELDS}
    require(r["scope"]==SCOPE and ident(r["case_id"]) and ident(r["fault"]) and r["domain"] in DOMAINS,"scope")
    for k in ("sent_datagrams","received_datagrams","received_bytes","transport_missing","intentionally_withheld","expected_accepted","accepted_observations"):
        require(type(r[k]) is int and 0<=r[k]<=2**31-1,"invalid count")
    require(r["received_datagrams"]<=r["sent_datagrams"] and r["transport_missing"]==r["sent_datagrams"]-r["received_datagrams"],"transport accounting")
    require(r["accepted_observations"]<=r["received_datagrams"],"observation accounting")
    require(finite(r["host_round_ms"],0,15000) and r["audio_policy"] in ("NORMAL","DUCK","MUTE"),"state")
    require(type(r["native_alert"]) is bool and type(r["pass"]) is bool,"flags")
    require(not r["pass"] or (r["expected_accepted"]==r["accepted_observations"] and not r["transport_missing"] and
                               (not r["native_alert"] or r["audio_policy"]=="MUTE")),"false pass")
    return r

def digest(prev,run_id,payload):
    return hashlib.sha256(canonical({"previous":prev,"run_id":run_id,"record":json.loads(payload)})).hexdigest()

class Journal:
    def __init__(self,path):
        self.db=sqlite3.connect(path,timeout=10,isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS evidence (
            seq INTEGER PRIMARY KEY, run_id TEXT NOT NULL, case_id TEXT NOT NULL,
            payload TEXT NOT NULL, previous TEXT NOT NULL, digest TEXT NOT NULL,
            UNIQUE(run_id,case_id))""")

    def close(self):
        self.db.close()

    def __enter__(self): return self
    def __exit__(self,*args): self.close()

    def _verified(self):
        prev=ZERO;expected=1;rows=[]
        for seq,run_id,case_id,payload,previous,tag in self.db.execute(
                "SELECT seq,run_id,case_id,payload,previous,digest FROM evidence ORDER BY seq"):
            r=record(json.loads(payload))
            require(seq==expected and ident(run_id) and r["case_id"]==case_id and
                    previous==prev and payload==canonical(r).decode("ascii") and tag==digest(prev,run_id,payload),
                    "journal integrity")
            rows.append((run_id,r));prev=tag;expected+=1
        return rows,prev

    def append(self,run_id,row):
        require(ident(run_id),"run identity")
        r=record(row);payload=canonical(r).decode("ascii")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            rows,head=self._verified()
            old=self.db.execute("SELECT payload FROM evidence WHERE run_id=? AND case_id=?",(run_id,r["case_id"])).fetchone()
            if old is not None:
                require(old[0]==payload,"conflicting evidence replay")
                self.db.execute("COMMIT")
                return "IDEMPOTENT"
            tag=digest(head,run_id,payload)
            self.db.execute("INSERT INTO evidence VALUES(?,?,?,?,?,?)",(len(rows)+1,run_id,r["case_id"],payload,head,tag))
            self.db.execute("COMMIT")
            return "APPENDED"
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def summary(self,run_id):
        rows,head=self._verified()
        selected=[r for rid,r in rows if rid==run_id]
        require(bool(selected),"empty run")
        result={}
        for domain in DOMAINS:
            subset=[r for r in selected if r["domain"]==domain]
            require(bool(subset),"missing domain")
            total=lambda key:sum(r[key] for r in subset)
            times=sorted(r["host_round_ms"] for r in subset)
            planned=total("sent_datagrams")+total("intentionally_withheld")
            result[domain]={"cases":len(subset),"failed":sum(not r["pass"] for r in subset),
                            "planned_datagrams_including_faults":planned,"sent_datagrams":total("sent_datagrams"),
                            "received_datagrams":total("received_datagrams"),"received_bytes":total("received_bytes"),
                            "host_round_p95_ms":times[math.ceil(.95*len(times))-1],
                            "unexpected_transport_missing":total("transport_missing"),
                            "native_alert_mismatches":sum(r["native_alert"] and r["audio_policy"]!="MUTE" for r in subset)}
        return {"scope":SCOPE,"run_id":run_id,"records":len(selected),"verified_journal_head":head,
                "domains":result,"limitations":"Synthetic traffic; host round includes process startup, not RF latency. Local hash chain is not signed or anchored.",
                "commercial_metrics":{"paid_customers":None,"revenue":None,"cost_per_node_hour":None,"production_slo":None},
                "physical_pilot_admission":"BLOCKED"}

    def checkpoint(self):
        self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
