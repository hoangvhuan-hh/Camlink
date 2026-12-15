# CamLink — quy tắc làm việc cho Claude

App Android cài và kiểm tra camera cho bên thi công (VINA LITE). Lõi Python ở `app/src/main/python/camlink_*.py`,
màn hình Kotlin ở `app/src/main/java/vn/vinalite/camlink/`, bài thử ở `tools/thu_*.py`.
Mọi nội dung trả cho anh Huan: 100% tiếng Việt, ngắn, mở đầu bằng bằng chứng.

## QUY TẮC BẮT BUỘC

Lý do: từ 08/11 đến 25/11/2026 kho này ra 61 bản trong 18 ngày vì giao bản chưa thử tới nơi. Không lặp lại.

1. **Hỏi "đạt khi…" trước khi làm việc mới.** Nêu cách hiểu + tiêu chí đạt kiểm được, chờ anh Huan chốt rồi mới code.
   Thứ gì tự tra được (code, tài liệu hãng, dữ liệu cũ) thì tự tra, không hỏi.
2. **Test trước, code sau.** Không viết code sản phẩm khi chưa có bài thử đang ĐỎ cho đúng việc đó.
   Chạy bài thử để thấy nó đỏ, rồi mới sửa cho xanh. Không sửa bài thử cho khớp với code sai.
3. **Lỗi đã sửa phải có bài thử giữ lại.** Thêm mục vào `tools/thu_hoiquy.py` (hoặc bài thử riêng) và ghi vào bảng đầu file đó.
4. **Không build, không phát hành khi bộ test chưa xanh đủ.** Lệnh: `sudo python3 tools/chay_test.py --du`.
   CI (`.github/workflows/build.yml`) tự chạy lệnh này trước; đỏ thì không ra APK. Không được gỡ hay nới bước này.
5. **Không báo "xong" khi chưa có bằng chứng.** Chạy lại lệnh kiểm ngay trước khi báo và dán dòng KẾT QUẢ thật.
   Phần nào chưa thử trên thiết bị thật thì nói rõ là chưa thử trên thiết bị thật.
6. **Gỡ lỗi tận gốc.** Tái hiện → tìm nguyên nhân gốc → một giả thuyết → sửa tại gốc → chạy lại cả bộ.
   Thủ công chạy được mà app tự động không chạy thì lỗi nằm ở code app, mở code ra kiểm, không đổ cho bên ngoài.
7. **Mỗi việc để lại một bài học.** Cuối việc, thêm đúng một dòng vào mục BÀI HỌC bên dưới.
8. **Code xong phải ĐI THỬ NHƯ NGƯỜI DÙNG trước khi phát hành.** Dựng dữ liệu giống máy anh Huan (Tân Triều chưa cài · Phú Lý đã xong · Tà Lài mở rộng),
   in ra đúng những gì từng màn hình sẽ hiện rồi soát: (a) thứ KHÔNG đủ điều kiện có bị hiện ra không (nút, dự án, câu hỏi);
   (b) có thêm thứ anh Huan KHÔNG yêu cầu làm màn hình rối hơn không — có thì bỏ. Giữ thành mục trong `tools/thu_nguoidung.py`.
   Code đúng mà logic sai / gây rối thì vẫn là hỏng: app để phục vụ người dùng, không phải để họ phải nghĩ thay nó.

9. **Quy trình cài điểm anh Huan chốt (04/12/2026), cả nút "Cài điểm này" lẫn cài tự động:**
   WiFi → đăng nhập modem → đăng nhập cam → cấu hình cam (IP, port, DDNS) → mở port modem → kiểm từ ngoài.
   Lỗi bước nào thì DỪNG và báo/hỏi ngay bước đó (sai mật khẩu → hộp nhập lại riêng cho điểm, nhập xong chạy tiếp từ bước đó).
   Không chạy hết lượt rồi mới gom lỗi. Mỗi thợ đặt mật khẩu modem một kiểu → app phải tự xử lý, không đẩy sang "yêu cầu nhà mạng".
10. **Không ghi "✔ xong" khi kết quả thật chưa đạt.** Một việc chỉ ✔ khi đã đo được nó đạt (vd RTSP mở thật).
11. **Kiểm đúng lúc.** Tên miền vừa nhập DDNS thì chờ tới khi về đúng IP của điểm (tối đa 5 phút, đếm ngược) rồi mới kết luận;
    cổng vừa đổi thì chờ dịch vụ lên (RTSP lên chậm hơn web), không kết luận sau 3 giây.
12. **Phân tích lỗi bằng dữ liệu thật trước khi nói.** Đọc nhật ký lượt cài (`camlink_<dự án>_diem<N>_<giờ>.txt`) và kiểm hiện trạng
    (DNS, cam, modem) trước; chưa kiểm thì ghi rõ là GIẢ THUYẾT. Không suy nguyên nhân từ ảnh màn hình, không đổ cho "thiết bị khác".
13. **Thiết bị giả trong bài thử dựng từ nhật ký / mẫu thật hiện trường**, không dựng theo tài liệu hay trí nhớ.
14. **Mật khẩu người dùng đưa phải rõ của thiết bị nào** (WiFi ≠ quản trị modem ≠ cam). Chưa rõ thì hỏi một câu, không tự gán.
15. **Đề xuất nằm trong phạm vi app.** Anh Huan đang làm app cho mọi thợ dùng: không đưa giải pháp ngoài app (phiếu yêu cầu nhà mạng,
    đổi cách mở port anh đã chốt) thay cho việc làm app xử lý đúng tình huống thực tế.
16. **Xin file trên điện thoại thì kiểm code trước để nói đúng tên file app đang sinh** và chỉ cách tìm bằng ô tìm kiếm.

Quy trình chi tiết: bộ skill Superpowers trong `.claude/skills/` (brainstorming → writing-plans → test-driven-development →
systematic-debugging → verification-before-completion). Dùng chúng cho mọi việc code trong kho này.

## Chạy bài thử

```
pip install requests openpyxl rsa pillow reportlab==4.2.5 cryptography
sudo python3 tools/chay_test.py --du      # đủ mọi bài (cần root: cam giả ở 127.0.4.x + iptables giả mất mạng)
python3 tools/chay_test.py --nhanh        # bỏ 4 bài cần mạng giả
python3 tools/chay_test.py thu_hoiquy     # một bài
```

- `tools/gialap_onvif.py`: cam giả lập ONVIF + RTSP dùng chung cho các bài thử.
- Bài thử mới: đặt tên `tools/thu_<ten>.py`, tự thoát mã khác 0 khi hỏng, không dùng đường dẫn cứng (dùng `tempfile`).
- Bài thử KHÔNG được gọi ra tên miền hay IP thật của công trình: mọi lời gọi mạng phải vào cam giả hoặc được thay bằng hàm giả.

## Phát hành

- Đẩy lên `main` → CI chạy test → xanh mới build → ghi đè APK ở nhánh `apk` (link tải của người dùng).
- Nhánh khác: CI chỉ chạy test, không build.
- Đổi `versionName` trong `app/build.gradle.kts` khi có thay đổi người dùng thấy được; tên file gửi anh Huan phải kèm số phiên bản.

## BÀI HỌC

- 26/11/2026 — 24/24 bài thử cũ không chạy được ở đâu ngoài phiên đã viết ra chúng (đường dẫn cứng, thiếu cam giả, thiếu thư viện),
  nên không bài nào canh cho 61 bản đã ra. Bài thử chỉ có giá trị khi CI chạy nó ở mỗi lần đẩy.
- 26/11/2026 — Lỗi gửi cảnh báo trống 0/0 lên LiteMark được ghi nhận từ 11/11 nhưng vẫn còn nguyên ở bản 2.12.18:
  lỗi đã biết mà không có bài thử thì sẽ nằm đó. Ghi lỗi nào là viết bài thử đỏ cho lỗi đó ngay.
- 26/11/2026 — `thu_theodoi4` xanh trên máy không có Internet nhưng đỏ trên CI: nó còn gọi ONVIF ra một IP thật rồi chờ hết giờ.
  Bài thử phải chạy thử trên CI (đẩy nhánh trước) rồi mới gộp `main`; "xanh trên máy mình" chưa phải bằng chứng.
- 26/11/2026 — Code đếm mọi thứ theo ghim vì ngầm coi "1 ghim = 1 modem = 1 tên miền"; Tà Lài mở rộng (1 modem, 2 cam, 2 ghim cách 100 m)
  làm lộ ra. Trước khi viết chỗ đếm / quét nào, dựng dữ liệu giả cho ĐỦ các kiểu công trình thật (Tà Lài, Phú Lý 3 cam một ghim, Tân Triều 4 cam).
- 26/11/2026 — Trang chủ báo "1 điểm lỗi" nhưng bấm vào lại hỏi chọn dự án: màn hình đã có dữ liệu mà không truyền sang bước sau.
  Thứ app đã biết thì không hỏi lại người dùng — mỗi con số hiện ra phải bấm được tới đúng thứ nó đếm.
- 26/11/2026 — 2.12.19 qua đủ 26 bài thử nhưng đi thử như người dùng mới lộ: nút "Ghim dùng chung modem" hiện cả ở Tân Triều (chưa có modem nào),
  và trên máy anh Huan app không tự hỏi vì Tà Lài cài tay (app chưa thấy 2 cam). Bài thử từng hàm không thay được việc soát cả màn hình.
- 26/11/2026 — Hồ sơ nghiệm thu: tách `du_lieu()` (thuần, bài thử soát được từng con số, soát không lộ mật khẩu) khỏi `ve_pdf()`, rồi dựng ảnh
  từng trang PDF ra NHÌN bằng mắt trước khi giao (lộ ngay cột "Cam" bị xuống dòng). Thứ để người đọc thì phải mở ra xem, bài thử không thấy bố cục.
- 26/11/2026 — Đặt tên "Hồ sơ nghiệm thu" là bó nó vào một thời điểm; anh Huan đổi thành "Hồ sơ hệ thống camera hiện tại" vì file tự cập nhật, dùng lúc nào cũng đúng.
  Đặt tên theo thứ nó LÀ (trạng thái hiện tại), không theo một dịp dùng nó.
- 26/11/2026 — QR hồ sơ trỏ sang LiteMark: người không dùng LiteMark quét ra không xem được gì; anh Huan đổi thành QR từng cam = link http kèm user/mật khẩu cam.
  Thứ đưa cho người ngoài (file, QR, link) phải dùng được mà KHÔNG cần cài app nào của mình; và mức bảo mật theo giai đoạn do anh Huan quyết, không tự siết.
- 27/11/2026 — "Sửa từ xa" có sẵn 2 việc trên modem nhưng danh sách việc-được-chạy không chứa chúng → chưa từng chạy lần nào, và tôi còn đề xuất "nhờ người tại điểm" cho app sửa TỪ XA.
  Tính năng nào cũng phải có bài thử đi TRỌN đường (hỏng thật → bấm nút → hết hỏng) trên thiết bị giả có tác dụng thật; và đề xuất phải đứng ở vai người dùng của app (thợ ở xa), không phải vai người viết code.
- 27/11/2026 — Tôi tự cho QR mở link ẢNH chụp ("vào thẳng, khỏi đăng nhập") và in cả user/mật khẩu ra chữ: anh Huan cần QR mở trang XEM TRỰC TIẾP (ảnh không chứng minh cam đang chạy),
  còn tài khoản đã nằm trong QR thì không in ra. Đừng đổi thứ người dùng yêu cầu ("xem cam") thành thứ dễ làm hơn ("xem ảnh"); thông tin của bên khác giao thì chỉ dùng, không phô ra.
- 27/11/2026 — Hồ sơ có toạ độ nhưng không có đường đi: bên nhận không dùng LiteMark là "mù đường". Mỗi thông tin in ra phải kèm cách DÙNG nó ngay
  (toạ độ → link chỉ đường bấm được, cam → QR xem trực tiếp); và hồ sơ gửi ra ngoài phải mang tên app làm ra nó.
- 27/11/2026 — Dòng "thực hiện bằng app CamLink" tôi in chữ xám nhỏ như chú thích → anh Huan thấy tên app "bị làm mờ ẩn". Thứ thêm vào để QUẢNG BÁ thì phải nổi (đậm, màu riêng), đừng trình bày như chữ phụ.
- 27/11/2026 — Sửa hồ sơ 4 bản liền nhưng trên máy anh Huan mở ra vẫn là file cũ: app chỉ vẽ PDF khi CHƯA có file, nên cập nhật app xong file do bản cũ vẽ vẫn nằm đó.
  File app tự sinh phải ghi dấu phiên bản đã sinh ra nó và sinh lại khi phiên bản / dữ liệu đổi; "xem file mẫu trên máy mình" không phải là "người dùng đã thấy".
- 27/11/2026 — QR gắn user/mật khẩu vào link trang web của cam: quét ra vẫn là ô đăng nhập (cam Oryza bỏ qua tài khoản trong link) — tôi đã ghi "chưa thử trên máy thật" rồi vẫn phát hành.
  "Tự động" chỉ được nói khi đã đi hết đường trên thiết bị thật hoặc trên đúng thứ thiết bị đó chấp nhận (link video nhận tài khoản, trang web thì không); chưa chắc thì đưa anh Huan một mẫu thử trước, đừng đưa vào bản phát hành.
- 27/11/2026 — Trang xem hiện mật khẩu "Aa…%40": bài thử của tôi dùng link video tự bịa (chưa đổi ký tự), còn link THẬT app lấy từ cam đã đổi @ thành %40.
  Dữ liệu giả trong bài thử phải lấy đúng dạng mà chính code của app sinh ra (gọi hàm thật để tạo), không tự gõ tay theo trí nhớ.
- 27/11/2026 — Bốn bản liền (2.13.1 → 2.14.1) tôi dựng đường "QR → trang trung gian → cài app → xem live", rồi anh Huan hỏi một câu là gỡ hết: người đã có app thì đâu cần quét.
  Thứ gửi ra ngoài phải qua hai câu hỏi TRƯỚC khi code: người nhận không cài gì có dùng được không; tờ giấy này lọt ra thì mất gì (hồ sơ chỉ mang tài khoản chỉ xem, không mang tài khoản quản trị).

- 27/11/2026 — Hồ sơ "mỗi ghim một trang" trông gọn ở Phú Lý (12 trang) nhưng dự án 100 cam thành 51 trang: tôi chỉ dựng ảnh trang của dự án nhỏ ra xem.
  Thứ in theo số lượng (điểm, cam) phải dựng thử ở cỡ LỚN NHẤT sẽ gặp và đếm số trang trước khi giao; thu nhỏ QR thì phải thử đọc lại bằng máy.
- 27/11/2026 — Bản 2.14.2 cho app TỰ TẠO tài khoản 'xemhoso' trên cam để QR không lộ mật khẩu admin; anh Huan (thầu phụ) chỉ ra: tự thêm tài khoản trên cam của chủ đầu tư khi chưa được phép = backdoor,
  và ai vào admin cũng thấy. Không bao giờ tự tạo / để lại tài khoản, cấu hình hay dấu vết trên thiết bị của bên khác; app chỉ DÙNG thứ họ đã cấp. Giải pháp "bảo mật" mà thêm quyền cho mình trên máy người khác là sai, dù ý tốt.
- 28/11/2026 — Quét từ xa chậm vì từng cam hỏi cam ~10 lượt NỐI TIẾP và các cam trong điểm quét lần lượt; vẽ hồ sơ chậm vì QR vẽ vector từng cái.
  Chỗ chậm của việc qua mạng là SỐ LƯỢT NỐI TIẾP, không phải CPU: song song hoá cam trong điểm + phân loại cam/web + nâng số điểm (van _MANG giữ 4G an toàn) → quét ~5x; QR dựng sẵn PNG thay vẽ vector → hồ sơ ~2x. Đo bằng cam giả gắn độ trễ (thu_tocdo), so cũ/mới trong một lần chạy, không nói cảm giác.
- 28/11/2026 — Bản 2.14.2/2.14.3 lỡ tạo 'xemhoso' trên cam Phú Lý; dọn tay 21 cam thì mệt. Thêm nút "Gỡ tài khoản chỉ xem" (go_tai_khoan_xem): vào từng cam bằng admin, xoá, ĐỌC LẠI từ cam xác nhận, cam không vào được thì báo để xoá tay.
  Việc dọn dấu vết trên thiết bị bên khác cũng phải đi TRỌN đường trên cam giả có tác dụng thật (tạo → gỡ → đọc lại hết sạch), và luôn chừa đường báo "cam nào chưa xử lý được" thay vì nói suông "đã sạch".
- 28/11/2026 — Nút gỡ tài khoản chỉ xem chạy nhưng không hiện tiến trình → anh Huan tưởng treo, bấm đi bấm lại. Thêm hộp tiến độ i/N (%) cập nhật liên tục + khoá chống bấm lại (_GO_TD, go_tien_do).
  Việc chạy nền lâu (quét / gỡ / sửa qua mạng) PHẢI hiện % và chặn thao tác trùng; "chạy im" là lỗi trải nghiệm.
- 03–04/12/2026 — Điểm 44 Tân Triều: app cài xong phần cam Oryza thật (khai báo, DDNS, HTTP 8080, IP .200) nhưng modem sai mật khẩu vẫn chạy tiếp, RTSP chỉ chờ 3 giây mà nhật ký vẫn ghi "✔ Cam 1 xong",
  và tôi kết luận vội "tên miền bị thiết bị khác dùng" — hỏi Google DNS sau đó thấy tên miền đã về đúng IP điểm (app kiểm quá sớm). Hai chuyến thật (Tà Lài 25/11, Tân Triều 03/12) đều kẹt đúng khâu đăng nhập modem.
  Đọc nhật ký thật + kiểm hiện trạng trước khi nói; lỗi bước nào dừng bước đó (quy tắc 9–16).
- 04/12/2026 — 2.15.0 quy trình 6 bước: ban đầu tôi cho sai mật khẩu modem DỪNG trước khi cài cam; anh Huan chỉnh: modem sai thì báo ngay nhưng VẪN cài xong cam, cuối lượt tổng kết + hỏi nhập lại, lần cài lại chỉ làm việc còn tồn.
  "Dừng ở bước lỗi" không có nghĩa bỏ dở việc làm được: việc nào không phụ thuộc bước hỏng thì làm cho xong, rồi chỉ chừa lại đúng phần tồn. Kèm: điểm chỉ "đã cài" khi chạy trọn và mọi cam đạt (chữ "ĐẠT" trong nhật ký không phải bằng chứng).
- 04/12/2026 — 2.15.1 chọn tên miền: app chỉ biết đo khoảng cách từ GHIM, ghim/file không có toạ độ là đổ ra 8 tên miền "không toạ độ" bắt thợ mò — anh Huan: "cài tự động mà 100 cái DDNS mò thì sao gọi tự động".
  Đi NGƯỢC từ thứ chắc chắn có tại hiện trường (GPS chỗ đứng) và tự làm giàu dữ liệu thiếu (tra bản đồ tên chỗ lúc nạp file, có kiểm độ lệch với ghim thật trước khi cho tự chọn); danh sách đưa người dùng tối đa 3 dòng có số mét.
- 05/12/2026 — 2.15.2: tem 2 modem thật Tân Triều (iGate GW040-NSv2, XSW050-NS) in sẵn admin/admin, mà app để trống "mật khẩu xuất xưởng" của dòng này nên chỉ thử 1 khoá, và nhật ký gọi nhầm là "AX3000".
  Mật khẩu mặc định của hãng in ngay trên tem thiết bị là nguồn chính thức: xin ảnh tem / tự hỏi từ đầu cho mỗi dòng thiết bị gặp ở công trình; gọi thiết bị đúng tên in trên tem.
- 05/12/2026 — 2.15.3: thêm 2 đời iGate mà tôi đổi luôn tên "AX3000" trong nhật ký thành "iGate" → anh Huan: AX3000 vẫn còn trong hệ thống, "không loại trừ, chỉ add thêm".
  Bổ sung thiết bị mới là CỘNG vào cái đang có (tên, nhận diện, mật khẩu), không thay thế hay đổi tên cái cũ khi chưa được hỏi.
- 06/12/2026 — 2.16.0 GĐ1 chiến lược toàn cầu: thiết bị là DỮ LIỆU (camlink_thietbi: nhận diện + mật khẩu tem + trình dùng chung), hồ sơ tải về chỉ nhận dữ liệu sạch; bản lên chợ (-Pkenh=cho) không tải lõi code; kiểm CGNAT ở bước 2.
  Lúc viết bài thử tôi đè mất tools/thu_hoso.py (bài của hồ sơ PDF) vì trùng tên — trước khi tạo file mới phải `ls` kiểm tên đã có chưa, nhất là tên chung kiểu "hoso".
- 06/12/2026 — 2.17.0 GĐ2 modem đời lạ: bộ dò trang lần đầu bò theo action của form → tạo luật NAT rỗng trên modem giả. Bộ dò "như người" chỉ được ĐỌC (href/src), không bao giờ bấm action/đăng xuất/khởi động lại; hồ sơ thao tác chỉ lưu khi ĐỌC LẠI thấy luật thật, và thiết bị giả của bài dò chưa phải mẫu thật — phải thay bằng mẫu thu từ modem hiện trường.
- 07/12/2026 — 2.17.1 quét từ xa: đo cũ/mới cùng lượt mới thấy chỗ chậm không phải số luồng mà là ĐIỂM IM LẶNG (4G rơi gói → mỗi cổng giữ van kết nối 4 giây × ~55 cổng) và lượt đo lại nối tiếp; chạm trước cổng chắc có, im cả loạt thì cổng còn lại chờ 1 giây, cả dự án + lượt 2 song song → 3,6x, kết quả từng cam giống hệt. Tăng luồng mà không đo thì chỉ dồn thêm vào cùng một van.
- 07/12/2026 — 2.17.2 chọn điểm quét: app đã có sẵn diem_da_cai() nhưng Kiểm tra từ xa chỉ lọc "chưa có tên miền", nên Tân Triều (đã nạp tên miền, mới lắp vài điểm) bị quét cả 48 điểm và bắt chờ lượt 2 mới thấy hình. Thứ app đã biết (điểm nào đã cài) phải dùng ở MỌI màn liên quan, và kết quả có được giữa chừng (cam đã lên) phải đưa ra ngay, không giữ lại chờ phần chậm nhất.
- 07/12/2026 — 2.17.3 app văng khi mở Giám sát: file lịch sử 180 KB bị nhiều luồng ghi đè cùng lúc (mỗi ô Giám sát hỏi luồng phụ rồi ghi lại cả file, không khoá, không ghi tạm) → JSON hỏng, và màn đọc nó không bắt lỗi nên app mở là văng. File dùng chung giữa các luồng phải có MỘT hàm ghi (khoá + ghi tạm + thay nguyên khối), và chỗ đọc phải chịu được file hỏng (cất .hong, chạy tiếp) — mẫu hỏng thật giữ trong tools/mau làm bài thử.
- 08/12/2026 — 2.17.4 điểm 1–4 cam: bài thử cũ so IP đã SẮP XẾP nên không thấy cam cũ bị đổi số khi thêm cam; so theo TỪNG cam mới lộ lỗi. Và tôi đặt tên hàm mới `sua_so_cam` trùng một hàm đã có ở cuối file nên bị đè im lặng — trước khi thêm hàm phải grep tên trong cả module, như đã phải `ls` trước khi thêm file.
- 08/12/2026 — 2.17.5 số cam theo LiteMark: tôi nói "app đã dùng số cam LiteMark" nhưng mở code mới thấy số đó chỉ lấy MỘT lần lúc nhận dự án và gắn theo SỐ ghim — LiteMark đánh số lại là lệch. Dữ liệu lấy từ app khác phải lấy lại ngay trước lúc dùng và ghép theo khoá bền (mã vị trí, toạ độ), không theo số thứ tự; và việc chậm phải ghi giờ từng bước để đo, không đoán.
- 08/12/2026 — 2.17.6 cổng bị chiếm trong cam (PTZ điểm 38): app coi quy ước cổng (8080+n) là cứng — cam từ chối thì dừng, thợ chỉnh tay thì lần sau ép lại và còn không quét thấy cổng 8088. Quy ước là mặc định, không phải luật: cam từ chối thì tự lấy cổng trống khác rồi mở modem đúng cổng đó; cổng đang chạy tốt do người đặt thì giữ; chỗ quét phải tìm được cả cổng ngoài quy ước.
- 08/12/2026 — 2.17.7 Giám sát thiếu cam: hộp chọn chỉ tick điểm "từng có dấu hiệu đã cài", nên điểm thợ cài tay mà lần quét trước cam chưa lên thì mãi không được quét lại, Giám sát chỉ hiện 13 cam. Trạng thái nhớ từ lần trước chỉ là gợi ý; trước khi lọc bỏ thứ gì phải đo lại hiện trạng (gõ nhanh tên miền 1,5 giây, song song) và tiêu đề phải ghi rõ đang tính bao nhiêu điểm trên tổng.
- 08/12/2026 — 2.17.8 số điểm: đứng ở TT06, LiteMark báo 29 mà CamLink báo 26 (và "29" của CamLink là TT01). Tên miền ghép theo mã nên vẫn đúng, nhưng số hiện cho thợ là số cũ lúc nhận dự án. Thứ người dùng đối chiếu giữa hai app (số điểm) phải hiện theo app kia ở thời điểm hiện tại, ghép bằng khoá bền; số nội bộ chỉ để làm khoá, không đưa ra màn hình. Lại đặt trùng tên hàm `ghep_ghim` (grep "_ghep_ghim" không bắt được "def ghep_ghim") — grep phải đúng `def <tên>(`.
- 09/12/2026 — 2.17.9 GĐ1 đầu ghi: trước khi thêm loại dự án mới, khoá hiện trạng loại A bằng bài so 216 đầu ra với mẫu 2.17.8 (thu_giu_loai_a) và đặt mã mới ở file riêng (camlink_diadiem). App chưa có mẫu đầu ghi thật nào nên làm nút Thu mẫu đọc thêm trang đầu ghi TRƯỚC, không tự dựng đầu ghi giả theo tài liệu; phần "thêm cam vào kênh đầu ghi" chờ mẫu thật.
- 09/12/2026 — 2.18.0 GĐ1 nhà/xưởng: anh Huan chỉnh quy tắc 13 cho phần CHƯA có mẫu — "hoàn thiện trước, mẫu chỉ để test lại; lỗi thì thu mẫu rồi sửa". Cách làm: tách bộ điều phối (thử kỹ bằng mạng giả trong bộ nhớ) khỏi lớp nói chuyện với thiết bị (viết theo tài liệu, mỗi lệnh ghi đều đọc lại xác nhận, lỗi thì cam sang vòng 2 chứ không dừng), và ghi rõ trong mã + báo cáo phần nào "theo tài liệu, chưa thử trên thiết bị thật".
- 10/12/2026 — 2.18.1 thu mẫu đầu ghi từ xa: tôi bắt anh Huan đăng nhập đầu ghi trên Chrome máy tính 3 lượt mà không xong (phiên đăng nhập không dùng chung giữa các tab, trang tải chậm, tôi không được gõ mật khẩu hộ). Việc cần mật khẩu của người dùng thì làm thành nút TRONG APP để họ tự nhập một lần, đừng dựng quy trình vòng qua trình duyệt.
- 10/12/2026 — 2.18.2 TT06: hai lượt cài (điểm 26 và 27) chạy chồng trên cùng modem vì chỗ khởi động không khoá, lõi dùng chung nhật ký. Đề xuất đầu của tôi chỉ chặn chồng lượt; anh Huan bắt phản biện mới lộ lỗi nặng hơn: lượt SAI ĐIỂM chạy một mình vẫn mời ghi đè tên miền điểm khác lên cam.
  Trước khi trình đề xuất sửa, tự hỏi "nếu chỉ còn riêng cái sai thì sao" cho từng dấu hiệu trong nhật ký; thứ app đã biết (tên miền trên cam thuộc điểm nào) phải dùng để chặn nhầm điểm; mỗi lượt chạy ghi nguồn khởi động để lần sau khỏi đoán.
- 10/12/2026 — 2.19.0 kẹt là tự thu mẫu + tự gửi: app chỉ tự thu khi "không nhận ra" thiết bị, còn nhận ra mà bị từ chối (TT06) thì bỏ qua, và mẫu chỉ nằm trên máy — anh Huan: khách dùng app thì không ai bấm Thu mẫu hộ, và việc chọn kỹ thuật (kho nhận ở đâu) là việc của tôi, không đẩy cho CEO.
  Mọi chỗ app DỪNG vì thiết bị phải tự để lại đủ dữ liệu để sửa (mẫu + nhật ký, che mật khẩu, không đăng nhập thêm khi đã bị từ chối) và tự đưa dữ liệu đó về; quyết định kỹ thuật thì tự chốt rồi báo, chỉ đưa anh Huan đúng việc chỉ anh làm được (đăng nhập tài khoản).
- 10/12/2026 — 2.19.1 bật kho nhận mẫu: trang Cloudflare báo timeout 3 lần liền, 40 phút sau thử lại là qua; và mã máy chủ đưa lên bằng cách chép từ file gốc trên GitHub rồi dán (không gõ lại tay 4.000 ký tự), xong gửi thử thật 3 ca (nhận / sai mã / không phải zip) trước khi trỏ app vào.
  Dịch vụ ngoài chập chờn thì hẹn giờ tự thử lại thay vì bắt anh Huan chờ; thứ triển khai lên máy chủ phải lấy từ đúng file trong kho và thử trên máy chủ thật trước khi app dùng; bộ thử phải tự tắt mọi địa chỉ thật (CAMLINK_MAU_URL rỗng).
- 11/12/2026 — 2.19.2 hỏi trước khi gửi mẫu: 2.19.1 tôi cho app tự gửi mẫu rồi mới báo "đã gửi về VINA LITE"; anh Huan hỏi "khách có hiểu lầm là thu thập bất hợp pháp không" mới lộ: gửi trước báo sau là sai với khách (Luật BVDLCN 2025, chính sách CH Play), và câu chữ phải nói theo tên sản phẩm (CamLink) + mục đích (để hỗ trợ).
  Thứ gì rời khỏi máy người dùng thì phải HỎI TRƯỚC một lần (nói rõ gửi gì, không gửi gì, ai nhận, tắt ở đâu), mặc định là không gửi, và có công tắc đổi lại; "tự động" chỉ bắt đầu sau khi họ đồng ý.
- 11/12/2026 — 2.20.0 cài từ xa GĐ1: anh Huan hỏi "có IP WAN, có DDNS, có user/mật khẩu thì cài từ xa được không" — câu trả lời đúng là "chỉ khi modem đã mở cửa", nên việc đầu tiên của tính năng là DÒ CỬA (chỉ đọc) rồi mới nói cài được hay không; qua cửa thì chỉ làm việc không tự cắt đường (khai báo, tên miền), không đổi IP/cổng cam.
  Tính năng làm qua đường người khác mở sẵn thì phải đo đường đó trước khi hứa, và không đổi thứ đang giữ đường đó mở; phần chưa có mẫu (cài qua cửa modem, cam Oryza thật qua WAN) ghi rõ "chưa thử trên thiết bị thật" trong mã và báo cáo.
- 11/12/2026 — 2.21.0 làm hết phần còn lại một lượt: lúc liệt kê "chưa code" tôi ghi cả "lưới Giám sát theo kênh đầu ghi" trong khi dd_giam_sat đã có từ 2.18.0 — nói theo trí nhớ bản thiết kế, không mở code. Và 4 việc ghi lên thiết bị (đầu ghi Dahua, kích hoạt cam Hik/Dahua, thu hẹp DHCP, cài qua cửa modem) tôi KHÔNG viết: riêng kích hoạt Hik đã tra, tài liệu công khai không có chi tiết mã hoá; ba việc kia chưa có mẫu thật.
  Trước khi nói "chưa có" phải grep code; việc ghi lên thiết bị của khách mà không có mẫu thật lẫn tài liệu lệnh chính xác thì để lại và nói rõ, không viết cho đủ danh sách.
- 11/12/2026 — 2.21.1 mục Hồ sơ mở "rất lâu": mở mục là vẽ lại PDF MỌI dự án rồi mới hiện danh sách, "file vừa bị ghi lại" bị coi là "dữ liệu đổi" (file dự án ghi lại mỗi 10 phút), ảnh cam nhét nguyên cỡ gốc (80 cam → PDF 63,8 MB), không hiện gì trong lúc chờ. Sửa: mở là liệt kê ngay, bấm dự án nào lập dự án đó có %, so NỘI DUNG chứ không so giờ file, ảnh thu 640 px + giữ lại mã QR đã dựng → 63,8 → 1,7 MB, vẽ lại 2,67 → 0,46 s.
  Màn hình chỉ được LIỆT KÊ thứ đã có; việc nặng làm khi người dùng bấm đúng thứ họ cần và phải thấy %. "Đã đổi chưa" so bằng nội dung, không bằng giờ ghi file. File đưa người đọc thì đo cả CỠ file ở dự án lớn nhất, không chỉ đo giây; và sau khi tối ưu một bước phải đo lại — bước chậm nhất đổi chỗ (hết ảnh thì tới mã QR).
- 12/12/2026 — 2.22.0 kênh chợ: soát gói THẬT mới lộ thứ đọc code không thấy — 17/20 thư viện gốc của bản nội bộ chưa đạt trang nhớ 16 KB (Python nhúng đời cũ), và sau khi nâng vẫn sót 1 thư viện vẽ chữ nằm TRONG gói Python (máy soát của chợ không nhìn tới, máy 16 KB thật mới hỏng). Làm tools/kiem_goi.py mở cả zip lồng trong gói, CI chạy nó trước khi đưa gói ra.
  Yêu cầu của bên ngoài (chợ, hãng) phải kiểm trên SẢN PHẨM ĐÃ DỰNG bằng công cụ chạy trong CI, không kiểm bằng cách đọc cấu hình; và thứ đang chạy ở công trình (bản nội bộ) giữ nguyên bộ công cụ — thay đổi cho kênh mới đi theo tham số riêng (-Pkenh=cho), không nâng chung.
- 12/12/2026 — 2.22.1: sắp bấm "tạo app" trên CH Play mới nhận ra tên gói là VĨNH VIỄN và bản chợ (khoá ký khác) trùng tên gói với bản nội bộ thì không cài đè được — anh Huan muốn thử bản chợ sẽ phải gỡ bản đang giữ dữ liệu công trình. Dừng lại, cho bản chợ tên gói riêng (vn.vinalite.camlink.app), bỏ ghi cứng tên gói ở chỗ chia sẻ file, công cụ soát gói chặn sai tên gói.
  Trước thao tác KHÔNG quay lại được ở hệ thống ngoài (tên gói, tên miền, mã số), tự hỏi "máy đang chạy bản cũ sẽ ra sao" rồi mới bấm; và số đo chất lượng (tỉ lệ cài trọn) phải do app tự đếm từ lượt chạy thật, không chấm theo cảm nhận.
- 12/12/2026 — 2.22.2: nút "Tạo tài khoản Xem cho khách" (thiết kế 15/11) vẫn nằm trong bản sắp lên chợ dù 27/11 đã chốt không tạo tài khoản trên thiết bị bên khác — bài học cũ chỉ gỡ chỗ app TỰ tạo, không soát chỗ người dùng bấm. Bản chợ bỏ nút và lõi từ chối ở kênh chợ; bản nội bộ giữ nguyên.
  Mỗi điều đã chốt phải grep cả app tìm MỌI đường dẫn tới hành vi đó (tự động lẫn nút bấm), và chặn ở lõi chứ không chỉ ẩn nút.
- 12/12/2026 — 2.23.0 cài từ xa đi từ địa chỉ: 2.20.0 tôi dựng màn theo cấu trúc dữ liệu của app (dự án → điểm → IP WAN) nên người hỗ trợ cầm IP WAN khách gửi "chả biết add vào đâu". Làm lại theo thứ người dùng CẦM TRÊN TAY (địa chỉ → xác nhận thiết bị → tài khoản → kết quả → hỏi lưu, mặc định không lưu); đường cũ giữ nguyên, địa chỉ trùng điểm đã biết thì tự nhận.
  Màn hình bắt đầu từ thứ người dùng đang có, không từ cách app cất dữ liệu; mỗi tính năng tự hỏi "người KHÔNG có dự án trên máy dùng được không". Mật khẩu của bên khác chỉ nhận sau khi đã xác nhận đúng thiết bị, và không nằm lại máy nếu người dùng không chọn lưu.
- 12/12/2026 — 2.24.0 cài từ xa qua cửa modem: anh Huan nhập 10.10.26.2, app đi dò rồi báo "modem chưa mở cổng… cần một người tại chỗ" — sai hai lần: địa chỉ nội bộ thì phải nói ngay là nội bộ, và app đã có sẵn đăng nhập modem từ xa + thêm luật mà luồng cài từ xa không dùng (tôi để lại vì "chờ mẫu thật"). Làm: nhận dải nội bộ / dùng chung; thấy trang modem thì xin tài khoản modem → vào 1 lần → chọn cam → thêm luật, đọc lại → dò lại → cài cam; hết đường thật thì nói đúng lý do (máy có trả lời / im hẳn).
  "Cần người tại chỗ" chỉ được nói sau khi đã dùng HẾT thứ người dùng đang có trong tay (địa chỉ, tài khoản modem, tài khoản cam); câu báo lỗi phải phân biệt được từng nguyên nhân thật, không gom vào một câu chung. Phần chưa có mẫu (lệnh đọc danh sách máy của modem VNPT) viết kèm đường lui không phụ thuộc nó (gợi ý / nhập IP cam) và ghi rõ chưa thử trên thiết bị thật.
- 12/12/2026 — 2.24.0 (soát lần 2): bản đầu qua 29 mục thử nhưng anh Huan dặn thử ở vai người thiết kế / vận hành hệ thống — ngồi liệt kê tình huống hiện trường trước khi phát hành thì ra thêm 9 chỗ bản đó xử lý sai: thay modem (cam ở cổng 8080 quy ước chứ không phải 80), modem đang có người khác đăng nhập bị báo thành "sai mật khẩu", nhà mạng chặn 554, người dùng đứng ngay trong mạng của điểm, IP cam do modem cấp tự động, điểm còn cam chưa mở cổng, tên luật trùng, app tắt giữa chừng mất ghi chép, đường cũ còn câu "chưa làm được".
  Trước khi phát hành một luồng mới, viết danh sách "ngoài hiện trường sẽ gặp gì" ở vai người vận hành (thay thiết bị, người khác đang dùng, nhà mạng chặn, đứng sai chỗ, cấp IP tự động, làm dở bị ngắt) và biến từng dòng thành bài thử đỏ; mỗi nguyên nhân thật một câu báo riêng kèm việc làm tiếp. Bài thử "đường đẹp" xanh chưa nói gì về bản dùng được.
- 14/12/2026 — 2.25.0 Cam AI, bước 1 = ĐỘNG CƠ LUẬT (anh Huan: "xây bộ quy tắc khi nào mới báo trước"; cam đường phố người/xe chạy 24/7, cứ thấy là báo thì sai). Tách động cơ luật (camlink_ai.py) khỏi model phát hiện: vào = danh sách phát hiện mỗi khung, ra = cảnh báo, qua 8 tham số/ luật (đối tượng·vùng·giờ·hướng·dai dẳng·chống lặp·độ tin·số lượng). Follow bộ sự kiện Hikvision/Dahua/Reolink/Frigate; preset theo view (cổng/sân/mặt tiền đường/cửa); lưu per-cam trong file dự án; test thuần bằng chuỗi phát hiện giả (thu_ai, 25 mục).
  "Thấy" không phải "đáng báo": giá trị nằm ở bộ luật lọc, không ở model (model mở nguồn đầy). Mặt tiền đường bỏ hẳn luật "vào vùng" nên người/xe đi ngang không báo; luật không gian của một cam đều theo MỘT vùng khách vẽ (nếu không vẽ = cả khung, dễ báo nhầm người đứng ngoài). Chưa có màn hình người dùng và chưa nối model on-device (cần điện thoại thật đo FPS/độ chính xác) — ghi rõ chưa thử trên cam thật.
  Kèm cấu hình KÊNH cảnh báo (app push free · Zalo OA ZNS · SMS · Telegram), lưu per-dự án, mặc định app; gửi THẬT ZNS/SMS để ở server điều phối (giữ key OA/nhà mạng, không để trên máy khách) — mỗi ZNS/SMS tốn phí nên bộ luật lọc tốt càng quan trọng. Thiết kế UI: nút "Bật cam AI" NẰM TRONG màn xem hình (vì vẽ vùng/vạch cần khung hình thật); bật hàng loạt ở danh sách/Giám sát theo view preset không cần vùng. Kênh khách TỰ CHỌN theo chi phí: không chọn gì = chỉ trong app (không đẩy đi đâu); Telegram miễn phí (khách cài app); Zalo/SMS trả phí (mua gói) — đẩy chi phí kênh về đúng người chọn, mình không bao lỗ.
- 14/12/2026 — 2.26.0 màn Cam AI (nút trong view hình → chọn view → vẽ vùng/vạch trên ảnh chụp từ cam → chọn kênh → Lưu=áp dụng): nút đặt ở ô cam trong Giám sát (chỗ DUY NHẤT đã có định danh cam stt+số + luồng hình để chụp khung mà vẽ vùng), không đặt ở XemLive (màn này cố tình không mang định danh cam). Gọi hàm chụp khung của libVLC (takeSnapshot) QUA reflection để chắc build được bất kể chữ ký API đổi; chụp hỏng thì KHÔNG chặn — vẫn cho vẽ vùng tương đối / để trống = cả khung. Kênh "app" mặc định bật+khoá (không đẩy đi đâu), Zalo/SMS gắn nhãn trả phí, ô số điện thoại chỉ hiện khi chọn kênh ngoài app. Màn mới = thay đổi người dùng thấy → nâng versionName. Kotlin không có bài thử chạy trên CI nhánh (nhánh chỉ chạy test Python) nên compile chỉ lộ khi gộp main — tránh API lạ, dùng reflection cho lời gọi không chắc.
- 14/12/2026 — 2.26.1 soát màn Cam AI ở vai dân cam AI 20 năm: (1) LỖI radio chọn được 2 view cùng lúc — RadioButton không gán id riêng nên RadioGroup không bỏ chọn cái kia; bỏ RadioGroup, tự vẽ radio ◉/◯ reset anh em khi bấm. (2) Thiếu phần GIẢM BÁO RÁC khách chỉnh — thêm: mô tả "sẽ báo gì" theo view, lọc đối tượng người/xe/động vật (lửa/khói luôn giữ), khung giờ (giữ mặc định/ban đêm/ban ngày), độ nhạy (đứng bao lâu mới báo). (3) Mở lại màn nạp đúng cấu hình đã lưu — lưu kèm "chon" trong luật + đọc lại. (4) Bớt rối: tô sáng nút chế độ đang vẽ, ẩn "Đổi hướng" khi vẽ vùng, bỏ câu "không lấy được ảnh" lặp 2 lần. HOÃN nút "Thử" tới khi có model on-device (chưa có model thì Thử là giả, không đáng tin). Giá trị cam AI nằm ở bộ LỌC (đối tượng·giờ·độ nhạy·vùng) vì mỗi ZNS/SMS tốn tiền — UI phải cho khách tự tắt thứ không cần.
- 15/12/2026 — 2.26.2 không biết cam đã bật AI chưa: nút "Bật cam AI" đứng im sau khi bật (anh Huan hỏi "làm sao biết đã bật"). Sửa: nút đọc trạng thái thật (ai_doc_json) → đã bật thì đổi "🤖 Cam AI: ĐANG BẬT · sửa" (xanh) + nhãn "🤖 AI" trên tiêu đề ô cam; thêm nút Tắt (có xác nhận) trong màn cấu hình. QUAN TRỌNG: màn Giám sát dựng ô cam MỘT lần, bật/tắt xong quay về vẫn nhãn cũ → thêm onResume vẽ lại điểm đang mở (pMo + daRoiMan). Mỗi thứ bật/tắt được phải hiện rõ TRẠNG THÁI hiện tại ngay trên nút, và màn gọi nó phải tự làm mới khi quay lại — nút "làm xong vẫn y nguyên" khiến người dùng không biết đã ăn hay chưa.
- 15/12/2026 — 2.27.0 nối "bộ não" cảnh báo (Phần A, chưa có con mắt): tu_model (kết quả model COCO → ds tâm đáy chuẩn hoá, chỉ giữ người/xe/động vật) · ai_xu_ly_khung (giữ DongCo per-cam qua các khung để đo dai dẳng/chống lặp, cam chưa bật→[]) · nhật ký cảnh báo per dự án (cắt 200, mới nhất đầu) + màn Cảnh báo trong app (kênh app miễn phí). Test thuần bằng ds giả (thu_ai E1–E5). Phần B (model TFLite on-device + vòng lấy khung + thông báo) CHƯA làm: workspace proxy chặn tải model .tflite (403 cả googleapis lẫn github raw) → sẽ cho CI (GitHub Actions có mạng) tải model lúc build, và CẦN điện thoại anh đo FPS/độ chính xác. Không ship wiring model chạy không được: bật AI ở 2.27.0 vẫn chưa ra cảnh báo tới khi có Phần B.
- 15/12/2026 — 2.26.2/2.27.0 đụng biên dịch: GiamSat ĐÃ CÓ onPause/onResume (dòng 679) mà tôi thêm onPause/onResume mới ở đầu lớp → "Conflicting overloads", main build đỏ (CI nhánh chỉ chạy test Python nên không bắt, lọt y như bài học 2.26.0). Gộp logic vào hàm vòng đời CÓ SẴN, không thêm hàm mới. Thêm bài thử N24 (thu_nguoidung) quét mọi Activity, cấm khai báo trùng onCreate/onResume/onPause/… — để lỗi biên dịch loại này bị bắt ngay ở CI nhánh. Trước khi thêm hàm vòng đời phải grep xem lớp đã có chưa (như đã phải grep def/ls trước khi thêm hàm/file ở lõi Python).
- 15/12/2026 — 2.28.0 Phần B "con mắt" cam AI (CHƯA thử trên điện thoại thật): model nhận người/xe chạy on-device bằng TFLite Task Vision ObjectDetector (efficientdet-lite0 COCO có metadata) — NhanDang.kt nạp model từ assets, trả bbox; lỗi/không có model → [] (không văng). Model .tflite KHÔNG commit vào kho (proxy máy ảo chặn tải) → CI tải lúc build (GitHub Actions có mạng) vào assets, kiểm cỡ >1MB mới cho build; gradle không nén .tflite + thêm thư viện task-vision. Vòng chạy: khi mở điểm trong Giám sát, mỗi 4s chụp 1 khung cam đã-bật-AI → model → ai_khung_tu_model_json (tu_model + động cơ luật) → cảnh báo → thông báo kênh app miễn phí (ThongBaoAI, bấm vào mở màn Cảnh báo). Chạy khi đang XEM điểm thôi (chưa nền toàn thời gian — bước sau, cần foreground service). CẦN điện thoại anh đo FPS + độ chính xác nhận dạng + cự ly. Store channel (cho.yml) chưa tải model nên bản chợ chưa có AI — tính sau; thư viện native TFLite có thể vướng kiểm 16KB của kênh chợ, kiểm khi lên chợ.
- 15/12/2026 — 2.28.1 "không thấy AI làm gì": bật AI ở cam đường (TT05) mà màn im, anh tưởng không chạy. Hai nguyên nhân: (1) AI chạy NGẦM, không hiện gì trên màn; (2) view "Mặt tiền đường" người/xe đi ngang KHÔNG báo là đúng thiết kế (chỉ báo đứng/đỗ lâu / tụ tập). Sửa: thêm DÒNG TRẠNG THÁI AI realtime trên ô cam — "🤖 AI HH:mm: đang quét… / thấy N người M xe · chưa tới ngưỡng báo (hoặc ⚠ tên cảnh báo) / chưa lấy được khung". Vừa cho người dùng THẤY mắt đang chạy + model thấy gì, vừa là cách chẩn đoán khi không đo được trên máy ảo. Tính năng chạy ngầm phải có dấu hiệu sống (quy tắc "chạy im là lỗi trải nghiệm") — nhất là AI, vì "không báo" có thể là đúng luật chứ không phải hỏng, người dùng cần thấy để phân biệt.
