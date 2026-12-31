#!/usr/bin/env python3
"""Analyze and master any soundtrack for the recap video."""
import argparse, hashlib, json, math, re, sys, warnings
import numpy as np
from scipy import signal
from scipy.ndimage import minimum_filter1d
from common import *

SR = 48000
DEFAULT_AUDIO = ROOT / "music" / "default_track_majik.aiff"
DEFAULT_MAP = ROOT / "music" / "default_track_majik.beatmap.json"
SCENE_LABELS = ["intro", "hero_drop", "highlights", "activity", "monthly", "themes", "posts", "milestones", "persona_montage", "outro"]
END_FADE_SECONDS = 2.0
END_HOLD_SECONDS = 0.5


def fade_ending(x, period, fade_seconds=END_FADE_SECONDS):
    """Fade over about 1.5–2s and land near silence on the final downbeat or phrase end."""
    y = np.asarray(x, dtype=np.float32).copy()
    fade = min(max(1.5, fade_seconds), 2.0, len(y) / SR)
    hold = min(END_HOLD_SECONDS, max(0.0, fade - 1.5))
    audible = max(0.05, fade - hold)
    n_hold = min(len(y), int(round(hold * SR)))
    n_audible = min(len(y) - n_hold, int(round(audible * SR)))
    if n_audible > 1:
        start = len(y) - n_hold - n_audible
        y[start:start + n_audible] *= np.cos(np.linspace(0, np.pi / 2, n_audible))[:, None]
    if n_hold:
        y[-n_hold:] = 0
    return y

def load_audio(path):
    p = run(["ffmpeg","-v","error","-i",str(path),"-vn","-f","f32le","-ac","2","-ar",str(SR),"-"])
    x = np.frombuffer(p.stdout, dtype="<f4").reshape(-1,2).copy()
    if len(x) == 0:
        raise ValueError("Audio file contains no audio.")
    if not np.isfinite(x).all():
        raise ValueError("Audio file contains invalid samples.")
    return x

def save_audio(path, x, codec="pcm_s24le"):
    import subprocess, tempfile
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg","-v","error","-y","-f","f32le","-ar",str(SR),"-ac","2","-i","-",
           "-c:a",codec,str(path)]
    p = subprocess.run(cmd, input=np.asarray(x,dtype="<f4").tobytes(), capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stderr.decode("utf-8","replace"))

def loudness(path):
    import subprocess
    p = subprocess.run(["ffmpeg","-hide_banner","-nostats","-i",str(path),"-map","0:a:0",
                        "-af","ebur128=peak=true","-f","null","-"], capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(p.stderr[-2000:])
    summary = p.stderr[p.stderr.rfind("Summary:"):]
    def get(pattern):
        m = re.search(pattern, summary)
        if not m:
            raise RuntimeError("Could not measure audio loudness.")
        return float(m.group(1))
    return {
        "integrated_lufs": get(r"I:\s*(-?[\d.]+|-inf)\s*LUFS"),
        "loudness_range_lu": get(r"LRA:\s*(-?[\d.]+)\s*LU"),
        "true_peak_dbtp": get(r"Peak:\s*(-?[\d.]+|-inf)\s*dBFS"),
    }

def peak_envelope(x):
    """Approximate per-sample true-peak envelope using 4x oversampling in chunks."""
    n = len(x)
    env = np.empty(n, dtype=np.float32)
    chunk, pad = SR * 10, 128
    for s in range(0, n, chunk):
        e = min(n, s + chunk)
        a, b = max(0, s-pad), min(n, e+pad)
        up = signal.resample_poly(x[a:b], 4, 1, axis=0)
        pk = np.max(np.abs(up), axis=1)
        pk = pk[:(b-a)*4].reshape(b-a, 4).max(axis=1)
        base = np.max(np.abs(x[a:b]), axis=1)
        env[s:e] = np.maximum(pk, base)[s-a:e-a]
    return env

def limit(x, ceiling_db=-1.5):
    ceiling = 10 ** (ceiling_db / 20)
    env = peak_envelope(x)
    if float(env.max(initial=0)) <= ceiling:
        return x, False
    # Work in short blocks to keep the lookahead limiter fast and stereo-linked.
    block = 48  # 1 ms
    n = len(x)
    nb = math.ceil(n / block)
    padded = np.zeros(nb * block, dtype=np.float32)
    padded[:n] = env
    peaks = padded.reshape(nb, block).max(axis=1)
    required = np.minimum(1.0, ceiling / np.maximum(peaks, 1e-12))
    attack = 5
    expanded = minimum_filter1d(required, size=2*attack+3, mode="nearest")
    release = math.exp(-1.0 / 100.0)  # ~100 ms
    g = np.empty(nb, dtype=np.float64)
    prev = 1.0
    for i, target in enumerate(expanded):
        if target < prev:
            prev = target
        else:
            prev = target + (prev-target) * release
        g[i] = prev
    # Smooth the attack without allowing the gain to rise above the required value.
    kernel = np.ones(attack) / attack
    gp = np.pad(g, (attack, attack), mode="edge")
    smooth = np.convolve(gp, kernel, mode="same")[attack:attack+nb]
    centers = np.arange(nb) * block + (block-1)/2
    gain = np.interp(np.arange(n), centers, smooth).astype(np.float32)
    y = x * gain[:,None]
    return y.astype(np.float32), True

def master(x, dest, target=-14.0):
    tmp = Path(dest).with_name(Path(dest).stem + ".measure.wav")
    try:
        save_audio(tmp, x, "pcm_f32le")
        initial = loudness(tmp)
        if not math.isfinite(initial["integrated_lufs"]):
            raise ValueError("Audio is silent or too short to measure loudness.")
        gain_db = target - initial["integrated_lufs"]
        ceiling = -1.5
        limited_any = False
        for _ in range(6):
            y, limited = limit(x * np.float32(10 ** (gain_db/20)), ceiling)
            limited_any |= limited
            save_audio(dest, y)
            measured = loudness(dest)
            diff = target - measured["integrated_lufs"]
            if measured["true_peak_dbtp"] > -1.0:
                ceiling -= measured["true_peak_dbtp"] + 1.2
                continue
            if abs(diff) <= 0.2:
                break
            gain_db += diff
        if measured["true_peak_dbtp"] > -1.0 or abs(measured["integrated_lufs"]-target) > 0.5:
            raise RuntimeError(f"Could not reach loudness target with transparent limiting: {measured}")
        return {"input": initial, "output": measured, "gain_db": round(gain_db,3), "limiter_applied": limited_any}
    finally:
        if tmp.exists():
            tmp.unlink()

def window_energy(csum, a, b):
    n = len(csum)-1
    a = int(max(0, min(n, round(a*SR))))
    b = int(max(0, min(n, round(b*SR))))
    if b <= a:
        return -120.0
    return 10 * math.log10(max(float(csum[b]-csum[a])/(b-a), 1e-12))

def cumulative(x):
    c = np.empty(len(x)+1, dtype=np.float64)
    c[0] = 0
    # Accumulate in chunks to limit temporary memory.
    step = SR*10
    for s in range(0,len(x),step):
        e = min(len(x),s+step)
        np.cumsum(np.square(x[s:e],dtype=np.float64), out=c[s+1:e+1])
        c[s+1:e+1] += c[s]
    return c

def analyze(x, bpm=None, drop_override=None):
    import librosa
    mono = x.mean(axis=1)
    if np.max(np.abs(mono)) < 1e-6:
        raise ValueError("Audio is silent.")
    y = librosa.resample(mono, orig_sr=SR, target_sr=22050)
    sr = 22050
    hop = 256
    onset = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
    kwargs = {"start_bpm": float(bpm)} if bpm else {}
    tempo, frames = librosa.beat.beat_track(onset_envelope=onset, sr=sr, hop_length=hop, **kwargs)
    beats = librosa.frames_to_time(frames, sr=sr, hop_length=hop)
    duration = len(x)/SR

    if len(beats) < 8 and not bpm:
        raise ValueError("Could not detect a steady beat. Pass --bpm to set the tempo.")
    period = 60.0 / float(bpm) if bpm else float(np.median(np.diff(beats)))
    if not 30 <= 60/period <= 300:
        raise ValueError("Detected tempo is outside the supported range (30–300 BPM). Pass --bpm.")

    if len(beats) >= 4:
        idx = np.zeros(len(beats))
        for i in range(1,len(beats)):
            idx[i] = idx[i-1] + max(1, round((beats[i]-beats[i-1])/period))
        if bpm:
            anchor = float(np.median(beats - idx*period))
        else:
            mask = np.ones(len(beats),dtype=bool)
            for _ in range(3):
                slope, anchor = np.polyfit(idx[mask], beats[mask], 1)
                mask = np.abs(beats-(slope*idx+anchor)) < max(0.035, period*0.12)
                if mask.sum() < 4:
                    break
            period = float(slope)
    else:
        anchor = 0.0

    # Refine phase against the start of transients, keeping the fitted tempo.
    anchor = anchor % period
    env_hop = 128
    frames = len(y) // env_hop
    energy = np.sqrt(np.mean(np.square(y[:frames*env_hop]).reshape(frames,env_hop),axis=1)+1e-12)
    flux = np.maximum(0, np.diff(np.log1p(energy*100),prepend=0))
    best_shift, best_value = 0.0, -1.0
    base_grid = np.arange(anchor,duration,period)
    for shift in np.linspace(-min(.08,period/4),min(.08,period/4),33):
        ids=np.rint((base_grid+shift)*sr/env_hop).astype(int)
        ids=ids[(ids>=0)&(ids<len(flux))]
        value=float(np.mean(flux[ids])) if len(ids) else 0
        if value>best_value:
            best_shift,best_value=float(shift),value
    anchor=(anchor+best_shift)%period
    grid=np.arange(anchor,duration,period)
    if len(grid)==0:
        raise ValueError("No beat grid could be built.")

    full = cumulative(mono)
    sos = signal.butter(4, 180, btype="low", fs=SR, output="sos")
    low = signal.sosfilt(sos, mono).astype(np.float32)
    low_c = cumulative(low)

    on_idx = np.clip(np.round(grid*sr/hop).astype(int), 0, len(onset)-1)
    low_onset = np.zeros(len(grid))
    spec = librosa.feature.melspectrogram(y=y, sr=sr, hop_length=hop, n_mels=32, fmax=2000)
    low_env = librosa.onset.onset_strength(S=librosa.power_to_db(spec[:6]), sr=sr, hop_length=hop)
    for i, j in enumerate(on_idx):
        low_onset[i] = float(np.max(low_env[max(0,j-2):min(len(low_env),j+3)], initial=0))
    phase_scores = [float(low_onset[p::4].mean()) if len(low_onset[p::4]) else 0 for p in range(4)]
    phase = int(np.argmax(phase_scores))

    bar = period*4
    # Combine loudness changes with spectral changes so compressed tracks still yield a useful drop.
    mel = librosa.power_to_db(librosa.feature.melspectrogram(y=y,sr=sr,hop_length=hop,n_mels=40),ref=np.max)
    beat_features=[]
    for i,t in enumerate(grid):
        lo=min(mel.shape[1]-1,int(t*sr/hop))
        hi=min(mel.shape[1],max(lo+1,int((t+period)*sr/hop)))
        beat_features.append(mel[:,lo:hi].mean(axis=1))
    F=np.asarray(beat_features)
    candidates=[]
    max_db=window_energy(full,0,duration)
    min_after=min(max(16.0,duration*.55),36.0)
    for i,t in enumerate(grid):
        t=float(t)
        if i<2 or duration-t<min_after or i+2>=len(F):
            continue
        b1=window_energy(full,t-bar,t)
        b2=window_energy(full,t-2*bar,t)
        a1=window_energy(full,t,t+bar)
        a2=window_energy(full,t,t+2*bar)
        lb=window_energy(low_c,t-bar,t)
        la=window_energy(low_c,t,t+bar)
        rise=.5*(a1-b1)+.5*(a2-b2)
        low_rise=max(la,max_db-40)-max(lb,max_db-40)
        before=F[max(0,i-8):i].mean(axis=0)
        after=F[i:min(len(F),i+8)].mean(axis=0)
        near_before=F[max(0,i-2):i].mean(axis=0)
        near_after=F[i:min(len(F),i+2)].mean(axis=0)
        spectral=.6*float(np.maximum(after-before,0).mean())+.4*float(np.maximum(near_after-near_before,0).mean())
        down=1.0 if i%4==phase else 0.0
        score=(.45*max(-20,min(30,rise))+.20*max(-20,min(30,low_rise))
               +1.2*spectral+.15*(a2-max_db)+.8*down)
        if t<4*bar-period*.25:
            score-=3
        candidates.append((score,i,t))

    detected = bool(candidates)
    if drop_override is not None:
        i = int(np.argmin(np.abs(grid-drop_override)))
        drop = float(grid[i])
        drop_index = i
    elif candidates:
        _, drop_index, drop = max(candidates)
        drop = float(drop)
    else:
        drop_index = min(len(grid)-1, phase+16)
        drop = float(grid[drop_index])

    # The drop defines a downbeat; use it as the phase for the whole grid.
    return {
        "period": period, "anchor": float(anchor), "drop": drop,
        "drop_index": int(drop_index), "detected_drop": detected,
        "source_beats": [round(float(b),6) for b in beats],
        "phase_scores": [round(v,4) for v in phase_scores],
    }

def make_sections(duration, period, drop):
    """Ten beat-aligned scenes. The hero starts exactly at the drop."""
    beat_end = duration / period
    drop_beat = int(round(drop/period))
    remaining = max(9, int(math.floor(beat_end + 0.05)) - drop_beat)
    # Prefer whole bars when the remaining length is a multiple of 9 bars.
    starts = [0, drop_beat]
    for i in range(1,9):
        raw = drop_beat + remaining*i/9
        bar_candidate = drop_beat + 4*round((raw-drop_beat)/4)
        if abs(bar_candidate-raw) < 0.01:
            b = int(bar_candidate)
        elif remaining >= 36:
            b = int(round(bar_candidate))
        else:
            b = int(round(raw))
        b = max(starts[-1]+1,b)
        starts.append(b)
    return [{"label": SCENE_LABELS[i], "beat": int(b), "bar": round(b/4,3), "time": round(b*period,6)}
            for i,b in enumerate(starts)]

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--audio", default=str(DEFAULT_AUDIO), help="Input audio; defaults to the bundled track")
    ap.add_argument("--out","--output-dir",dest="out",default="work",help="Working directory (default: work)")
    ap.add_argument("--beat-map",help="Use a previously verified beat map for this audio")
    ap.add_argument("--bpm",type=float,help="Override detected tempo")
    ap.add_argument("--drop",type=float,help="Override drop time in the source audio, in seconds")
    ap.add_argument("--max-duration",type=float,default=None,help="Maximum video duration in seconds (default: 40 bars, up to 90 seconds)")
    ap.add_argument("--reanalyze",action="store_true",help="Analyze even when a saved beat map is available")
    a = ap.parse_args()

    src = Path(a.audio).expanduser().resolve()
    if not src.is_file():
        raise SystemExit(f"Audio file not found: {src}")
    out = Path(a.out)
    out.mkdir(parents=True,exist_ok=True)
    x = load_audio(src)
    source_duration = len(x)/SR
    saved = Path(a.beat_map) if a.beat_map else (DEFAULT_MAP if src == DEFAULT_AUDIO.resolve() else None)
    if a.reanalyze or a.bpm or a.drop is not None:
        if a.beat_map:
            ap.error("--beat-map cannot be combined with --reanalyze, --bpm or --drop.")
        saved = None

    dest = out/"audio"/"soundtrack.wav"
    if saved:
        bm = read_json(saved)
        if abs(float(bm["duration"])-source_duration) > 0.15:
            raise SystemExit("The saved beat map duration does not match this audio. Analyze the audio without --beat-map.")
        if bm.get("source_sha256"):
            h = hashlib.sha256(src.read_bytes()).hexdigest()
            if h != bm["source_sha256"]:
                raise SystemExit("The saved beat map belongs to a different audio file.")
        y = x.copy()
        period = float(bm["beat_period"])
        drop = float(bm["drop"])
        edit = {"source_start":0.0,"leading_silence":0.0,"trimmed":False}
        method = bm.get("grid_method","saved beat map")
        detected_beats = None
    else:
        if source_duration < 20:
            raise SystemExit("Choose an audio track at least 20 seconds long.")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            info = analyze(x,a.bpm,a.drop)
        period, drop_src = info["period"], info["drop"]
        intro = 16*period
        start = drop_src-intro
        leading = max(0.0,-start)
        s0 = max(0,int(round(start*SR)))
        y = x[s0:]
        if leading > 0:
            y = np.concatenate([np.zeros((int(round(leading*SR)),2),dtype=np.float32),y])
            edit_start = -leading
        else:
            edit_start = s0/SR
        drop = drop_src-edit_start

        # Default length: 40 bars, limited by --max-duration.
        target_bars = 40
        target = max(20.0,a.max_duration) if a.max_duration is not None else min(target_bars*4*period,90.0)
        if target < len(y)/SR:
            # End on a downbeat where possible.
            bars = int(math.floor(target/(4*period)+1e-6))
            end = bars*4*period if bars >= 13 else target
        else:
            end = len(y)/SR
        trimmed = end < len(y)/SR - 0.05
        y = y[:int(round(end*SR))].copy()
        if len(y)/SR < 20:
            raise SystemExit("Less than 20 seconds remain after aligning the drop. Choose another --drop or a longer track.")

        # Short anti-click fade at a cut; preserve audio that naturally starts at zero.
        if abs(edit_start) > 0.001:
            n = min(len(y),int(0.01*SR))
            offset = int(round(leading*SR))
            y[offset:offset+n] *= np.linspace(0,1,len(y[offset:offset+n]))[:,None]
        y = fade_ending(y, period)
        edit = {"source_start":round(edit_start,6),"source_drop":round(drop_src,6),
                "leading_silence":round(leading,6),"trimmed":trimmed,
                "end_fade_seconds": END_FADE_SECONDS}
        method = "Constant BPM grid fitted to detected beats; downbeats anchored to the detected drop"
        detected_beats = [round(b-edit_start,6) for b in info["source_beats"] if 0 <= b-edit_start < len(y)/SR]
        bm = {}

    if saved:
        y = fade_ending(y, period)
        edit = {**edit, "end_fade_seconds": END_FADE_SECONDS}

    levels = master(y,dest)
    duration = len(y)/SR
    count = int(math.floor(duration/period+1e-5))
    grid = [round(i*period,6) for i in range(count+1) if i*period <= duration+1e-5]
    if saved and bm.get("sections"):
        sections = bm["sections"]
    else:
        sections = make_sections(duration,period,drop)
    result = {
        "audio":"audio/soundtrack.wav",
        "source":src.name,
        "duration":round(duration,6),
        "tempo":round(60/period,4),
        "beat_period":period,
        "bar_period":period*4,
        "bars":max(1,int(round(duration/(period*4)))),
        "drop":round(drop,6),
        "grid_beats":grid,
        "grid_downbeats":grid[::4],
        "grid_method":method,
        "sections":sections,
        "edit":edit,
        "loudness":levels,
    }
    if detected_beats is not None:
        result["detected_beats"] = detected_beats
    write_json(out/"audio"/"beat_map.json",result)
    print(json.dumps({k:result[k] for k in ("duration","tempo","drop","loudness")},indent=2))
    print(f"Wrote {dest} and {out/'audio'/'beat_map.json'}")

if __name__ == "__main__":
    try:
        main()
    except (ValueError,RuntimeError) as e:
        raise SystemExit(str(e))
