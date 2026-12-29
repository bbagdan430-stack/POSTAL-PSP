"""Inspect on-device PST1 indexed frames and optionally encode silent gameplay."""
import argparse
import json
from pathlib import Path
import struct
import subprocess

HEADER = struct.Struct("<8I8i")
SIZE = HEADER.size + 1024 + 424*240
KEYS = "tag ms play_ms video game stage mode buttons lx ly level x z hp shots reserved".split()

def read_frames(source):
    frames = []
    with source.open("rb") as f:
        for i in range(source.stat().st_size // SIZE):
            f.seek(i*SIZE)
            data = dict(zip(KEYS, HEADER.unpack(f.read(HEADER.size))))
            if (data["tag"] != 0x31545350 or data["mode"] > 2 or
                (frames and any(data[k] < frames[-1][k] for k in ("ms","play_ms","game","video")))):
                raise ValueError(f"Bad frame {i}")
            data["index"] = i
            frames.append(data)
    if not frames:
        raise ValueError("No complete frame")
    return frames

def inspect(path, frames):
    stages = []
    for data in frames:
        if not stages or data["stage"] != stages[-1]:
            stages.append(data["stage"])
    live = [d for d in frames if d["mode"]==1]
    summary = dict(records=len(frames), incomplete_bytes=path.stat().st_size % SIZE,
                   stages=stages, samples_in_game=len(live), last=frames[-1])
    if live:
        summary.update(duration_ms=live[-1]["play_ms"]-live[0]["play_ms"],
                       positions=len({(r["x"],r["z"]) for r in live}),
                       max_shots=max(r["shots"] for r in live),
                       gameplay_frames=live[-1]["game"]-live[0]["game"])
    return summary

def encode(source, frames, output):
    from PIL import Image
    live = [r for r in frames if r["mode"]==1]
    if len(live)<2:
        raise ValueError("No gameplay to encode")
    # Use elapsed gameplay time, skipping the front-end and any loading screens.
    # Repeat the preceding captured frame, never synthesize movement or audio.
    duration = min(120000, live[-1]["play_ms"]-live[0]["play_ms"])
    if duration<125:
        raise ValueError("Capture too short")
    command=["ffmpeg","-hide_banner","-loglevel","error","-n","-f","rawvideo",
             "-pix_fmt","rgb24","-s","424x240","-r","24","-i","pipe:0","-an",
             "-c:v","libx264","-threads","2","-preset","veryfast","-crf","17",
             "-pix_fmt","yuv420p","-movflags","+faststart",str(output)]
    with source.open("rb") as f, subprocess.Popen(command,stdin=subprocess.PIPE) as encoder:
        idx = 0
        previous = -1
        for tick in range(duration*24//1000):
            t = live[0]["play_ms"] + tick*1000//24
            while idx+1<len(live) and live[idx+1]["play_ms"]<=t:
                idx+=1
            if idx!=previous:
                f.seek(live[idx]["index"]*SIZE+HEADER.size)
                palette=f.read(1024)
                image=Image.frombytes("P",(424,240),f.read(424*240))
                image.putpalette(bytes(v for i,v in enumerate(palette) if i%4!=3))
                rgb=image.convert("RGB").tobytes()
                previous=idx
            encoder.stdin.write(rgb)
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("ffmpeg failed")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source",type=Path)
    parser.add_argument("--mp4", type=Path)
    args=parser.parse_args()
    frames=read_frames(args.source)
    print(json.dumps(inspect(args.source,frames),indent=2))
    if args.mp4:
        encode(args.source,frames,args.mp4)
if __name__=="__main__":
    main()
