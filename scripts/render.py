#!/usr/bin/env python3
"""Render vertical 1080x1920 and/or square 1080x1080 recap videos or stills."""
import argparse, os, shutil, subprocess, sys, tempfile
from common import *
from data_check import require_check, validate
from presentation import merge_config

def stream(cmd, cwd=None):
    p = subprocess.run([str(c) for c in cmd], cwd=cwd)
    if p.returncode:
        raise SystemExit(f"Command failed with exit code {p.returncode}: {cmd[0]}")

def find_headless_shell():
    roots = [
        ROOT / "remotion" / "node_modules" / ".remotion" / "chrome-headless-shell",
        Path.home() / ".remotion" / "chrome-headless-shell",
    ]
    found = []
    for root in roots:
        if root.is_dir():
            found.extend(p for p in root.rglob("chrome-headless-shell") if p.is_file())
            found.extend(p for p in root.rglob("chrome-headless-shell.exe") if p.is_file())
    return str(sorted(found)[-1].resolve()) if found else None

def find_browser(explicit=None):
    chosen = explicit or os.environ.get("REMOTION_BROWSER_EXECUTABLE")
    if chosen:
        p = Path(chosen).expanduser()
        if p.is_file():
            return str(p.resolve())
        found = shutil.which(chosen)
        if found:
            return found
        raise SystemExit(f"Browser executable not found: {chosen}")
    shell = find_headless_shell()
    if shell:
        return shell
    # System Chrome no longer supports the old headless mode Remotion needs.
    # Prefer Chromium builds, then let Remotion download chrome-headless-shell.
    for name in ("chromium","chromium-browser"):
        found = shutil.which(name)
        if found:
            return found
    return None  # Remotion downloads its own browser when needed.

def preserve(path):
    path = Path(path)
    if path.exists():
        folder = path.parent / "attempts"
        folder.mkdir(parents=True,exist_ok=True)
        i=1
        while (folder / f"{path.stem}_attempt{i}{path.suffix}").exists():
            i+=1
        shutil.move(str(path),str(folder / f"{path.stem}_attempt{i}{path.suffix}"))

def resolve_wordmark(value):
    if not value:
        return None
    p=Path(value).expanduser()
    candidates=[p] if p.is_absolute() else [Path.cwd()/p,ROOT/p]
    for c in candidates:
        if c.is_file():
            return c.resolve()
    raise SystemExit(f"Wordmark file not found: {value}")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stats",required=True,help="Checked stats.json")
    ap.add_argument("--config",help="Optional presentation config JSON")
    ap.add_argument("--work",default="work",help="Working directory containing audio/ (default: work)")
    ap.add_argument("--audio",help="Prepared master audio; default <work>/audio/soundtrack.wav")
    ap.add_argument("--beat-map",help="Beat map for the prepared audio; default <work>/audio/beat_map.json")
    ap.add_argument("--out","--output-dir",dest="out",default="renders",help="Output directory (default: renders)")
    ap.add_argument("--format",choices=["vertical","square","both"],default="both")
    ap.add_argument("--wordmark",help="Optional transparent PNG, SVG or WebP shown as a persistent bottom-right overlay")
    ap.add_argument("--no-wordmark",action="store_true",help="Disable any configured wordmark")
    ap.add_argument("--browser",help="chrome-headless-shell or Chromium executable. Prefer the binary from: npx remotion browser ensure")
    ap.add_argument("--concurrency",type=int,default=4)
    ap.add_argument("--draft",action="store_true",help="Disable motion blur for a faster preview")
    ap.add_argument("--still",type=int,metavar="FRAME",help="Render a single PNG at this frame")
    ap.add_argument("--start",type=float,default=0,help="Start time in seconds for a partial preview")
    ap.add_argument("--duration",type=float,help="Duration in seconds for a partial preview")
    a=ap.parse_args()

    require_check(a.stats)
    stats=read_json(a.stats)
    if a.config:
        stats=merge_config(stats,read_json(a.config))
        errors,_,_=validate(stats)
        if errors:
            raise SystemExit("Configuration failed validation: "+"; ".join(errors))

    work=Path(a.work).resolve()
    audio=Path(a.audio).resolve() if a.audio else work/"audio"/"soundtrack.wav"
    beat_path=Path(a.beat_map).resolve() if a.beat_map else work/"audio"/"beat_map.json"
    for p in (audio,beat_path):
        if not p.is_file():
            raise SystemExit(f"Missing {p}. Run scripts/prepare_audio.py first.")
    bm=beat_map_for_stats(read_json(beat_path), stats)
    fps=30
    total=max(1,round(float(bm["duration"])*fps))
    out=Path(a.out).resolve()
    out.mkdir(parents=True,exist_ok=True)

    remotion=ROOT/"remotion"
    cli=remotion/"node_modules"/".bin"/("remotion.cmd" if os.name=="nt" else "remotion")
    if not cli.exists():
        raise SystemExit("Remotion is not installed. Run: npm ci --prefix remotion")
    browser=find_browser(a.browser)
    formats=["vertical","square"] if a.format=="both" else [a.format]

    mark=None
    if not a.no_wordmark:
        configured=stats.get("wordmark") or (stats.get("brand") or {}).get("wordmark")
        if a.wordmark:
            mark=resolve_wordmark(a.wordmark)
        elif configured:
            p=Path(configured).expanduser()
            mark=p if p.is_absolute() else ROOT/p
            if not mark.is_file():
                raise SystemExit(f"Wordmark file not found: {configured}")
        if mark and mark.suffix.lower() not in (".png",".svg",".webp",".jpg",".jpeg"):
            raise SystemExit("Wordmark must be a PNG, SVG, WebP or JPEG image.")
    if a.no_wordmark:
        stats.setdefault("brand",{})["wordmark_text"]=""

    with tempfile.TemporaryDirectory(prefix="x-year-in-review-") as td:
        tmp=Path(td)
        public=tmp/"public"
        (public/"fonts").mkdir(parents=True)
        shutil.copytree(remotion/"public"/"fonts",public/"fonts",dirs_exist_ok=True)
        (public/"audio").mkdir()
        audio_name="audio/soundtrack"+audio.suffix.lower()
        shutil.copy2(audio,public/audio_name)
        wm=None
        if mark:
            (public/"assets").mkdir()
            wm="assets/wordmark"+mark.suffix.lower()
            shutil.copy2(mark,public/wm)

        props={"stats":stats,"beatMap":bm,"audio":audio_name,"wordmark":wm,"motionBlur":not a.draft}
        props_path=tmp/"props.json"
        write_json(props_path,props)
        common=[]
        if browser:
            common.append(f"--browser-executable={browser}")
        bundle=tmp/"bundle"
        stream([cli,"bundle","src/index.ts",f"--out-dir={bundle}",f"--public-dir={public}"],cwd=remotion)

        for fmt in formats:
            comp="Vertical" if fmt=="vertical" else "Square"
            if a.still is not None:
                if not 0 <= a.still < total:
                    raise SystemExit(f"Still frame must be between 0 and {total-1}.")
                dest=out/f"recap_{fmt}_{a.still}.png"
                stream([cli,"still",bundle,comp,dest,f"--frame={a.still}",f"--props={props_path}",*common],cwd=remotion)
                print(dest)
                continue

            first=max(0,round(a.start*fps))
            last=total-1 if a.duration is None else min(total-1,first+max(1,round(a.duration*fps))-1)
            if first>=total or last<first:
                raise SystemExit("Requested preview range is outside the video.")
            partial=first!=0 or last!=total-1
            suffix="_preview" if partial else ""
            dest=out/f"recap_{fmt}{suffix}.mp4"
            temp=tmp/f"{fmt}.mp4"
            cmd=[cli,"render",bundle,comp,temp,f"--props={props_path}","--codec=h264",
                 "--crf=24" if a.draft else "--crf=16",f"--concurrency={a.concurrency}",
                 "--muted","--pixel-format=yuv420p",*common]
            if partial:
                cmd.append(f"--frames={first}-{last}")
            stream(cmd,cwd=remotion)

            # Mux the mastered soundtrack directly for consistent loudness in both formats.
            length=(last-first+1)/fps
            muxed=tmp/f"{fmt}_muxed.mp4"
            filt=f"[1:a]atrim=start={first/fps:.6f}:duration={length:.6f},asetpts=PTS-STARTPTS[a]"
            run(["ffmpeg","-v","error","-y","-i",temp,"-i",audio,"-filter_complex",filt,
                 "-map","0:v:0","-map","[a]","-c:v","copy","-c:a","aac","-b:a","256k",
                 "-movflags","+faststart",muxed])
            from prepare_audio import loudness
            levels=loudness(muxed)
            if not partial and levels["true_peak_dbtp"]>-1.0:
                gain=-1.2-levels["true_peak_dbtp"]
                fixed=tmp/f"{fmt}_fixed.mp4"
                run(["ffmpeg","-v","error","-y","-i",muxed,"-c:v","copy",
                     "-af",f"volume={gain:.2f}dB","-c:a","aac","-b:a","256k","-movflags","+faststart",fixed])
                muxed=fixed
                levels=loudness(muxed)
            preserve(dest)
            shutil.copy2(muxed,dest)
            print(f"Rendered {dest} | {levels['integrated_lufs']} LUFS | {levels['true_peak_dbtp']} dBTP")

if __name__=="__main__":
    main()
