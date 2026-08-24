#!/usr/bin/env python3
"""
Bước 0: gom đúng những tệp cần upload lên Kaggle làm dataset.

Kaggle CHỈ cần audio — WhisperX không dùng gì khác. Text epub, metadata,
script dựng DAISY đều ở lại máy cục bộ.

Tạo thư mục kaggle_upload/ chứa HARD LINK tới 6 tệp mp3 (không tốn thêm ổ
cứng) + dataset-metadata.json, sẵn sàng để kéo thả lên kaggle.com hoặc đẩy
bằng CLI.

Chạy: python3 scripts/00_kaggle_dataset.py [--user TEN_KAGGLE]
"""
import json, os, shutil, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "audio"
OUT   = ROOT / "kaggle_upload"
SLUG  = "dem-trang-audio"


def main(user: str):
    mp3 = sorted(AUDIO.glob("DemTrang_*.mp3"))
    if not mp3:
        raise SystemExit(f"Không thấy mp3 nào trong {AUDIO} "
                         f"— chạy scripts/03_split_audio.py trước.")

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()

    tong = 0
    for f in mp3:
        dich = OUT / f.name
        try:
            os.link(f, dich)          # hard link: không nhân đôi dung lượng
        except OSError:
            shutil.copy2(f, dich)
        tong += f.stat().st_size
        print(f"  {f.name:24s} {f.stat().st_size/1e6:6.1f} MB")

    (OUT / "dataset-metadata.json").write_text(json.dumps({
        "title": "Dem Trang audiobook segments",
        "id": f"{user}/{SLUG}",
        "licenses": [{"name": "other"}],
    }, indent=2), encoding="utf-8")

    print(f"\n{len(mp3)} tệp, tổng {tong/1e6:.0f} MB -> {OUT.relative_to(ROOT.parent)}")
    print(f"""
Cách 1 — giao diện web (không cần cài gì):
  kaggle.com/datasets  ->  New Dataset  ->  kéo thả 6 tệp mp3 trong
  {OUT}
  Đặt tên "{SLUG}", để Private, Create.

Cách 2 — CLI:
  pip install kaggle          # rồi đặt token vào ~/.kaggle/kaggle.json
  kaggle datasets create -p "{OUT}" --dir-mode zip

Sửa "{user}" trong dataset-metadata.json thành username Kaggle của bạn nếu
chưa đúng. Sau đó mở DemTrang_WhisperX_Kaggle.ipynb, Add Input dataset này.""")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default="TEN_KAGGLE_CUA_BAN")
    main(ap.parse_args().user)
