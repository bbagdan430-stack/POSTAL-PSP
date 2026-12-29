"""Condense a PPSSPP map check without distributing screenshots or game data."""
import argparse, csv, json, re, sys
from pathlib import Path

parser=argparse.ArgumentParser()
parser.add_argument("run",type=Path,help="A levels.py output folder")
parser.add_argument("log",type=Path,help="postal.log from the matching session")
args=parser.parse_args()
records=[json.loads(line) for line in (args.run/"results.jsonl").read_text().splitlines()]
log=args.log.read_text(errors="replace")
maps=[]
for block in log.split("before realm:")[1:]:
    name=re.search(r"Open OK rb \[res/levels/single/(\w+)/(\w+\.rlm)\]",block)
    memory=re.search(r"start realm: used=(\d+)",block)
    if name and memory:
        maps.append((*name.groups(),int(memory[1])))
if not records or len(maps)!=sum(1+r.get("retries",0) for r in records):
    sys.exit("Supply a complete log containing only the selected run")
if len(set(r["sha256"] for r in records))!=1: sys.exit("Mixed builds")
writer=csv.writer(sys.stdout,lineterminator="\n")
writer.writerow(("sha256","at","difficulty","level","rlm","entry_s","start_kib","elapsed_us",
                 "frames","audio_calls","nonzero","fired","hits","running_ms","retries","returned"))
for record in records:
    difficulty,filename,kib=maps.pop(0)
    retries=record.get("retries",0)
    for _ in range(retries):
        d,f,mem=maps.pop(0)
        if (d,f)!=(difficulty,filename): sys.exit("Unexpected map in retry")
    g=record["gameplay"]
    writer.writerow((record["sha256"],record["at"],difficulty,record["level"],filename,
                     record["entry_seconds"],kib,record["elapsed_us"],g["gameFrames"],
                     g["audioCallbacks"],g["audioNonzero"],g["Stat_BulletsFired"],
                     g["Stat_BulletsHit"],g["Stat_TimeRunning"],retries,record["returned"]))
