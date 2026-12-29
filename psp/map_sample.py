"""Short PPSSPP frame samples from Level Select. Requires matching archived ELF."""
import debug as d, levels as l, time,sys,json,subprocess,os,hashlib
from pathlib import Path
out=Path('build/preview'+sys.argv[1])
port=int(sys.argv[2])
elf=out/'postal.elf'
for row in subprocess.check_output([str(Path(os.environ['PSPDEV'])/'bin/psp-nm'),'-C',str(elf)],text=True).splitlines():
    parts=row.split(maxsplit=2)
    if len(parts)==3 and parts[1] in ('b','B','d','D'):
        d.symbols[parts[2]]=0x08804000+int(parts[0],16)
sha=hashlib.sha256((out/'EBOOT.PBP').read_bytes()).hexdigest()
for i in range(80):
    try:
        d.connect(port)
        if (d.request('game.status').get('game') or {}).get('title')=='POSTAL (1997)':break
    except Exception:pass
    time.sleep(.4)
def sample():
    return [d.request('cpu.status')['us'],d.read('gameFrames')]
if len(sys.argv)<4:l.wait_menu('menuMain',90)
for idx in range(int(sys.argv[3])-1 if len(sys.argv)>3 else 0,22):
    l.level_screen()
    l.select(idx,'menuLoadLevel')
    l.wait_for(lambda s:s['cut'],30,'loading')
    time.sleep(1)
    l.enter_play(idx)
    a=[sample()]
    while a[-1][0]-a[0][0]<5500000:
        time.sleep(.22)
        a.append(sample())
    fps=round((a[-1][1]-a[0][1])*1e6/(a[-1][0]-a[0][0]),2)
    state=d.state()
    print(idx+1,fps,state,flush=True)
    assert state['level']==idx and state['mode']==1 and fps>0
    d.capture(out/f'map{idx+1}.png')
    (out/f'map{idx+1}.json').write_text(json.dumps(dict(sha=sha,idx=idx,samples=a,fps=fps,state=state)))
    l.press('start')
    l.wait_menu('menuClientGame')
    l.select(3,'menuClientGame')
    l.wait_menu('menuLoadLevel',35)
