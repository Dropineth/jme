"""Two-device synthetic bench CLI for an explicitly authorized isolated LAN.
No sensor capture, vehicle/UAV control, discovery, broadcast or WAN operation.
Receiver keys are ephemeral and are never included in release artifacts.
"""
import argparse
import base64
import ipaddress
import json
import os
import socket
import stat
import time
from dataclasses import asdict
from pathlib import Path
from .gates import DOMAINS, exact, require
from .swarm_link import Receiver, Transform, decode, MAX_DATAGRAM
from .swarm_bench import fixture
from .edge import step

NETWORKS=tuple(ipaddress.ip_network(x) for x in ("127.0.0.0/8","10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))

def host(value):
    ip=ipaddress.IPv4Address(value)
    require(any(ip in n for n in NETWORKS) and not ip.is_multicast and not ip.is_unspecified,
            "only explicit IPv4 loopback or RFC1918 laboratory host")
    require(ip not in {n.network_address for n in NETWORKS}|{n.broadcast_address for n in NETWORKS},
            "no network/broadcast address")
    return str(ip)

def port(value):
    value=int(value)
    require(1024<=value<=65535,"invalid unprivileged port")
    return value

def read(path,secret=False):
    path=Path(path)
    require(path.is_file() and path.stat().st_size<=65536,"configuration size")
    if secret and os.name=="posix":
        require(stat.S_IMODE(path.stat().st_mode)&0o077==0,"receiver configuration must be private (chmod 600)")
    return json.loads(path.read_text(encoding="utf-8"))

def private_write(path,obj):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:
        json.dump(obj,f,indent=2,allow_nan=False);f.write("\n")

def prepare(directory,domain):
    out=Path(directory);out.mkdir(mode=0o700,parents=True,exist_ok=False)
    rx,batches,_,_=fixture(domain,"blocked")
    cfg={"request":rx.request,"session_id":rx.session_id,"keys_hex":{k:v.hex() for k,v in rx.keys.items()},
         "transforms":{k:asdict(v) for k,v in rx.transforms.items()},"expected_datagrams":2}
    private_write(out/"receiver.json",cfg)
    for i,batch in enumerate(batches):
        private_write(out/f"sender-{i}.json",{"datagrams":[base64.b64encode(x).decode("ascii") for x in batch]})
    return out

def receiver_config(path):
    cfg=read(path,secret=True)
    exact(cfg,set("request session_id keys_hex transforms expected_datagrams".split()),"receiver config")
    require(type(cfg["expected_datagrams"]) is int and 1<=cfg["expected_datagrams"]<=32,"expected datagrams")
    keys={k:bytes.fromhex(v) for k,v in cfg["keys_hex"].items()}
    require(1<=len(keys)<=8 and all(len(k)==32 for k in keys.values()),"lab keys")
    tf={k:Transform(**{**v,"translation_m":tuple(v["translation_m"])}) for k,v in cfg["transforms"].items()}
    require(set(tf)==set(keys),"transform registry")
    return Receiver(cfg["request"],cfg["session_id"],keys,tf),cfg["expected_datagrams"]

def send(path,address,udp_port):
    address=host(address);udp_port=port(udp_port)
    cfg=read(path);exact(cfg,{"datagrams"},"sender config")
    require(type(cfg["datagrams"]) is list and 1<=len(cfg["datagrams"])<=16,"batch")
    data=[base64.b64decode(x,validate=True) for x in cfg["datagrams"]]
    for raw in data: decode(raw)
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        for raw in data: sock.sendto(raw,(address,udp_port))
    return {"scope":"synthetic_lab_datagrams","sent_datagrams":len(data),"sent_bytes":sum(map(len,data))}

def receive(path,address,udp_port,seconds=30.):
    address=host(address);udp_port=port(udp_port)
    require(1<=seconds<=120,"bounded receive window")
    rx,n=receiver_config(path)
    started=time.monotonic();deadline=started+seconds
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind((address,udp_port))
        for _ in range(n):
            left=deadline-time.monotonic()
            if left<=0: break
            sock.settimeout(left)
            try: raw,_=sock.recvfrom(MAX_DATAGRAM+1)
            except socket.timeout: break
            rx.ingest(raw)
    x,stats=rx.finish()
    result=step(x)
    ok=stats["received_datagrams"]==n and stats["accepted_observations"]==n and result["status"]=="OK"
    return {"scope":"synthetic_lab_datagrams","expected_datagrams":n,**stats,"decision":result["decision"],
            "status":"PASS" if ok else "INCOMPLETE_OR_REJECTED","physical_admission":"BLOCKED"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--authorized-lab",action="store_true",required=True)
    sub=p.add_subparsers(dest="command",required=True)
    init=sub.add_parser("prepare");init.add_argument("directory");init.add_argument("--domain",choices=DOMAINS,default="tunnel_robot")
    for verb in ("send","receive"):
        a=sub.add_parser(verb);a.add_argument("config");a.add_argument("--host",required=True);a.add_argument("--port",type=int,required=True)
        if verb=="receive": a.add_argument("--seconds",type=float,default=30.)
    a=p.parse_args()
    if a.command=="prepare":
        prepare(a.directory,a.domain)
        print("Synthetic bench files created. Keep receiver.json private; never commit it.")
        return 0
    if a.command=="send":
        result=send(a.config,a.host,a.port)
    else:
        result=receive(a.config,a.host,a.port,a.seconds)
    print(json.dumps(result,indent=2,allow_nan=False))
    return int(result.get("status","PASS")!="PASS")

if __name__=="__main__":
    raise SystemExit(main())
