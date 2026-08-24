#!/usr/bin/env python3
"""
Bước 4 (bản CĂN TOÀN CỤC): ghép câu sách với mốc thời gian ASR — xem fuzzy_map.py.

LƯU Ý: bản chạy chính hiện nay là scripts/fuzzy_map_loop.py (vòng lặp + fuzzy
ngưỡng 80, dừng khi >5 câu liên tiếp không khớp), gọi qua
DemTrang_Mapping_Local.ipynb. Script này GHI ĐÈ CÙNG MỘT TỆP
align/chuong{N}_aligned_corrected.json, nên chỉ chạy khi muốn dùng bản căn
toàn cục thay cho bản vòng lặp.

Nội dung sách lấy NGUYÊN VĂN từ doc/Chuong{N}.txt (chính tả đúng tuyệt đối);
ASR chỉ đóng góp mốc thời gian. Đây là thứ tệp SMIL của DAISY cần.

Vào : align/chuong{N}_aligned.json  +  doc/Chuong{N}.txt
Ra  : align/chuong{N}_aligned_corrected.json  +  align/chuong{N}_qc.txt
"""
import json, sys, argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import fuzzy_map as fm


def chay(n: int):
    aj = ROOT / "align" / f"chuong{n}_aligned.json"
    if not aj.exists():
        raise SystemExit(f"Thiếu {aj} — chạy bước 2 (WhisperX) trước.")

    kq = json.loads(aj.read_text(encoding="utf-8"))
    tieu_de, cau = fm.doc_chuong(ROOT / "doc" / f"Chuong{n}.txt")
    seg, tk = fm.ghep(kq, cau)

    out = ROOT / "align" / f"chuong{n}_aligned_corrected.json"
    out.write_text(json.dumps(
        {"segments": [{k: s[k] for k in ("start", "end", "text")} for s in seg],
         "tieu_de": tieu_de, "thong_ke": tk},
        ensure_ascii=False), encoding="utf-8")

    # xếp câu theo mức khớp tăng dần -> soi những câu lời đọc lệch nhiều nhất
    yeu = sorted((s for s in seg if s["ti_le_khop"] < 0.5),
                 key=lambda s: s["ti_le_khop"])
    dong = [f"Chương {n} — {tieu_de}",
            json.dumps(tk, ensure_ascii=False, indent=2), "",
            f"Câu khớp dưới 50% token: {len(yeu)}/{len(seg)}",
            "(khớp thấp = lời đọc lệch nhiều so với chữ trong sách,",
            " hoặc người đọc bỏ/thêm câu — cần nghe kiểm tra)", ""]
    for s in yeu[:40]:
        dong.append(f"  [{s['start']:8.2f}s] khớp {s['ti_le_khop']:.0%}  "
                    f"{s['text'][:80]}")
    if len(yeu) > 40:
        dong.append(f"  ... còn {len(yeu)-40} câu nữa")
    (ROOT / "align" / f"chuong{n}_qc.txt").write_text(
        "\n".join(dong), encoding="utf-8")

    print(f"Chương {n}: {tk['so_cau_khop']}/{tk['so_cau_sach']} câu khớp | "
          f"token {tk['ti_le_khop_token']:.1%} | "
          f"câu khớp yếu {tk['so_cau_khop_yeu']} -> {out.name}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("chuong", nargs="*", type=int, default=[1, 2, 3, 4, 5])
    for n in ap.parse_args().chuong:
        chay(n)
