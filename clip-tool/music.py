"""Pick stable music per clip and render one speech-aware backing track for both players."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
from tempfile import NamedTemporaryFile

EXTENSIONS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus"}


def collection(folder):
    root = Path(folder).expanduser().resolve()
    tracks = sorted(f.name for f in root.iterdir() if f.is_file() and f.suffix.lower() in EXTENSIONS)
    if not tracks:
        raise ValueError("Choose a folder containing music files.")
    return {"folder": str(root), "tracks": tracks, "seed": secrets.token_hex(8)}


def selected(p, c):
    pool = p.get("music") or {}
    tracks = pool.get("tracks", [])
    d = p["decisions"].get(c, {})
    if not tracks or d.get("music_off"): return None
    number = int.from_bytes(hashlib.sha256((pool["seed"]+c).encode()).digest()[:8], "big")
    return Path(pool["folder"]) / tracks[(number + d.get("music_next", 0)) % len(tracks)]


def level(p, c):
    return min(.4, max(0., float(p["decisions"].get(c, {}).get("music_level", .16))))


def signature(p, c):
    track = selected(p,c)
    if not track: return None
    return [str(track), track.stat().st_mtime_ns if track.is_file() else None, level(p,c), "speech-bed-v1"]


def bed(p, c, cuts):
    track = selected(p,c)
    if not track or not track.is_file():
        raise ValueError(f"Music file unavailable: {track}. Choose another track or turn music off.")
    voice = p["source"]
    key = [signature(p,c)[:2], voice, Path(voice).stat().st_mtime_ns, cuts, "speech-bed-v1"]
    cache = p.dir / ".cache" / "music"
    cache.mkdir(parents=True, exist_ok=True)
    target = cache / (hashlib.sha256(json.dumps(key).encode()).hexdigest() + ".m4a")
    if target.is_file(): return target
    inputs, filters = [], []
    for i,(s,e) in enumerate(cuts):
        inputs += ["-ss",str(s),"-t",str(e-s),"-i",voice]
        filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,asetpts=PTS-STARTPTS[a{i}]")
    count = len(cuts)
    duration = sum(e-s for s,e in cuts)
    inputs += ["-stream_loop","-1","-i",str(track)]
    chain = "".join(f"[a{i}]" for i in range(count))
    filters += [
        f"{chain}concat=n={count}:v=0:a=1,asplit[key][envelope]",
        "[envelope]aeval=abs(val(0)),lowpass=f=5,aeval='min(1,0.008+2*max(0,val(0)))',pan=stereo|c0=c0|c1=c0[cap]",
        f"[{count}:a]atrim=duration={duration},asetpts=PTS-STARTPTS,loudnorm=I=-18:TP=-3:LRA=10,aresample=48000,aformat=channel_layouts=stereo,alimiter=limit=0.35:level=0[music]",
        "[music][key]sidechaincompress=threshold=.04:ratio=5:attack=12:release=220[ducked]",
        f"[ducked][cap]amultiply,afade=t=in:d=0.12,afade=t=out:st={max(0,duration-.3)}:d=0.3[out]"
    ]
    # A preview request and an export may finish concurrently. Publish only complete files.
    with NamedTemporaryFile(dir=cache,suffix=".m4a",delete=False) as tmp: partial = Path(tmp.name)
    try:
        subprocess.run(["ffmpeg","-v","error","-y",*inputs,"-filter_complex",";".join(filters),
                        "-map","[out]","-t",str(duration),"-c:a","aac","-b:a","160k",str(partial)],check=True)
        os.replace(partial,target)
    finally:
        partial.unlink(missing_ok=True)
    return target
