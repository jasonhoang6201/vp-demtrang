#!/usr/bin/env python3
"""
Bước 3: Cắt tệp MP3 liền 2h18' thành 5 tệp theo chương.

Mốc cắt lấy từ align/boundaries.json. Mốc ban đầu do dò khoảng lặng
(ffmpeg silencedetect) + đối chiếu tỉ lệ số từ của từng chương; SAU KHI
có kết quả ASR ở bước 2 thì thay bằng mốc chính xác từ transcript.
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC  = ROOT.parent / "dem-trang" / "9337-dem-trang-thuviensach.vn.mp3"
OUT  = ROOT / "audio"
BND  = ROOT / "align" / "boundaries.json"


def main():
    b = json.loads(BND.read_text(encoding="utf-8"))
    moc, tong = b["moc_giay"], b["thoi_luong_giay"]

    # Lời giới thiệu của sách nói (tên sách, dịch giả, giọng đọc) không có
    # trong epub -> cắt RA RIÊNG trước khi chạy ASR, để ASR chương 1 chỉ
    # nhìn thấy nội dung sách và chỉ số khớp không bị nhiễu.
    intro = b.get("intro_ket_thuc_giay")
    ten = [c["tieu_de"] for c in json.loads(
        (ROOT / "metadata.json").read_text(encoding="utf-8"))["chuong"]]

    dau = 0.0
    OUT.mkdir(parents=True, exist_ok=True)

    if intro:
        f = OUT / "DemTrang_00_intro.mp3"
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
             "-ss", "0", "-to", f"{intro:.3f}", "-i", str(SRC),
             "-c", "copy", str(f)], check=True)
        print(f"Lời giới thiệu:            {0.0:8.1f}s -> {intro:8.1f}s "
              f"({intro/60:5.1f} phút)  {f.name}")
        dau = intro

    diem = [dau] + moc + [tong]

    for i in range(len(ten)):
        d, c = diem[i], diem[i + 1]
        f = OUT / f"DemTrang_{i+1:02d}.mp3"
        # -c copy: cắt không giải mã lại -> giữ nguyên chất lượng, nhanh
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
             "-ss", f"{d:.3f}", "-to", f"{c:.3f}", "-i", str(SRC),
             "-c", "copy", str(f)], check=True)
        print(f"Chương {i+1}: {ten[i]:14s} {d:8.1f}s -> {c:8.1f}s "
              f"({(c-d)/60:5.1f} phút)  {f.name}")


if __name__ == "__main__":
    if not BND.exists():
        sys.exit(f"Thiếu {BND} — chạy bước dò mốc trước.")
    main()
