"""Smoke-test levels via the game's menus, using an isolated PPSSPP profile."""
import argparse
from contextlib import closing
import datetime
import hashlib
import json
from pathlib import Path
import time
import debug

def wait_for(check, timeout, label):
    end = time.monotonic()+timeout
    while time.monotonic()<end:
        state = debug.state()
        if check(state):
            return state
        time.sleep(.12)
    raise RuntimeError(f"{label}: timed out, last state {state}")

def wait_menu(menu, timeout=15):
    return wait_for(lambda s:s["menu"]==menu,timeout,menu)

def press(key):
    debug.press(key,hold=.115,delay=.145)

def select(item,menu):
    for _ in range(25):
        current = wait_menu(menu,4)["item"]
        if current==item:
            press("cross")
            return
        press("down" if current<item else "up")
    raise RuntimeError(f"Could not select {item} in {menu}")

def analog(x,y):
    debug.request("input.analog.send",x=x,y=y)

def level_screen():
    state = debug.state()
    if state["menu"]=="menuLoadLevel": return
    if state["menu"]=="menuClientGame":
        select(3,"menuClientGame")
        wait_menu("menuLoadLevel")
        return
    if state["menu"]=="0x0":
        state = wait_for(lambda s:s["menu"]!="0x0",40,"main menu")
    if state["menu"]=="menuMain":
        select(0,"menuMain")
        state=wait_menu("menuStart")
    if state["menu"]=="menuStart":
        select(0,"menuStart")
        state=wait_menu("menuStartSingle")
    if state["menu"]=="menuStartSingle":
        select(2,"menuStartSingle")
    wait_menu("menuLoadLevel")

def enter_play(level):
    end=time.monotonic()+65
    while time.monotonic()<end:
        state=debug.state()
        if state["mode"]==1:
            if state["level"]!=level: raise RuntimeError(f"wrong level {state}")
            return
        if state["cut"]: press("cross")
        time.sleep(.45)
    raise RuntimeError(f"game loop not reached {state}")

def exercise(level,out,seconds,extended=False):
    label=f"level-{level+1:02d}"
    level_screen()
    select(level,"menuLoadLevel")
    started=time.monotonic()
    wait_for(lambda s:s["cut"] and s["level"]==level,20,"opening")
    time.sleep(2.0)
    enter_play(level)
    load=round(time.monotonic()-started,2)
    size=debug.capture(out/(label+"-entry.png"))
    if size!=(480,272): raise RuntimeError(f"Unexpected GE render dimensions {size}")
    with debug.stopped():
        before=debug.stats()
        t0=debug.request("cpu.status")["us"]
    retries=0
    if extended:
        retries=stress(level,seconds,out,label)
    else:
        basic(seconds)
    with debug.stopped():
        t1=debug.request("cpu.status")["us"]
        after=debug.stats()
    debug.capture(out/(label+"-play.png"))
    state=debug.state()
    if state["mode"] not in (1,2): raise RuntimeError(f"left game unexpectedly {state}")
    press("start")
    wait_menu("menuClientGame")
    select(3,"menuClientGame")
    wait_menu("menuLoadLevel",30)
    delta={k:after[k]-v for k,v in before.items() if k!="audio_opened"}
    if delta["gameFrames"]<=0 or delta["audioCallbacks"]<=0:
        raise RuntimeError(f"No frames or audio callbacks {delta}")
    return dict(level=level+1,entry_seconds=load,elapsed_us=t1-t0,
                gameplay=delta,final_mode=state["mode"],returned=True,retries=retries)

def basic(seconds):
    try:
        analog(.75,-.35)
        debug.buttons("square",True)
        time.sleep(seconds/2)
        debug.buttons("triangle",True)
        analog(-.65,.5)
        time.sleep(seconds/2)
    finally:
        debug.buttons("square,triangle",False)
        analog(0,0)
def stress(level,seconds,out,label):
    """Vary aim, stick, weapons and pause. Retry through the game if needed."""
    import math
    retries=0
    played=0
    step=0
    next_pause=23
    fire=("square","square,triangle","triangle","triangle,circle","circle",
          "circle,cross","cross","cross,square","rtrigger","ltrigger")
    last_frames=debug.read("videoFrames")
    while True:
        state=debug.state()
        # A Cross press that started just after death may have launched the
        # restart between two samples. Wait for this load instead of sending
        # another button or classifying the loading screen as a failed run.
        if state["mode"]==0 and state["menu"]=="0x0" and state["level"]==level:
            enter_play(level)
            retries+=1
            last_frames=debug.read("videoFrames")
            continue
        if played>=seconds: break
        if state["mode"]==2:
            if not retries: debug.capture(out/(label+"-death.png"))
            time.sleep(.5)
            press("cross")
            time.sleep(.5)
            enter_play(level)
            retries+=1
            last_frames=debug.read("videoFrames")
            continue
        if state["mode"]!=1 or state["level"]!=level:
            raise RuntimeError(f"unexpected state in soak {state}")
        if played>=next_pause:
            press("start")
            wait_menu("menuClientGame")
            select(0,"menuClientGame")
            wait_for(lambda s:s["mode"] in (1,2),10,"resume")
            next_pause+=37
            continue
        angle=step*1.76+level*.33
        trigger=fire[(step+level)%len(fire)]
        if step%9==6: trigger+=",right"
        if step%9==8: trigger+=",left"
        if step%7==2: trigger+=",down"
        length=min(seconds-played,1.7)
        try:
            analog(math.cos(angle),math.sin(angle))
            debug.buttons(trigger,True)
            time.sleep(length)
        finally:
            debug.buttons(trigger,False)
            analog(0,0)
        time.sleep(.12)
        frames=debug.read("videoFrames")
        if frames==last_frames and length>1 and debug.state()["mode"]==1:
            raise RuntimeError(f"video stalled during {label}")
        last_frames=frames
        step+=1
        played+=length
    return retries

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=19783)
    parser.add_argument("--first",type=int,default=1)
    parser.add_argument("--last",type=int,default=16)
    parser.add_argument("--seconds",type=float,default=3)
    parser.add_argument("--stress",action="store_true",help="Exercise additional inputs and retry on death")
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    if not 1<=args.first<=args.last<=22: parser.error("Invalid level range")
    if args.seconds<=0: parser.error("Invalid duration")
    out=args.output
    out.mkdir(parents=True,exist_ok=True)
    pbp=Path(__file__).resolve().parents[1]/"EBOOT.PBP"
    digest=hashlib.sha256(pbp.read_bytes()).hexdigest()
    with (out/"results.jsonl").open("a",encoding="utf8") as log:
        with closing(debug.connect(args.port)):
            if (debug.request("game.status").get("game") or {}).get("title")!="POSTAL (1997)":
                raise RuntimeError("Start the matching POSTAL PSP build first")
            for index in range(args.first-1,args.last):
                print("Testing",index+1,flush=True)
                result=exercise(index,out,args.seconds,args.stress)
                result.update(at=datetime.datetime.now().isoformat(),sha256=digest)
                print(json.dumps(result),file=log,flush=True)
                print(result,flush=True)
if __name__=="__main__":
    main()
