"""Isolated worker executed inside ~/.editbro/venvs/indic_parler for Indic Parler-TTS inference.

Supports single-line (--json) or batch (--batch-json) synthesis so model weights load only once.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")


def _stitch_pause_segments(chunks: list[tuple], sr: int, pause_ms_list: list[int], speed: float = 1.0):
    import numpy as np

    trimmed: list[np.ndarray] = []
    for arr, p_ms in zip(chunks, pause_ms_list):
        a = np.asarray(arr, dtype=np.float32).squeeze()
        if a.ndim > 1:
            a = a.mean(axis=-1)
        # Soft fade in/out & gently trim excess dead silence while protecting quiet final consonants
        nz = np.flatnonzero(np.abs(a) > 0.002)
        if len(nz) > 0:
            s_i = max(0, int(nz[0]) - int(0.05 * sr))
            e_i = min(len(a), int(nz[-1]) + int(0.12 * sr))
            a = a[s_i:e_i]
        if len(a) > 64:
            fade = min(len(a) // 8, int(0.012 * sr))
            a[:fade] *= np.linspace(0.0, 1.0, fade, dtype=np.float32)
            a[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
        trimmed.append(a)
        eff_pause = max(40, int(round(p_ms / max(0.85, min(1.15, speed)))))
        trimmed.append(np.zeros(int(sr * eff_pause / 1000.0), dtype=np.float32))
    return np.concatenate(trimmed) if trimmed else np.zeros(int(0.5 * sr), dtype=np.float32)


def main() -> int:
    parser = argparse.ArgumentParser(description="Indic Parler-TTS isolated venv worker")
    parser.add_argument("--batch-json", required=True, help="Path to JSON file containing synthesis jobs")
    args = parser.parse_args()

    payload = json.loads(Path(args.batch_json).read_text(encoding="utf-8"))
    model_id = payload.get("model_id", "ai4bharat/indic-parler-tts")
    token = os.environ.get("HF_TOKEN") or None

    import numpy as np
    import soundfile as sf
    import torch
    from parler_tts import ParlerTTSForConditionalGeneration
    from transformers import AutoTokenizer

    t_load0 = time.perf_counter()
    pref_dev = os.environ.get("EDITBRO_PARLER_DEVICE", "").strip().lower()
    device = pref_dev if pref_dev in ("cpu", "cuda", "cuda:0") else ("cuda:0" if torch.cuda.is_available() else "cpu")
    torch_dtype = torch.float16 if device.startswith("cuda") else torch.float32
    model = ParlerTTSForConditionalGeneration.from_pretrained(
        model_id,
        token=token,
        torch_dtype=torch_dtype,
    )
    try:
        model = model.to(device)
    except RuntimeError:
        if device.startswith("cuda"):
            torch.cuda.empty_cache()
            device = "cpu"
            torch_dtype = torch.float32
            model = model.to(device, dtype=torch_dtype)
        else:
            raise
    model.eval()

    tokenizer = AutoTokenizer.from_pretrained(model_id, token=token)
    desc_name = getattr(getattr(model.config, "text_encoder", None), "_name_or_path", None) or "google/flan-t5-large"
    desc_tokenizer = AutoTokenizer.from_pretrained(desc_name, token=token)
    sr = int(getattr(model.config, "sampling_rate", 44100))
    load_sec = round(time.perf_counter() - t_load0, 3)

    results = []
    jobs_list = payload.get("jobs", [])
    for j_idx, job in enumerate(jobs_list, 1):
        out_raw = Path(job["raw_wav"])
        out_raw.parent.mkdir(parents=True, exist_ok=True)
        seed = int(job.get("seed", 42))
        speed = float(job.get("speed", 1.0))
        desc = str(job["description"])
        segments = job.get("segments") or [{"text": job["text"], "pause_after_ms": 200}]

        t0 = time.perf_counter()
        desc_tok = desc_tokenizer(desc, return_tensors="pt").to(device)
        wav_chunks = []
        pauses = []
        for idx, seg in enumerate(segments):
            torch.manual_seed(seed + idx)
            if device.startswith("cuda"):
                torch.cuda.manual_seed_all(seed + idx)
            p_tok = tokenizer(str(seg["text"]), return_tensors="pt").to(device)
            try:
                with torch.no_grad():
                    gen = model.generate(
                        input_ids=desc_tok.input_ids,
                        attention_mask=desc_tok.attention_mask,
                        prompt_input_ids=p_tok.input_ids,
                        prompt_attention_mask=p_tok.attention_mask,
                    )
            except RuntimeError as exc:
                if device.startswith("cuda") and "out of memory" in str(exc).lower():
                    torch.cuda.empty_cache()
                    device = "cpu"
                    model = model.to("cpu", dtype=torch.float32)
                    desc_tok = desc_tok.to("cpu")
                    p_tok = p_tok.to("cpu")
                    with torch.no_grad():
                        gen = model.generate(
                            input_ids=desc_tok.input_ids,
                            attention_mask=desc_tok.attention_mask,
                            prompt_input_ids=p_tok.input_ids,
                            prompt_attention_mask=p_tok.attention_mask,
                        )
                else:
                    raise
            wav_chunks.append(gen.cpu().float().numpy().squeeze())
            pauses.append(int(seg.get("pause_after_ms", 250)))

        combined = _stitch_pause_segments(wav_chunks, sr, pauses, speed=speed)
        peak = float(np.max(np.abs(combined))) or 1.0
        combined = np.clip(combined / peak * 0.92, -0.99, 0.99)
        sf.write(str(out_raw), combined, sr, subtype="PCM_16")
        aud_dur = round(len(combined) / float(sr), 3)
        gen_sec = round(time.perf_counter() - t0, 3)
        sys.stderr.write(f"[parler_worker] {j_idx}/{len(jobs_list)} -> {out_raw.name} ({aud_dur}s audio in {gen_sec}s on {device})\n")
        sys.stderr.flush()
        results.append({
            "raw_wav": str(out_raw),
            "sample_rate": sr,
            "audio_duration_sec": aud_dur,
            "elapsed_sec": gen_sec,
            "device": device,
        })

    print(json.dumps({
        "status": "ok",
        "model_id": model_id,
        "device": device,
        "model_load_sec": load_sec,
        "results": results,
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
