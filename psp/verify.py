"""Inspect the PSP package and optionally compare a staged copy with Steam data."""
import argparse
import configparser
import hashlib
from pathlib import Path
import struct

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def inspect(pbp):
    data=pbp.read_bytes()
    magic,version,*offsets=struct.unpack_from("<4sI8I",data)
    require(magic==b"\0PBP" and offsets[0]==40,"Bad PBP header")
    require(offsets==sorted(offsets) and offsets[-1]<=len(data),"Invalid PBP offsets")
    sfo=data[offsets[0]:offsets[1]]
    magic,_,keys,values,count=struct.unpack_from("<4s4I",sfo)
    require(magic==b"\0PSF" and 20+16*count<=keys<=values<len(sfo),"Bad SFO header")
    info={}
    for i in range(count):
        k,typ,n,maximum,index=struct.unpack_from("<HHIII",sfo,20+16*i)
        key=sfo[keys+k:values].split(b"\0",1)[0].decode()
        val=sfo[values+index:values+index+n]
        require(n==len(val) and n<=maximum,"Invalid SFO field "+key)
        info[key]=int.from_bytes(val,"little") if typ==0x404 else val.rstrip(b"\0").decode()
    require(info["TITLE"]=="POSTAL (1997)" and info["MEMSIZE"]==1,"Unexpected title or memory flag")
    prx=data[offsets[6]:offsets[7]]
    require(prx[:6]==b"\x7fELF\x01\x01","Missing 32-bit little-endian PRX")
    require(struct.unpack_from("<HH",prx,16)==(0xffa0,8),"Expected a MIPS PRX")
    print(f'{info["TITLE"]}, {info["DISC_ID"]}, MEMSIZE={info["MEMSIZE"]}, PRX={len(prx)} bytes')
    print("EBOOT.PBP SHA256",digest(pbp))

def check_levels(folder):
    realms=configparser.ConfigParser(interpolation=None,strict=False)
    realms.read(folder/"res/levels/postal plus realms.ini",encoding="latin1")
    total=0
    for prefix,count in (("Realm",16),("AddOn",4),("JAddOn",2),("Gauntlet",23),("RealmEnd",1)):
        for i in range(count):
            section=realms[prefix+str(i+1) if prefix!="RealmEnd" else prefix]
            for key in (["Realm"] if prefix=="Gauntlet" else ["RealmEasy","RealmMedium","RealmHard"]):
                name=section[key].replace("\\","/")
                require(name.startswith("res/levels/") and ".." not in name.split("/"),"Invalid RLM path")
                require((folder/name).is_file(),"Missing "+name)
                total+=1
    print("Level references resolved:",total)

def compare(steam,folder):
    count=size=0
    for part in ("res","title"):
        for src in (steam/part).rglob("*"):
            rel=src.relative_to(steam)
            if not src.is_file() or "savegame" in rel.parts: continue
            dst=folder/rel
            require(dst.is_file() and digest(src)==digest(dst),f"Data mismatch: {rel}")
            count+=1
            size+=src.stat().st_size
    print(f"Matched {count} resource files ({size} bytes) against Steam")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--folder",type=Path,help="PSP/GAME/POSTAL")
    parser.add_argument("--steam",type=Path,help="Local Steam POSTAL1 directory")
    args=parser.parse_args()
    pbp=Path(__file__).resolve().parents[1]/"EBOOT.PBP"
    inspect(pbp)
    if args.steam: check_levels(args.steam)
    if args.folder:
        require(digest(args.folder/pbp.name)==digest(pbp),"Different EBOOT.PBP")
        require((args.folder/"POSTAL.INI").is_file() and (args.folder/"savegame").is_dir(),"Incomplete layout")
        check_levels(args.folder)
        if args.steam: compare(args.steam,args.folder)

if __name__=="__main__":
    main()
