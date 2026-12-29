"""Generate standalone offline HTML audition playlist for YF-29 F<->G<->B transform SFX.

Scans curated candidates across ALL Macross 30 audio pools in the repo:
  - YF29_Resources/02_音效/WAV/          (BANK_SE.nub decoded WAVs)
  - YF29_Resources/02_音效/流式音效/WAV/  (stream_se 48kHz AT3 decoded WAVs)

Outputs:
  art_source/stageB_m30_model/audio/YF29_Transform_Audio_Playlist.html
"""

from __future__ import annotations

import array
import base64
import json
import math
import wave
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RES_ROOT = REPO_ROOT / "YF29_Resources"
OUT_HTML = REPO_ROOT / "art_source" / "stageB_m30_model" / "audio" / "YF29_Transform_Audio_Playlist.html"

MAX_PLAY_SR = 24000

TRACK_SPECS = [
    # Group 1: Core VF / MA Transform (V1-V4)
    {
        "code": "V1",
        "cat": "core",
        "label": "VF 变形（正统主音）",
        "rel": "02_音效/WAV/SE_ID_035_VF 变形.wav",
        "orig": "VF変形Fbc.vag (SE_ID_035 / 188)",
        "tag": "强烈推荐 · 已在Pak内",
        "desc": "Macross 30 正统 VF 多段机械变形主音：多级折合 + 伺服电机 + 金属锁止，质感最还原动画/原作。已 cook 为 SW_YF29_Transform_Deploy，当前未被机体变形启用。",
        "rec": "F→G / G→B",
    },
    {
        "code": "V2",
        "cat": "core",
        "label": "MA 变形（紧凑折收）",
        "rel": "02_音效/WAV/SE_ID_018_MA 变形.wav",
        "orig": "018_MA変形.vag (SE_ID_018 / 084)",
        "tag": "推荐 · 已在Pak内",
        "desc": "紧凑型液压折收 + 金属锁止，1.02s 长度非常贴合游戏内 0.85s 单段变形节奏，特别适合 B→F 收回战机或 G→B 展开。已 cook 为 SW_YF29_Transform_Stow。",
        "rec": "B→F / G→B",
    },
    {
        "code": "V3",
        "cat": "core",
        "label": "经典 Transform（复古升频）",
        "rel": "02_音效/WAV/SE_ID_166_变形.wav",
        "orig": "166_Transform_11k.vag (SE_ID_166)",
        "tag": "经典怀旧",
        "desc": "复古 Macross 风格的高音调电机/涡轮升频变形声（11kHz 采样率略复古，适合偏好老一代 VF 变身感的方案）。",
        "rec": "F→G / 全段",
    },
    {
        "code": "V4",
        "cat": "core",
        "label": "流式 · 重机械变形联动",
        "rel": "02_音效/流式音效/WAV/str_se115.wav",
        "orig": "stream_se/str_se115.at3 (48kHz Stereo)",
        "tag": "48kHz 流式宝藏",
        "desc": "从 48kHz 流式音效库挖出的高清重机械联动变形音，低中频扎实、折合锁止层次分明，音质远高于 11k/22k 旧 VAG。",
        "rec": "F→G / G→B / B→F",
    },

    # Group 2: Heavy Mechanical Folding / Hydraulics (M1-M7)
    {
        "code": "M1",
        "cat": "mech",
        "label": "流式 · 金属折叠机构切换",
        "rel": "02_音效/流式音效/WAV/206.wav",
        "orig": "stream_se/206.at3 (48kHz)",
        "tag": "48kHz · 精准0.85s",
        "desc": "时长恰好 0.85s！超清脆的重金属机械折叠与卡扣联动声，与当前一阶段变形动画几乎一帧不差。",
        "rec": "G→B / B→F",
    },
    {
        "code": "M2",
        "cat": "mech",
        "label": "流式 · 重装甲滑开锁紧",
        "rel": "02_音效/流式音效/WAV/str_se111.wav",
        "orig": "stream_se/str_se111.at3 (48kHz Stereo)",
        "tag": "48kHz 立体声",
        "desc": "重型金属机构滑动展开 + 结尾清脆撞击锁紧，适合人形展开或大型关节展开。",
        "rec": "G→B / F→G",
    },
    {
        "code": "M3",
        "cat": "mech",
        "label": "舱体气压解锁展开",
        "rel": "02_音效/WAV/SE_ID_278.wav",
        "orig": "コンテナ開く音改.at3 (SE_ID_278)",
        "tag": "48kHz 立体声",
        "desc": "高清高压气体泄压“嘶——”叠加重金属锁扣弹开，机械仪式感极强，适合 F→G 展腿或叠层使用。",
        "rec": "F→G / 叠层",
    },
    {
        "code": "M4",
        "cat": "mech",
        "label": "重型液压装甲门开启",
        "rel": "02_音效/WAV/SE_ID_057.wav",
        "orig": "扉開く.vag (SE_ID_057)",
        "tag": "重工业液压",
        "desc": "沉重液压驱动 + 金属板材摩擦展开，偏厚重大型机甲质感。",
        "rec": "G→B",
    },
    {
        "code": "M5",
        "cat": "mech",
        "label": "流式 · 气压泄放+重锁落地",
        "rel": "02_音效/流式音效/WAV/str_se103.wav",
        "orig": "stream_se/str_se103.at3 (48kHz)",
        "tag": "48kHz 高清",
        "desc": "先高压气动释放再接一声厚重金属“哐当”锁定，很有腿部/躯干到位锁死的力量感。",
        "rec": "F→G / B→F",
    },
    {
        "code": "M6",
        "cat": "mech",
        "label": "流式 · 低频重机构展开",
        "rel": "02_音效/流式音效/WAV/200.wav",
        "orig": "stream_se/200.at3 (48kHz)",
        "tag": "48kHz 低频厚重",
        "desc": "带低频共振的重型金属结构动作与到位撞击，适合做厚重风格变形主音。",
        "rec": "G→B",
    },
    {
        "code": "M7",
        "cat": "mech",
        "label": "流式 · 重型机甲结构合体",
        "rel": "02_音效/流式音效/WAV/201.wav",
        "orig": "stream_se/201.at3 (48kHz)",
        "tag": "48kHz 沉重金属",
        "desc": "与 M6 同系列，更偏向多段结构收拢合体、沉重到位感。",
        "rec": "B→F",
    },

    # Group 3: Latch / Lock / Weapon Mount (L1-L6)
    {
        "code": "L1",
        "cat": "lock",
        "label": "武器换装机构（当前 F→G/G→B）",
        "rel": "02_音效/WAV/SE_ID_272_武器换装.wav",
        "orig": "武器換装.vag (SE_ID_272)",
        "tag": "当前线上使用中",
        "desc": "清脆机械挂架换装音（48kHz，0.81s）。原本是为背部炮塔展开挑的，用于整机变形偏轻巧。",
        "rec": "炮塔 / 轻快变形",
    },
    {
        "code": "L2",
        "cat": "lock",
        "label": "重机械卡扣锁止（当前 B→F）",
        "rel": "02_音效/WAV/SE_ID_244.wav",
        "orig": "ガコッ3cc.vag (SE_ID_244)",
        "tag": "当前线上使用中 · 绝佳尾音",
        "desc": "干脆利落的 0.40s 重金属“咔嚓”锁死声。单播略短，但作为任意变形主音结尾（0.65s 处）的锁止叠层效果极佳！",
        "rec": "结尾锁止叠层",
    },
    {
        "code": "L3",
        "cat": "lock",
        "label": "滑轨拉栓装填锁止",
        "rel": "02_音效/WAV/SE_ID_067_装填.wav",
        "orig": "reload_seed01.vag (SE_ID_067)",
        "tag": "44.1kHz 清脆金属",
        "desc": "精密滑轨滑动 + 金属上膛“咔嗒”声，非常适合 G→B 变形时手臂抽出机炮舱（we_290）的阶段或作为叠层。",
        "rec": "G→B / 叠层",
    },
    {
        "code": "L4",
        "cat": "lock",
        "label": "短促重金属机械切合",
        "rel": "02_音效/WAV/SE_ID_194.wav",
        "orig": "se_194.vag (SE_ID_194)",
        "tag": "44.1kHz 短锁止",
        "desc": "0.55s 短促厚重的金属碰撞锁合音，比 L2 略沉，适合做快速锁止或收尾。",
        "rec": "结尾锁止叠层",
    },
    {
        "code": "L5",
        "cat": "lock",
        "label": "机体整备合体完成",
        "rel": "02_音效/WAV/SE_ID_180_机体完成.wav",
        "orig": "機体完成mix.at3 (SE_ID_180)",
        "tag": "48kHz 金属+完成音",
        "desc": "先重金属合体撞击，尾段带一声清亮的完成提示音（偏机库/仪式感）。",
        "rec": "备选参考",
    },
    {
        "code": "L6",
        "cat": "lock",
        "label": "低沉齿轮伺服运转",
        "rel": "02_音效/WAV/SE_ID_222.wav",
        "orig": "装置動作音_16k.vag (SE_ID_222)",
        "tag": "伺服电机",
        "desc": "0.87s 连续机械装置齿轮运转声，偏低沉电机底噪，可作辅助叠层。",
        "rec": "辅助叠层",
    },

    # Group 4: Aero Brake / Thrusters / High-Speed Transition Layers (A1-A7)
    {
        "code": "A1",
        "cat": "aero",
        "label": "空气制动 / 减速板展开",
        "rel": "02_音效/WAV/SE_ID_160_空气制动.wav",
        "orig": "エアブレーキ新.at3 (SE_ID_160)",
        "tag": "48kHz 立体声 · 绝配 F→G",
        "desc": "高清气动减速板展开与气流急刹冲击！和 V1/V4 叠加在 F→G 阶段，瞬间就有战机急停展腿变 GERWALK 的空气动力学临场感。",
        "rec": "F→G 叠层强烈推荐",
    },
    {
        "code": "A2",
        "cat": "aero",
        "label": "姿控小型推进器喷流",
        "rel": "02_音效/WAV/SE_ID_245_小型推进器.wav",
        "orig": "245_小バーニア用.vag (SE_ID_245)",
        "tag": "48kHz 高清 · 绝配 G→B",
        "desc": "清澈的姿态控制小推进器喷射音，叠加在 G→B 变形中段非常有零重力/空中悬停姿控点火的感觉。",
        "rec": "G→B 叠层推荐",
    },
    {
        "code": "A3",
        "cat": "aero",
        "label": "大型主推进器爆发",
        "rel": "02_音效/WAV/SE_ID_052_大型推进器.wav",
        "orig": "ゼーガペイン大スラスター (SE_ID_052)",
        "tag": "绝配 B→F 加速",
        "desc": "厚重的大型推力喷射，叠加在 B→F 收回战机后半段，很有变回战机瞬间推力全开窜出去的爽感！",
        "rec": "B→F 叠层推荐",
    },
    {
        "code": "A4",
        "cat": "aero",
        "label": "流式 · 机械液压+高速气流变形",
        "rel": "02_音效/流式音效/WAV/str_se119.wav",
        "orig": "stream_se/str_se119.at3 (48kHz Stereo)",
        "tag": "48kHz 立体声",
        "desc": "流式库高清复合音：兼有机械机构动作与高速喷流/气动呼啸，单条就很有空中高速变形电影感。",
        "rec": "B→F / F→G 主音",
    },
    {
        "code": "A5",
        "cat": "aero",
        "label": "流式 · 高能气动+重金属冲击",
        "rel": "02_音效/流式音效/WAV/str_se105.wav",
        "orig": "stream_se/str_se105.at3 (48kHz)",
        "tag": "48kHz 高冲击",
        "desc": "气流啸叫切入 + 重金属冲击收尾，极有爆发力。",
        "rec": "B→F / 叠层",
    },
    {
        "code": "A6",
        "cat": "aero",
        "label": "急升拉起气流爆发",
        "rel": "02_音效/WAV/SE_ID_034_急升.wav",
        "orig": "034_急上昇SE_01_11k.vag (SE_ID_034)",
        "tag": "机动气流",
        "desc": "高机动拉起喷流，适合高速切换战机时的气流层。",
        "rec": "B→F 叠层",
    },
    {
        "code": "A7",
        "cat": "aero",
        "label": "弹射器（解锁+强推）",
        "rel": "02_音效/WAV/SE_ID_262_弹射器.wav",
        "orig": "catapult.at3 (SE_ID_262)",
        "tag": "48kHz 立体声",
        "desc": "前段蓄力解锁 + 后段强喷射，偏长（2.94s），截取前段/中段极具爆发力。",
        "rec": "参考 / 截段叠层",
    },

    # Group 5: Cockpit Mode UI Chime (U1-U2)
    {
        "code": "U1",
        "cat": "ui",
        "label": "驾驶舱模式展开电子音",
        "rel": "02_音效/WAV/SE_ID_113.wav",
        "orig": "ウィンドウ開く.at3 (SE_ID_113)",
        "tag": "48kHz 驾驶舱提示",
        "desc": "清脆科幻的面板展开电子提示音，小音量叠在变形开始或结束时可增强驾驶舱电子感。",
        "rec": "可选电子叠层",
    },
    {
        "code": "U2",
        "cat": "ui",
        "label": "驾驶舱模式收起电子音",
        "rel": "02_音效/WAV/SE_ID_114.wav",
        "orig": "ウィンドウ閉じる.vag (SE_ID_114)",
        "tag": "48kHz 驾驶舱提示",
        "desc": "与 U1 成对的闭合提示音，适合 B→F 收回战机时小音量点缀。",
        "rec": "可选电子叠层",
    },
]


def load_track_pcm(path: Path):
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        nf = wf.getnframes()
        raw = wf.readframes(nf)
    if sw != 2:
        raise ValueError(f"Expected 16-bit WAV: {path}")
    s = array.array("h")
    s.frombytes(raw)
    if ch == 1:
        mono = [x / 32768.0 for x in s]
    else:
        inv = 1.0 / (ch * 32768.0)
        mono = [sum(s[i : i + ch]) * inv for i in range(0, len(s), ch)]
    dur = len(mono) / float(sr)

    # Trim negligible trailing/leading dead silence only if > 5ms
    pk = max((abs(x) for x in mono), default=0.0)
    if pk > 1e-4:
        gain = 0.88 / pk
        mono = [x * gain for x in mono]

    # Downsample to <= 24000 Hz for crisp audition while keeping HTML compact
    play_sr = sr
    if sr > MAX_PLAY_SR:
        play_sr = MAX_PLAY_SR
        n_out = max(1, int(round(len(mono) * play_sr / float(sr))))
        ratio = sr / float(play_sr)
        n_in = len(mono)
        out = []
        for i in range(n_out):
            pos = i * ratio
            idx = int(pos)
            frac = pos - idx
            a = mono[min(idx, n_in - 1)]
            b = mono[min(idx + 1, n_in - 1)]
            out.append(a + (b - a) * frac)
        mono = out

    # 44-bar visual waveform
    bars = []
    nb = 44
    step = max(1, len(mono) // nb)
    for bi in range(nb):
        seg = mono[bi * step : (bi + 1) * step]
        if not seg:
            bars.append(0.05)
        else:
            rms = math.sqrt(sum(x * x for x in seg) / len(seg))
            bars.append(round(min(1.0, max(0.04, rms * 2.2)), 2))

    pcm16 = array.array("h", (max(-32767, min(32767, int(round(x * 32767.0)))) for x in mono))
    b64 = base64.b64encode(pcm16.tobytes()).decode("ascii")
    return {
        "origSr": sr,
        "ch": ch,
        "playSr": play_sr,
        "dur": round(dur, 2),
        "bars": bars,
        "pcm": b64,
    }


def main() -> int:
    tracks = []
    for sp in TRACK_SPECS:
        wav_path = RES_ROOT / sp["rel"]
        if not wav_path.exists():
            raise FileNotFoundError(f"Missing WAV: {wav_path}")
        meta = load_track_pcm(wav_path)
        item = dict(sp)
        item.update(meta)
        tracks.append(item)

    tracks_json = json.dumps(tracks, ensure_ascii=False)
    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>YF-29 Durandal · Macross 30 变形音效全库试听台</title>
  <style>
    :root {{
      --bg: #0b1120; --card: #131c31; --card2: #19243d; --fg: #e2e8f0;
      --muted: #94a3b8; --border: #293856; --primary: #3b82f6;
      --green: #22c55e; --amber: #f59e0b; --purple: #a855f7; --red: #ef4444;
    }}
    * {{ box-sizing: border-box; }}
    body {{ font-family: "Microsoft YaHei UI", system-ui, -apple-system, sans-serif; margin: 0; padding: 18px; background: var(--bg); color: var(--fg); }}
    .wrap {{ max-width: 1040px; margin: 0 auto; display: flex; flex-direction: column; gap: 14px; }}
    .hdr {{ border-bottom: 1px solid var(--border); padding-bottom: 12px; }}
    .hdr h1 {{ font-size: 20px; margin: 0 0 6px; font-weight: 700; letter-spacing: 0.3px; }}
    .hdr p {{ font-size: 12.5px; color: var(--muted); margin: 0; line-height: 1.55; }}
    .studio {{ background: linear-gradient(135deg, #131f3a, #171e34); border: 1px solid #355084; border-radius: 12px; padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; position: sticky; top: 8px; z-index: 20; box-shadow: 0 10px 28px rgba(0,0,0,0.45); }}
    .studio-top {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; }}
    .slots {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(175px, 1fr)); gap: 8px; }}
    .slot {{ background: rgba(11,17,32,0.7); border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; font-size: 12px; display: flex; flex-direction: column; gap: 3px; }}
    .slot .sl-lbl {{ color: var(--muted); font-size: 11px; }}
    .slot .sl-val {{ font-family: monospace; font-weight: 700; color: #93c5fd; font-size: 12.5px; }}
    .slot.layer .sl-val {{ color: #d8b4fe; }}
    .studio-btns {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }}
    .toolbar {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }}
    .tabs {{ display: flex; gap: 6px; flex-wrap: wrap; }}
    .tab {{ font-size: 12.5px; padding: 6px 12px; border-radius: 7px; border: 1px solid var(--border); background: var(--card); color: var(--fg); cursor: pointer; }}
    .tab.active {{ background: var(--primary); border-color: var(--primary); color: #fff; font-weight: 600; }}
    .volbox {{ display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--muted); }}
    .status {{ font-size: 12px; padding: 5px 10px; border-radius: 6px; background: var(--card2); color: #cbd5e1; border: 1px solid var(--border); }}
    .list {{ display: grid; grid-template-columns: 1fr; gap: 10px; }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px; display: flex; flex-direction: column; gap: 8px; transition: border-color 0.15s, background 0.15s; }}
    .card.playing {{ border-color: var(--green); box-shadow: 0 0 0 1px var(--green); background: #13252a; }}
    .top {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }}
    .title-grp {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .code {{ font-family: monospace; font-weight: 800; font-size: 12.5px; padding: 2px 8px; border-radius: 5px; background: #1e3a8a; color: #dbeafe; }}
    .code.mech {{ background: #3f2e6e; color: #f3e8ff; }}
    .code.lock {{ background: #713f12; color: #fef3c7; }}
    .code.aero {{ background: #0f4c5c; color: #cffafe; }}
    .code.ui {{ background: #334155; color: #e2e8f0; }}
    .fname {{ font-size: 14px; font-weight: 700; }}
    .tag {{ font-size: 11px; padding: 2px 7px; border-radius: 99px; background: rgba(59,130,246,0.16); border: 1px solid rgba(59,130,246,0.4); color: #93c5fd; }}
    .meta {{ font-family: monospace; font-size: 11.5px; color: var(--muted); }}
    .desc {{ font-size: 12.5px; color: #cbd5e1; line-height: 1.45; }}
    .wave {{ display: flex; align-items: flex-end; gap: 2px; height: 28px; padding: 2px 0; cursor: pointer; }}
    .bar {{ flex: 1; background: #334155; border-radius: 2px; min-height: 2px; }}
    .card.playing .bar {{ background: var(--green); }}
    .actions {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }}
    .btn {{ font-size: 12px; padding: 5px 10px; border-radius: 6px; border: 1px solid var(--border); background: var(--card2); color: var(--fg); cursor: pointer; }}
    .btn:hover {{ filter: brightness(1.15); }}
    .btn.play {{ background: #2563eb; border-color: #3b82f6; color: #fff; font-weight: 600; }}
    .btn.fit {{ background: #0d9488; border-color: #14b8a6; color: #fff; font-weight: 600; }}
    .btn.combo {{ background: #7c3aed; border-color: #8b5cf6; color: #fff; font-weight: 600; }}
    .btn.stop {{ background: #dc2626; border-color: #ef4444; color: #fff; font-weight: 600; }}
    .btn.on-fg {{ background: #15803d; border-color: #22c55e; color: #fff; font-weight: 600; }}
    .btn.on-gb {{ background: #1d4ed8; border-color: #60a5fa; color: #fff; font-weight: 600; }}
    .btn.on-bf {{ background: #b45309; border-color: #f59e0b; color: #fff; font-weight: 600; }}
    .btn.on-ly {{ background: #7e22ce; border-color: #c084fc; color: #fff; font-weight: 600; }}
    .preset-bar {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; font-size: 12px; color: var(--muted); }}
    .foot {{ font-size: 12px; color: var(--muted); border-top: 1px solid var(--border); padding-top: 10px; line-height: 1.6; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="hdr">
      <h1>YF-29 Durandal · Macross 30 变形音效全库试听台（BANK_SE + 48kHz 流式库）</h1>
      <p>覆盖仓库内全部 M30 音频矿藏精选出的 26 条变形/重机械/锁止/气动素材（纯离线内嵌 Web Audio PCM，双击即播）。当前游戏单段变形时长为 <b>0.85s</b>，每条均支持「原速试听」与「0.85s 贴合试听」，并支持给 <b>F→G、G→B、B→F</b> 分别选主音与叠层音后直接连播试听。</p>
    </div>

    <div class="studio">
      <div class="studio-top">
        <span id="playStatus" class="status">就绪 · 点击下方「▶ 原速」或上方推荐组合试听</span>
        <div class="volbox">
          <label for="vol">主音量</label>
          <input id="vol" type="range" min="15" max="150" value="85" />
          <span id="volTxt" style="font-family:monospace;min-width:36px;">85%</span>
          <label for="lvol" style="margin-left:6px;">叠层</label>
          <input id="lvol" type="range" min="10" max="120" value="55" />
          <span id="lvolTxt" style="font-family:monospace;min-width:36px;">55%</span>
        </div>
      </div>

      <div class="slots">
        <div class="slot"><span class="sl-lbl">① F → G（战机变半人形）</span><span class="sl-val" id="sl_fg">V1 + A1</span></div>
        <div class="slot"><span class="sl-lbl">② G → B（半人形变人形）</span><span class="sl-val" id="sl_gb">V1 + A2</span></div>
        <div class="slot"><span class="sl-lbl">③ B → F（人形收回战机）</span><span class="sl-val" id="sl_bf">V2 + A3</span></div>
        <div class="slot layer"><span class="sl-lbl">④ 结尾锁止叠层（0.65s 处）</span><span class="sl-val" id="sl_lk">L2</span></div>
      </div>

      <div class="studio-btns">
        <button class="btn combo" id="playSeqBtn">▶ 三段连播（F→G · G→B · B→F）</button>
        <button class="btn play" id="playFgBtn">▶ 试听 F→G 混音</button>
        <button class="btn play" id="playGbBtn">▶ 试听 G→B 混音</button>
        <button class="btn play" id="playBfBtn">▶ 试听 B→F 混音</button>
        <button class="btn stop" id="stopAllBtn">⏹ 停止</button>
        <button class="btn" id="copyBtn" style="margin-left:auto;border-color:#60a5fa;color:#bfdbfe;">📋 复制我的方案编号</button>
      </div>

      <div class="preset-bar">
        <span>一键预设对比：</span>
        <button class="btn" data-preset="classic">① 原作正统混音（V1+A1 / V1+A2 / V2+A3 + L2锁止）</button>
        <button class="btn" data-preset="hd48">② 48kHz 流式高清（V4+A1 / M1+L3 / A4 + L2锁止）</button>
        <button class="btn" data-preset="heavy">③ 重机甲质感（M3+A1 / M2+A2 / M7+A3 + L4锁止）</button>
        <button class="btn" data-preset="pure">④ 纯净无叠层（V1 / V4 / V2）</button>
        <button class="btn" data-preset="current">⑤ 对比当前线上版（L1 / L1 / L2）</button>
      </div>
    </div>

    <div class="toolbar">
      <div class="tabs" id="tabs">
        <button class="tab active" data-tab="all">全部 (26)</button>
        <button class="tab" data-tab="core">① 原版 VF/MA 变形 (4)</button>
        <button class="tab" data-tab="mech">② 重机械开合/流式 (7)</button>
        <button class="tab" data-tab="lock">③ 换装/锁止卡扣 (6)</button>
        <button class="tab" data-tab="aero">④ 气动/推进叠层 (7)</button>
        <button class="tab" data-tab="ui">⑤ 驾驶舱电子音 (2)</button>
      </div>
    </div>

    <div id="list" class="list"></div>

    <div class="foot">
      <b>技术备注：</b>V1 (`SW_YF29_Transform_Deploy`)、V2 (`SW_YF29_Transform_Stow`)、L1 (`SW_YF29_Transform_WeaponDeploy`)、L2 (`SW_YF29_Transform_Lock`) 4 条已经 cook 在当前 pak 内，切换只需改 Lua；若选中其他 48kHz 流式或 BANK_SE 素材（如 V4、M1、M3、A1、A2、A3 等），我会用 <code>build_yf29_m30_audio.py</code> 统一转成 48kHz 音频、通过 UE5 Cook 打包进 pak，并同步接入<b>实时变形 + 战后回放</b>（同时修好回放机炮/EMLB 音效）。
    </div>
  </div>

  <script>
    const TRACKS = {tracks_json};
    const BY_CODE = Object.fromEntries(TRACKS.map(t => [t.code, t]));

    let ctx = null;
    const decoded = {{}};
    let activeSources = [];
    let timers = [];
    let curTab = "all";
    let mainVol = 0.85;
    let layerVol = 0.55;

    const pick = {{
      fg: "V1", fgLayer: "A1",
      gb: "V1", gbLayer: "A2",
      bf: "V2", bfLayer: "A3",
      lock: "L2",
    }};

    const PRESETS = {{
      classic: {{ fg:"V1", fgLayer:"A1", gb:"V1", gbLayer:"A2", bf:"V2", bfLayer:"A3", lock:"L2" }},
      hd48:    {{ fg:"V4", fgLayer:"A1", gb:"M1", gbLayer:"L3", bf:"A4", bfLayer:"",   lock:"L2" }},
      heavy:   {{ fg:"M3", fgLayer:"A1", gb:"M2", gbLayer:"A2", bf:"M7", bfLayer:"A3", lock:"L4" }},
      pure:    {{ fg:"V1", fgLayer:"",   gb:"V4", gbLayer:"",   bf:"V2", bfLayer:"",   lock:""   }},
      current: {{ fg:"L1", fgLayer:"",   gb:"L1", gbLayer:"",   bf:"L2", bfLayer:"",   lock:""   }},
    }};

    function ensureCtx() {{
      if (!ctx) ctx = new (window.AudioContext || window.webkitAudioContext)();
      if (ctx.state === "suspended") ctx.resume();
      return ctx;
    }}

    function getBuffer(code) {{
      if (!code || !BY_CODE[code]) return null;
      if (decoded[code]) return decoded[code];
      const t = BY_CODE[code];
      const bin = atob(t.pcm);
      const len = bin.length >> 1;
      const bytes = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      const view = new DataView(bytes.buffer);
      const c = ensureCtx();
      const buf = c.createBuffer(1, len, t.playSr);
      const ch = buf.getChannelData(0);
      for (let i = 0; i < len; i++) ch[i] = view.getInt16(i * 2, true) / 32768.0;
      decoded[code] = buf;
      return buf;
    }}

    function stopAll() {{
      for (const s of activeSources) {{ try {{ s.stop(); }} catch(e) {{}} }}
      activeSources = [];
      for (const id of timers) clearTimeout(id);
      timers = [];
      document.querySelectorAll(".card.playing").forEach(el => el.classList.remove("playing"));
      setStatus("已停止");
    }}

    function setStatus(txt) {{
      document.getElementById("playStatus").textContent = txt;
    }}

    function playOne(code, {{ vol = mainVol, delay = 0, fitDur = 0, markCard = true }} = {{}}) {{
      const buf = getBuffer(code);
      if (!buf) return 0;
      const c = ensureCtx();
      const src = c.createBufferSource();
      src.buffer = buf;
      const gain = c.createGain();
      const t0 = c.currentTime + delay;
      let dur = buf.duration;

      if (fitDur > 0 && dur > fitDur * 1.15) {{
        // Gently speed up up to 1.25x and fade tail smoothly at fitDur + 0.18s
        const rate = Math.min(1.25, dur / fitDur);
        src.playbackRate.value = rate;
        const playLen = Math.min(dur / rate, fitDur + 0.22);
        gain.gain.setValueAtTime(vol, t0);
        gain.gain.setValueAtTime(vol, t0 + Math.max(0.05, playLen - 0.12));
        gain.gain.linearRampToValueAtTime(0.0001, t0 + playLen);
        src.connect(gain); gain.connect(c.destination);
        src.start(t0);
        src.stop(t0 + playLen + 0.02);
        dur = playLen;
      }} else {{
        gain.gain.setValueAtTime(vol, t0);
        src.connect(gain); gain.connect(c.destination);
        src.start(t0);
      }}
      activeSources.push(src);

      if (markCard) {{
        const card = document.querySelector(`.card[data-code="${{code}}"]`);
        if (card) {{
          const tOn = setTimeout(() => card.classList.add("playing"), delay * 1000);
          const tOff = setTimeout(() => card.classList.remove("playing"), (delay + dur) * 1000 + 40);
          timers.push(tOn, tOff);
        }}
      }}
      return dur;
    }}

    function playStageMix(stageName, mainCode, lyCode, delay = 0) {{
      const d1 = playOne(mainCode, {{ vol: mainVol, delay, fitDur: 0.92, markCard: true }});
      let d2 = 0;
      if (lyCode) d2 = playOne(lyCode, {{ vol: mainVol * layerVol, delay: delay + 0.04, fitDur: 0.98, markCard: true }});
      let d3 = 0;
      if (pick.lock && pick.lock !== mainCode) {{
        d3 = 0.62 + playOne(pick.lock, {{ vol: mainVol * 0.72, delay: delay + 0.62, fitDur: 0, markCard: true }});
      }}
      const total = Math.max(d1, d2, d3, 0.9);
      const parts = [mainCode, lyCode, (pick.lock && pick.lock !== mainCode) ? ("锁止:" + pick.lock) : ""].filter(Boolean).join(" + ");
      timers.push(setTimeout(() => setStatus(`正在试听 ${{stageName}}：${{parts}}`), delay * 1000));
      return total;
    }}

    function updateSlots() {{
      const fmt = (m, l) => m + (l ? ` + 叠层:${{l}}` : "");
      document.getElementById("sl_fg").textContent = fmt(pick.fg, pick.fgLayer);
      document.getElementById("sl_gb").textContent = fmt(pick.gb, pick.gbLayer);
      document.getElementById("sl_bf").textContent = fmt(pick.bf, pick.bfLayer);
      document.getElementById("sl_lk").textContent = pick.lock || "无（纯主音）";
      renderList();
    }}

    function renderList() {{
      const el = document.getElementById("list");
      const items = TRACKS.filter(t => curTab === "all" || t.cat === curTab);
      el.innerHTML = items.map(t => {{
        const barsHtml = t.bars.map(h => `<div class="bar" style="height:${{Math.round(h*100)}}%"></div>`).join("");
        const isFg = pick.fg === t.code;
        const isGb = pick.gb === t.code;
        const isBf = pick.bf === t.code;
        const isLy = pick.fgLayer === t.code || pick.gbLayer === t.code || pick.bfLayer === t.code || pick.lock === t.code;
        const isAeroOrUi = (t.cat === "aero" || t.cat === "ui" || t.cat === "lock");
        return `
          <div class="card" data-code="${{t.code}}">
            <div class="top">
              <div class="title-grp">
                <span class="code ${{t.cat}}">${{t.code}}</span>
                <span class="fname">${{t.label}}</span>
                <span class="tag">${{t.tag}}</span>
              </div>
              <div class="meta">${{t.dur.toFixed(2)}}s · ${{(t.origSr/1000).toFixed(1)}}kHz${{t.ch===2?" 立体声":""}} · ${{t.orig}}</div>
            </div>
            <div class="desc">${{t.desc}} <span style="color:#93c5fd;">（建议：${{t.rec}}）</span></div>
            <div class="wave" data-play="${{t.code}}" title="点击试听">${{barsHtml}}</div>
            <div class="actions">
              <button class="btn play" data-play="${{t.code}}">▶ 原速试听</button>
              <button class="btn fit" data-fit="${{t.code}}">▶ 0.85s 贴合预览</button>
              <button class="btn ${{isFg?'on-fg':''}}" data-set="fg" data-code="${{t.code}}">${{isFg?'✓ ':''}}设为 F→G 主音</button>
              <button class="btn ${{isGb?'on-gb':''}}" data-set="gb" data-code="${{t.code}}">${{isGb?'✓ ':''}}设为 G→B 主音</button>
              <button class="btn ${{isBf?'on-bf':''}}" data-set="bf" data-code="${{t.code}}">${{isBf?'✓ ':''}}设为 B→F 主音</button>
              ${{isAeroOrUi ? `
                <button class="btn ${{pick.fgLayer===t.code?'on-ly':''}}" data-set="fgLayer" data-code="${{t.code}}">${{pick.fgLayer===t.code?'✓ ':''}}F→G叠层</button>
                <button class="btn ${{pick.gbLayer===t.code?'on-ly':''}}" data-set="gbLayer" data-code="${{t.code}}">${{pick.gbLayer===t.code?'✓ ':''}}G→B叠层</button>
                <button class="btn ${{pick.bfLayer===t.code?'on-ly':''}}" data-set="bfLayer" data-code="${{t.code}}">${{pick.bfLayer===t.code?'✓ ':''}}B→F叠层</button>
                <button class="btn ${{pick.lock===t.code?'on-ly':''}}" data-set="lock" data-code="${{t.code}}">${{pick.lock===t.code?'✓ ':''}}设为结尾锁止</button>
              ` : ""}}
            </div>
          </div>`;
      }}).join("");
    }}

    document.getElementById("list").addEventListener("click", (e) => {{
      const p = e.target.closest("[data-play]");
      if (p) {{
        stopAll();
        const code = p.dataset.play;
        playOne(code, {{ vol: mainVol }});
        setStatus(`正在原速试听：${{code}} · ${{BY_CODE[code].label}}`);
        return;
      }}
      const f = e.target.closest("[data-fit]");
      if (f) {{
        stopAll();
        const code = f.dataset.fit;
        playOne(code, {{ vol: mainVol, fitDur: 0.85 }});
        setStatus(`正在 0.85s 贴合试听：${{code}} · ${{BY_CODE[code].label}}`);
        return;
      }}
      const s = e.target.closest("[data-set]");
      if (s) {{
        const slot = s.dataset.set;
        const code = s.dataset.code;
        if (slot.endsWith("Layer") || slot === "lock") {{
          pick[slot] = (pick[slot] === code) ? "" : code;
        }} else {{
          pick[slot] = code;
        }}
        updateSlots();
      }}
    }});

    document.getElementById("tabs").addEventListener("click", (e) => {{
      const btn = e.target.closest(".tab");
      if (!btn) return;
      document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      curTab = btn.dataset.tab;
      renderList();
    }});

    document.querySelectorAll("[data-preset]").forEach(btn => {{
      btn.addEventListener("click", () => {{
        Object.assign(pick, PRESETS[btn.dataset.preset]);
        updateSlots();
        document.getElementById("playSeqBtn").click();
      }});
    }});

    document.getElementById("playFgBtn").addEventListener("click", () => {{ stopAll(); playStageMix("F→G", pick.fg, pick.fgLayer, 0); }});
    document.getElementById("playGbBtn").addEventListener("click", () => {{ stopAll(); playStageMix("G→B", pick.gb, pick.gbLayer, 0); }});
    document.getElementById("playBfBtn").addEventListener("click", () => {{ stopAll(); playStageMix("B→F", pick.bf, pick.bfLayer, 0); }});
    document.getElementById("playSeqBtn").addEventListener("click", () => {{
      stopAll();
      let t = 0;
      t += playStageMix("① F→G", pick.fg, pick.fgLayer, t) + 0.45;
      t += playStageMix("② G→B", pick.gb, pick.gbLayer, t) + 0.45;
      t += playStageMix("③ B→F", pick.bf, pick.bfLayer, t);
      timers.push(setTimeout(() => setStatus("三段连播完成"), t * 1000 + 120));
    }});
    document.getElementById("stopAllBtn").addEventListener("click", stopAll);

    document.getElementById("vol").addEventListener("input", (e) => {{
      mainVol = Number(e.target.value) / 100.0;
      document.getElementById("volTxt").textContent = e.target.value + "%";
    }});
    document.getElementById("lvol").addEventListener("input", (e) => {{
      layerVol = Number(e.target.value) / 100.0;
      document.getElementById("lvolTxt").textContent = e.target.value + "%";
    }});

    document.getElementById("copyBtn").addEventListener("click", async () => {{
      const txt = `YF-29 变形音效选定：F→G = ${{pick.fg}}${{pick.fgLayer?"+"+pick.fgLayer:""}} | G→B = ${{pick.gb}}${{pick.gbLayer?"+"+pick.gbLayer:""}} | B→F = ${{pick.bf}}${{pick.bfLayer?"+"+pick.bfLayer:""}} | 结尾锁止 = ${{pick.lock||"无"}}`;
      try {{
        await navigator.clipboard.writeText(txt);
        setStatus("已复制：" + txt);
      }} catch (e) {{
        prompt("请复制以下方案发给我：", txt);
      }}
    }});

    updateSlots();
  </script>
</body>
</html>
"""
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"[OK] Generated {OUT_HTML} ({OUT_HTML.stat().st_size / 1024:.1f} KB, {len(tracks)} tracks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
