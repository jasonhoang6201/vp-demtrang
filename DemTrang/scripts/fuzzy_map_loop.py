#!/usr/bin/env python3
"""
Ghép câu epub <-> mốc thời gian ASR bằng VÒNG LẶP + FUZZY (ngưỡng 80).

Khác với fuzzy_map.py (căn chuỗi TOÀN CỤC bằng difflib), file này làm đúng
cách bạn mô tả: duyệt lần lượt từng câu trong epub, tìm đoạn khớp nhất trong
dòng từ ASR, điểm >= 80 thì nhận mốc thời gian, < 80 thì BỎ QUA câu đó
(người đọc có thể đã bỏ sót). Quá 5 câu liên tiếp không khớp -> DỪNG để
kiểm tra tay.

Ba chi tiết thêm vào so với "for loop thuần", đều để chống TRÔI CON TRỎ:

1. Con trỏ chỉ tiến: mỗi câu chỉ được tìm trong một cửa sổ bắt đầu từ chỗ câu
   trước kết thúc. Tìm tự do trên cả chương thì một câu ngắn kiểu "- Vâng."
   sẽ khớp 100% với chỗ nào đó ở cuối chương và làm mốc nhảy loạn.
2. Câu ngắn (< 4 từ) bị nhốt trong cửa sổ hẹp hơn nữa. "Cô..." khớp được với
   bất kỳ chỗ nào; cho nó cửa sổ rộng là nó kéo con trỏ đi mất.
3. Cứu trôi: sau 2 câu liên tiếp không khớp, câu DÀI kế tiếp được tìm trong
   cửa sổ rộng (±vài nghìn ký tự) và ĐƯỢC PHÉP kéo con trỏ lùi lại. Không có
   bước này, một lần trôi là hỏng hết phần còn lại của chương.

Vào : align/chuong{N}_aligned.json   (WhisperX, chạy trên Kaggle)
       doc/Chuong{N}.txt              (epub, nguồn chữ chuẩn)
Ra  : align/chuong{N}_aligned_corrected.json   (đầu vào của 05_build_daisy.py)
       align/chuong{N}_qc.txt                  (báo cáo soi tay)

Chạy: pip install rapidfuzz    (không có cũng chạy được, dùng difflib chậm hơn)
      python3 scripts/fuzzy_map_loop.py 1 2 3 4 5
"""
import json, re, sys, bisect, difflib, argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fuzzy_map import chuan_hoa, tach_token, tach_cau, doc_chuong, _lay_tu_asr, _va_moc_thieu

ROOT = Path(__file__).resolve().parent.parent

NGUONG        = 80    # điểm fuzzy tối thiểu để nhận một câu
MAX_MISS      = 5     # quá bao nhiêu câu liên tiếp không khớp thì dừng

# Cửa sổ tìm kiếm quanh con trỏ, tính bằng KÝ TỰ của chuỗi ASR đã chuẩn hoá.
CUA_SO_HE_SO  = 2.0   # cửa sổ = hệ số * độ dài câu ...
CUA_SO_CONG   = 150   # ... cộng thêm bấy nhiêu (ASR nuốt/thêm chữ, đọc chậm)
LUI_LAI       = 60    # cho phép lùi lại chút ở đầu cửa sổ

# Câu quá ngắn ("- Vâng.", "Cô...") khớp được với BẤT KỲ chỗ nào, nên phải
# nhốt nó vào cửa sổ hẹp, nếu không nó sẽ kéo con trỏ trôi đi mất.
CAU_NGAN      = 4     # dưới bấy nhiêu từ thì coi là câu ngắn
NGAN_CUA_SO   = 60    # cửa sổ thêm cho câu ngắn
NGAN_LUI_LAI  = 25

# Cứu trôi: sau vài câu liên tiếp không khớp, rất có thể con trỏ đã trôi.
# Cho một câu DÀI (mốc neo tin cậy) tìm trong cửa sổ rộng để neo lại.
CUU_SAU       = 2     # bắt đầu cứu sau bấy nhiêu câu miss liên tiếp
CUU_LUI       = 800   # cửa sổ cứu: lùi bấy nhiêu ký tự ...
CUU_TIEN      = 2500  # ... và tiến bấy nhiêu ký tự

try:
    from rapidfuzz import fuzz
    CO_RAPIDFUZZ = True
except ImportError:            # pragma: no cover
    CO_RAPIDFUZZ = False


class CanKiemTraTay(Exception):
    """Quá MAX_MISS câu liên tiếp không khớp — dừng lại cho người soi."""


# ---------------------------------------------------------------- dòng từ ASR
def dong_tu_asr(kq):
    """
    kq WhisperX -> (danh sách từ có mốc, chuỗi ký tự đã chuẩn hoá, mảng offset).

    chuoi  : các từ đã chuẩn hoá nối bằng 1 dấu cách -> để chạy fuzzy ký tự.
    offset : offset[i] = vị trí ký tự bắt đầu của từ thứ i trong `chuoi`.
    """
    tu = _va_moc_thieu(_lay_tu_asr(kq))
    manh, offset, vt = [], [], 0
    giu = []
    for w in tu:
        c = chuan_hoa(w["word"]).strip()
        if not c:
            continue
        giu.append(w)
        offset.append(vt)
        manh.append(c)
        vt += len(c) + 1
    return giu, " ".join(manh), offset


def _tu_trong_khoang(offset, dau_ky_tu, cuoi_ky_tu):
    """Chỉ số các từ ASR nằm trong khoảng ký tự [dau, cuoi)."""
    i = max(bisect.bisect_right(offset, dau_ky_tu) - 1, 0)
    j = bisect.bisect_left(offset, cuoi_ky_tu)
    return i, max(j, i + 1)


# ------------------------------------------------------------------ chấm điểm
def _khop_rapidfuzz(cau_norm, cua_so):
    al = fuzz.partial_ratio_alignment(cau_norm, cua_so, score_cutoff=NGUONG - 15)
    if al is None:
        return 0.0, None, None
    return al.score, al.dest_start, al.dest_end


def _khop_difflib(cau_norm, cua_so):
    """Bản dự phòng khi không có rapidfuzz — chấm điểm ở mức TỪ cho nhanh."""
    a = cau_norm.split()
    b_tu = cua_so.split()
    if not a or not b_tu:
        return 0.0, None, None
    # offset ký tự của từng từ trong cửa sổ
    off, vt = [], 0
    for t in b_tu:
        off.append(vt); vt += len(t) + 1

    sm = difflib.SequenceMatcher(None, a, b_tu, autojunk=False)
    khop = [bl for bl in sm.get_matching_blocks() if bl.size]
    if not khop:
        return 0.0, None, None
    tong = sum(bl.size for bl in khop)
    b0 = khop[0].b
    b1 = khop[-1].b + khop[-1].size
    diem = 100.0 * 2 * tong / (len(a) + (b1 - b0))
    return diem, off[b0], off[b1 - 1] + len(b_tu[b1 - 1])


def cham_diem(cau_norm, cua_so):
    return (_khop_rapidfuzz if CO_RAPIDFUZZ else _khop_difflib)(cau_norm, cua_so)


# --------------------------------------------------------------------- ghép
def ghep_vong_lap(kq_whisperx, cau_sach, nguong=None, max_miss=None,
                  dung_khi_lech=True):
    """
    Trả về (segments, thong_ke).

    segments[i] = {"start","end","text","khop","diem"}
        text  : NGUYÊN VĂN câu trong epub (không bao giờ lấy chữ của ASR)
        khop  : True nếu điểm fuzzy >= nguong
        start/end : mốc thật nếu khớp; nội suy nếu không khớp

    Ném CanKiemTraTay nếu có > max_miss câu liên tiếp không khớp.

    nguong/max_miss = None -> lấy biến toàn cục, để notebook chỉnh được bằng
    `fl.NGUONG = 85` mà không phải truyền tham số ở mọi chỗ gọi.
    """
    nguong   = NGUONG   if nguong   is None else nguong
    max_miss = MAX_MISS if max_miss is None else max_miss
    tu, chuoi, offset = dong_tu_asr(kq_whisperx)
    if not tu:
        raise CanKiemTraTay("Kết quả WhisperX không có từ nào có mốc thời gian.")

    seg = []
    con_tro = 0          # vị trí ký tự trong `chuoi`; chỉ tiến, trừ khi phải cứu trôi
    so_lan_cuu = 0
    miss_lien_tiep = 0
    chuoi_miss = []      # các câu trong chuỗi miss hiện tại

    for i, c in enumerate(cau_sach):
        cau_norm = " ".join(tach_token(c))
        if not cau_norm:
            seg.append({"start": None, "end": None, "text": c,
                        "khop": False, "diem": 0.0})
            continue

        toks = cau_norm.split()
        ngan = len(toks) < CAU_NGAN
        cuu  = miss_lien_tiep >= CUU_SAU and not ngan

        if cuu:
            # đã miss mấy câu liên tiếp -> nghi con trỏ trôi, mở rộng cửa sổ
            # cho câu dài này neo lại (cho phép cả lùi về trước con trỏ).
            dau  = max(0, con_tro - CUU_LUI)
            cuoi = min(len(chuoi), con_tro + int(len(cau_norm) * CUA_SO_HE_SO) + CUU_TIEN)
        elif ngan:
            dau  = max(0, con_tro - NGAN_LUI_LAI)
            cuoi = min(len(chuoi), dau + len(cau_norm) + NGAN_CUA_SO)
        else:
            dau  = max(0, con_tro - LUI_LAI)
            cuoi = min(len(chuoi), dau + int(len(cau_norm) * CUA_SO_HE_SO) + CUA_SO_CONG)

        diem, d0, d1 = cham_diem(cau_norm, chuoi[dau:cuoi])

        if diem >= nguong and d0 is not None:
            i0, i1 = _tu_trong_khoang(offset, dau + d0, dau + d1)
            i1 = min(i1, len(tu))
            seg.append({"start": tu[i0]["start"], "end": tu[i1 - 1]["end"],
                        "text": c, "khop": True, "diem": round(diem, 1)})
            con_tro = dau + d1
            if cuu:
                # neo lại thành công -> các câu vừa bị bỏ giữa chừng là do trôi,
                # ghi nhận để báo cáo nhưng không tính vào chuỗi miss nữa.
                so_lan_cuu += 1
            miss_lien_tiep = 0
            chuoi_miss = []
        else:
            # BỎ QUA: người đọc có thể đã không đọc câu này.
            # Con trỏ ĐỨNG YÊN -> câu sau vẫn tìm từ đúng chỗ này.
            seg.append({"start": None, "end": None, "text": c,
                        "khop": False, "diem": round(diem, 1)})
            miss_lien_tiep += 1
            chuoi_miss.append((i, c, round(diem, 1)))
            if dung_khi_lech and miss_lien_tiep > max_miss:
                raise CanKiemTraTay(_bao_cao_dung(chuoi_miss, chuoi, con_tro, seg))

    _noi_suy(seg)
    tk = _thong_ke(seg, tu, cau_sach, nguong)
    tk["so_lan_neo_lai"] = so_lan_cuu
    return seg, tk


def _bao_cao_dung(chuoi_miss, chuoi, con_tro, seg):
    khop_cuoi = next((s for s in reversed(seg) if s["khop"]), None)
    dong = [f"DỪNG: {len(chuoi_miss)} câu liên tiếp không khớp.", ""]
    if khop_cuoi:
        dong.append(f"Câu khớp cuối cùng kết thúc ở {khop_cuoi['end']:.2f}s:")
        dong.append(f"    {khop_cuoi['text'][:100]}")
        dong.append("")
    dong.append("Các câu trong epub không khớp được:")
    for i, c, d in chuoi_miss:
        dong.append(f"  #{i:<4} điểm {d:5.1f}   {c[:90]}")
    dong += ["", "ASR đang đọc gì ở chỗ con trỏ dừng:",
             "    " + chuoi[con_tro:con_tro + 400].strip(), "",
             "Cách xử lý:",
             "  - nếu ASR ở đây đúng là chỗ khác hẳn -> mốc cắt audio chương này sai;",
             "  - nếu người đọc thật sự bỏ cả đoạn -> chạy lại với dung_khi_lech=False;",
             "  - nếu ASR nhận dạng hỏng cả đoạn -> hạ ngưỡng hoặc soi lại audio."]
    return "\n".join(dong)


def _noi_suy(seg):
    """Câu bị bỏ qua vẫn phải có mốc để DAISY dựng được -> chia đều khoảng trống."""
    n = len(seg)
    i = 0
    while i < n:
        if seg[i]["khop"]:
            i += 1
            continue
        j = i
        while j < n and not seg[j]["khop"]:      # [i, j) là một chuỗi câu bị bỏ
            j += 1
        tr = seg[i - 1]["end"] if i > 0 else None
        sa = seg[j]["start"] if j < n else None
        k = j - i
        if tr is None and sa is None:            # cả chương không khớp gì
            for t, s in enumerate(seg[i:j]):
                s["start"], s["end"] = float(t), float(t) + 0.05
        elif tr is None:                         # chuỗi nằm ở đầu chương
            buoc = min(0.5, sa / max(k, 1)) if sa else 0.5
            for t, s in enumerate(seg[i:j]):
                s["start"] = max(0.0, sa - buoc * (k - t))
                s["end"] = s["start"] + buoc
        elif sa is None:                         # chuỗi nằm ở cuối chương
            for t, s in enumerate(seg[i:j]):
                s["start"] = tr + 0.5 * t
                s["end"] = s["start"] + 0.5
        else:                                    # chia đều khoảng trống ở giữa
            buoc = (sa - tr) / k
            for t, s in enumerate(seg[i:j]):
                s["start"] = tr + buoc * t
                s["end"] = s["start"] + buoc
        i = j

    # ép đơn điệu, không chồng lấn, không âm
    truoc = 0.0
    for s in seg:
        s["start"] = max(float(s["start"] or 0.0), truoc)
        s["end"] = max(float(s["end"] or 0.0), s["start"] + 0.05)
        truoc = s["end"]


def _thong_ke(seg, tu, cau_sach, nguong=None):
    khop = [s for s in seg if s["khop"]]
    diem = sorted(s["diem"] for s in khop)
    return {
        "so_cau_sach": len(cau_sach),
        "so_cau_khop": len(khop),
        "so_cau_bo_qua": len(seg) - len(khop),
        "ti_le_khop_cau": round(len(khop) / max(len(seg), 1), 4),
        "so_tu_asr": len(tu),
        "diem_trung_vi": diem[len(diem) // 2] if diem else 0.0,
        "diem_thap_nhat": diem[0] if diem else 0.0,
        "miss_lien_tiep_dai_nhat": _chuoi_miss_dai_nhat(seg),
        "nguong": nguong,
        "bo_do_khop": "rapidfuzz" if CO_RAPIDFUZZ else "difflib",
    }


def _chuoi_miss_dai_nhat(seg):
    dai = cur = 0
    for s in seg:
        cur = 0 if s["khop"] else cur + 1
        dai = max(dai, cur)
    return dai


# ----------------------------------------------------------------------- CLI
def chay(n: int, dung_khi_lech=True, nguong=None):
    nguong = NGUONG if nguong is None else nguong
    aj = ROOT / "align" / f"chuong{n}_aligned.json"
    if not aj.exists():
        raise SystemExit(f"Thiếu {aj} — chạy notebook WhisperX trên Kaggle trước.")

    kq = json.loads(aj.read_text(encoding="utf-8"))
    tieu_de, cau = doc_chuong(ROOT / "doc" / f"Chuong{n}.txt")
    seg, tk = ghep_vong_lap(kq, cau, nguong=nguong, dung_khi_lech=dung_khi_lech)

    out = ROOT / "align" / f"chuong{n}_aligned_corrected.json"
    out.write_text(json.dumps(
        {"segments": [{k: s[k] for k in ("start", "end", "text")} for s in seg],
         "tieu_de": tieu_de, "thong_ke": tk,
         "chi_tiet": [{"khop": s["khop"], "diem": s["diem"]} for s in seg]},
        ensure_ascii=False), encoding="utf-8")

    bo = [(i, s) for i, s in enumerate(seg) if not s["khop"]]
    dong = [f"Chương {n} — {tieu_de}",
            json.dumps(tk, ensure_ascii=False, indent=2), "",
            f"Câu bị bỏ qua (điểm < {nguong}): {len(bo)}/{len(seg)}",
            "(mốc của các câu này là NỘI SUY, không phải mốc thật)", ""]
    for i, s in bo[:60]:
        dong.append(f"  #{i:<4} [{s['start']:8.2f}s] điểm {s['diem']:5.1f}  {s['text'][:80]}")
    if len(bo) > 60:
        dong.append(f"  ... còn {len(bo)-60} câu nữa")
    (ROOT / "align" / f"chuong{n}_qc.txt").write_text("\n".join(dong), encoding="utf-8")

    print(f"Chương {n}: {tk['so_cau_khop']}/{tk['so_cau_sach']} câu khớp "
          f"({tk['ti_le_khop_cau']:.1%}) | điểm trung vị {tk['diem_trung_vi']:.0f} | "
          f"chuỗi miss dài nhất {tk['miss_lien_tiep_dai_nhat']} -> {out.name}")
    return seg, tk


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("chuong", nargs="*", type=int, default=[1, 2, 3, 4, 5])
    ap.add_argument("--nguong", type=float, default=NGUONG)
    ap.add_argument("--khong-dung", action="store_true",
                    help="không dừng khi gặp >5 câu liên tiếp không khớp")
    a = ap.parse_args()
    for n in a.chuong:
        try:
            chay(n, dung_khi_lech=not a.khong_dung, nguong=a.nguong)
        except CanKiemTraTay as e:
            print(f"\n=== CHƯƠNG {n} ===\n{e}\n")
            raise SystemExit(1)
