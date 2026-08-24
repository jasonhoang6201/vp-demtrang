#!/usr/bin/env python3
"""
Bước 2: ASR + forced alignment bằng WhisperX  ==> CẦN GPU.
Chạy trên Kaggle (P100/T4 free) hoặc Google Colab, KHÔNG chạy được trên máy Mac này.

Vào : audio/DemTrang_{N}.mp3
Ra  : align/chuong{N}_aligned.json   (segments: start/end/text + word_segments)

Cài: pip install -U whisperx
"""
import json, gc, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def chay(n: int, model_name="large-v3", device="cuda", batch_size=16):
    import whisperx, torch

    mp3 = ROOT / "audio" / f"DemTrang_{n:02d}.mp3"
    out = ROOT / "align" / f"chuong{n}_aligned.json"
    out.parent.mkdir(parents=True, exist_ok=True)

    audio = whisperx.load_audio(str(mp3))

    # 1) nhận dạng thô
    model = whisperx.load_model(model_name, device, compute_type="float16",
                                language="vi")
    kq = model.transcribe(audio, batch_size=batch_size)
    del model; gc.collect(); torch.cuda.empty_cache()

    # 2) forced alignment -> mốc thời gian tới từng TỪ (đây là thứ SMIL cần)
    # Hard-code model căn: mặc định cũ 'wav2vec2-base-vi' chỉ pretrain, căn ra
    # kết quả rác mà không báo lỗi (PR m-bain/whisperX#776, merged 03/10/2025).
    ma, meta = whisperx.load_align_model(
        language_code="vi", device=device,
        model_name="nguyenvulebinh/wav2vec2-base-vi-vlsp2020")
    kq = whisperx.align(kq["segments"], ma, meta, audio, device,
                        return_char_alignments=False)
    del ma; gc.collect(); torch.cuda.empty_cache()

    kq["transcription_model"] = model_name
    kq["audio_file"] = mp3.name
    out.write_text(json.dumps(kq, ensure_ascii=False), encoding="utf-8")
    print(f"Chương {n}: {len(kq['segments'])} segment -> {out.name}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("chuong", nargs="*", type=int, default=[1, 2, 3, 4, 5])
    ap.add_argument("--model", default="large-v3")
    a = ap.parse_args()
    for n in a.chuong:
        chay(n, a.model)
