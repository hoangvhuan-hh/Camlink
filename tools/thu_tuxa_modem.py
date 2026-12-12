# CÀI TỪ XA QUA CỬA MODEM — anh Huan giao 12/12/2026 18:50 (bản 2.24.0): "biết địa chỉ WAN, biết user/mật khẩu modem, tên miền, user/pass cam
# mà không vào được để cấu hình từ xa thì gọi gì là từ xa". Đạt khi:
#   1. Nhập địa chỉ nội bộ (10.x, 172.16–31.x, 192.168.x, 100.64–127.x): ra NGAY câu "địa chỉ nội bộ", không dò, không đổ cho modem.   (M1)
#   2. Điểm chỉ mở trang modem: nhập tài khoản modem → app tự mở cổng → cam lên hình từ ngoài, không cần người tại chỗ.               (M2, M4, M5)
#   3. Sai mật khẩu modem: dừng sau đúng 1 lần thử, chưa đổi gì trên modem.                                                          (M3)
#   4. Luật mở cổng app thêm được đọc lại từ modem mới tính là xong; mở rồi mà không thấy cam thì nói thật, nêu tên luật còn lại.     (M5, M6)
#   5. Đường cũ và cài tại chỗ không đổi.                                                          (thu_caixa, thu_hotro_tuxa, thu_giu_loai_a)
# Thêm: M7 IP cam nhập sai dải → từ chối trước khi chạm modem · M8 modem cho đọc danh sách máy → app tự gợi ý cam · M9 lưu / không lưu
#       M10 cổng ngoài đã có luật khác → lấy cổng trống kế · M11 chung khoá một-lượt.
# Modem giả = modem VNPT AX3000 của gialap_diem (dựng từ mẫu Tà Lài 25/11) + "bộ NAT" có tác dụng thật: luật thêm vào là cổng ngoài chuyển tiếp thật tới cam.
# Lệnh đọc danh sách máy của modem VNPT (M8) là dạng GIẢ ĐỊNH — chưa có mẫu thật; modem thật qua WAN: CHƯA thử trên thiết bị thật.
import os, sys, time, json, threading, tempfile, socket, types
os.environ["CAMLINK_THU_NOI_BO"] = "1"
os.environ["CAMLINK_MAU_URL"] = ""
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_diem import *          # noqa: F401,F403
import gialap_diem as G
import camlink_core as K
import camlink_caixa as X
import camlink_modem as M
import gialap_onvif

WAN = GW                            # "IP WAN" của điểm = chính modem: chỉ mở trang quản trị (cổng 80), CHƯA có cổng nào tới cam
CAM_LAN = "127.0.8.13"              # cam nằm "trong mạng" của modem, web 80, hình 554 — từ ngoài chỉ vào được khi modem có luật
MK_CAM, MK_MODEM, MK_DDNS = "CamKhach#7731", "ModemKhach#42", "DdnsKhach#55"
DOM = "khach-m.ddns.net"
X.CONG_WEB, X.CONG_RTSP, X.CONG_MODEM = (8080, 8081, 80), (554, 5541), (80,)
X.NGU = lambda s: time.sleep(0.3)      # bộ NAT giả cần ~0,1 giây mới mở cổng chuyển tiếp
X.CHO_LUAT = 9
X.phan_giai_goc = X.phan_giai
X.phan_giai = lambda ten: WAN if ten == DOM else X.phan_giai_goc(ten)
K.lam_moi_so_cam = lambda *a, **k: None
K.lam_moi_so_ghim = lambda *a, **k: None
C.doc_cai_dat = lambda: {"cam_user": "admin", "cam_pw": HE_THONG, "modem_user": "admin", "modem_pw": HE_THONG}

# ---- bộ NAT giả có tác dụng thật: mỗi luật trong bảng của modem giả = một cổng nghe ở WAN chuyển tiếp tới máy trong mạng
CHUYEN = {}
CHAN_NGOAI = set()                  # cổng ngoài bị "nhà mạng chặn": luật có trên modem nhưng từ ngoài không thông
TINH = {"noi_khac": False}          # modem đang có người khác đăng nhập


def _noi(a, b):
    try:
        while True:
            d = a.recv(65536)
            if not d:
                break
            b.sendall(d)
    except OSError:
        pass
    for s in (a, b):
        try: s.close()
        except OSError: pass


def _nghe(sk, ip, cong):
    while True:
        try:
            k, _ = sk.accept()
        except OSError:
            return
        try:
            d = socket.create_connection((ip, cong), timeout=3)
        except OSError:
            k.close(); continue
        threading.Thread(target=_noi, args=(k, d), daemon=True).start(); threading.Thread(target=_noi, args=(d, k), daemon=True).start()


def _bo_nat():
    while True:
        for d in list(Modem.nat):
            o = d.split("|")
            ngoai, trong, ip = int(o[1]), int(o[4]), o[6]
            if ngoai not in CHUYEN and ngoai not in CHAN_NGOAI:
                sk = socket.socket(); sk.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                    sk.bind((WAN, ngoai)); sk.listen(16)
                except OSError:
                    continue
                CHUYEN[ngoai] = (sk, ip, trong)
                threading.Thread(target=_nghe, args=(sk, ip, trong), daemon=True).start()
        for ngoai in [p for p in CHUYEN if not any(int(d.split("|")[1]) == p for d in Modem.nat)]:
            sk = CHUYEN.pop(ngoai)[0]
            try: sk.shutdown(socket.SHUT_RDWR)      # đánh thức luồng đang chờ accept để cổng được nhả thật
            except OSError: pass
            sk.close()
        time.sleep(0.05)


threading.Thread(target=_bo_nat, daemon=True).start()
C.nen_tang = lambda ip, port: "oryza" if ip == WAN and port in CHUYEN and any(c.ip == CHUYEN[port][1] and c.http == CHUYEN[port][2] for c in CAM) else "khac"
RS = []
MAY_NOI = {"co": False}             # M8: modem có cho đọc danh sách máy không
_post_goc = G.HM.do_POST


def _post(self):
    if self.path.endswith("login.cmd") and TINH["noi_khac"]:
        self.rfile.read(int(self.headers.get("Content-Length") or 0)); Modem.lan += 1
        return self.tra('{"status":"user exist"}')
    if self.path.endswith("dhcpinfo.json") and MAY_NOI["co"]:
        n = int(self.headers.get("Content-Length") or 0); than = self.rfile.read(n).decode("latin-1")
        if "sessionKey=777" not in than:
            return self.tra('{"status":"fail authen"}')
        return self.tra(json.dumps({"dhcpLeases": f"IPC-Oryza/a4:14:37:0b:22:c1/{CAM_LAN}/86000|Galaxy-A54/5c:e9:1e:aa:bb:01/127.0.8.5/3000"}))
    return _post_goc(self)


G.HM.do_POST = _post


def dung_canh(luat_san=(), cams=None):
    cams = cams or [(CAM_LAN, 80)]
    for sk in RS:
        try: sk.shutdown(socket.SHUT_RDWR)
        except OSError: pass
        sk.close()
    del RS[:]
    time.sleep(0.2)
    for c in CAM: c.tat()
    del CAM[:]
    lam_moi(*[Cam(f"cam{i + 1}", ip, MK_CAM, http=h, rtsp=5599 - i) for i, (ip, h) in enumerate(cams)], so=len(cams))      # 559x: cổng hình của cam giả nhường 554 cho bộ trả lời RTSP bên dưới
    Modem.pw = MK_MODEM
    Modem.nat.extend(luat_san)
    CHAN_NGOAI.clear(); TINH["noi_khac"] = False
    for ip, _ in cams:
        sk = socket.socket(); sk.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); sk.bind((ip, 554)); sk.listen(8)
        RS.append(sk)
        threading.Thread(target=gialap_onvif._rtsp_phuc_vu, args=(types.SimpleNamespace(user="admin", pw=MK_CAM), sk), daemon=True).start()
    del DDNS_GHI[:]
    time.sleep(0.2)
    g = tempfile.mkdtemp(prefix="camlink_tuxa_modem_")
    K.khoi_tao(g)
    os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True); os.makedirs(os.path.join(K.GOC, "ketqua"), exist_ok=True)
    return g


def tim_chuoi(goc, chuoi):
    thay = []
    for thu_muc, _, tep in os.walk(goc):
        for t in tep:
            try:
                with open(os.path.join(thu_muc, t), "rb") as f:
                    if chuoi.encode() in f.read():
                        thay.append(os.path.relpath(os.path.join(thu_muc, t), goc))
            except OSError:
                pass
    return thay


nk1 = []

# ---------------- M1 địa chỉ nội bộ: nói ngay, không dò
goc = dung_canh()
del os.environ["CAMLINK_THU_NOI_BO"]
t0 = time.time()
do = json.loads(K.tx_do("10.10.26.2", nk1.append))
lau = time.time() - t0
print("   MÀN HÌNH 10.10.26.2:", do.get("cau"))
kt(f"M1: nhập 10.10.26.2 (đúng địa chỉ anh Huan nhập 12/12) → ra ngay câu 'địa chỉ nội bộ' trong {lau:.2f} giây, không dò cổng nào",
   do.get("dung") == "noi_bo" and "nội bộ" in do.get("cau", "") and lau < 1 and not any("Dò cửa" in x for x in nk1))
kt("M1: câu báo KHÔNG đổ cho 'modem chưa mở cổng', không cho đi tiếp, và chỉ cách làm tiếp (tên miền DDNS / IP công khai)",
   "chưa mở cổng" not in do.get("cau", "") and not do.get("phien") and do.get("co_cua") is False and "tên miền" in do.get("cau", ""))
for dc, chu in (("192.168.1.10", "nội bộ"), ("172.20.3.4", "nội bộ"), ("http://192.168.1.64:8080/doc", "nội bộ"), ("100.72.1.9", "dùng chung")):
    d2 = json.loads(K.tx_do(dc, nk1.append))
    kt(f"M1: {dc} → '{chu}' — {d2.get('cau', '')[:70]}…", d2.get("dung") == "noi_bo" and chu in d2.get("cau", ""))
os.environ["CAMLINK_THU_NOI_BO"] = "1"

# ---------------- M2 chỉ có cửa modem: mời nhập tài khoản modem (chưa đăng nhập gì)
goc = dung_canh()
lan0 = Modem.lan
do = json.loads(K.tx_do(WAN, nk1.append))
print("   MÀN HÌNH CHỈ CÓ MODEM:", do.get("cau"))
kt(f"M2: điểm chỉ mở trang modem → app nói thấy modem và MỜI nhập tài khoản modem để tự mở cổng (không còn câu 'cần người tại chỗ') — co_modem={do.get('co_modem')}",
   do.get("co_modem") is True and do.get("phien") and not do.get("cam") and "tài khoản modem" in do.get("cau", "") and "tại chỗ" not in do.get("cau", ""))
kt(f"M2: bước dò không đăng nhập modem lần nào (vẫn {lan0} lần)", Modem.lan == lan0)
phien = do["phien"]

# ---------------- M3 sai mật khẩu modem
tra = json.loads(K.tx_modem_vao(phien, "admin", "SaiHoanToan#1", nk1.append))
print("   MÀN HÌNH SAI MK MODEM:", tra.get("cau"))
kt(f"M3: sai mật khẩu modem → dừng sau ĐÚNG 1 lần thử ({Modem.lan - lan0} lần), chưa đổi gì trên modem — {tra.get('dung')}",
   tra.get("ok") is False and tra.get("dung") == "sai_pass_modem" and Modem.lan - lan0 == 1 and Modem.nat == [] and "SaiHoanToan#1" not in json.dumps(tra, ensure_ascii=False))

# ---------------- M4 đúng mật khẩu, modem KHÔNG cho đọc danh sách máy (đúng hiện trạng: chưa có mẫu lệnh này của VNPT)
Modem.sai = 0
tra = json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
print("   MÀN HÌNH VÀO MODEM:", tra.get("cau"), "· gợi ý:", [g.get("nhan") for g in tra.get("may", [])])
kt(f"M4: đúng tài khoản → vào được modem, đọc được luật đang có ({tra.get('luat')}), chưa thêm gì", tra.get("ok") is True and tra.get("luat") == [] and Modem.nat == [])
kt("M4: modem không cho danh sách máy → app không bịa: đưa gợi ý theo dải mạng của modem (đều KHÔNG tick sẵn) và cho nhập IP cam",
   tra.get("doc_duoc_may") is False and tra.get("may") and all(not g.get("tick") for g in tra["may"]) and all(g["ip"].startswith("127.0.8.") for g in tra["may"]))

# ---------------- M5 mở cổng qua modem → cam lên từ ngoài → cài cam trọn đường
del nk1[:]
mo = json.loads(K.tx_modem_mo(phien, json.dumps([CAM_LAN]), nk1.append))
print("   NHẬT KÝ MỞ CỔNG:\n   " + "\n   ".join(nk1))
print("   MÀN HÌNH SAU MỞ CỔNG:", mo.get("cau"), "·", [c.get("nhan") for c in mo.get("cam", [])])
kt(f"M5: app tự thêm 2 luật trên modem (web → cam:80, hình → cam:554) và ĐỌC LẠI thấy đủ — {Modem.nat}",
   len(Modem.nat) == 2 and any(d.split("|")[4] == "80" and d.split("|")[6] == CAM_LAN for d in Modem.nat) and any(d.split("|")[4] == "554" for d in Modem.nat)
   and len(mo.get("luat_them") or []) == 2 and all(x.get("doc_lai") for x in mo["luat_them"]))
kt("M5: cổng web ngoài KHÔNG trùng cổng trang modem (80) — lấy 8080", any(d.split("|")[1] == "8080" for d in Modem.nat) and not any(d.split("|")[1] == "80" for d in Modem.nat))
kt(f"M5: sau khi mở, dò lại từ ngoài THẤY cam ở cổng 8080 → cho đi tiếp bước xác nhận cam — {mo.get('cam')}",
   mo.get("co_cua") is True and [c["port"] for c in mo.get("cam", [])] == [8080])
kt("M5: nhật ký mở cổng không chứa mật khẩu modem", MK_MODEM not in "\n".join(nk1) and MK_MODEM not in json.dumps(mo, ensure_ascii=False))
tra = json.loads(K.tx_ho_tro(phien, json.dumps([8080]), "admin", MK_CAM, DOM, "u", MK_DDNS, nk1.append))
print("   MÀN HÌNH KẾT QUẢ:", tra.get("cau"))
kt(f"M5: đi tiếp cài cam qua cổng vừa mở → ĐẠT: tên miền nhập 1 lần, web + hình vào được từ ngoài, KHÔNG cần người tại chỗ — {tra.get('cam')}",
   tra.get("dat") is True and DDNS_GHI == [DOM] and tra["cam"][0]["web"] and tra["cam"][0]["hinh"] == 554)
kt("M5: cam giữ nguyên IP và cổng trong mạng (không tự cắt đường vừa mở)", (CAM[0].ip, CAM[0].http) == (CAM_LAN, 80) and CAM[0].doi_ip is False)

# ---------------- M9 lưu: tài khoản modem + cam lưu riêng cho điểm; không lưu thì không còn gì
luu = json.loads(K.tx_luu("", "Khách M", "", "Cổng"))
da = K._doc_du_an(luu["ma"]); d = da["diem"][luu["stt"]]
kt("M9: lưu thành điểm → tài khoản modem + cam khách đưa lưu RIÊNG cho điểm, có ghi các luật app đã mở để sau này biết",
   C.cd_diem(d, C.doc_cai_dat())["modem_pw"] == MK_MODEM and C.cd_diem(d, C.doc_cai_dat())["cam_pw"] == MK_CAM and len(da["cai_tu_xa"][luu["stt"]].get("luat") or []) == 2)
goc = dung_canh()
do = json.loads(K.tx_do(WAN, nk1.append)); phien = do["phien"]
json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append)); json.loads(K.tx_modem_mo(phien, json.dumps([CAM_LAN]), nk1.append))
json.loads(K.tx_ho_tro(phien, json.dumps([8080]), "admin", MK_CAM, "", "", "", nk1.append))
K.tx_bo()
con = tim_chuoi(goc, MK_MODEM) + tim_chuoi(goc, MK_CAM)
kt(f"M9: chọn KHÔNG LƯU → máy không còn file nào chứa mật khẩu modem / cam của khách — {con}", con == [])

# ---------------- M6 nhập IP không có cam: không báo đạt, nói thật, nêu luật còn lại
goc = dung_canh()
do = json.loads(K.tx_do(WAN, nk1.append)); phien = do["phien"]
json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
mo = json.loads(K.tx_modem_mo(phien, json.dumps(["127.0.8.77"]), nk1.append))
print("   MÀN HÌNH MỞ NHẦM IP:", mo.get("cau"))
kt("M6: IP nhập vào không có cam → app KHÔNG báo thấy cam, nói rõ đã mở cổng nào tới IP nào mà không thấy cam trả lời, và nêu tên luật còn trên modem",
   mo.get("co_cua") is False and not mo.get("cam") and "127.0.8.77" in mo.get("cau", "") and "cam_77_web" in mo.get("cau", "") and "không thấy cam" in mo.get("cau", ""))

# ---------------- M7 IP sai dải → từ chối trước khi chạm modem
goc = dung_canh()
do = json.loads(K.tx_do(WAN, nk1.append)); phien = do["phien"]
json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
lan1 = Modem.lan
for sai in (["8.8.8.8"], ["127.0.9.13"], ["khong-phai-ip"], [], [WAN]):
    mo = json.loads(K.tx_modem_mo(phien, json.dumps(sai), nk1.append))
    kt(f"M7: IP cam {sai} (ngoài dải mạng của modem / không hợp lệ / chính modem) → từ chối, không đăng nhập, không thêm luật — {mo.get('dung')}",
       mo.get("dung") == "ip_sai" and Modem.nat == [] and Modem.lan == lan1)

# ---------------- M8 modem cho đọc danh sách máy → app tự gợi ý cam
goc = dung_canh()
MAY_NOI["co"] = True
do = json.loads(K.tx_do(WAN, nk1.append)); phien = do["phien"]
tra = json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
print("   DANH SÁCH MÁY:", [(g.get("nhan"), g.get("tick")) for g in tra.get("may", [])])
kt("M8: modem cho danh sách máy → app liệt kê đúng máy thật đang nối, tick sẵn máy giống cam (tên IPC…), không tick điện thoại",
   tra.get("doc_duoc_may") is True and [(g["ip"], g["tick"]) for g in tra["may"]] == [(CAM_LAN, True), ("127.0.8.5", False)])
MAY_NOI["co"] = False

# ---------------- M10 cổng ngoài 8080 đã có luật khác → lấy cổng trống kế (8081), không ghi đè
goc = dung_canh(luat_san=("cu_khac|8080|8080|TCP|8080|8080|127.0.8.50|veip0.11",))
do = json.loads(K.tx_do(WAN, nk1.append)); phien = do["phien"]
tra = json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
kt(f"M10: (chuẩn bị) modem đang có sẵn 1 luật 8080 → máy khác — {tra.get('luat')}", [8080, "127.0.8.50"] in [list(x) for x in tra.get("luat") or []])
mo = json.loads(K.tx_modem_mo(phien, json.dumps([CAM_LAN]), nk1.append))
kt(f"M10: cổng 8080 đã có chủ → app lấy 8081 cho cam, luật cũ giữ nguyên — {[d.split('|')[1] + '→' + d.split('|')[6] for d in Modem.nat]}",
   Modem.nat[0].startswith("cu_khac|8080|") and any(d.split("|")[1] == "8081" and d.split("|")[6] == CAM_LAN for d in Modem.nat) and [c["port"] for c in mo.get("cam", [])] == [8081])
K.tx_bo()

# ---------------- M11 chung khoá một-lượt
goc = dung_canh()
K._ghi_du_an("tt2", {"ten": "Thử", "diem": {"44": {"ten": "TT44", "so": 1, "domain": "x.ddns.net", "u": "u", "p": "p"}}})
do = json.loads(K.tx_do(WAN, nk1.append)); phien = do["phien"]
goc_chay = C.chay; C.chay = lambda *a, **k: time.sleep(1.2)
th = threading.Thread(target=lambda: K.chay("tt2", "44", "", "", lambda s: None, "bấm Cài điểm này")); th.start(); time.sleep(0.3)
lan1 = Modem.lan
tra = json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
th.join(); C.chay = goc_chay
kt(f"M11: đang cài một điểm tại chỗ → không đăng nhập modem từ xa chồng lên, báo một câu — {tra.get('dung')}", tra.get("dung") == "ban" and Modem.lan == lan1)

# ============================================================================================================================
# SOÁT Ở VAI NGƯỜI VẬN HÀNH (anh Huan dặn 12/12 19:18: thử như người thiết kế / vận hành hệ thống để chạm lỗi thực tế, không chờ lỗi tới mới sửa)
#   M12 thay modem xong mất luật: cam vẫn ở IP .200, web 8080 theo quy ước CamLink → luật phải trỏ đúng cổng 8080 của cam, không phải 80
#   M13 cam dùng cổng web khác 80 → người dùng nhập "IP:cổng"
#   M14 modem đang có người khác đăng nhập / đang khoá → nói đúng lý do, không bảo "hỏi lại mật khẩu"
#   M15 nhà mạng chặn cổng 554 → app tự mở cổng hình khác rồi mới đi tiếp, nói rõ luật 554 còn lại
#   M16 người dùng đang ở chính mạng của điểm → nói đúng (dùng Cài điểm này / tắt WiFi), không đổ cho modem
#   M17 IP cam do modem cấp tự động → nhắc sẽ đổi; cam theo quy ước IP tĩnh thì không nhắc
#   M18 điểm đã thấy 1 cam, còn cam nữa chưa mở cổng → mở thêm qua modem, cam cũ giữ nguyên
#   M19 tên luật theo số cuối IP cam (không trùng nhau, người vận hành đọc là hiểu)
#   M20 các luật đã thêm được ghi ra file nhật ký (app bị tắt giữa chừng vẫn còn ghi chép), không lộ mật khẩu
#   M21 đường cũ (chọn điểm trong dự án) gặp điểm chỉ có modem → chỉ sang đường tài khoản modem, không còn nói "bản này chưa làm được"

# ---------------- M12 + M19
goc = dung_canh(cams=[("127.0.8.200", 8080)])
do = json.loads(K.tx_do(WAN, nk1.append)); phien = do["phien"]
tra = json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
mo = json.loads(K.tx_modem_mo(phien, json.dumps(["127.0.8.200"]), nk1.append))
print("   THAY MODEM — LUẬT:", Modem.nat, "·", mo.get("cau"))
kt("M12: cam ở IP quy ước .200 (đã cài bằng CamLink, modem vừa thay) → luật trỏ đúng cổng web 8080 và hình 554 của cam, cổng ngoài = cổng trong như lúc cài",
   any(d.split("|")[1] == "8080" and d.split("|")[4] == "8080" and d.split("|")[6] == "127.0.8.200" for d in Modem.nat) and [c["port"] for c in mo.get("cam", [])] == [8080])
kt(f"M19: tên luật theo số cuối IP cam — {[d.split('|')[0] for d in Modem.nat]}", sorted(d.split("|")[0] for d in Modem.nat) == ["cam_200_rtsp", "cam_200_web"])
kt("M17: cam theo quy ước (IP tĩnh do CamLink đặt) → không nhắc chuyện IP đổi", "có thể đổi" not in mo.get("cau", ""))
K.tx_bo()

# ---------------- M13
goc = dung_canh(cams=[(CAM_LAN, 8088)])
do = json.loads(K.tx_do(WAN, nk1.append)); phien = do["phien"]
json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
mo = json.loads(K.tx_modem_mo(phien, json.dumps([CAM_LAN + ":8088"]), nk1.append))
kt(f"M13: nhập 'IP:cổng' cho cam dùng cổng web 8088 → luật trỏ đúng {CAM_LAN}:8088, từ ngoài thấy cam — {Modem.nat[:1]}",
   any(d.split("|")[4] == "8088" and d.split("|")[6] == CAM_LAN for d in Modem.nat) and len(mo.get("cam", [])) == 1)
kt("M17: cam ở IP do modem cấp tự động → có câu nhắc IP này có thể đổi và cách giữ (đặt IP tĩnh / gán cố định trên modem)", "có thể đổi" in mo.get("cau", "") and "cố định" in mo.get("cau", ""))
K.tx_bo()

# ---------------- M14
goc = dung_canh()
do = json.loads(K.tx_do(WAN, nk1.append)); phien = do["phien"]
TINH["noi_khac"] = True
tra = json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
print("   MÀN HÌNH NƠI KHÁC ĐANG ĐĂNG NHẬP:", tra.get("cau"))
kt(f"M14: modem đang có người khác đăng nhập → báo đúng lý do, bảo đăng xuất ở nơi đó; KHÔNG bảo 'hỏi lại mật khẩu' — {tra.get('dung')}",
   tra.get("dung") == "noi_khac" and "nơi khác" in tra.get("cau", "") and "Hỏi lại khách" not in tra.get("cau", ""))
TINH["noi_khac"] = False
Modem.khoa = True
tra = json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
print("   MÀN HÌNH MODEM ĐANG KHOÁ:", tra.get("cau"))
kt(f"M14: modem đang tự khoá (đã sai 3 lần trước đó) → báo đang khoá, chờ hết khoá rồi thử; không mời nhập lại ngay — {tra.get('dung')}",
   tra.get("dung") == "khoa" and "khoá" in tra.get("cau", "") and "chờ" in tra.get("cau", "").lower())
Modem.khoa = False; Modem.sai = 0

# ---------------- M15
goc = dung_canh()
CHAN_NGOAI.add(554)
do = json.loads(K.tx_do(WAN, nk1.append)); phien = do["phien"]
json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
mo = json.loads(K.tx_modem_mo(phien, json.dumps([CAM_LAN]), nk1.append))
print("   NHÀ MẠNG CHẶN 554 — LUẬT:", [d.split("|")[0] + ":" + d.split("|")[1] for d in Modem.nat], "·", mo.get("cau"))
kt("M15: cổng hình 554 có luật nhưng từ ngoài không thông → app tự mở thêm cổng hình 5541 tới cam và nói rõ (554 có thể bị nhà mạng chặn, luật 554 còn trên modem)",
   any(d.split("|")[1] == "5541" and d.split("|")[4] == "554" for d in Modem.nat) and "554" in mo.get("cau", "") and "chặn" in mo.get("cau", ""))
tra = json.loads(K.tx_ho_tro(phien, json.dumps([8080]), "admin", MK_CAM, "", "", "", nk1.append))
kt(f"M15: đi tiếp → hình lên qua cổng 5541, lượt đạt — {tra.get('cam')}", tra.get("dat") is True and tra["cam"][0]["hinh"] == 5541)
K.tx_bo()

# ---------------- M16
goc = dung_canh()
goc_ip = C.hoi_ip_ngoai
C.hoi_ip_ngoai = lambda: "127.0.9.77"
do = json.loads(K.tx_do("127.0.9.77", nk1.append))
print("   MÀN HÌNH ĐANG Ở TẠI ĐIỂM:", do.get("cau"))
kt("M16: địa chỉ nhập trùng IP công khai của chính mạng điện thoại đang dùng → nói đang ở trong mạng của điểm: dùng 'Cài điểm này' hoặc tắt WiFi sang 4G rồi dò lại",
   do.get("dung") == "cung_mang" and "Cài điểm này" in do.get("cau", "") and "4G" in do.get("cau", ""))
C.hoi_ip_ngoai = goc_ip

# ---------------- M18
goc = dung_canh(cams=[(CAM_LAN, 80), ("127.0.8.14", 80)],
                luat_san=(f"cam_13_web|8080|8080|TCP|80|80|{CAM_LAN}|veip0.11", f"cam_13_rtsp|554|554|TCP|554|554|{CAM_LAN}|veip0.11"))
time.sleep(0.4)
do = json.loads(K.tx_do(WAN, nk1.append)); phien = do["phien"]
kt(f"M18: điểm đã có 1 cam mở cổng + trang modem → màn dò báo cả hai, cho phép mở thêm cam qua modem — cam {[c['port'] for c in do.get('cam', [])]} · mo_them={do.get('mo_them')}",
   [c["port"] for c in do.get("cam", [])] == [8080] and do.get("mo_them") is True)
tra = json.loads(K.tx_modem_vao(phien, "admin", MK_MODEM, nk1.append))
mo = json.loads(K.tx_modem_mo(phien, json.dumps(["127.0.8.14"]), nk1.append))
kt(f"M18: mở thêm cam .14 → lấy cổng 8081 / 5541, luật của cam cũ giữ nguyên, từ ngoài thấy đủ 2 cam — {[d.split('|')[1] + '→' + d.split('|')[6][-3:] for d in Modem.nat]}",
   Modem.nat[0].startswith("cam_13_web|8080|") and any(d.split("|")[1] == "8081" and d.split("|")[6] == "127.0.8.14" for d in Modem.nat)
   and any(d.split("|")[1] == "5541" and d.split("|")[6] == "127.0.8.14" for d in Modem.nat) and [c["port"] for c in mo.get("cam", [])] == [8080, 8081])

# ---------------- M20
tep = [f for f in os.listdir(os.path.join(K.GOC, "ketqua")) if "modem" in f]
nd = open(os.path.join(K.GOC, "ketqua", tep[0]), encoding="utf-8").read() if tep else ""
kt(f"M20: các luật vừa thêm được ghi ra file nhật ký ngay (app bị tắt giữa chừng vẫn còn ghi chép), không có mật khẩu modem — {tep}",
   bool(tep) and "cam_14_web" in nd and "8081" in nd and MK_MODEM not in nd)
K.tx_bo()

# ---------------- M21
goc = dung_canh()
C.PHU_LY["44"].update(domain="x.ddns.net", so=1)
del nk[:]
kq = X.cai(C.PHU_LY, "44", WAN, "admin", MK_CAM, nk.append, _phan_giai=lambda d: WAN, _ngu=lambda s: None, cho_dns=10)
print("   ĐƯỜNG CŨ GẶP ĐIỂM CHỈ CÓ MODEM:", kq.get("cau"))
kt("M21: đường cũ gặp điểm chỉ có trang modem → chỉ sang 'Cài từ xa → nhập địa chỉ' để vào bằng tài khoản modem; không còn câu 'Bản này chưa cài cam qua cửa modem'",
   kq.get("dung") == "chi_modem" and "tài khoản modem" in kq.get("cau", "") and "Bản này chưa" not in kq.get("cau", ""))

print(f"\nKẾT QUẢ: {G.dat} mục đạt — thu_tuxa_modem · modem giả dựng từ mẫu VNPT AX3000 Tà Lài; modem thật qua WAN và lệnh đọc danh sách máy: chưa thử trên thiết bị thật")
