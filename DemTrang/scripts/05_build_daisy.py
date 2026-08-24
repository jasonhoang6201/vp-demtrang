#!/usr/bin/env python3
"""
Bước 5: Dựng gói DAISY 3 (ANSI/NISO Z39.86-2005) cho từng chương.

Vào : align/chuong{N}_aligned_corrected.json  (kết quả bước 4)
      audio/DemTrang_{N}.mp3
      metadata.json
Ra  : build/DemTrang-Chuong{N}/DemTrang/{book.opf, dtbook.xml, mo0.smil,
      navigation.ncx, resources.res, DemTrang_{N}.mp3}
      + DemTrang.zip và DemTrang_sha256sums.txt
"""
import json, hashlib, shutil, zipfile, argparse
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
META = json.loads((ROOT / "metadata.json").read_text(encoding="utf-8"))
RES  = Path(__file__).resolve().parent / "resources.res"

DT_DTD  = '<!DOCTYPE dtbook PUBLIC "-//NISO//DTD dtbook 2005-3//EN" "http://www.daisy.org/z3986/2005/dtbook-2005-3.dtd">'
SM_DTD  = '<!DOCTYPE smil PUBLIC "-//NISO//DTD dtbsmil 2005-2//EN" "http://www.daisy.org/z3986/2005/dtbsmil-2005-2.dtd">'
NCX_DTD = '<!DOCTYPE ncx\n  PUBLIC "-//NISO//DTD ncx 2005-1//EN" "http://www.daisy.org/z3986/2005/ncx-2005-1.dtd">'
OPF_DTD = '<!DOCTYPE package\n  PUBLIC "+//ISBN 0-9673008-1-9//DTD OEB 1.2 Package//EN" "http://openebook.org/dtds/oeb-1.2/oebpkg12.dtd">'

CUSTOM = ("PAGE_NUMBER pagenum|NOTE note|NOTE_REFERENCE noteref|ANNOTATION annotation|"
          "LINE_NUMBER linenum|OPTIONAL_SIDEBAR sidebar|OPTIONAL_PRODUCER_NOTE prodnote")


def hhmmss(giay: float) -> str:
    g = int(giay); return f"{g//3600}:{(g%3600)//60:02d}:{g%60:02d}"


def dtbook(muc, uid, tieu_de, mp3):
    d = META["dc"]
    h = [f'<meta name="dtb:uid" content="{uid}" />',
         '<meta name="dtb:generator" content="DemTrang DAISY builder" />',
         f'<meta name="dc:Title" content="{escape(tieu_de)}" />',
         f'<meta name="dc:Creator" content="{escape(d["Creator"])}" />',
         f'<meta name="dc:Contributor" content="{escape(d["Contributor"])}" />',
         f'<meta name="dc:Publisher" content="{escape(d["Publisher"])}" />',
         f'<meta name="dc:Date" content="{d["Date"]}" />',
         f'<meta name="dc:Language" content="{d["Language"]}" />',
         f'<meta name="dc:Identifier" content="{uid}" />']
    than, i = [], 4
    for m in muc:
        p = []
        for sg in m["seg"]:
            p.append(f'<p id="p_{i}" smilref="mo0.smil#seq_{i-3}">'
                     f'<sent id="id_{i}" smilref="mo0.smil#sid_{i}">'
                     f'{escape(sg["text"].strip())}</sent></p>')
            i += 1
        than.append(f'<level1><h1 id="h_{m["ma"]}">'
                    f'<sent id="id_h_{m["ma"]}">{escape(m["tieu_de"])}</sent></h1>'
                    f'{"".join(p)}</level1>')
    return (f'<?xml version="1.0" encoding="utf-8"?>\n{DT_DTD}\n'
            f'<dtbook xmlns="http://www.daisy.org/z3986/2005/dtbook/" '
            f'xml:lang="{d["Language"]}" version="2005-3"><head>{"".join(h)}</head>'
            # frontmatter/h1 KHÔNG gắn smilref: chúng không có <par> tương ứng
            # trong mo0.smil, gắn vào sẽ tạo tham chiếu chết (dangling ref).
            f'<book showin="blp"><frontmatter>'
            f'<doctitle id="forsmil-1">'
            f'<sent id="id_1">{escape(tieu_de)}</sent></doctitle>'
            f'<docauthor id="forsmil-2">'
            f'<sent id="id_2">{escape(d["Creator"])}</sent></docauthor>'
            f'</frontmatter><bodymatter id="bodymatter_0001">'
            f'{"".join(than)}</bodymatter></book></dtbook>')


def smil(muc, uid, mp3, tong):
    ct = "".join(f'<customTest defaultState="false" id="{i}" override="visible" />'
                 for _, i in (x.split() for x in CUSTOM.split("|")))
    body, i = [], 4
    for m in muc:
        for sg in m["seg"]:
            body.append(
                f'<seq id="seq_{i-3}" class="p"><par id="sid_{i}" class="sent">'
                f'<text src="dtbook.xml#id_{i}" />'
                f'<audio src="{m["mp3"]}" clipBegin="{sg["start"]:.3f}s" '
                f'clipEnd="{sg["end"]:.3f}s" /></par></seq>')
            i += 1
    return (f'<?xml version="1.0" encoding="utf-8"?>\n{SM_DTD}\n'
            f'<smil xmlns="http://www.w3.org/2001/SMIL20/"><head>'
            f'<meta content="{uid}" name="dtb:uid" />'
            f'<meta content="{hhmmss(tong)}" name="dtb:totalElapsedTime" />'
            f'<meta content="DemTrang DAISY builder" name="dtb:generator" />'
            f'<customAttributes>{ct}</customAttributes></head>'
            f'<body><seq id="root-seq">{"".join(body)}</seq></body></smil>')


def ncx(uid, tieu_de, muc):
    d = META["dc"]
    st = "".join(f'<smilCustomTest bookStruct="{b}" defaultState="false" id="{i}" '
                 f'override="visible"/>' for b, i in (x.split() for x in CUSTOM.split("|")))
    nav, i = [], 4
    for k, m in enumerate(muc, start=1):
        nav.append(f'<navPoint playOrder="{k}" id="ncx-{k}"><navLabel>'
                   f'<text>{escape(m["tieu_de"])}</text></navLabel>'
                   f'<content src="mo0.smil#sid_{i}"/></navPoint>')
        i += len(m["seg"])
    return (f'<?xml version="1.0" encoding="utf-8"?>\n{NCX_DTD}\n'
            f'<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1"><head>'
            f'<meta content="DemTrang DAISY builder" name="dtb:generator"/>'
            f'<meta name="dtb:uid" content="{uid}"/>'
            f'<meta name="dtb:depth" content="1"/>'
            f'<meta name="dtb:totalPageCount" content="0"/>'
            f'<meta name="dtb:maxPageNumber" content="0"/>{st}</head>'
            f'<docTitle><text>{escape(tieu_de)}</text></docTitle>'
            f'<docAuthor><text>{escape(d["Creator"])}</text></docAuthor>'
            f'<navMap>{"".join(nav)}</navMap></ncx>')


def opf(uid, tieu_de, mp3s, tong):
    d = META["dc"]
    D = lambda k, v, extra="": (f'<dc:{k} xmlns:dc="http://purl.org/dc/elements/1.1/"'
                                f'{extra}>{escape(v)}</dc:{k}>')
    ID_ATTR = ' id="uid"'   # tách ra ngoài f-string để khỏi lồng nháy
    return (f'<?xml version="1.0" encoding="utf-8"?>\n{OPF_DTD}\n'
            f'<package xmlns="http://openebook.org/namespaces/oeb-package/1.0/" '
            f'unique-identifier="uid"><metadata><dc-metadata>'
            f'{D("Title", tieu_de)}{D("Creator", d["Creator"])}'
            f'{D("Contributor", d["Contributor"])}'
            f'{D("Language", d["Language"])}{D("Publisher", d["Publisher"])}'
            f'{D("Subject", d["Subject"])}{D("Format", d["Format"])}'
            f'{D("Date", d["Date"])}{D("Source", d["Source"])}'
            f'{D("Identifier", uid, ID_ATTR)}'
            f'{D("Description", d["Description"])}</dc-metadata><x-metadata>'
            f'<meta name="dtb:multimediaType" content="audioFullText"/>'
            f'<meta name="dtb:totalTime" content="{hhmmss(tong)}"/>'
            f'<meta name="dtb:multimediaContent" content="audio,text"/>'
            f'</x-metadata></metadata><manifest>'
            f'<item href="book.opf" id="opf" media-type="text/xml"/>'
            f'<item href="dtbook.xml" id="opf-1" media-type="application/x-dtbook+xml"/>'
            f'<item href="mo0.smil" id="mo0" media-type="application/smil"/>'
            + "".join(f'<item href="{f}" id="audio{k}" media-type="audio/mpeg"/>'
                      for k, f in enumerate(mp3s)) +
            f'<item href="navigation.ncx" id="ncx" media-type="application/x-dtbncx+xml"/>'
            f'<item href="resources.res" id="resource" '
            f'media-type="application/x-dtbresource+xml"/>'
            f'</manifest><spine><itemref idref="mo0"/></spine></package>')


def dung(n: int):
    tieu_de = META["chuong"][n - 1]["tieu_de"]
    aj  = ROOT / "align" / f"chuong{n}_aligned_corrected.json"
    mp3 = ROOT / "audio" / f"DemTrang_{n:02d}.mp3"
    for f in (aj, mp3):
        if not f.exists():
            raise SystemExit(f"Thiếu {f}")
    intro_mp3 = ROOT / "audio" / "DemTrang_00_intro.mp3"

    seg = [s for s in json.loads(aj.read_text(encoding="utf-8"))["segments"]
           if s.get("text", "").strip()]

    # Lời giới thiệu của sách nói (tên sách, giọng đọc, nguồn...) không có trong
    # epub. Nếu đã bóc tách và hiệu đính vào chuong{N}_intro.json thì đưa vào
    # thành MỘT MỤC RIÊNG có thể điều hướng — không cắt bỏ khỏi audio.
    muc = []
    ij = ROOT / "align" / f"chuong{n}_intro.json"
    if ij.exists():
        gt = [s for s in json.loads(ij.read_text(encoding="utf-8"))["segments"]
              if s.get("text", "").strip()]
        if gt:
            if not intro_mp3.exists():
                raise SystemExit(f"Thiếu {intro_mp3}")
            muc.append({"ma": "gt", "tieu_de": "Lời giới thiệu",
                        "seg": gt, "mp3": intro_mp3.name, "tep": intro_mp3})
    muc.append({"ma": "1", "tieu_de": tieu_de, "seg": seg,
                "mp3": mp3.name, "tep": mp3})

    tong = max(s["end"] for m in muc for s in m["seg"])
    uid  = f'urn:daisy:demtrang-9337-ch{n}'

    goi = ROOT / "build" / f"DemTrang-Chuong{n}"
    thu_muc = goi / "DemTrang"
    if goi.exists():
        shutil.rmtree(goi)
    thu_muc.mkdir(parents=True)

    (thu_muc / "dtbook.xml").write_text(dtbook(muc, uid, tieu_de, mp3.name), encoding="utf-8")
    (thu_muc / "mo0.smil").write_text(smil(muc, uid, mp3.name, tong), encoding="utf-8")
    (thu_muc / "navigation.ncx").write_text(ncx(uid, tieu_de, muc), encoding="utf-8")
    (thu_muc / "book.opf").write_text(
        opf(uid, tieu_de, [m["mp3"] for m in muc], tong), encoding="utf-8")
    shutil.copy(RES, thu_muc / "resources.res")
    for m in muc:
        shutil.copy(m["tep"], thu_muc / m["mp3"])

    z = goi / "DemTrang.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(thu_muc.iterdir()):
            zf.write(f, f"DemTrang/{f.name}")
    (goi / "DemTrang_sha256sums.txt").write_text(
        hashlib.sha256(z.read_bytes()).hexdigest() + "\n", encoding="utf-8")

    print(f"Chương {n}: {tieu_de:14s} {sum(len(m['seg']) for m in muc):4d} câu, "
          f"{len(muc)} mục, {hhmmss(tong)} -> {z.relative_to(ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("chuong", nargs="*", type=int, default=[1, 2, 3, 4, 5])
    for n in ap.parse_args().chuong:
        dung(n)
