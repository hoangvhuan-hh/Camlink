# Bài thử HỒI QUY — mỗi lỗi đã từng lọt ra bản phát hành có ít nhất một mục giữ ở đây, để không tái phát.
# Lỗi mới sửa xong thì THÊM mục vào file này (hoặc bài thử riêng) trước khi phát hành. Chạy: python3 tools/thu_hoiquy.py
#
# Bảng 10 lỗi cũ (ghi nhận tới 26/11/2026) và nơi canh:
#   1  PIN Quản trị nhập số nào cũng vào ........................ HQ1 (file này)
#   2  Gửi cảnh báo trống 0/0 lên LiteMark ...................... HQ2 (file này)
#   3  Nút Thu mẫu thiết bị không chạy .......................... HQ3 (file này)
#   4  Tên miền không phân giải → lượt kiểm dừng/không nói rõ ... HQ4 (file này)
#   5  Cam UNV (trang Accept + mật khẩu mạnh) chưa hỗ trợ ....... thu_caitron.py (L1, L3, L4)
#   6  Không báo tiến trình % khi cài ........................... thu_caitron.py (L1: % tiến độ)
#   7  Chọn tên miền xong lại quay về hộp thoại chọn (vòng lặp) . HQ7 (file này)
#   8  Tên miền còn trỏ IP cũ mà báo nhầm "modem chặn" .......... HQ8 (file này)
#   9  Chỉ thử 1 mật khẩu rồi ngưng ............................. HQ9 (file này) + thu_caitron.py (L3, L4) + thu_modem.py
#   10 Bấm cài khi chưa có tên miền thì cài mù .................. HQ10 (file này) + thu_tenmien.py
#   11 Cam nằm ở ghim khác ghim đặt modem → báo "thiếu tên miền" . thu_chungmodem.py (Tà Lài 6 định vị · 6 cam · 5 modem)
#   12 Bấm "điểm lỗi" ở Trang chủ lại hỏi chọn dự án (cả dự án chưa cài) . thu_diemloi.py
#   13 Sửa từ xa không bao giờ chạy 2 việc trên modem (mất luật mở port vẫn bảo "ra điểm") . thu_suamodem.py (M1, M2)
#   14 Cập nhật app xong, mở Hồ sơ vẫn ra file do bản cũ vẽ (app chỉ tạo file khi chưa có) . thu_hoso.py (H6a–H6d)
#   15 Quét QR hồ sơ chỉ ra trang đăng nhập của cam (không tự vào, không thấy live) . thu_trangxem.py (X11–X27) + thu_hoso.py (H1i–H1i3)
#   16 Bài thử dùng cú pháp chỉ có ở Python 3.12+ → xanh trên máy viết, đỏ trên CI (3.11) . HQ16 (file này)
#   17 Trang xem hiện mật khẩu sai dạng %40; iPhone bấm "Mở trang cam" bị trắng trong trình duyệt nhúng . thu_trangxem.py (X2d, X2e, X28–X31)
#   18 Quét từ xa / vẽ hồ sơ chậm (nối tiếp từng cam, QR vẽ vector) → song song hoá + QR PNG . thu_tocdo.py (so cũ/mới ≥5x, hồ sơ <1,6s)
#   19 Gỡ tài khoản chỉ xem xemhoso lỡ tạo trên cam (go_tai_khoan_xem) . thu_goxem.py (tạo trên cam giả → gỡ → đọc lại hết sạch; cam tắt thì báo)
#   20 Nút gỡ chạy im (không thấy tiến trình) → go_tien_do báo i/N % . thu_goxem.py (G6)
#   21 Sai mật khẩu modem mà không báo ngay / chạy hết rồi gom ✖ (điểm 44 Tân Triều 03/12) . thu_buoc.py (B1, B2) + thu_caitron.py (L3a)
#   22 RTSP chỉ chờ 3 giây sau đổi IP, không khởi động lại cam Oryza, vẫn ghi "✔ Cam 1 xong" (điểm 44) . thu_buoc.py (B4, B5, B6)
#   23 Kiểm tên miền ngay sau khi nhập DDNS → cảnh báo sai "cần IP …" (điểm 44) . thu_buoc.py (B7)
#   24 Chữ "thử No-IP: ĐẠT" trong nhật ký làm app tưởng điểm đã cài xong . thu_buoc.py (B8)
#   25 Cài tự động mà điểm chưa có tên miền thì đứng yên, bắt thợ cuộn cả kho tên miền (tới 8 dòng "file không có toạ độ") . thu_chontm.py (T3–T8)
#   26 Modem VNPT iGate còn mật khẩu in trên tem (admin/admin) mà app chỉ thử 1 khoá; nhật ký gọi nhầm "AX3000" . thu_buoc.py (B9)
#   27 Mật khẩu tem / tên đời modem viết cứng trong code → thêm đời mới phải ra bản mới; hồ sơ tải về có thể mang code . thu_thietbi.py (H1–H5)
#   28 App tự tải / nạp lõi code Python qua mạng — trái luật Google Play & Apple 2.5.2 cho bản lên chợ . thu_thietbi.py (H6)
#   29 Nhà mạng dùng IP chung (CGNAT) mà app vẫn đi mở port vô ích . thu_buoc.py (B10, B11)
#   30 Modem đời lạ (không có trong kho) → app đứng ở bước 2, không tự tìm được trang đăng nhập / mở port . thu_dotrang.py (D1–D7)
#   31 Máy chủ AI chuyển nguyên bước nguy hiểm (reboot, xoá…) về app . thu_maychu_ai.py (A1–A6)
#   32 Báo IP chung (CGNAT) nói "mã P2P ghi trong hồ sơ" mà kết quả không hề mang hãng/serial cam . thu_buoc.py (B12)
#   33 Kiểm tra từ xa chậm: 10 điểm một lượt, điểm im lặng chờ 4 giây × ~55 cổng, lượt đo lại nối tiếp . thu_tocdo_duan.py (≥3x, kết quả giống hệt)
#   34 Điểm đã xanh trên rada mà bấm vào báo "chưa có kết quả chi tiết — chờ quét xong" . thu_tocdo_duan.py (RADA_CT mỗi điểm)
#   35 Kiểm tra từ xa quét cả điểm chưa cài (có tên miền nhưng chưa lắp cam) và bắt chờ hết lượt 2 mới thấy hình . thu_chonquet.py (Q1–Q5)
#   36 App văng khi mở Giám sát: lịch sử kiểm tuxa_<dự án>.json bị nhiều luồng ghi chồng → JSON hỏng (Tân Triều 07/12) . thu_lichsu_hong.py (L1–L4)
#   37 Thêm cam vào điểm đã cài: cam mới chiếm .200, cam cũ bị đổi IP/port (xếp theo IP rồi gán lại từ đầu) . thu_nhieucam.py (N2)
#   38 File ghi 4 cam mà thấy 3: app chỉ ghi cảnh báo rồi báo điểm đạt; cam cổng lạ / dải IP khác bị bỏ sót im lặng . thu_nhieucam.py (N3–N5)
#   39 Điểm 43 Tân Triều: 2 cam mới cùng IP xuất xưởng → app quét 1 lần thấy 1 cam, cài 1 con rồi thôi (tay cài từng con thì lên đủ) . thu_nhieucam.py (N6, N7)
#   40 Số cam của điểm lấy một lần lúc nhận dự án, theo SỐ ghim → LiteMark đánh số lại là lấy nhầm ghim khác . thu_socam_lm.py (S1–S4)
#   41 Cài điểm chậm: chờ IP cũ 25 giây + quét lại cả mạng dù đã đủ số cam; không ghi giờ từng bước nên không đo được chỗ chậm . thu_nhieucam.py (N8–N13)
#   42 Điểm 38 Tân Triều: cam PTZ từ chối 8083 "Port in use" → app dừng; thợ đặt tay 8088 thì lần cài sau app lại ép về 8083 và không thấy cam ở 8088 . thu_nhieucam.py (N14, N15)
#   43 Giám sát Tân Triều chỉ 13 cam dù hơn 20 cam đang lên: điểm cài tay hôm qua bị đỏ không có dấu hiệu "đã cài" nên không được tick quét lại . thu_chonquet.py (Q6, Q7)
#   44 Tân Triều: đứng ở TT06, LiteMark báo điểm 29 nhưng CamLink báo "điểm 26" (số lúc nhận dự án; số 29 của CamLink lại là TT01) . thu_so_lm.py (L1–L4)
#   45 TT06 10/12: hai lượt cài (điểm 26 và 27) chạy chồng trên cùng modem → nhật ký lẫn, so tên miền nhầm điểm, mời ghi đè tên miền điểm khác lên cam . thu_motluot.py (M1, M2, D1–D4, G1)
#   46 TT06 10/12: modem được nhận ra nhưng từ chối mọi khoá → app xếp "sai mật khẩu", KHÔNG tự thu mẫu; mẫu thu xong chỉ nằm trên máy, không tự gửi . thu_tuthumau.py (T1–T3, G1–G3)
#   47 2.19.1 tự gửi mẫu khi CHƯA hỏi người dùng, câu báo ghi "về VINA LITE" dễ bị hiểu là thu thập lén . thu_tuthumau.py (Y1–Y4, G2)
#   48 11/12: mục Hồ sơ hệ thống camera mở rất lâu, không báo gì (vẽ lại PDF mọi dự án mỗi lần mở, ảnh nguyên cỡ gốc → PDF hàng chục MB); các mục tab Thêm chờ theo . thu_hoso_nhanh.py (Q1–Q7), thu_nguoidung.py (N17)
#   49 12/12: nhà/xưởng — cổng mở thêm ở vòng 2 (cam cắm sau) không được lưu vào phương án → thay modem bấm 'mở lại cổng' thì cam đó mất hình . thu_mr.py (R5b)
#   50 12/12: bản chợ còn nút tạo tài khoản Xem trên cam (trái điều chốt 27/11: không tự tạo tài khoản trên thiết bị bên khác) . thu_cho.py (G8)
#   51 12/12: Cài từ xa bắt chọn điểm trong dự án có sẵn rồi mới cho nhập IP WAN → người hỗ trợ (không có dự án của khách) không có chỗ nhập . thu_hotro_tuxa.py (H2–H9), thu_nguoidung.py (N19)
#   52 12/12: nhập địa chỉ nội bộ 10.10.26.2 → app dò rồi đổ 'modem chưa mở cổng'; có tài khoản modem mà app không dùng để tự mở cổng . thu_tuxa_modem.py (M1–M11), thu_nguoidung.py (N20)
#   53 Cam chạy tên miền đúng, app lưu tên khác (TT08 18/12): vẫn ghi tên sai lên ghim LiteMark, chờ 3 phút tên sai, ghi 'làm trọn' dưới dòng ✖ . thu_tenmien_cam.py (C1–C4)
#   54 Cam điểm A khai nhầm tên miền điểm B → tên miền nhảy giữa hai modem, điểm B lúc ra cam mình lúc ra cam điểm A (42/43, 18/12) . thu_gianh_tenmien.py (G1–G6)
#   55 Cài một điểm chậm: cam cấu hình nối tiếp, modem mở cổng sau cùng, đứng chờ No-IP rồi mới cho xem hình . thu_tocdo_cai.py (1 / 2 / 4 cam, so với mốc 2.33.9)
#   56 Điểm 1 cam hiện 2 ô cam: số cam app tự nâng qua tên miền không còn là của điểm (TT08 18/12) . thu_dem_lai_cam.py (D1–D5)
#   57 Cài thủ công phải đứng chờ quét lại IP gốc để đếm cam: nhập số cam, đổi IP đúng số đó (18/12) ............ thu_nhap_so_cam.py (S1–S6)
#   58 Nhập 2 cam mà báo "2/3": chỗ giữ IP cũ của cam không còn trả lời làm cam thật thành cam 3 (TT36 18/12) .. thu_nhap_so_cam.py (S7–S8)
#   59 Trang chủ 81/88 mà Kiểm tra 74/93; số cam người dùng chốt bị lượt cài / hồ sơ tự nâng lại (18/12) ...... thu_doi_chieu_tong.py (D1–D14), thu_nhap_so_cam.py (S9)
#   60 Điểm quét đủ cam mà bị báo "tên miền đang bị chính điểm đó giành" (TT25, file Excel 18/12 22:27) ........ thu_gianh_tenmien.py (G7)
#   61 Modem iGate GW040-HS bị nhận nhầm OpenWrt, không đăng nhập được (trang riêng, cookie base64, 3 lần thử) ...... thu_gw040hs.py (W1–W19)
#   62 Báo cáo ghi số điểm nội bộ, app ghi số ghim LiteMark → tra "điểm 3" ra hai điểm; báo giành khi hai IP khác nhau ... thu_so_diem.py (D1–D11)
#   63 Hồ sơ PDF tự đếm tổng cam theo luật riêng (96, gồm điểm không còn trên LiteMark); hộp sửa số cam không nút nào gọi ........ thu_tong_hoso.py (H1–H18)
#   64 Đường cập nhật nhẹ hỏng: công cụ gói 12 tệp, app nhận 6, lõi 23 tệp → nạp lệch; gói hỏng không có đường lui ................ thu_goi_loi.py (G1–G25)
#   65 Giám sát: cam rớt phải tìm nút sửa ở thẻ dưới, qua hộp xác nhận, chạy im lặng, phải tự bấm Kiểm tra sâu; hai đường sửa khác nhau ..... thu_sua_khung.py (S1–S13)
#   66 LiteMark lệch CamLink: tên miền trên ghim không đổi theo khi đổi / bỏ điểm; điểm không còn ghim gửi nhầm lên số ghim cũ; 2.40.1 che lỗi thật của ghim trùng số ..... thu_lm_dongnhat.py (D1–D12)
#   67 Cài qua đầu ghi: không modem là dừng; kênh dự kiến đang có cam thì ghi đè; đầu ghi Dahua chưa đọc / thêm kênh được; không có danh sách seri ..... thu_noibo_dd.py (P1–U6) + thu_nguoidung N42
#   68 Cam AI chưa đọc được biển số, chưa theo dõi được một biển cụ thể qua các cam (đọc một lần đã tin / đoán biển nhỏ là sai) ..... thu_bienso.py (A1–E3) + thu_maychu_bien.py (P1–S2) + thu_nguoidung N43
import os, sys, json, shutil, tempfile, time, socket
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(tempfile.gettempdir(), "camlink_thu", "hoiquy"); shutil.rmtree(G, True); os.makedirs(G + "/ketqua")

import camlink_core as K, camlink_dt as C, camlink_quantri as Q, camlink_litemark as L, camlink_modem as M, camlink_tuxa as T
K.khoi_tao(G)

dat = 0
def kt(ten, dk):
    global dat
    assert dk, "HỎNG: " + ten
    dat += 1; print("✓", ten)


# ---------------------------------------------------------------- HQ1: PIN Quản trị
Q.tao_tai_khoan("4826", "may-chu", "Máy chủ")
kt("HQ1a: PIN sai bị từ chối", Q.kiem_pin("0000") != "")
kt("HQ1b: PIN trống bị từ chối", Q.kiem_pin("") != "")
kt("HQ1c: PIN đúng vào được", Q.kiem_pin("4826") == "")
for _ in range(Q.SAI_TOI_DA):
    Q.kiem_pin("1111")
kt("HQ1d: sai đủ số lần → khoá, kể cả khi sau đó nhập đúng", Q.kiem_pin("4826") != "")
Q._ghi("mo_khoa.json", {"sai": 0, "khoa_den": 0})
kt("HQ1e: hết khoá thì PIN đúng vào lại được", Q.kiem_pin("4826") == "")

# ---------------------------------------------------------------- HQ2: cảnh báo trống 0/0 lên LiteMark
da_gui = []
L.lien_ket = lambda ma: {"id": "ct-thu", "ten": "Công trình thử"}
L._goi = lambda duong, than=None: (da_gui.append((duong, than)), {"ok": True})[1]
r = L.goi_canh_bao("hq", {"dat": 0, "tong_cam": 0, "diem": []}, "thu", log=lambda s: None)
kt("HQ2a: chưa kiểm cam nào (0/0) → KHÔNG gửi lên LiteMark", not da_gui and not r)
kt("HQ2b: bản trống không nằm lại trong hàng đợi gửi bù", not os.path.exists(L._f("cho_hq.json")))
kq1 = {"dat": 1, "tong_cam": 2, "diem": [
    {"stt": "1", "ten": "Cột 1", "muc": "xanh", "tong": "ĐẠT", "cam": []},
    {"stt": "2", "ten": "Cột 2", "muc": "do", "tong": "0/1 cam đạt", "domain": "x.ddns.net",
     "cam": [{"so": 1, "http": 8080, "muc": "do", "nhan": "Mất kết nối", "nguyen_nhan": "thử", "viec": ["a"]}]}]}
L.goi_canh_bao("hq", kq1, "thu", log=lambda s: None)
kt("HQ2c: có cam đã kiểm → gửi đúng 1 lần, đúng tổng 1/2", len(da_gui) == 1 and da_gui[0][1]["tong"] == {"dat": 1, "tong": 2})
kt("HQ2d: bản gửi chỉ mang điểm lỗi + danh sách điểm đạt", [d["stt"] for d in da_gui[0][1]["diem"]] == ["2"] and da_gui[0][1]["diem_dat"] == ["1"])

# ---------------------------------------------------------------- HQ3: nút Thu mẫu thiết bị
nk = []
_quet, _ip_may = C.quet, C.ip_may
C.quet = lambda mang, bo=None: []
C.ip_may = lambda: "192.168.1.50"
try:
    ra = K.thu_mau("192.168.1.50", "192.168.1.1", nk.append)
finally:
    C.quet, C.ip_may = _quet, _ip_may
kt("HQ3a: bấm Thu mẫu chạy được tới cùng (không văng lỗi), mạng trống → trả rỗng", ra == "")
kt("HQ3b: mạng không có thiết bị → báo rõ cho người dùng, không im lặng", any("Không thấy thiết bị" in s for s in nk))

# ---------------------------------------------------------------- HQ4: tên miền không phân giải được
nk4 = []
r4 = T.kiem_du_an(G, {"ten": "HQ", "diem": {"5": {"ten": "Bến phà 5", "domain": "ten-mien-khong-ton-tai-camlink.invalid", "so": 1, "bs": 0, "u": "", "p": ""}}},
                  "hq4", {"cam_user": "admin", "cam_pw": "x"}, log=nk4.append, tu_sua=False)
p5 = r4["diem"][0]
van = json.dumps(p5, ensure_ascii=False)
kt("HQ4a: lượt kiểm chạy tới cùng, điểm bị đánh dấu ĐỎ (không dừng giữa chừng)", p5["muc"] == "do")
kt("HQ4b: nói rõ nguyên nhân 'không phân giải được'", "không phân giải" in van)
kt("HQ4c: chỉ việc tiếp theo là kiểm tên miền trên No-IP", "No-IP" in van or "noip" in van.lower())
kt("HQ4d: không tính là cam đạt", r4["dat"] == 0)

# ---------------------------------------------------------------- HQ7: chọn tên miền không lặp lại
K._ghi_du_an("hq7", {"ten": "HQ7", "toa_do": {}, "diem": {
    "1": {"ten": "Cột 1", "domain": "", "u": "", "p": "", "so": 1, "bs": 0, "map": ""},
    "2": {"ten": "Cột 2", "domain": "", "u": "", "p": "", "so": 1, "bs": 0, "map": ""}},
    "kho_ddns": [{"no": "1", "ten": "hq 01", "domain": "hq-01.ddns.net", "u": "u1", "p": "p1", "so": 0, "bs": 0},
                 {"no": "2", "ten": "hq 02", "domain": "hq-02.ddns.net", "u": "u2", "p": "p2", "so": 0, "bs": 0}]})
kt("HQ7a: điểm chưa có tên miền + có kho → phải cho chọn", K.can_chon_ten_mien("hq7", "1"))
dom = K.gan_ten_mien("hq7", "1", 0)
kt("HQ7b: chọn xong thì điểm mang đúng tên miền đã chọn", dom == "hq-01.ddns.net" and K.ten_mien_diem("hq7", "1") == "hq-01.ddns.net")
kt("HQ7c: chọn xong KHÔNG hỏi chọn lại (hết vòng lặp) → đi tiếp vào cài", not K.can_chon_ten_mien("hq7", "1"))
tat_ca = json.loads(K.tat_ca_ten_mien("hq7", "2"))
kt("HQ7d: tên miền đã dùng được đánh dấu đang ở điểm 1, điểm 2 không lấy trùng",
   [x["giu"] for x in tat_ca] == ["1", ""] and K.can_chon_ten_mien("hq7", "2"))

# ---------------------------------------------------------------- HQ8: tên miền trỏ IP cũ ≠ modem chặn
K._ghi_du_an("hq8", {"ten": "HQ8", "toa_do": {}, "kho_ddns": [], "diem": {
    "1": {"ten": "Cột 1", "domain": "hq8.ddns.net", "u": "u", "p": "p", "so": 1, "bs": 0, "map": ""}}})
C.KQ_CUOI = {"stt": "1", "ten": "Cột 1", "domain": "hq8.ddns.net", "wan": "113.0.0.9",
             "cam": [{"so": 1, "ip": "192.168.1.200", "http": 8080, "rtsp": 554, "model": "", "mac": "", "ok": True, "ghi": ""}]}
_ghbn, _sleep, _time = socket.gethostbyname, time.sleep, time.time
gio = [_time()]
socket.gethostbyname = lambda h: "14.0.0.1" if h == "hq8.ddns.net" else _ghbn(h)      # tên miền còn trỏ IP cũ
time.sleep = lambda s: gio.__setitem__(0, gio[0] + s)                                   # tua nhanh 3 phút chờ
time.time = lambda: gio[0]
nk8 = []
try:
    kq8 = json.loads(K.bang_chung("hq8", "1", nk8.append))
finally:
    socket.gethostbyname, time.sleep, time.time = _ghbn, _sleep, _time
c8 = kq8["cam"][0]
kt("HQ8a: tên miền trỏ IP cũ → ghi nhận 'tên miền chưa trỏ', không tính xem được từ ngoài", kq8["ten_mien_chua_tro"] and not c8["ngoai"])
kt("HQ8b: lý do nói rõ KHÔNG phải do modem chặn", "KHÔNG phải do modem chặn" in c8["loi_ngoai"])
kt("HQ8c: có chờ tên miền cập nhật rồi mới kết luận (không kết luận vội)", any("chờ tên miền cập nhật" in s for s in nk8))

# ---------------------------------------------------------------- HQ9: thử đủ 2 mật khẩu, không đoán thêm
ds = M._chum("admin", "MatKhauHeThong@1", [], [("admin", "admin")])
kt("HQ9a: thử mật khẩu đã lưu TRƯỚC, rồi tới mật khẩu xuất xưởng được cấp", [(u, p) for u, p, _ in ds] == [("admin", "MatKhauHeThong@1"), ("admin", "admin")])
kt("HQ9b: không được cấp mật khẩu xuất xưởng → chỉ thử đúng 1 mật khẩu, không đoán mò", len(M._chum("admin", "MatKhauHeThong@1", [], None)) == 1)
kt("HQ9c: hai mật khẩu trùng nhau → chỉ thử 1 lần (không phí lượt, tránh khoá thiết bị)", len(M._chum("admin", "admin", [], [("admin", "admin")])) == 1)
kt("HQ9d: mật khẩu trống bị bỏ qua", len(M._chum("admin", "", [], [("admin", "admin")])) == 1)

# ---------------------------------------------------------------- HQ10: không cài mù khi chưa có tên miền
K._ghi_du_an("hq10", {"ten": "HQ10", "toa_do": {}, "kho_ddns": [], "diem": {
    "1": {"ten": "Cột 1", "domain": "", "u": "", "p": "", "so": 2, "bs": 0, "map": ""}}})
kt("HQ10a: điểm chưa có tên miền được nhận ra (rỗng)", K.ten_mien_diem("hq10", "1") == "")
kt("HQ10b: tên miền nhập sai dạng bị từ chối, không lưu bừa", K.dat_ten_mien_tay("hq10", "1", "abc xyz") != "" and K.ten_mien_diem("hq10", "1") == "")
kt("HQ10c: nhập đúng thì lưu và điểm sẵn sàng cài", K.dat_ten_mien_tay("hq10", "1", "hq10-01.ddns.net", "u", "p") == "" and K.ten_mien_diem("hq10", "1") == "hq10-01.ddns.net")

# ---------------------------------------------------------------- HQ16: mã phải chạy được trên Python 3.11 (bản CI và app dùng), không chỉ trên máy viết
import glob, shutil, subprocess
goc_kho = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
tep_py = sorted(glob.glob(os.path.join(goc_kho, "app/src/main/python/*.py")) + glob.glob(os.path.join(goc_kho, "tools/*.py")))
py311 = shutil.which("python3.11") or (sys.executable if sys.version_info[:2] == (3, 11) else "")
if py311:
    loi = [os.path.basename(x) for x in tep_py if subprocess.run([py311, "-c", "import sys; compile(open(sys.argv[1], encoding='utf-8').read(), sys.argv[1], 'exec')", x], capture_output=True).returncode != 0]
    kt("HQ16: mọi tệp Python (lõi app + bài thử) đúng cú pháp Python 3.11", loi == [], loi) if "them" in kt.__code__.co_varnames else kt("HQ16: mọi tệp Python (lõi app + bài thử) đúng cú pháp Python 3.11 " + str(loi), loi == [])
else:
    print("· (máy này không có python3.11 → bỏ qua HQ16; CI chạy bằng 3.11)")

print(f"\n✓ HỒI QUY: {dat}/{dat} mục đạt — 10 lỗi cũ đều có nơi canh (xem bảng đầu file)")
