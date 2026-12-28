#!/usr/bin/env python3
"""Read-only deterministic decision aid: no dispatch, permissions, or schedule changes."""
import argparse
import hashlib
import json
from pathlib import PurePosixPath
import re
import sys

def need(ok,message):
    if not ok: raise ValueError(message)

def obj(v,keys):
    need(isinstance(v,dict) and set(v)==set(keys),"missing or extra fields")

def identifier(v):
    return isinstance(v,str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}",v)

def path(v):
    need(isinstance(v,str) and v and "\\" not in v and ":" not in v,"unsafe context path")
    p=PurePosixPath(v)
    need(not p.is_absolute() and p.as_posix()==v and v!="." and all(x not in (".","..",".git") for x in p.parts),"unsafe path")
    return tuple(x.casefold() for x in p.parts)

def overlap(a,b):
    return a[:len(b)]==b or b[:len(a)]==a

def plan(data):
    obj(data,["max_parallel","max_rounds","round","budget_remaining","capabilities","tasks"])
    for k,lo,hi in (("max_parallel",1,8),("max_rounds",1,10),("round",1,100),("budget_remaining",0,10**9)):
        need(type(data[k]) is int and lo<=data[k]<=hi,"invalid budget")
    caps=data["capabilities"]; obj(caps,["local","cloud","approved_remote","branch_lease"])
    need(all(type(v) is bool for v in caps.values()),"unverified capability")
    tasks=data["tasks"]; need(isinstance(tasks,list) and len(tasks)<=128,"invalid tasks")
    ids=set(); paths={}; reads={}
    for t in tasks:
        obj(t,["id","depends","writes","context","risk","approved_scope","target","cost","state"])
        need(identifier(t["id"]) and t["id"] not in ids,"invalid task ID"); ids.add(t["id"])
        need(isinstance(t["depends"],list) and all(identifier(x) for x in t["depends"]) and len(t["depends"])==len(set(t["depends"])),"invalid dependencies")
        need(isinstance(t["writes"],list) and isinstance(t["context"],list),"invalid paths")
        paths[t["id"]]=[path(x) for x in t["writes"]]; reads[t["id"]]=[path(x) for x in t["context"]]
        need(t["risk"]!="read-only" or not t["writes"],"read-only task cannot write")
        need(t["risk"] in ("read-only","reversible","sensitive","destructive","external") and type(t["approved_scope"]) is bool and t["target"] in ("local","cloud","either") and t["state"] in ("pending","done","failed") and type(t["cost"]) is int and 0<=t["cost"]<=10**9,"invalid task")
    graph={t["id"]:set(t["depends"]) for t in tasks}
    need(all(d<=ids for d in graph.values()),"unknown dependency")
    visited=set()
    while len(visited)<len(ids):
        ready={i for i,d in graph.items() if i not in visited and d<=visited}
        need(ready,"cycle"); visited.update(ready)
    done={t["id"] for t in tasks if t["state"]=="done"}
    need(all(graph[i]<=done for i in done),"inconsistent completed dependencies")
    batch=[]; blocked=[]; remaining=data["budget_remaining"]; used=[]; read_used=[]
    for t in tasks:
        i=t["id"]
        if i in done: continue
        cloud=caps["cloud"] and caps["approved_remote"] and caps["branch_lease"]
        target=("local" if caps["local"] else "cloud" if cloud else None) if t["target"]=="either" else t["target"]
        reason=None
        if data["round"]>data["max_rounds"]: reason="REPLAN"
        elif not t["approved_scope"] or t["risk"] in ("sensitive","destructive","external"): reason="APPROVAL_REQUIRED"
        elif not graph[i]<=done: reason="DEPENDENCY"
        elif target is None or (target=="local" and not caps["local"]) or (target=="cloud" and not cloud): reason="CAPABILITY_OR_LEASE"
        elif t["cost"]>remaining: reason="BUDGET"
        elif len(batch)>=data["max_parallel"] or any(overlap(a,b) for a in paths[i] for b in used+read_used) or any(overlap(a,b) for a in reads[i] for b in used): reason="NEXT_BATCH"
        if reason: blocked.append({"id":i,"reason":reason}); continue
        used.extend(paths[i]); read_used.extend(reads[i]); remaining-=t["cost"]
        batch.append({"id":i,"target":target,"context":t["context"],"writes":t["writes"],"owner":"MAIN" if not batch else "WORKER","cost":t["cost"]})
    return {"status":"PROPOSAL_ONLY","batch":batch,"blocked":blocked,"budget_remaining":remaining,
            "policy":"Host and user permission checks remain mandatory; MAIN owns dispatch and merge."}

SLOTS={"six-hour","research","daily","weekly","monthly"}
def maintenance(data):
    obj(data,["registered_slots","events","previous_ids"])
    need(isinstance(data["registered_slots"],list) and all(x in SLOTS for x in data["registered_slots"]),"unknown schedule")
    need(isinstance(data["previous_ids"],list) and all(isinstance(x,str) and re.fullmatch(r"[a-f0-9]{64}",x) for x in data["previous_ids"]),"invalid previous IDs")
    seen=set(data["previous_ids"]); results=[]
    need(isinstance(data["events"],list) and len(data["events"])<=128,"invalid events")
    for e in data["events"]:
        obj(e,["id","kind","slot","evidence","eligible"])
        need(identifier(e["id"]) and e["kind"] in ("quality","model-upgrade","dependency","version","knowledge","security","recovery") and e["slot"] in SLOTS and type(e["eligible"]) is bool,"invalid event")
        path(e["evidence"])
        h=hashlib.sha256(json.dumps([e["id"],e["kind"],e["slot"]],separators=(",",":")).encode()).hexdigest()
        if h in seen: continue
        seen.add(h)
        results.append({"id":h,"kind":e["kind"],"slot":e["slot"],"evidence":e["evidence"],
                        "action":"REVIEW_REQUEST" if e["eligible"] and e["slot"] in data["registered_slots"] else "PENDING",
                        "owner":"PROJECT-QA","execution":"not_dispatched"})
    return {"status":"PROPOSAL_ONLY","requests":results}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("action",choices=("plan","maintenance")); a=p.parse_args()
    def unique(pairs):
        d=dict(pairs); need(len(d)==len(pairs),"duplicate JSON keys"); return d
    raw=sys.stdin.buffer.read(262145); need(len(raw)<=262144,"input too large")
    data=json.loads(raw,object_pairs_hook=unique)
    print(json.dumps((plan if a.action=="plan" else maintenance)(data),ensure_ascii=False,indent=2))
if __name__=="__main__":
    try: main()
    except (TypeError,ValueError,KeyError,RecursionError) as exc:
        print("Invalid operations input: "+type(exc).__name__,file=sys.stderr); sys.exit(2)
