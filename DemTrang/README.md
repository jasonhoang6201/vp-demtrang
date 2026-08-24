# Bộ dữ liệu DAISY 3 — "Đêm trắng" (Dostoevsky)

Sách nói DAISY 3 (ANSI/NISO Z39.86-2005) hỗ trợ người khiếm thị:
văn bản và âm thanh được đồng bộ tới từng câu qua tệp SMIL.

## 1. Nguồn gốc dữ liệu

| Mục | Giá trị |
|---|---|
| Nhan đề | Đêm trắng (nguyên tác *Белые ночи*, 1848) |
| Tác giả | Fyodor Mikhailovich Dostoevsky |
| Người dịch | **Đoàn Tử Huyến** |
| Nguồn text | vnthuquan.net, ebook do Nguyễn Kim Vỹ tạo 27/12/2003 |
| Nguồn audio | thuviensach.vn / dilib.vn, mã tài liệu 9337 |
| Giọng đọc | Hoàng Quân |
| Thời lượng | 02:18:38 (MP3 128 kbps, 1 tệp liền) |
| Số từ (sau làm sạch) | 24.075 |
| Số chương | 5 |

> Tệp ebook vnthuquan.net không in tên người dịch bên trong; dịch giả được
> xác định là **Đoàn Tử Huyến** (1952–2020). Bản dịch này cũng được Đông Tây –
> NXB Hà Nội phát hành dưới dạng sách in.

Nguyên tác thuộc phạm vi công cộng (Dostoevsky mất 1881); bản quyền **bản dịch**
thuộc dịch giả/đơn vị phát hành. Bộ dữ liệu được xây dựng phi thương mại cho
mục đích học tập và hỗ trợ người khiếm thị.

## 2. Quy trình

```
EPUB ─01─> doc/Chuong{1..5}.txt ────────────┐
                                            ├─04─> aligned_corrected.json ─05─> DAISY 3
MP3 ─03─> audio/DemTrang_{01..05}.mp3 ─02─> aligned.json ──┘
```

| Bước | Script | Chạy ở đâu |
|---|---|---|
| 1. Tách + làm sạch text | `01_split_text.py` | máy cục bộ ✅ |
| 3. Cắt audio theo chương | `03_split_audio.py` | máy cục bộ ✅ |
| 0. Gom mp3 để upload Kaggle | `00_kaggle_dataset.py` | máy cục bộ ✅ |
| 2. ASR + forced alignment (WhisperX) | `DemTrang_WhisperX_Kaggle.ipynb` | **cần GPU** (Kaggle) |
| 4. Ghép câu sách ↔ mốc thời gian | `DemTrang_Mapping_Local.ipynb` | máy cục bộ ✅ |
| 5. Dựng gói DAISY 3 | `05_build_daisy.py` | máy cục bộ |

**Kaggle chỉ làm đúng bước 2.** Dataset upload lên Kaggle chỉ gồm **6 tệp mp3**
(133 MB) — không cần text epub, không cần script. Tải về
`align/chuong{N}_aligned.json` rồi làm tiếp ở máy.

Kiểm thử: mở `book.opf` bằng **Dolphin EasyReader**.

### Nguyên tắc then chốt: ASR chỉ cho *thời gian*, epub cho *chữ*

| Lấy từ | Thứ gì |
|---|---|
| WhisperX | mốc thời gian tới từng **từ** (forced alignment) |
| epub | **nội dung chữ** — nguyên văn, chính tả đúng tuyệt đối |

Tên riêng Nga (Nastenka, Peterburg, Neva…) nhờ vậy không bao giờ sai chính tả
— lỗi mà ASR tiếng Việt luôn mắc, và là lý do nhóm làm Thủy Hử phải dùng LLM
để hiệu đính.

Có **hai bộ ghép độc lập**, dùng chung dữ liệu vào, để đối chiếu chéo nhau:

| | `fuzzy_map_loop.py` (mặc định) | `fuzzy_map.py` |
|---|---|---|
| cách làm | duyệt từng câu epub, fuzzy ngưỡng 80 | căn chuỗi **toàn cục** `difflib` |
| câu không khớp | **bỏ qua**, mốc nội suy, ghi vào QC | vẫn cố gán theo khối khớp |
| an toàn | **dừng khi > 5 câu liên tiếp không khớp** | không dừng |
| dùng khi | chạy chính | đối chiếu chéo ở ô 6 của notebook |

Ô 6 của `DemTrang_Mapping_Local.ipynb` so mốc của hai bộ với nhau: hai cách
làm khác hẳn nhau mà ra mốc gần nhau thì kết quả đáng tin.

### Chống trôi con trỏ trong bộ ghép vòng lặp

Vòng lặp thuần "mỗi câu tìm chỗ khớp nhất" **hỏng** với văn bản này, và kiểm
thử đã bắt được: chương 1 có chuỗi câu cực ngắn (`Cô...`, `tim tôi thắt lại...`)
do bản dịch dùng nhiều dấu ba chấm. Câu 2–3 chữ khớp được với *bất kỳ* chỗ nào,
nó kéo con trỏ nhảy tới 300 s sau, và toàn bộ phần còn lại của chương nằm sau
lưng con trỏ → không câu nào khớp nữa. Ba biện pháp:

1. **con trỏ chỉ tiến** — mỗi câu chỉ tìm trong cửa sổ bắt đầu từ chỗ câu
   trước kết thúc, không tìm tự do trên cả chương;
2. **câu < 4 từ bị nhốt trong cửa sổ hẹp** (60 ký tự thay vì 150 + 2×độ dài);
3. **cứu trôi** — sau 2 câu liên tiếp không khớp, câu *dài* kế tiếp được tìm
   trong cửa sổ ±vài nghìn ký tự và **được phép kéo con trỏ lùi lại** để neo
   lại. Không có bước này, một lần trôi là hỏng hết phần còn lại của chương.

Kiểm thử với ASR mô phỏng (sinh từ chính text epub, có mốc thời gian biết
trước, người đọc bỏ 1 câu / 50):

| ASR sai | bộ đo | câu khớp | lệch mốc trung vị | P90 | chuỗi miss dài nhất |
|---|---|---|---|---|---|
| 10% số từ | rapidfuzz | 95,7% | 0,00 s | 0,35 s | 2 |
| 10% số từ | difflib | 89,9% | 0,00 s | 0,35 s | 2 |
| 25% số từ | rapidfuzz | 86,3% | 0,34 s | 0,69 s | 6 |

**100% câu xuất ra đúng nguyên văn epub** trong mọi lần chạy, mốc luôn đơn
điệu không chồng lấn. Cơ chế dừng: thử bỏ hẳn 8 câu liên tiếp → dừng đúng chỗ
và in ra ASR đang đọc gì tại con trỏ.

## 3. Cấu trúc gói kết quả

```
build/DemTrang-Chuong{N}/
├── DemTrang.zip
│   └── DemTrang/  book.opf · dtbook.xml · mo0.smil
│                  navigation.ncx · resources.res · DemTrang_{N}.mp3
└── DemTrang_sha256sums.txt
```

## 4. Vấn đề gặp phải và cách giải quyết

**4.1. Nguồn chỉ có 1 tệp audio và 1 tệp text liền khối.**
Sách nói là 1 MP3 dài 2h18', text là 1 tệp HTML. Phải tự tách thành 5 chương.
Text tách theo tiêu đề in đậm; audio tách theo mốc dò được (mục 4.4).

**4.2. Nhiễu do pdftohtml và trang nguồn.**
Text lẫn footer `https://thuviensach.vn` ở mỗi trang, running header
"Dostoevsky / Đêm Trắng" ở đầu mỗi chương, khối mục lục, và colophon
vnthuquan cuối sách. Đã lọc bằng biểu thức chính quy trong `01_split_text.py`.
Ngoài ra pdftohtml căn đều chữ tạo ra nhiều khoảng trắng liên tiếp giữa các từ,
và cắt một đoạn văn thành nhiều thẻ `<p>` ở mỗi lần sang trang — đã chuẩn hoá
khoảng trắng và nối lại các đoạn không kết thúc bằng dấu câu.

**4.3. Mục lục bị nhận nhầm thành tiêu đề chương.**
5 dòng mục lục ở đầu sách có nội dung trùng y hệt tên 5 chương, khiến lần chạy
đầu cho ra 4 chương rỗng. Khắc phục: chỉ nhận tiêu đề nằm trong thẻ `<b>`
và không phải link `<a href>`, đồng thời bỏ qua toàn bộ khối trước tiêu đề
in đậm đầu tiên.

**4.4. Section "BUỔI SÁNG" bị kết xuất lặp 2 lần, mỗi bản mất chữ một chỗ khác nhau.**
Nguồn epub chứa chương cuối hai lần. 18/21 đoạn trùng khớp tuyệt đối, 3 đoạn
lệch: bản A cụt đầu ở đoạn #4, bản B cụt cuối ở đoạn #8 và cụt đầu ở đoạn #18
— tức **không bản nào đầy đủ một mình**. Khắc phục: hợp nhất theo từng đoạn
bằng `difflib.SequenceMatcher`, ở mỗi điểm khác biệt giữ bên nhiều chữ hơn,
thu được 1.160 từ (nhiều hơn cả A=1.080 lẫn B=1.047). Bản lặp cũng từng bị
chương 4 nuốt nhầm (118→97 đoạn sau khi sửa).

**4.5. Không có mốc chương trong audio.**
Dò khoảng lặng bằng `ffmpeg silencedetect` (−35 dB, ≥1,2 s) được 218 khoảng,
rồi đối chiếu với mốc ước lượng theo tỉ lệ số từ của từng chương. Cả 4 mốc
chọn ra đều nằm trong **top-7 khoảng lặng dài nhất** toàn tệp:

| Mốc | Ước lượng theo số từ | Khoảng lặng chọn | Hạng |
|---|---|---|---|
| hết Đêm 1 | 1862,7 s | 1873,5 s (2,48 s) | #6 |
| hết Đêm 2 | 5483,7 s | 5565,0 s (3,25 s) | #1 |
| hết Đêm 3 | 6468,7 s | 6560,6 s (3,16 s) | #2 |
| hết Đêm 4 | 7917,5 s | 7960,7 s (2,47 s) | #7 |

Kiểm chứng chéo bằng tốc độ đọc (sau khi đã tách lời giới thiệu):

| Chương | từ | phút | từ/phút |
|---|---|---|---|
| ĐÊM THỨ NHẤT | 5.391 | 28,7 | **187,6** |
| ĐÊM THỨ HAI | 10.480 | 61,5 | 170,3 |
| ĐÊM THỨ BA | 2.851 | 16,6 | 171,8 |
| ĐÊM THỨ TƯ | 4.193 | 23,3 | 179,7 |
| BUỔI SÁNG | 1.160 | 6,0 | **194,6** |

Chương 2–4 rất nhất quán (170–180). Chương 1 và 5 lệch cao ~10%, **cần ASR xác
nhận**: chương 1 có thể do điểm cắt lời giới thiệu ăn vào một ít văn xuôi đầu
chương; chương 5 có thể do bước hợp nhất ở 4.4 giữ lại ít chữ dư. Cả hai đều
không mất dữ liệu — audio phần giới thiệu vẫn giữ nguyên trong
`DemTrang_00_intro.mp3`, chỉ cần dịch mốc rồi chạy lại `03_split_audio.py`.

**4.6. Tham chiếu chết giữa dtbook và SMIL.**
Bản dựng đầu gắn `smilref` cho `doctitle`, `docauthor`, `h1` trỏ tới
`sid_1..3` trong khi SMIL chỉ sinh `par` từ `sid_4` — 3 tham chiếu chết mà
validator DAISY sẽ báo lỗi. Khắc phục: bỏ `smilref` ở các phần tử frontmatter
không có `par` tương ứng. Đã kiểm tra lại: 0 tham chiếu chết cả hai chiều.

**4.7. Model căn thời gian tiếng Việt mặc định của WhisperX bị hỏng ở bản cũ.**
`load_align_model(language_code="vi")` từng lấy mặc định là
`nguyenvulebinh/wav2vec2-base-vi` — bản **chỉ pretrain**, không fine-tune CTC,
nên căn thời gian ra kết quả rác **mà không báo lỗi**. PR
[m-bain/whisperX#776](https://github.com/m-bain/whisperX/pull/776) (merged
03/10/2025) đã đổi sang `nguyenvulebinh/wav2vec2-base-vi-vlsp2020` (fine-tune
trên 250h VLSP, WER 8,66%). Khắc phục: ghi thẳng tên model `-vlsp2020` vào
tham số `model_name` thay vì dựa vào mặc định, để không phụ thuộc phiên bản
whisperx cài được trên Kaggle; notebook còn in cảnh báo nếu phát hiện bản cũ.

**4.8. Sách nói có lời giới thiệu không nằm trong epub.**
**148,95 giây đầu** (~2,5 phút) là phần giới thiệu — thông tin sách đọc theo
dòng (0–37,75 s, nhận ra nhờ 8 khoảng lặng ngắn liên tiếp), rồi một đoạn giới
thiệu tác phẩm đọc liền mạch. Mốc này do **người nghe xác nhận**, không suy ra
từ thống kê: ước lượng ban đầu theo tốc độ đọc cho ~38 s và đã sai.

Điểm cắt chọn 148,95 s = giữa khoảng lặng 147,98–149,93 s. Ngay sau đó là một
câu dài **1,31 s** đứng lẻ giữa hai khoảng lặng ~2 s (149,93–151,24 s) — câu
xướng tên chương; văn xuôi bắt đầu từ 153,03 s. Cắt trước câu xướng tên để nó
nằm cùng chương 1, **nhất quán với chương 2–5** vốn cũng được cắt tại điểm bắt
đầu khoảng lặng nên cũng chứa câu xướng tên ở đầu tệp.

Cách xử lý: cắt thành tệp riêng `DemTrang_00_intro.mp3` **trước khi chạy ASR**,
để ASR chương 1 chỉ nhìn thấy nội dung sách — chỉ số `ti_le_khop_token` của
chương 1 nhờ vậy không bị ~100 từ giới thiệu làm nhiễu. Về mặt cấu trúc, lời
giới thiệu là frontmatter của cả cuốn sách chứ không thuộc "ĐÊM THỨ NHẤT".

Transcript đoạn này lấy từ ASR rồi hiệu đính tay (~100 từ), lưu vào
`align/chuong1_intro.json`. Bộ dựng tạo thêm một `<level1>` "Lời giới thiệu"
có navPoint riêng, **dùng tệp audio riêng của nó**: `book.opf` khai báo 2 mục
audio, các `<par>` của lời giới thiệu trỏ vào `DemTrang_00_intro.mp3`, các
`<par>` của chương trỏ vào `DemTrang_01.mp3`. Nhờ vậy phần giới thiệu vẫn
highlight chữ và điều hướng được, thay vì thành đoạn audio chết.

**4.9. Lời đọc không trùng khớp 100% với chữ trong epub.**
Người đọc đôi chỗ diễn đạt khác hoặc bỏ/thêm chữ. Do DAISY highlight ở mức
**câu**, sai lệch vài từ trong câu không ảnh hưởng gì; căn chuỗi toàn cục lại
tự neo lại ở mỗi khối khớp nên không tích luỹ trôi.

Chỉ 3 tình huống thực sự đáng lo, và đều đo được:
- người đọc **bỏ hẳn một câu** → câu đó `ti_le_khop = 0%`, mốc phải nội suy;
- người đọc **thêm lời không có trong sách** → đoạn đó không câu nào khớp;
- **bản dịch trong audio khác bản dịch trong epub** → `ti_le_khop_token` tụt sâu.

`fuzzy_map.py` chấm điểm khớp cho **từng câu**; `04_correct_text.py` xuất
`chuong{N}_qc.txt` liệt kê câu khớp dưới 50% kèm mốc thời gian để nghe kiểm.
Thử với 3 câu bị bỏ có chủ ý: phát hiện đúng 3/3, không báo nhầm câu nào.
Ngưỡng dùng: token ≥85% tốt · 70–85% dùng được nhưng nên soi · <70% có vấn đề.

**4.10. Không có GPU trên máy cục bộ.**
WhisperX cần CUDA. Bước 2 phải chạy trên Kaggle (T4 x2/P100 miễn phí), sau đó
tải `align/chuong{N}_aligned.json` về máy để chạy tiếp bước 4–5. Ranh giới
Kaggle/máy cục bộ đặt đúng chỗ này: Kaggle chỉ nhận 6 tệp mp3 và trả về JSON
mốc thời gian, không cần biết gì về epub hay DAISY.

**4.11. Câu ngắn làm trôi con trỏ khi ghép bằng vòng lặp.**
Xem mục 2 — đã xử lý bằng cửa sổ hẹp cho câu ngắn + cơ chế cứu trôi.

## 5. Hạn chế còn lại

- Mốc cắt audio hiện là **ước lượng**, chưa qua ASR xác nhận.
- Chưa chèn mốc trang (`pagenum`) — bản nguồn là ebook, không có số trang in.
