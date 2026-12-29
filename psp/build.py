"""Build upstream POSTAL with the PSPDEV cross compiler. Run from any directory."""
from concurrent.futures import ThreadPoolExecutor
import functools
import argparse, hashlib, os, pathlib, re, shutil, subprocess, sys

Path = pathlib.Path
os.chdir(Path(__file__).resolve().parents[1])
opts = argparse.ArgumentParser()
opts.add_argument("-j", type=int, default=min(os.cpu_count() or 2, 6))
opts.add_argument("--rebuild", action="store_true")
opts.add_argument("--street-test", action="store_true",
                  help="Build a separate on-device smoke test in build/POSTALQA")
opts.add_argument("--artwork", action="store_true",
                  help="Embed PSP XMB artwork and menu music from psp/artwork")
opts.add_argument("--trace-play", action="store_true",
                  help="Include optional level telemetry for PPSSPP input tests")
args = opts.parse_args()
root = os.environ.get("PSPDEV")
if not root:
    compiler = shutil.which("psp-g++")
    if not compiler:
        sys.exit("Set PSPDEV to the PSPDEV installation directory.")
    root = Path(compiler).parent.parent
root = Path(root).resolve().as_posix()
os.environ["PSPDEV"] = root
os.environ["PATH"] = root + "/bin" + os.pathsep + os.environ["PATH"]
sdk = root + "/psp/sdk"
out = Path("build")
out.mkdir(exist_ok=True)
# Keep upstream's source list and include order. Use PSPDEV's SDL, not desktop SDL.
mk = Path("makefile").read_text()
sources = re.findall(r'^\s*([\w./]+\.cpp)\b',mk.split("SRCS += $(RSSRCS)")[0],re.M)
sources.remove("ProtoBSDIP.cpp")  # Street is an offline target
sources.append("psp/platform.cpp")
incs = [p.replace("$(SRCDIR)",".").replace("Multigrid","MultiGrid") for p in
        re.findall(r'^CFLAGS \+= -I(\S+)',mk,re.M) if "SDL2" not in p]
flags = ["-std=gnu++11","-G0","-O2","-g1","-fsigned-char","-fno-strict-aliasing",
         "-ffunction-sections","-fdata-sections","-fpermissive","-w",
         "-DPLATFORM_UNIX","-DLOCALE=US","-DTARGET=POSTAL_2015","-DALLOW_TWINSTICK",
         "-DNDEBUG","-D_NDEBUG","-D_PSP_FW_VERSION=660","-DPSP","-DPOSTAL_PSP",
         "-I"+root+"/psp/include/SDL2","-I"+sdk+"/include"] + ["-I"+p for p in incs]
def run(cmd):
    print(" ".join(cmd),flush=True)
    subprocess.run(cmd,check=True)
@functools.lru_cache(None)
def mtime(p):
    try:
        return Path(p).stat().st_mtime_ns
    except FileNotFoundError:
        return float("inf")
def build(src):
    obj = out / (src.replace("/","_") + ".o")
    dep = obj.with_suffix(".d")
    cfg = obj.with_suffix(".cmd")
    extra = ["-DPOSTAL_TRACE_PLAY"] if args.trace_play and src=="play.cpp" else []
    if args.street_test and src in ("psp/platform.cpp","game.cpp","play.cpp","title.cpp"):
        extra.append("-DPOSTAL_STREET_TEST")
    if src in ("scene.cpp","realm.cpp","doofus.cpp","person.cpp","band.cpp","Thing3d.cpp","smash.cpp","RSPiX/Src/GREEN/3D/pipeline.cpp","RSPiX/Src/GREEN/3D/render.cpp"):
        extra.extend(["-O3","-fno-math-errno"])
    cmd = ["psp-g++",*flags,*extra,"-MMD","-MF",str(dep),"-c",src,"-o",str(obj)]
    if not args.rebuild and obj.exists() and dep.exists() and cfg.exists() and cfg.read_text()==repr(cmd):
        deps = dep.read_text().replace("\\\n"," ").split(": ",1)[-1].split()
        changed = obj.stat().st_mtime_ns
        if deps and all(mtime(p) < changed for p in deps):
            return str(obj)
    cfg.unlink(missing_ok=True)
    proc = subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if proc.returncode:
        print("FAIL",src,proc.stdout.decode(errors="replace"),flush=True)
        return None
    cfg.write_text(repr(cmd))
    print("OK",src,flush=True)
    return str(obj)
print("Compiling",len(sources),"files with",root,flush=True)
with ThreadPoolExecutor(args.j) as pool:
    objects = list(pool.map(build,sources))
if None in objects:
    sys.exit(f"{objects.count(None)} files failed")
(out/"objects.rsp").write_text("\n".join(Path(p).as_posix() for p in objects))
libs = "SDL2 GL pspvram pspaudio pspvfpu pspdisplay pspgu pspge psphprm pspctrl psppower pspdebug pspsdk m pthread"
run(["psp-g++","-G0","-L"+sdk+"/lib","-specs="+sdk+"/lib/prxspecs",
     "-Wl,-q,-T"+sdk+"/lib/linkfile.prx","-Wl,-zmax-page-size=128,--gc-sections,-Map=build/postal.map",
     "-o","build/postal.elf","@build/objects.rsp",sdk+"/lib/prxexports.o",
     "-Wl,--start-group",*["-l"+lib for lib in libs.split()],"-Wl,--end-group"])
run(["psp-fixup-imports","build/postal.elf"])
run(["psp-size","build/postal.elf"])
run(["psp-prxgen","build/postal.elf","build/postal.prx"])
title = "POSTAL - PSP Test" if args.street_test else "POSTAL (1997)"
disc = "PSTQ01997" if args.street_test else "PSTL01997"
run(["mksfoex","-d","MEMSIZE=1","-s","DISC_ID="+disc,title,"build/PARAM.SFO"])
art = Path("psp/artwork")
assets = [str(art / name) if args.artwork and (art / name).is_file() else "NULL"
          for name in ("ICON0.PNG", "ICON1.PMF", "PIC0.PNG", "PIC1.PNG", "SND0.AT3")]
run(["pack-pbp","build/EBOOT.PBP","build/PARAM.SFO",*assets,"build/postal.prx","NULL"])
dest = out/"POSTALQA" if args.street_test else (out/"preview30" if os.environ.get("POSTAL_PREVIEW") else Path("."))
dest.mkdir(exist_ok=True)
shutil.copyfile("build/EBOOT.PBP",dest/"EBOOT.PBP")
print(dest/"EBOOT.PBP",hashlib.sha256((dest/"EBOOT.PBP").read_bytes()).hexdigest())
