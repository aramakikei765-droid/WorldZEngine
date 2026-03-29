import sys
import os
import re
import numpy as np
import pyworld as pw
import soundfile as sf
from scipy.interpolate import interp1d

# ==============================================================================
# 1. UTAU互換ユーティリティ
# ==============================================================================
def decode_pitch(p_str):
    if not p_str: return np.array([0.0])
    table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
    matches = re.finditer(r'([A-Za-z0-9+/]{2})(?:#(\d+)#)?', p_str)
    vals = []
    for m in matches:
        chars = m.group(1)
        c1, c2 = table.find(chars[0]), table.find(chars[1])
        if c1 < 0 or c2 < 0: continue
        v = (c1 << 6) | c2
        v = v - 4096 if v >= 2048 else v
        count = int(m.group(2)) if m.group(2) else 1
        vals.extend([v] * count)
    return np.array(vals) if vals else np.array([0.0])

def note_to_hz(note):
    names = ['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']
    m = re.match(r'([A-G]#?)(-?\d+)', note)
    if not m: return 440.0
    midi = (int(m.group(2)) + 1) * 12 + names.index(m.group(1))
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))

def py_resize(data, orig_fix, target_fix, target_tar):
    orig_fix = min(max(1, orig_fix), len(data) - 1)
    target_fix = min(max(1, target_fix), target_tar - 1)
    c, v = data[:orig_fix], data[orig_fix:]
    c_new = interp1d(np.linspace(0, 1, len(c)), c, axis=0, fill_value="extrapolate")(np.linspace(0, 1, target_fix))
    v_new = interp1d(np.linspace(0, 1, len(v)), v, axis=0, fill_value="extrapolate")(np.linspace(0, 1, max(1, target_tar - target_fix)))
    return np.concatenate([c_new, v_new])

def load_frq(frq_path, fs):
    try:
        with open(frq_path, "rb") as f:
            bytes_data = f.read()[40:]
        f0_data = np.frombuffer(bytes_data, dtype=np.float64)[::2]
        frq_hop_sec = 256.0 / fs
        frq_t = np.arange(len(f0_data)) * frq_hop_sec
        return f0_data, frq_t
    except:
        return None, None

# ==============================================================================
# 2. メイン合成エンジン
# ==============================================================================
def main():
    if len(sys.argv) < 14: return
    in_wav, out_wav, note = sys.argv[1:4]
    velocity = float(sys.argv[4]) / 100.0
    flags_str = sys.argv[5]
    offset, target_ms, fixed_ms, blank = map(float, sys.argv[6:10])
    pitch_str = sys.argv[13]

    def get_flag(C, default=0):
        matches = re.findall(f'{C}([-+]?\\d+)', flags_str, re.IGNORECASE)
        return int(matches[-1]) if matches else default

    G_VAL, B_VAL, Z_VAL, W_VAL, D_VAL = get_flag('G'), get_flag('B'), get_flag('Z'), get_flag('W'), get_flag('D', 0)

    # --- ステップ1: 音声解析-
    data, fs = sf.read(in_wav)
    if data.ndim > 1: data = np.mean(data, axis=1) # モノラル化
    
    # UTAUのoffset/blank仕様に基づく切り出し (index計算)
    start_idx = int(offset * fs / 1000.0)
    if blank >= 0:
        end_idx = len(data) - int(blank * fs / 1000.0)
    else:
        end_idx = start_idx + int(abs(blank) * fs / 1000.0)
    
    
    start_idx = max(0, min(start_idx, len(data)-1))
    end_idx = max(start_idx + 1, min(end_idx, len(data)))
    x = data[start_idx:end_idx].astype(np.float64)
    
    # 振幅正規化 (NumPy)
    rms = np.sqrt(np.mean(x**2))
    if rms > 1e-6: x *= (0.15 / rms)
    
    hop = 5.0 

    # FRQ読み込み
    frq_path1 = in_wav.replace(".wav", "_wav.frq")
    frq_path2 = in_wav.replace(".wav", ".frq")
    frq_path = frq_path1 if os.path.exists(frq_path1) else (frq_path2 if os.path.exists(frq_path2) else None)

    if frq_path:
        raw_f0, raw_t = load_frq(frq_path, fs)
        if raw_f0 is not None:
            num_frames = int(len(x) * 1000.0 / fs / hop) + 1
            t = np.arange(num_frames) * (hop / 1000.0)
            # offsetを考慮してF0をサンプリング
            f0 = np.interp(t + (offset/1000.0), raw_t, raw_f0)
            f0[f0 < 40.0] = 0.0
        else:
            f0, t = pw.harvest(x, fs, frame_period=hop, f0_floor=40.0)
    else:
        f0, t = pw.harvest(x, fs, frame_period=hop, f0_floor=40.0)

    # 解析 (World)
    sp, ap = pw.cheaptrick(x, f0, t, fs), pw.d4c(x, f0, t, fs)

    # 伸縮
    sp_f = py_resize(sp, int(fixed_ms/hop), int((fixed_ms/velocity)/hop), int(target_ms/hop))
    ap_f = py_resize(ap, int(fixed_ms/hop), int((fixed_ms/velocity)/hop), int(target_ms/hop))
    num_frames = len(sp_f)

    # ピッチ生成
    pitches = decode_pitch(pitch_str)
    f0_final = note_to_hz(note) * (2.0 ** (interp1d(np.linspace(0,1,len(pitches)), pitches, fill_value="extrapolate")(np.linspace(0,1,num_frames)) / 1200.0))

    # ==============================================================================
    # ステップ2: スペクトル加工 (ベクトル演算)
    # ==============================================================================
    freqs = np.linspace(0, fs/2, sp_f.shape[1])
    ref_hz = 440.0 * (2.0 ** ((62 - 69) / 12.0))
    BASE_G_WARP = 1.0 / (1.1 ** (G_VAL / 10.0))
    shelf_mask = 1.0 / (1.0 + np.exp(-(freqs - 9000.0) / 400.0))
    formant_width = 1200.0 * (2.0 ** (-W_VAL / 100.0))

    F0 = f0_final[:, np.newaxis]
    GATES = (f0_final > 40.0).astype(np.float64)[:, np.newaxis]
    RATIOS = np.maximum(0.1, f0_final / ref_hz)[:, np.newaxis]
    FREQS = freqs[np.newaxis, :] 

    # ジェンダー変形 (ループ部分は軽量なnp.interpを維持)
    warp_factors = BASE_G_WARP * (1.0 - np.log2(RATIOS.flatten()) * -0.1 * GATES.flatten())
    for i in range(num_frames):
        if GATES[i, 0] > 0:
            sp_f[i] = np.interp(freqs, freqs * warp_factors[i], sp_f[i])

    # 各種バランサー・エフェクト (一括行列演算)
    high_mask = (GATES > 0) & (RATIOS > 1.0)
    auto_gain_db = np.where(high_mask, np.log2(RATIOS) * 5.0, 0.0)
    sp_f *= (10 ** (auto_gain_db / 20.0))
    
    body_center, body_boost_db = 2000.0, np.where(high_mask, np.log2(RATIOS) * 3.0, 0.0)
    body_mask = np.exp(-((FREQS - body_center)**2) / (2 * (1000.0 * RATIOS)**2))
    sp_f *= (10 ** (body_boost_db * body_mask / 20.0))

    b_scale = np.clip(RATIOS ** 1.8, 0.7, 6.0)
    f0_mask = np.exp(-((FREQS - F0)**2) / (2 * (F0 * 0.12 + 1e-6)**2))
    sp_f *= (1.0 - np.minimum(0.70, 0.40 * b_scale) * f0_mask * GATES)
    
    h_boost = (1.0 + np.minimum(1.80, 1.60 * b_scale) * np.exp(-((FREQS - 2*F0)**2) / (2 * (F0 * 0.15 + 1e-6)**2)) + 
                     np.minimum(1.75, 1.55 * b_scale) * np.exp(-((FREQS - 3*F0)**2) / (2 * (F0 * 0.20 + 1e-6)**2)) +
                     np.minimum(1.70, 1.50 * b_scale) * np.exp(-((FREQS - 4*F0)**2) / (2 * (F0 * 0.22 + 1e-6)**2)) + 
                     np.minimum(1.70, 1.40 * b_scale) * np.exp(-((FREQS - 5*F0)**2) / (2 * (F0 * 0.25 + 1e-6)**2)))
    sp_f = np.where(GATES > 0, sp_f * h_boost, sp_f)

    formant_center = 4000.0 * (RATIOS ** 0.1)
    dynamic_w = np.maximum(formant_width * 0.5, formant_width / (RATIOS ** 0.2))
    sf_bell = np.exp(-((FREQS - formant_center)**2) / (2 * dynamic_w**2))
    sp_f *= (10 ** (((np.maximum(0, np.log2(RATIOS) * 8.0)) + ((Z_VAL / 100.0) * 20.0)) * GATES * sf_bell / 20.0))
    sp_f *= (10 ** (np.log2(RATIOS) * 8.0 * GATES * shelf_mask[np.newaxis, :] / 20.0))

    if B_VAL != 0:
        b_f = np.clip(B_VAL / 100.0, -1.0, 1.0)
        b_m = 1.0 / (1.0 + np.exp(-(FREQS - 3000.0) / 1000.0))
        if b_f > 0:
            ap_f = np.where(GATES > 0, np.clip(ap_f + b_f * 0.60 * b_m, 0.001, 0.99), ap_f)
            sp_f = np.where(GATES > 0, sp_f * (1.0 - 0.40 * b_f * b_m), sp_f)
        else: ap_f = np.maximum(ap_f * (1.0 + b_f), 0.001)

    cutoff = F0 * 0.8
    hpf_m = 1.0 / (1.0 + np.exp(-(FREQS - cutoff) / np.where(cutoff == 0, 1.0, cutoff * 0.1 * RATIOS)))
    sp_f = np.where(GATES > 0, sp_f * hpf_m, sp_f)

    # --- ステップ3: 再合成 ---
    y = pw.synthesize(f0_final, sp_f, ap_f, fs, frame_period=hop)
    
    p = np.max(np.abs(y))
    if p > 0.9: y = np.tanh(y / p) * 0.9 
    y = y * np.clip((D_VAL + 100.0) / 100.0, 0.0, 2.0) * 0.5
    
    fp = np.max(np.abs(y))
    if fp > 0.95: y = y / fp * 0.95
    
    sf.write(out_wav, y.astype(np.float32), int(fs))

if __name__ == "__main__":
    main()