"""Play a campaign in PPSSPP using controller input and the optional trace build."""
import argparse
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path
import random
import time
import debug
from levels import select, press, analog, wait_for

def start():
    state=wait_for(lambda s:s["menu"]!="0x0" or s["cut"] or s["mode"],35,"opening menu")
    if state["menu"]=="menuMain":
        select(0,"menuMain")
        select(0,"menuStart")
        select(0,"menuStartSingle")
        select(0,"menuNewCampaign")
    elif state["mode"]==2:
        press("cross")
    elif not (state["cut"] or state["mode"]==1):
        raise RuntimeError(f"Start on the main menu or in an active campaign: {state}")

def resume():
    end=time.monotonic()+55
    while time.monotonic()<end:
        s=debug.state()
        if s["mode"]==1: return
        if s["cut"]: press("cross")
        time.sleep(.45)
    raise TimeoutError(f"Gameplay not reached: {s}")

def aim(point,target):
    return math.atan2(point[1]-target[1],target[0]-point[0])

def release():
    analog(0,0)
    debug.buttons("rtrigger,square,cross,circle,triangle",False)

class Driver:
    def __init__(self,seed):
        self.random=random.Random(seed)
        self.escape=0
        self.heading=0
        self.at=None
        self.last=0
        self.keys=set()
        self.last_damage=0
        self.target_hp=0
        self.distance=self.random.randint(265,420)
        self.item=None
        self.item_start=0
        self.ignore={}

    def tick(self,m):
        point=(m["x"],m["z"])
        clock=m["time"]
        picks=m["targets"]
        keys=set()
        if not self.at or math.dist(point,self.at)>32:
            self.at=point
            self.last=clock
        if clock-self.last>2000:
            self.last=clock
            self.escape=clock+self.random.randrange(700,1700)
            self.heading=self.random.uniform(-math.pi,math.pi)
        if picks:
            target=min(picks,key=lambda t:math.dist(t[:2],point))
            angle=aim(point,target)
            distance=math.dist(target[:2],point)
            if target[2]!=self.target_hp:
                self.last_damage=clock
                self.target_hp=target[2]
                self.last=clock
            direction=angle
            speed=1
            if clock<self.escape:
                direction=self.heading
            elif distance<self.distance and clock-self.last_damage<2200:
                # The stick sets the exact aim angle even at low walking speed.
                speed=.295
            elif distance<95:
                direction=angle+math.pi/2
                speed=.85
            if distance<500:
                if direction==angle:
                    keys.add("rtrigger")
                else:
                    buttons=["circle","circle,triangle","triangle","triangle,square",
                             "square","square,cross","cross","circle,cross"]
                    keys.update(buttons[round(angle*4/math.pi)%8].split(","))
        else:
            # Wait for the game's own level counters to settle.
            direction=self.heading
            speed=0
        supplies=[t for t in m.get("items",[]) if self.ignore.get(t,0)<clock]
        if m["hp"]<=280 and supplies and (not picks or distance>180):
            item=min(supplies,key=lambda t:math.dist(point,t[:2]))
            if item!=self.item:
                self.item=item
                self.item_start=clock
            if clock-self.item_start>8000:
                self.ignore[item]=clock+32000
                self.item=None
            elif clock>=self.escape:
                direction=aim(point,item)
                speed=1
                keys.clear()
        if self.keys-keys: debug.buttons(",".join(self.keys-keys),False)
        analog(math.cos(direction)*speed,math.sin(direction)*speed)
        if keys-self.keys: debug.buttons(",".join(keys-self.keys),True)
        self.keys=keys

def run(args,out,log):
    debug.load_symbols()
    if "playMetrics" not in debug.symbols: raise RuntimeError("Need --trace-play")
    start()
    resume()
    seed=args.seed
    driver=Driver(seed)
    end=time.monotonic()+args.seconds
    next_log=0
    attempts=0
    initial=None
    previous=None
    while time.monotonic()<end:
        m=debug.metrics()
        now=time.monotonic()
        if m["births"]==0 and not m["time"]:
            time.sleep(.15)
            continue
        if initial is None: initial=m["level"]
        current=(m["level"],m["kills"],m["dead"])
        if previous!=current or now>=next_log:
            record={k:v for k,v in m.items() if k not in ("targets","items")}
            record["attempt"]=attempts+1
            record["seen"]=len(m["targets"])
            record["pickups"]=len(m.get("items",[]))
            print(json.dumps(record),file=log,flush=True)
            if previous!=current: print(record,flush=True)
            previous=current
            next_log=now+2
        if m["level"]!=initial:
            release()
            debug.capture(out/"next-level.png")
            print("Reached next level",m["level"]+1,flush=True)
            return
        if m["dead"]:
            attempts+=1
            release()
            time.sleep(1.3)
            debug.capture(out/f"death-{attempts}.png")
            if attempts>args.retries: return
            press("cross")
            time.sleep(.8)
            resume()
            driver=Driver(seed+attempts)
            continue
        if m["births"] and m["kills"]*100>=m["goal"]*m["births"]:
            release()
            time.sleep(.8)
            debug.capture(out/"goal.png")
            press("select")
            time.sleep(2)
            resume()
            time.sleep(.4)
            continue
        driver.tick(m)
        time.sleep(.12)
    release()
    debug.capture(out/"timeout.png")
    print("Time limit reached",flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=19783)
    parser.add_argument("--seconds",type=float,default=180)
    parser.add_argument("--seed",type=int,default=1997)
    parser.add_argument("--retries",type=int,default=4)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    pbp=Path(__file__).resolve().parents[1]/"EBOOT.PBP"
    (out/"build.sha256").write_text(hashlib.sha256(pbp.read_bytes()).hexdigest())
    with closing(debug.connect(args.port)), (out/"run.jsonl").open("w") as log:
        if (debug.request("game.status").get("game") or {}).get("title")!="POSTAL (1997)":
            raise RuntimeError("Start POSTAL first")
        try:
            run(args,out,log)
        finally:
            release()

if __name__=="__main__":
    main()
