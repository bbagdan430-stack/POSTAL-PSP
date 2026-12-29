"""Check controller behavior in a --trace-play build using only emulator input."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import time

import debug
from levels import analog, press, select, wait_for, wait_menu
from campaign import start, resume

def hold(keys,duration=.45):
    debug.buttons(keys,True)
    try:
        time.sleep(duration)
        return debug.metrics()
    finally:
        debug.buttons(keys,False)
        time.sleep(.16)

def test(out):
    wait_menu("menuMain",35)
    start()
    resume()
    time.sleep(.3)
    shots=debug.stats()["Stat_BulletsFired"]
    aims={}
    for expected,direction in enumerate(["circle","triangle,circle","triangle",
                         "triangle,square","square","square,cross","cross","cross,circle"]):
        current=hold(direction)
        actual=current["angle"]%360
        aims[direction]=actual
        print("Aim",direction,actual,flush=True)
        if actual!=expected*45:
            debug.capture(out/"aim-error.png")
            raise RuntimeError(f"Expected {expected*45} facing {direction}, got {actual}")
    after=debug.stats()["Stat_BulletsFired"]
    if after<=shots: raise RuntimeError("No fire")
    hold("rtrigger",.8)
    forward=debug.stats()["Stat_BulletsFired"]-after
    if forward<=0: raise RuntimeError("R did not fire")
    if "playerDucking" in debug.symbols:
        debug.buttons("ltrigger",True)
        try:
            time.sleep(.6)
            duck=debug.read("playerDucking")
            debug.capture(out/"duck.png")
        finally:
            debug.buttons("ltrigger",False)
        if not duck: raise RuntimeError("No crouch")
        time.sleep(.8)
        if debug.read("playerDucking"): raise RuntimeError("Still crouching")
    current=debug.metrics()
    before=current["weapon"]
    next_weapon=hold("right",.90)["weapon"]
    press("left")
    previous=debug.metrics()["weapon"]
    press("right")
    repeated=debug.metrics()["weapon"]
    press("left")
    if repeated!=next_weapon or debug.metrics()["weapon"]!=before:
        raise RuntimeError("Rapid D-pad taps were dropped")
    print("Weapon sequence",before,next_weapon,previous,flush=True)
    if next_weapon==before or previous!=before:
        raise RuntimeError("Weapon switch did not cycle")
    coords=[]
    for x,y in [(0,0),(.9,0),(0,1),(-1,0),(0,-1),(0,0)]:
        analog(x,y)
        time.sleep(.65)
        m=debug.metrics()
        coords.append([m["x"],m["z"]])
    print("Position",coords,flush=True)
    if len(set(map(tuple,coords)))<3: raise RuntimeError("Movement not detected")
    debug.capture(out/"motion.png")
    press("start")
    wait_menu("menuClientGame")
    debug.capture(out/"paused.png")
    select(0,"menuClientGame")
    wait_for(lambda s:s["mode"]==1,8,"resume")
    time.sleep(.5)
    debug.capture(out/"resumed.png")
    press("start")
    wait_menu("menuClientGame")
    select(3,"menuClientGame")
    wait_menu("menuMain",20)
    return dict(aims=aims,shots=after-shots,trigger=forward,positions=coords,
                weapons=[before,next_weapon,previous],pause=True,resume=True,
                duck=bool(duck) if "playerDucking" in debug.symbols else None)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=19783)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(exist_ok=True,parents=True)
    with closing(debug.connect(args.port)):
        if (debug.request("game.status").get("game") or {}).get("title")!="POSTAL (1997)":
            raise RuntimeError("Start POSTAL")
        debug.load_symbols()
        if "playMetrics" not in debug.symbols: raise RuntimeError("Need --trace-play")
        try:
            result=test(args.output)
        finally:
            analog(0,0)
    pbp=Path(__file__).resolve().parents[1]/"EBOOT.PBP"
    result["sha256"]=hashlib.sha256(pbp.read_bytes()).hexdigest()
    (args.output/"controls.json").write_text(json.dumps(result,indent=2))
    print(result)

if __name__=="__main__":
    main()
