#!/usr/bin/env python3
"""
Bước 1: Tách text tham chiếu từ EPUB thành 5 chương + làm sạch nhiễu pdftohtml.

Nguồn: 9337-dem-trang-thuviensach.vn.epub (text gốc vnthuquan.net)
Ra:    doc/Chuong{N}.txt  — dùng làm reference để hiệu đính kết quả ASR.
"""
import re, html, json, zipfile, unicodedata, difflib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EPUB = ROOT.parent / "dem-trang" / "9337-dem-trang-thuviensach.vn.epub"
OUT  = ROOT / "doc"

CHUONG = ["ĐÊM THỨ NHẤT", "ĐÊM THỨ HAI", "ĐÊM THỨ BA", "ĐÊM THỨ TƯ", "BUỔI SÁNG"]

# Nhiễu do thuviensach.vn/pdftohtml chèn vào mỗi trang PDF
NHIEU = re.compile(
    r"https?://(thuviensach\.vn|vnthuquan\.net)|^Chào mừng các bạn đón đọc|"
    r"^Phát hành:|^Nguồn:|^Mục lục$|^Tạo Ebook:|"
    r"^Dostoevsky$|^Đêm Trắng$|"                    # running header trang bìa chương
    r"^Được bạn:|^Thành Viên VNthuquan|^Lời cuối:|^vào ngày:|đưa lên vào ngày", # colophon
    re.I)


def lay_doan(html_src: str):
    """
    Trả về list (text, la_tieu_de) theo thứ tự xuất hiện trong <p>.
    la_tieu_de = nằm trong <b> và KHÔNG phải link -> phân biệt tiêu đề chương
    thật với 5 dòng mục lục ở đầu sách (vốn là <a href="#pN">).
    """
    doan = []
    for tho in re.findall(r"<p\b[^>]*>(.*?)</p>", html_src, re.S):
        if "<img" in tho:
            continue
        la_tieu_de = "<b" in tho and "<a href" not in tho
        t = re.sub(r"<[^>]+>", "", tho)
        t = html.unescape(t)
        t = unicodedata.normalize("NFC", t)
        # pdftohtml căn đều -> nhiều khoảng trắng giữa các từ
        t = re.sub(r"\s+", " ", t).strip()
        if not t or NHIEU.search(t):
            continue
        doan.append((t, la_tieu_de))
    return doan


def go_footer(t: str) -> str:
    """Footer thuviensach.vn hay dính vào cuối/giữa câu."""
    t = re.sub(r"\s*https?://\S*(thuviensach\.vn|vnthuquan\.net)\S*\s*", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def noi_doan(doan):
    """
    pdftohtml cắt 1 đoạn văn thành nhiều <p> ở mỗi lần sang trang.
    Nối lại: nếu đoạn trước không kết thúc bằng dấu câu -> nối với đoạn sau.
    """
    ket = ('.', '!', '?', '…', '"', '»', ':', ';')
    ra = []
    for t in doan:
        t = go_footer(t)
        if not t:
            continue
        if ra and not ra[-1].endswith(ket):
            noi = "" if ra[-1].endswith("-") else " "
            ra[-1] = (ra[-1].rstrip("-") + noi + t).strip()
        else:
            ra.append(t)
    return ra


def hop_nhat(A, B):
    """
    Nguồn epub có section 'BUỔI SÁNG' được kết xuất 2 lần; mỗi bản bị
    pdftohtml làm mất một mẩu chữ ở ranh giới trang, và mất ở hai chỗ
    KHÁC nhau (18/21 đoạn trùng khớp tuyệt đối, 3 đoạn lệch).
    -> hợp nhất theo từng đoạn: ở mỗi khác biệt, giữ bên nhiều chữ hơn.
    """
    if len(A) != len(B):
        # khác số đoạn thì không hợp nhất được an toàn -> lấy bản dài hơn
        return A if sum(len(x) for x in A) >= sum(len(x) for x in B) else B
    ra = []
    for a, b in zip(A, B):
        if a == b:
            ra.append(a)
            continue
        sm = difflib.SequenceMatcher(None, a, b)
        buf = []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                buf.append(a[i1:i2])
            else:
                x, y = a[i1:i2], b[j1:j2]
                buf.append(x if len(x) >= len(y) else y)
        ra.append(re.sub(r"\s+", " ", "".join(buf)).strip())
    return ra


def main():
    with zipfile.ZipFile(EPUB) as z:
        src = z.read("index_split_000.html").decode("utf-8")

    cap = lay_doan(src)

    # Bỏ khối mục lục ở đầu: nó cũng chứa đủ 5 tên chương nhưng không in đậm.
    # Thân sách bắt đầu từ tiêu đề in đậm đầu tiên.
    dau_than = next(i for i, (t, b) in enumerate(cap)
                    if b and t.strip().rstrip(" .") in CHUONG)

    # gom mọi lần xuất hiện của từng tiêu đề trong thân sách
    xuat_hien = {c: [] for c in CHUONG}
    for i in range(dau_than, len(cap)):
        tu = cap[i][0].strip().rstrip(" .")
        if tu in CHUONG:
            xuat_hien[tu].append(i)
    thieu = [c for c, v in xuat_hien.items() if not v]
    if thieu:
        raise SystemExit(f"Không tìm thấy mốc chương: {thieu}")

    # mốc bắt đầu = lần xuất hiện ĐẦU TIÊN (tránh chương trước nuốt bản lặp)
    moc = [xuat_hien[c][0] for c in CHUONG] + [len(cap)]

    OUT.mkdir(parents=True, exist_ok=True)
    tom_tat = []

    for n, ten in enumerate(CHUONG, start=1):
        vt = xuat_hien[ten]
        if len(vt) == 1:
            than = noi_doan([t for t, _ in cap[moc[n - 1] + 1: moc[n]]])
            ghi_chu = None
        else:
            # section bị kết xuất lặp -> hợp nhất các bản
            khoi = []
            for k, d in enumerate(vt):
                het = vt[k + 1] if k + 1 < len(vt) else len(cap)
                khoi.append(noi_doan([t for t, _ in cap[d + 1: het]]))
            than = khoi[0]
            for kh in khoi[1:]:
                than = hop_nhat(than, kh)
            ghi_chu = f"nguồn lặp {len(vt)} bản, đã hợp nhất"

        f = OUT / f"Chuong{n}.txt"
        f.write_text(ten + "\n\n" + "\n\n".join(than) + "\n", encoding="utf-8")
        so_tu = sum(len(p.split()) for p in than)
        tom_tat.append({"chuong": n, "tieu_de": ten, "so_doan": len(than),
                        "so_tu": so_tu, "file": f.name, "ghi_chu": ghi_chu})
        print(f"Chương {n}: {ten:16s} {len(than):3d} đoạn, {so_tu:6,d} từ"
              + (f"  [{ghi_chu}]" if ghi_chu else ""))

    (OUT / "chapters.json").write_text(
        json.dumps(tom_tat, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nTổng: {sum(c['so_tu'] for c in tom_tat):,} từ")


if __name__ == "__main__":
    main()
