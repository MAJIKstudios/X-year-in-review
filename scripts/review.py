#!/usr/bin/env python3
"""Extract review frames and check video dimensions, duration and audio loudness."""
import argparse, json, math
from common import *
from prepare_audio import loudness

def ending_rms(video, duration):
    import subprocess
    import numpy as np
    start = max(0.0, duration - 0.5)
    p = subprocess.run(
        ["ffmpeg","-v","error","-ss",f"{start:.3f}","-i",str(video),"-t","0.5","-ac","1","-ar","16000","-f","f32le","-"],
        capture_output=True,
    )
    if p.returncode or not p.stdout:
        return None
    samples = np.frombuffer(p.stdout, dtype="<f4")
    if samples.size == 0:
        return None
    return float(np.sqrt(np.mean(np.square(samples))))

def margin_warnings(out, frames, dims):
    try:
        from PIL import Image
    except ImportError:
        return []
    w, h = dims
    safe = 60 if h > w else 48
    header = 220 if h > w else 110
    footer = 170 if h > w else 130
    warnings = []
    for fr in frames:
        if not any(str(label).startswith("settled_") for label in fr.get("labels") or []):
            continue
        path = Path(out) / fr["file"]
        if not path.is_file():
            continue
        im = Image.open(path).convert("RGB")
        px = im.load()
        hits = {"left": 0, "right": 0}
        samples = 0
        for y in range(header, max(header + 1, h - footer), 3):
            # Skip full-bleed ticker rows.
            edge = 0
            for x in range(0, w, 8):
                r, g, b = px[x, y]
                if r + g + b > 90:
                    edge += 1
            if edge > (w / 8) * 0.45:
                continue
            samples += 1
            for x in range(safe):
                r, g, b = px[x, y]
                if max(r, g, b) > 70 and (r + g + b) > 140:
                    hits["left"] += 1
                    break
            for x in range(w - safe, w):
                r, g, b = px[x, y]
                if max(r, g, b) > 70 and (r + g + b) > 140:
                    hits["right"] += 1
                    break
        if samples and (hits["left"] > samples * 0.08 or hits["right"] > samples * 0.08):
            warnings.append(
                f"{fr['file']} has bright content inside the {safe}px side margins "
                f"(left {hits['left']}/{samples}, right {hits['right']}/{samples})."
            )
    return warnings

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video",required=True,help="Rendered MP4")
    ap.add_argument("--beat-map",default="work/audio/beat_map.json")
    ap.add_argument("--stats",help="stats.json used for the render; required to review the optional circle scene")
    ap.add_argument("--out","--output-dir",dest="out",default="renders/review")
    ap.add_argument("--beat-every",type=int,default=8,help="Sample every N beats (default: 8, two bars)")
    a=ap.parse_args()
    if a.beat_every<1:
        ap.error("--beat-every must be at least 1")
    bm=read_json(a.beat_map)
    stats_path = a.stats
    if not stats_path:
        guess = Path(a.beat_map).resolve().parent.parent / "stats.json"
        if guess.is_file():
            stats_path = str(guess)
    stats=read_json(stats_path) if stats_path else {}
    bm=beat_map_for_stats(bm, stats)
    video=Path(a.video)
    out=Path(a.out)
    out.mkdir(parents=True,exist_ok=True)
    probe=json.loads(run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",video],text=True).stdout)
    vs=next(s for s in probe["streams"] if s["codec_type"]=="video")
    fps=30.0
    duration=float(probe["format"]["duration"])
    total=int(vs.get("nb_frames") or round(duration*fps))
    samples={}
    def add(frame,label):
        f=int(round(frame))
        if 0<=f<total:
            samples.setdefault(f,[]).append(label)

    drop=round(bm["drop"]*fps)
    for off in (-1,0,1,2,4,12):
        add(drop+off,f"drop{off:+d}")
    default_scenes = 11 if circle_enabled(stats) else 10
    sections=bm.get("sections") or [
        {"time":i*16*bm["beat_period"],"label":f"scene{i+1}"} for i in range(default_scenes)
    ]
    for i,s in enumerate(sections):
        f=round(s["time"]*fps)
        if i:
            for off in (-1,0,3,6):
                add(f+off,f"transition_{i+1}_{s['label']}_{off:+d}")
        end=round(sections[i+1]["time"]*fps) if i+1<len(sections) else total
        add(f+(end-f)*0.75,f"settled_{i+1}_{s['label']}")
    beats=bm.get("grid_beats") or [i*bm["beat_period"] for i in range(int(bm["duration"]/bm["beat_period"]))]
    for i in range(0,len(beats),a.beat_every):
        add(beats[i]*fps,f"beat_{i}")
    add(total-round(fps*1.5),"ending")

    frames=[]
    for f in sorted(samples):
        name=f"frame_{f:05d}.png"
        run(["ffmpeg","-v","error","-y","-ss",f"{f/fps:.6f}","-i",video,"-frames:v","1",out/name])
        frames.append({"frame":f,"time":round(f/fps,3),"labels":samples[f],"file":name})

    sheets=[]
    try:
        from PIL import Image,ImageDraw
        cols=5
        tw=270
        th=round(tw*vs["height"]/vs["width"])
        for n in range(0,len(frames),20):
            group=frames[n:n+20]
            sheet=Image.new("RGB",(cols*tw,math.ceil(len(group)/cols)*(th+24)),(24,24,24))
            draw=ImageDraw.Draw(sheet)
            for j,fr in enumerate(group):
                im=Image.open(out/fr["file"]).convert("RGB").resize((tw,th))
                x,y=(j%cols)*tw,(j//cols)*(th+24)
                sheet.paste(im,(x,y+24))
                draw.text((x+5,y+5),f'{fr["time"]:.2f}s  f{fr["frame"]}',fill=(255,255,255))
            name=f"contact_{n//20+1:02d}.jpg"
            sheet.save(out/name,quality=90)
            sheets.append(name)
    except ImportError:
        pass

    dims=(vs["width"],vs["height"])
    has_audio=any(s["codec_type"]=="audio" for s in probe["streams"])
    levels=loudness(video) if has_audio else None
    issues=[]
    layout_warnings=[]
    if dims not in ((1080,1920),(1080,1080)):
        issues.append(f"Unexpected dimensions: {dims}")
    if abs(duration-float(bm["duration"]))>0.2:
        issues.append(f"Video duration {duration:.2f}s differs from beat map {bm['duration']:.2f}s.")
    if not levels:
        issues.append("Video has no audio.")
    else:
        if abs(levels["integrated_lufs"]+14)>1:
            issues.append(f"Integrated loudness is {levels['integrated_lufs']} LUFS; expected about -14.")
        if levels["true_peak_dbtp"]>-1:
            issues.append(f"True peak is {levels['true_peak_dbtp']} dBTP; expected <= -1.")
        tail = ending_rms(video, duration)
        if tail is not None and tail > 0.02:
            issues.append(f"Last 0.5s RMS is {tail:.4f}; expected near silence after the ending fade.")
    layout_warnings.extend(margin_warnings(out, frames, dims))
    report={"video":video.name,"width":dims[0],"height":dims[1],"duration":duration,
            "loudness":levels,"technical_issues":issues,"layout_warnings":layout_warnings,
            "frames":frames,"contact_sheets":sheets}
    write_json(out/"review.json",report)
    print(json.dumps({k:v for k,v in report.items() if k!="frames"},indent=2))
    print(f"Extracted {len(frames)} frames to {out}. Inspect the images; layout warnings are heuristic only.")
    if issues:
        raise SystemExit(1)

if __name__=="__main__":
    main()
