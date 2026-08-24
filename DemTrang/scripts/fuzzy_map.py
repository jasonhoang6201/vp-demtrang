#!/usr/bin/env python3
"""
Ghép câu trong sách (epub) với mốc thời gian của WhisperX.

Ý tưởng: KHÔNG dùng chữ của ASR làm nội dung sách. ASR chỉ dùng để lấy
mốc thời gian; nội dung lấy nguyên văn từ epub -> chính tả đúng tuyệt đối,
tên riêng Nga (Nastenka, Peterburg, Neva...) không bị sai.

Cách làm: căn chuỗi TOÀN CỤC giữa 2 dãy token đã chuẩn hoá
    - dãy A: các từ ASR (mỗi từ có start/end nhờ forced alignment)
    - dãy B: các từ trong text epub
bằng difflib.SequenceMatcher, rồi chiếu ngược: mỗi câu epub chiếm đoạn nào
trong dãy B -> các từ ASR nào khớp vào đoạn đó -> lấy min(start), max(end).

So với cách so khớp từng segment một, cách này chịu được việc ASR tách/gộp
câu khác với sách, và không bị trôi khi có một đoạn nhận dạng sai nặng.
"""
import re, unicodedata, difflib


def chuan_hoa(t: str) -> str:
    """Bỏ dấu câu, hạ chữ thường — chỉ dùng để SO KHỚP, không dùng để xuất."""
    t = unicodedata.normalize("NFC", t).lower()
    return re.sub(r"[^\w\s]", " ", t)


def tach_token(t: str):
    return chuan_hoa(t).split()


def tach_cau(doan: str):
    """Tách đoạn văn thành câu. Giữ nguyên văn, không đụng vào chính tả."""
    cau = re.split(r"(?<=[.!?…])\s+", doan.strip())
    return [c.strip() for c in cau if c.strip()]


def doc_chuong(duong_dan):
    """Đọc doc/Chuong{N}.txt -> (tieu_de, [câu...])."""
    txt = open(duong_dan, encoding="utf-8").read()
    khoi = [d.strip() for d in txt.split("\n\n") if d.strip()]
    tieu_de, than = khoi[0], khoi[1:]
    return tieu_de, [c for d in than for c in tach_cau(d)]


def _lay_tu_asr(kq):
    """
    Rút danh sách từ có mốc thời gian từ kết quả WhisperX.
    Ưu tiên word_segments; nếu thiếu thì suy ra từ segments.
    """
    tu = []
    for w in kq.get("word_segments") or []:
        chu = (w.get("word") or "").strip()
        if chu:
            tu.append({"word": chu, "start": w.get("start"), "end": w.get("end")})
    if tu:
        return tu
    for s in kq.get("segments", []):
        for w in s.get("words") or []:
            chu = (w.get("word") or "").strip()
            if chu:
                tu.append({"word": chu, "start": w.get("start"), "end": w.get("end")})
        else:
            if not (s.get("words") or []):
                for chu in (s.get("text") or "").split():
                    tu.append({"word": chu, "start": s.get("start"), "end": s.get("end")})
    return tu


def _va_moc_thieu(tu):
    """WhisperX đôi khi trả start/end = None -> nội suy tuyến tính."""
    n = len(tu)
    for i, w in enumerate(tu):
        if w["start"] is None:
            truoc = next((tu[j]["end"] for j in range(i - 1, -1, -1)
                          if tu[j]["end"] is not None), None)
            w["start"] = truoc
        if w["end"] is None:
            sau = next((tu[j]["start"] for j in range(i + 1, n)
                        if tu[j]["start"] is not None), None)
            w["end"] = sau
    # còn None ở hai đầu -> lấp bằng hàng xóm
    for i, w in enumerate(tu):
        if w["start"] is None:
            w["start"] = next((tu[j]["start"] for j in range(i, n)
                               if tu[j]["start"] is not None), 0.0)
        if w["end"] is None:
            w["end"] = next((tu[j]["end"] for j in range(i, -1, -1)
                             if tu[j]["end"] is not None), w["start"])
    return tu


def ghep(kq_whisperx, cau_sach):
    """
    Trả về (segments, thong_ke).
    segments: [{"start","end","text","khop"}] — text là NGUYÊN VĂN câu trong sách.
    """
    tu = _va_moc_thieu(_lay_tu_asr(kq_whisperx))
    A = [chuan_hoa(w["word"]).strip() for w in tu]          # token ASR
    A = [a if a else "\x00" for a in A]                     # giữ đúng chỉ số

    # dãy token của sách + bản đồ token -> chỉ số câu
    B, cau_cua_token = [], []
    for i, c in enumerate(cau_sach):
        for t in tach_token(c):
            B.append(t); cau_cua_token.append(i)

    # căn chuỗi toàn cục
    sm = difflib.SequenceMatcher(None, A, B, autojunk=False)
    # với mỗi câu: gom mốc thời gian của các từ ASR khớp vào câu đó
    moc = {i: [] for i in range(len(cau_sach))}
    dem_khop = {i: 0 for i in range(len(cau_sach))}   # số token khớp / câu
    khop_token = 0
    for a0, b0, n in sm.get_matching_blocks():
        for k in range(n):
            ci = cau_cua_token[b0 + k]
            w = tu[a0 + k]
            moc[ci].append((w["start"], w["end"]))
            dem_khop[ci] += 1
            khop_token += 1

    # dựng segment theo thứ tự câu, lấp chỗ trống bằng nội suy
    tong_token_cau = [max(len(tach_token(c)), 1) for c in cau_sach]
    seg = []
    for i, c in enumerate(cau_sach):
        m = moc[i]
        # tỉ lệ token của câu này được ASR khớp -> đo mức khớp giữa
        # lời đọc và chữ trong sách, dùng để soi câu đáng ngờ
        ti_le = round(dem_khop[i] / tong_token_cau[i], 3)
        if m:
            seg.append({"start": min(x[0] for x in m),
                        "end":   max(x[1] for x in m),
                        "text":  c, "khop": True, "ti_le_khop": ti_le})
        else:
            seg.append({"start": None, "end": None, "text": c,
                        "khop": False, "ti_le_khop": 0.0})

    # nội suy câu không khớp: chia đều khoảng giữa 2 câu khớp gần nhất
    n = len(seg)
    for i, s in enumerate(seg):
        if s["khop"]:
            continue
        tr = next((seg[j]["end"] for j in range(i - 1, -1, -1) if seg[j]["khop"]), None)
        sa = next((seg[j]["start"] for j in range(i + 1, n) if seg[j]["khop"]), None)
        if tr is None and sa is None:
            s["start"] = s["end"] = 0.0
        elif tr is None:
            s["start"], s["end"] = max(0.0, sa - 0.5), sa
        elif sa is None:
            s["start"], s["end"] = tr, tr + 0.5
        else:
            # đếm số câu trống liên tiếp để chia đều
            j = i
            while j < n and not seg[j]["khop"]:
                j += 1
            k = j - i
            buoc = (sa - tr) / max(k, 1)
            vt = i - next((x for x in range(i, -1, -1) if seg[x]["khop"]), 0)
            s["start"] = tr + buoc * (vt - 1 if vt else 0)
            s["end"] = s["start"] + buoc

    # ép đơn điệu, không chồng lấn, không âm
    truoc = 0.0
    for s in seg:
        s["start"] = max(float(s["start"]), truoc)
        s["end"] = max(float(s["end"]), s["start"] + 0.05)
        truoc = s["end"]

    yeu = [s for s in seg if s["ti_le_khop"] < 0.5]
    tk = {"so_cau_sach": len(cau_sach),
          "so_cau_khop": sum(1 for s in seg if s["khop"]),
          "so_tu_asr": len(tu), "so_tu_sach": len(B),
          "token_khop": khop_token,
          "ti_le_khop_token": round(khop_token / max(len(B), 1), 4),
          "so_cau_khop_yeu": len(yeu),          # câu khớp < 50% token
          "ti_le_khop_cau_min": round(min((s["ti_le_khop"] for s in seg), default=0), 3)}
    return seg, tk
