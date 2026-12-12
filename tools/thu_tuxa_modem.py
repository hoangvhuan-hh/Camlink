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
            if ngoai not in CHUYEN:
                sk = socket.socket(); sk.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                    sk.bind((WAN, ngoai)); sk.listen(16)
                except OSError:
                    continue
                CHUYEN[ngoai] = (sk, ip, trong)
                threading.Thread(target=_nghe, args=(sk, ip, trong), daemon=True).start()
        for ngoai in [p for p in CHUYEN if not any(int(d.split("|")[1]) == p for d in Modem.nat)]:
            CHUYEN.pop(ngoai)[0].close()
        time.sleep(0.05)


threading.Thread(target=_bo_nat, daemon=True).start()
C.nen_tang = lambda ip, port: "oryza" if ip == WAN and port in CHUYEN and any(c.ip == CHUYEN[port][1] and c.http == CHUYEN[port][2] for c in CAM) else "khac"
RS = []
MAY_NOI = {"co": False}             # M8: modem có cho đọc danh sách máy không
_post_goc = G.HM.do_POST


def _post(self):
    if self.path.endswith("dhcpinfo.json") and MAY_NOI["co"]:
        n = int(self.headers.get("Content-Length") or 0); than = self.rfile.read(n).decode("latin-1")
        if "sessionKey=777" not in than:
            return self.tra('{"status":"fail authen"}')
        return self.tra(json.dumps({"dhcpLeases": f"IPC-Oryza/a4:14:37:0b:22:c1/{CAM_LAN}/86000|Galaxy-A54/5c:e9:1e:aa:bb:01/127.0.8.5/3000"}))
    return _post_goc(self)


G.HM.do_POST = _post


def dung_canh(luat_san=()):
    for sk in RS:
        try: sk.shutdown(socket.SHUT_RDWR)
        except OSError: pass
        sk.close()
    del RS[:]
    time.sleep(0.2)
    for c in CAM: c.tat()
    del CAM[:]
    lam_moi(Cam("cam1", CAM_LAN, MK_CAM, http=80, rtsp=5599), so=1)      # 5599: cổng hình thật của cam giả do bộ trả lời RTSP bên dưới giữ ở 554
    Modem.pw = MK_MODEM
    Modem.nat.extend(luat_san)
    sk = socket.socket(); sk.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); sk.bind((CAM_LAN, 554)); sk.listen(8)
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
   mo.get("co_cua") is False and not mo.get("cam") and "127.0.8.77" in mo.get("cau", "") and "cam_1_web" in mo.get("cau", "") and "không thấy cam" in mo.get("cau", ""))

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

print(f"\nKẾT QUẢ: {G.dat} mục đạt — thu_tuxa_modem · modem giả dựng từ mẫu VNPT AX3000 Tà Lài; modem thật qua WAN và lệnh đọc danh sách máy: chưa thử trên thiết bị thật")
