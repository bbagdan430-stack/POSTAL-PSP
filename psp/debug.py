"""Drive a local PPSSPP debugger. Requires websocket-client."""
import argparse, time, json, base64, subprocess, os, shutil, struct
from pathlib import Path
from contextlib import contextmanager
import websocket

def connect(port):
    global ws
    ws=websocket.create_connection(f"ws://127.0.0.1:{port}/debugger",
                                  subprotocols=["debugger.ppsspp.org"],timeout=8)
    return ws

def request(event, **params):
    ws.send(json.dumps(dict(event=event, ticket=event, **params)))
    while True:
        data=json.loads(ws.recv())
        if data.get("event")=="error":
            raise RuntimeError(data)
        if data.get("ticket")==event:
            return data

symbols = {}
ws = None
def load_symbols():
    if not symbols:
        elf = Path(__file__).resolve().parents[1]/"build/postal.elf"
        nm = shutil.which("psp-nm") or str(Path(os.environ["PSPDEV"])/"bin/psp-nm")
        for row in subprocess.check_output([nm,"-C",str(elf)],text=True).splitlines():
            parts=row.split(maxsplit=2)
            if len(parts)==3 and parts[1] in ("b","B","d","D"):
                symbols[parts[2]]=0x08804000+int(parts[0],16)

def read(name,bits=32):
    load_symbols()
    return request(f"memory.read_u{bits}",address=symbols[name])["value"]

def state():
    menu=read("ms_pmenu")
    return dict(menu=next((name for name,addr in symbols.items() if addr==menu),hex(menu)),
                item=read("ms_sCurItem",16), mode=read("mode"),
                level=read("m_sRealmNum",16),cut=bool(read("ms_pCut")))

def stats():
    load_symbols()
    fields=["Stat_BulletsFired","Stat_BulletsHit","Stat_TimeRunning","playthroughMS",
            "audio_opened","audioCallbacks","audioNonzero","gameFrames","videoFrames"]
    return {name:read(name,8 if name=="audio_opened" else 32) for name in fields if name in symbols}

def metrics():
    load_symbols()
    if "playMetrics" not in symbols:
        raise RuntimeError("Use psp/build.py --trace-play and start the resulting EBOOT first")
    fmt="<206i"
    for _ in range(20):
        data=request("memory.read",address=symbols["playMetrics"],size=struct.calcsize(fmt))
        fields=struct.unpack(fmt,base64.b64decode(data["base64"]))
        if fields[0]==fields[2]:
            result=dict(zip(("level","time","x","z","angle","hp","weapon","dead","kills",
                             "births","goal","population"),fields[1:13]))
            result["targets"]=[fields[i:i+3] for i in range(14,14+3*fields[13],3)]
            if "playItems" in symbols:
                data=request("memory.read",address=symbols["playItems"],size=97*4)
                items=struct.unpack("<97i",base64.b64decode(data["base64"]))
                result["items"]=[items[i:i+3] for i in range(1,1+3*items[0],3)]
            return result
        time.sleep(.01)
    raise RuntimeError("Could not read a complete telemetry sample")

def buttons(value,down):
    request("input.buttons.send",buttons=dict.fromkeys(value.split(","),down))

def press(value,hold=.16,delay=.24):
    buttons(value,True)
    try:
        time.sleep(hold)
    finally:
        buttons(value,False)
    time.sleep(delay)

@contextmanager
def stopped():
    """Keep all sampled counters on the same emulated frame."""

    resume=not request("cpu.status")["stepping"]
    if resume:
        ws.send(json.dumps({"event":"cpu.stepping"}))
    try:
        for _ in range(60):
            if request("cpu.status")["stepping"]: break
            time.sleep(.02)
        else:
            raise TimeoutError("PPSSPP failed to enter stepping mode")
        yield
    finally:
        if resume:
            ws.send(json.dumps({"event":"cpu.resume"}))
            time.sleep(.05)

def capture(path,op="frame"):
    with stopped():
        result=request("gpu.buffer.screenshot" if op=="shot" else "gpu.buffer.renderColor")
    path.write_bytes(base64.b64decode(result["uri"].split(",")[1]))
    return result["width"],result["height"]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=19783)
    parser.add_argument("--output",type=Path,default=Path("build/shots"))
    parser.add_argument("actions",nargs="+",help="status, wait=seconds, press=button, down=button, up=button, analog=x,y, shot=name")
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    connect(args.port)
    try:
        for action in args.actions:
            op,_,value=action.partition("=")
            if op=="wait":
                time.sleep(float(value))
            elif op=="metrics":
                print(metrics(),flush=True)
            elif op=="stats":
                print(stats(),flush=True)
            elif op=="state":
                print(state(),flush=True)
            elif op=="status":
                print(request("game.status"),request("cpu.status"))
            elif op in ("shot","frame"):
                path=args.output/(value+".png")
                print(path,*capture(path,op),flush=True)
            elif op=="analog":
                x,y=map(float,value.split(","))
                request("input.analog.send",x=x,y=y)
            elif op in ["press","down","up"]:
                if op=="press": press(value)
                else: buttons(value,op=="down")
            else:
                parser.error(action)
    finally:
        ws.close()

if __name__=="__main__":
    main()
