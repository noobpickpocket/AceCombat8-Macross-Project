"""Preprocess Macross 30 YF-29 beam weapon & transform WAV files for UE 5.4.4 SoundWave import.

Outputs 48 kHz / 16-bit mono PCM WAV files (silence-trimmed, peak-normalized, click-free fades)
into art_source/stageB_m30_model/audio/.

Usage:
  python scripts/build_yf29_m30_audio.py
"""

from __future__ import annotations

import array
import math
import wave
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RES_ROOT = REPO_ROOT / "YF29_Resources"
SRC_DIR = RES_ROOT / "02_音效" / "WAV"
OUT_DIR = REPO_ROOT / "art_source" / "stageB_m30_model" / "audio"
TARGET_SR = 48000


@dataclass(frozen=True)
class AudioSpec:
    out_name: str
    src_name: str
    max_duration: float | None = None
    fade_in_ms: float = 3.0
    fade_out_ms: float = 40.0
    target_peak: float = 0.89  # ~ -1.0 dBFS


@dataclass(frozen=True)
class LayerSpec:
    rel_path: str
    gain: float = 1.0
    delay_sec: float = 0.0
    fit_dur: float = 0.0  # >0 gently speeds up (<=1.25x) & fades tail to match 0.85s transform


@dataclass(frozen=True)
class MixSpec:
    out_name: str
    layers: tuple[LayerSpec, ...]
    target_peak: float = 0.90


MIX_SPECS: tuple[MixSpec, ...] = (
    # F -> G: V1 (SE_ID_035 VF变形) + A1 (SE_ID_160 空气制动) + L2 (SE_ID_244 结尾锁止 @ 0.62s)
    MixSpec(
        "SW_YF29_Transform_F2G",
        (
            LayerSpec("02_音效/WAV/SE_ID_035_VF 变形.wav", gain=1.00, delay_sec=0.00, fit_dur=0.92),
            LayerSpec("02_音效/WAV/SE_ID_160_空气制动.wav", gain=0.55, delay_sec=0.04, fit_dur=0.98),
            LayerSpec("02_音效/WAV/SE_ID_244.wav", gain=0.72, delay_sec=0.62, fit_dur=0.0),
        ),
    ),
    # G -> B: V1 (SE_ID_035 VF变形) + A2 (SE_ID_245 小型推进器) + L2 (SE_ID_244 结尾锁止 @ 0.62s)
    MixSpec(
        "SW_YF29_Transform_G2B",
        (
            LayerSpec("02_音效/WAV/SE_ID_035_VF 变形.wav", gain=1.00, delay_sec=0.00, fit_dur=0.92),
            LayerSpec("02_音效/WAV/SE_ID_245_小型推进器.wav", gain=0.55, delay_sec=0.04, fit_dur=0.98),
            LayerSpec("02_音效/WAV/SE_ID_244.wav", gain=0.72, delay_sec=0.62, fit_dur=0.0),
        ),
    ),
    # B -> F: M5 (stream_se/str_se103) + A3 (SE_ID_052 大型推进器) + L2 (SE_ID_244 结尾锁止 @ 0.62s)
    MixSpec(
        "SW_YF29_Transform_B2F",
        (
            LayerSpec("02_音效/流式音效/WAV/str_se103.wav", gain=1.00, delay_sec=0.00, fit_dur=0.92),
            LayerSpec("02_音效/WAV/SE_ID_052_大型推进器.wav", gain=0.55, delay_sec=0.04, fit_dur=0.98),
            LayerSpec("02_音效/WAV/SE_ID_244.wav", gain=0.72, delay_sec=0.62, fit_dur=0.0),
        ),
    ),
)


SPECS: tuple[AudioSpec, ...] = (
    # EMLB Dorsal Twin Heavy Quantum Beam Cannon candidates
    AudioSpec("SW_YF29_EMLB_TwinBeam", "SE_ID_101_双联光束.wav", max_duration=1.30, fade_in_ms=8.0, fade_out_ms=65.0),
    AudioSpec("SW_YF29_EMLB_HeavyLaser", "SE_ID_239.wav", max_duration=1.65, fade_in_ms=10.0, fade_out_ms=90.0),
    AudioSpec("SW_YF29_EMLB_Cannon", "SE_ID_027_加农炮.wav", max_duration=1.65, fade_in_ms=12.0, fade_out_ms=100.0),
    # GUN (Gunpod Beam) candidates
    AudioSpec("SW_YF29_Gun_BeamPulse", "SE_ID_024_光束步枪发射.wav", max_duration=0.38, fade_in_ms=3.0, fade_out_ms=55.0),
    AudioSpec("SW_YF29_Gun_GunpodBeam", "SE_ID_030_机炮舱光束.wav", max_duration=0.45, fade_in_ms=3.0, fade_out_ms=65.0),
    AudioSpec("SW_YF29_Gun_FighterGunpod", "SE_ID_165_机炮舱·战机.wav", max_duration=0.42, fade_in_ms=3.0, fade_out_ms=55.0),
    AudioSpec("SW_YF29_Gun_RapidCannon", "SE_ID_152_机枪.wav", max_duration=0.58, fade_in_ms=5.0, fade_out_ms=110.0),
    # Dorsal Turret Transform Deploy / Stow / Lock
    AudioSpec("SW_YF29_Transform_Deploy", "SE_ID_035_VF 变形.wav", max_duration=1.35, fade_in_ms=4.0, fade_out_ms=55.0),
    AudioSpec("SW_YF29_Transform_WeaponDeploy", "SE_ID_272_武器换装.wav", max_duration=0.81, fade_in_ms=4.0, fade_out_ms=45.0),
    AudioSpec("SW_YF29_Transform_Stow", "SE_ID_018_MA 变形.wav", max_duration=1.02, fade_in_ms=4.0, fade_out_ms=50.0),
    AudioSpec("SW_YF29_Transform_Lock", "SE_ID_244.wav", max_duration=0.40, fade_in_ms=3.0, fade_out_ms=35.0),
)


def read_mono_float(path: Path) -> tuple[list[float], int]:
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        nf = wf.getnframes()
        raw = wf.readframes(nf)
    if sw != 2:
        raise ValueError(f"Expected 16-bit PCM WAV for {path.name}, got {sw * 8}-bit")
    samples = array.array("h")
    samples.frombytes(raw)
    if ch == 1:
        mono = [s / 32768.0 for s in samples]
    else:
        inv = 1.0 / (ch * 32768.0)
        mono = [sum(samples[i : i + ch]) * inv for i in range(0, len(samples), ch)]
    return mono, sr


def trim_silence(samples: list[float], threshold_ratio: float = 0.015) -> list[float]:
    peak = max((abs(x) for x in samples), default=0.0)
    if peak <= 1e-6:
        return samples
    thresh = peak * threshold_ratio
    start = 0
    while start < len(samples) and abs(samples[start]) < thresh:
        start += 1
    end = len(samples) - 1
    while end > start and abs(samples[end]) < thresh:
        end -= 1
    return samples[start : end + 1]


def resample_cubic(samples: list[float], src_sr: int, dst_sr: int) -> list[float]:
    if src_sr == dst_sr or len(samples) < 4:
        return list(samples)
    ratio = src_sr / float(dst_sr)
    dst_len = max(1, int(round(len(samples) * dst_sr / float(src_sr))))
    n = len(samples)
    out = [0.0] * dst_len
    for i in range(dst_len):
        pos = i * ratio
        idx = int(pos)
        t = pos - idx
        p0 = samples[max(0, idx - 1)]
        p1 = samples[min(n - 1, idx)]
        p2 = samples[min(n - 1, idx + 1)]
        p3 = samples[min(n - 1, idx + 2)]
        # Catmull-Rom cubic interpolation for smooth upsampling without harsh aliasing
        a0 = -0.5 * p0 + 1.5 * p1 - 1.5 * p2 + 0.5 * p3
        a1 = p0 - 2.5 * p1 + 2.0 * p2 - 0.5 * p3
        a2 = -0.5 * p0 + 0.5 * p2
        a3 = p1
        out[i] = ((a0 * t + a1) * t + a2) * t + a3
    return out


def apply_fades_and_normalize(samples: list[float], sr: int, spec: AudioSpec) -> list[float]:
    if spec.max_duration is not None:
        max_n = int(round(spec.max_duration * sr))
        if len(samples) > max_n:
            samples = samples[:max_n]

    # Remove DC offset
    mean_val = sum(samples) / max(1, len(samples))
    samples = [x - mean_val for x in samples]

    # Normalize to target peak
    peak = max((abs(x) for x in samples), default=0.0)
    if peak > 1e-6:
        gain = spec.target_peak / peak
        samples = [x * gain for x in samples]

    # Smooth cosine fade-in / fade-out
    n = len(samples)
    fi = min(n // 4, int(round(spec.fade_in_ms * 0.001 * sr)))
    for i in range(fi):
        w = 0.5 * (1.0 - math.cos(math.pi * i / float(max(1, fi))))
        samples[i] *= w

    fo = min(n // 2, int(round(spec.fade_out_ms * 0.001 * sr)))
    for i in range(fo):
        w = 0.5 * (1.0 - math.cos(math.pi * i / float(max(1, fo))))
        samples[n - 1 - i] *= w

    return samples


def write_pcm16_wav(path: Path, samples: list[float], sr: int) -> None:
    pcm = array.array("h", (max(-32767, min(32767, int(round(x * 32767.0)))) for x in samples))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def build_mix_track(mix: MixSpec, sr: int) -> list[float]:
    rendered_layers: list[tuple[int, list[float]]] = []
    max_end = 0
    for ly in mix.layers:
        src = RES_ROOT / ly.rel_path
        if not src.exists():
            raise FileNotFoundError(f"Missing mix layer WAV: {src}")
        mono, src_sr = read_mono_float(src)
        # Normalize each layer peak to 0.88 before mixing (exact match with audition studio)
        pk = max((abs(x) for x in mono), default=0.0)
        if pk > 1e-6:
            g = 0.88 / pk
            mono = [x * g for x in mono]
        dur = len(mono) / float(src_sr)
        eff_sr = src_sr
        cut_len_sec = None
        if ly.fit_dur > 0.0 and dur > ly.fit_dur * 1.15:
            rate = min(1.25, dur / ly.fit_dur)
            eff_sr = int(round(src_sr * rate))
            cut_len_sec = min(dur / rate, ly.fit_dur + 0.22)
        res = resample_cubic(mono, eff_sr, sr)
        if cut_len_sec is not None:
            max_n = int(round(cut_len_sec * sr))
            if len(res) > max_n:
                res = res[:max_n]
            # 120 ms smooth fade-out on trimmed tail
            fo = min(len(res) // 2, int(round(0.120 * sr)))
            for i in range(fo):
                w = 0.5 * (1.0 - math.cos(math.pi * i / float(max(1, fo))))
                res[len(res) - 1 - i] *= w
        else:
            fo = min(len(res) // 3, int(round(0.035 * sr)))
            for i in range(fo):
                w = 0.5 * (1.0 - math.cos(math.pi * i / float(max(1, fo))))
                res[len(res) - 1 - i] *= w
        # 3 ms click-free fade-in
        fi = min(len(res) // 4, int(round(0.003 * sr)))
        for i in range(fi):
            w = 0.5 * (1.0 - math.cos(math.pi * i / float(max(1, fi))))
            res[i] *= w
        scaled = [x * ly.gain for x in res]
        start_idx = int(round(ly.delay_sec * sr))
        rendered_layers.append((start_idx, scaled))
        max_end = max(max_end, start_idx + len(scaled))

    out = [0.0] * max_end
    for start_idx, samples in rendered_layers:
        for i, v in enumerate(samples):
            out[start_idx + i] += v

    # Remove DC offset & gentle soft-clip / peak normalize to target_peak
    mean_val = sum(out) / max(1, len(out))
    out = [x - mean_val for x in out]
    pk = max((abs(x) for x in out), default=0.0)
    if pk > 1e-6:
        gain = mix.target_peak / pk
        out = [x * gain for x in out]
    return out


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for spec in SPECS:
        src = SRC_DIR / spec.src_name
        if not src.exists():
            raise FileNotFoundError(f"Missing source WAV: {src}")
        mono, src_sr = read_mono_float(src)
        trimmed = trim_silence(mono)
        resampled = resample_cubic(trimmed, src_sr, TARGET_SR)
        processed = apply_fades_and_normalize(resampled, TARGET_SR, spec)
        out_path = OUT_DIR / f"{spec.out_name}.wav"
        write_pcm16_wav(out_path, processed, TARGET_SR)
        print(
            f"[AUDIO] {spec.out_name}.wav <- {spec.src_name} "
            f"({src_sr}Hz -> {TARGET_SR}Hz, dur={len(processed)/TARGET_SR:.2f}s, {out_path.stat().st_size} B)"
        )
    for mix in MIX_SPECS:
        mixed = build_mix_track(mix, TARGET_SR)
        out_path = OUT_DIR / f"{mix.out_name}.wav"
        write_pcm16_wav(out_path, mixed, TARGET_SR)
        print(
            f"[MIX]   {mix.out_name}.wav <- {len(mix.layers)} layers "
            f"({TARGET_SR}Hz, dur={len(mixed)/TARGET_SR:.2f}s, {out_path.stat().st_size} B)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
