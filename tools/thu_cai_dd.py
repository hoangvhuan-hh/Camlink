# CÀI TỰ ĐỘNG — dự án một địa điểm (GĐ1). Anh Huan chốt 09/12/2026:
#   "lỗi là lỗi chỗ vào modem và wifi thôi: dừng để hỏi, không âm thầm; còn lại lỗi cam nào thì bỏ qua, chạy ngầm vòng 2;
#    hệ thống phải hoàn toàn tự động, chỉ cần check đồng ý là app tự chạy".
# Bài này thử BỘ ĐIỀU PHỐI camlink_diadiem.cai() trên một mạng giả trong bộ nhớ (TrinhGia) — phần nói chuyện với thiết bị thật thử ở thu_daughi_ghi.py.
#  C1  không có WiFi điểm → dừng "wifi", chưa đụng thiết bị nào
#  C2  sai mật khẩu modem → dừng "modem", chưa đổi gì trên cam; nhập lại đúng → chạy trọn
#  C3  15 cam (12 PoE + 3 LAN: 1 chưa kích hoạt, 1 sai mật khẩu, 1 ok) → KHÔNG dừng; kích hoạt, đổi IP, thêm kênh, mở cổng, kiểm ngoài;
#      cam sai mật khẩu để vòng 2; vòng 2 thử mật khẩu khác đúng → cam đó lên
#  C4  4 cam mới trùng IP xuất xưởng → lần lượt từng con, mỗi con 1 IP riêng, đủ 4
#  C5  cam chưa cắm lúc quét, cắm sau → vòng 2 tự tìm thấy, cấp IP + kênh kế tiếp
#  C6  cam hỏng hẳn (sai mật khẩu mãi) → kết thúc vẫn "xong", ghi rõ cam đó chưa được, không hỏi
#  C7  chạy lại lần 2 trên hệ đã xong → không đổi IP, không thêm kênh lần nữa
#  C8  loại C (cam lẻ, không đầu ghi): mỗi cam 2 luật modem, tên miền đặt trên cam đầu
import os, sys, copy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_diadiem as D

hong = []
def kt(t, dk, them=""):
    print(("✓ " if dk else "✖ TRƯỢT: ") + t + (f" — {them}" if them and not dk else ""))
    if not dk:
        hong.append(t)


class TrinhGia:
    """Mạng giả: cam = dict(ip, pw, kich_hoat, co_mat); đầu ghi = dict(ip, kenh{số: ip}); modem = dict(pw, luat[])."""

    def __init__(self, cam, dg=None, modem_pw="mk_modem", wifi=True):
        self.cam, self.dg, self.modem_pw, self.wifi = cam, dg, modem_pw, wifi
        self.luat, self.ddns, self.nk = [], None, []

    def _o(self, ip):
        return [c for c in self.cam if c["ip"] == ip and c.get("co_mat", True)]

    def wifi_ok(self, gw):
        return self.wifi

    def modem_vao(self, gw, user, pw, log):
        return ({"ok": True}, "") if pw == self.modem_pw else (None, "Sai user hoặc mật khẩu modem")

    def cam_trang_thai(self, ip, port, user, ds_pw):
        o = self._o(ip)
        if not o:
            return "khong_thay", None
        c = o[0]
        if not c.get("kich_hoat", True):
            return "chua_kich_hoat", None
        for p in ds_pw:
            if p == c["pw"]:
                return "ok", p
        return "sai_mk", None

    def cam_kich_hoat(self, ip, port, pw, hang):
        c = self._o(ip)[0]; c["kich_hoat"], c["pw"] = True, pw; self.nk.append(("kich_hoat", ip)); return True

    def cam_dat_ip(self, ip, port, user, pw, ip_moi):
        c = self._o(ip)[0]; c["ip"] = ip_moi; self.nk.append(("dat_ip", ip, ip_moi)); return True

    def dg_dat_ip(self, d, user, pw, ip_moi):
        self.dg["ip"] = ip_moi; self.nk.append(("dg_ip", ip_moi)); return True

    def dg_them_kenh(self, d_ip, d_port, user, pw, kenh, cam_ip, cam_user, cam_pw, hang):
        self.dg["kenh"][kenh] = cam_ip; self.nk.append(("them_kenh", kenh, cam_ip)); return True

    def dat_ddns(self, loai, ip, port, user, pw, hang, dom, du, dp):
        self.ddns = (loai, ip, dom); return True

    def modem_mo(self, m, luat, log):
        for l in luat:
            if l["ngoai"] not in [x["ngoai"] for x in self.luat]:
                self.luat.append(l)
        return len(luat)

    def kiem_ngoai(self, dom, luat, log):
        return {l["ngoai"]: any(x["ngoai"] == l["ngoai"] for x in self.luat) for l in luat}

    def kenh_len(self, dom, rtsp_ngoai, kenh, user, pw):
        ip = self.dg["kenh"].get(kenh)
        if str(ip).startswith("poe"):
            return True
        return bool(ip and self._o(ip) and self._o(ip)[0].get("kich_hoat", True))

    def cam_len(self, dom, rtsp_ngoai, user, pw):
        l = [x for x in self.luat if x["ngoai"] == rtsp_ngoai]
        return bool(l and self._o(l[0]["trong_ip"]))

    def quet_moi(self, da_biet, user, pw):
        return [{"id": "moi_" + c["ip"], "ip": c["ip"], "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok"}
                for c in self.cam if c.get("co_mat", True) and c["ip"] not in da_biet]


TK = {"cam_user": "admin", "cam_pw": "mk_cam", "modem_user": "admin", "modem_pw": "mk_modem", "domain": "xuong.ddns.net", "ddns_u": "u", "ddns_p": "p", "mk_them": []}
MODEM = {"ip": "192.168.1.1", "dhcp": [2, 150]}


def dung_15():
    cam = [{"ip": "192.168.1.108", "pw": "", "kich_hoat": False}, {"ip": "192.168.1.65", "pw": "mk_rieng"}, {"ip": "192.168.1.120", "pw": "mk_cam"}]
    dg = {"ip": "192.168.1.64", "kenh": {i: f"poe{i}" for i in range(1, 13)}}
    tb = {"modem": MODEM, "sau_dau_ghi": 12,
          "dau_ghi": [{"id": "dg", "ip": "192.168.1.64", "http": 80, "rtsp": 554, "hang": "hik", "kenh_tong": 16, "kenh_dung": 12, "kenh_cua": {}}],
          "cam": [{"id": "c1", "ip": "192.168.1.108", "http": 80, "rtsp": 554, "hang": "dahua", "trang_thai": "chua_kich_hoat"},
                  {"id": "c2", "ip": "192.168.1.65", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "sai_mk"},
                  {"id": "c3", "ip": "192.168.1.120", "http": 80, "rtsp": 554, "hang": "onvif", "trang_thai": "ok"}]}
    return TrinhGia(cam, dg), tb


ngu = lambda s: None
# ---- C1
t, tb = dung_15(); t.wifi = False
pa = D.lap_phuong_an(tb, {"che_do": "qua_dau_ghi"})
kq = D.cai(tb, pa, TK, t, lambda s: None, ngu=ngu)
kt("C1: không WiFi → dừng 'wifi', chưa đụng gì", kq["dung"] == "wifi" and not t.nk, str(kq.get("dung")))
# ---- C2
t, tb = dung_15(); pa = D.lap_phuong_an(tb, {"che_do": "qua_dau_ghi"})
kq = D.cai(tb, pa, dict(TK, modem_pw="SAI"), t, lambda s: None, ngu=ngu)
kt("C2: sai mật khẩu modem → dừng 'modem', chưa đổi gì trên cam", kq["dung"] == "modem" and not t.nk and "mật khẩu modem" in kq.get("cau", ""), str(kq))
# ---- C3
nk = []
kq = D.cai(tb, pa, dict(TK, mk_them=["mk_rieng"]), t, nk.append, ngu=ngu)
c = kq["cam"]
kt("C2→C3: nhập đúng mật khẩu modem → chạy trọn, không dừng", kq["dung"] is None, str(kq.get("dung")))
kt("C3: cam chưa kích hoạt được kích hoạt + lên", c["c1"]["tt"] == "ok" and ("kich_hoat", "192.168.1.108") in t.nk, str(c["c1"]))
kt("C3: cam sai mật khẩu → vòng 2 thử mật khẩu khác → lên", c["c2"]["tt"] == "ok" and c["c2"].get("vong") == 2, str(c["c2"]))
kt("C3: đầu ghi đổi IP tĩnh + 3 cam vào kênh 13–15", t.dg["ip"] == pa["dau_ghi"][0]["ip_moi"] and sorted(k for k in t.dg["kenh"] if k > 12) == [13, 14, 15], str(t.dg))
kt("C3: tên miền đặt trên đầu ghi, mở đủ 3 cổng, kiểm ngoài đạt", t.ddns and t.ddns[0] == "dau_ghi" and len(t.luat) == 3 and kq["ngoai_ok"], str((t.ddns, len(t.luat), kq.get("ngoai_ok"))))
kt("C3: tổng kết 15/15 lên hình", kq["len_hinh"] == 15 and kq["tong"] == 15, f"{kq.get('len_hinh')}/{kq.get('tong')}")
# ---- C7 chạy lại
truoc = len(t.nk)
tb2 = copy.deepcopy(tb)
for x, ip in zip(tb2["cam"], [c["c1"]["ip"], c["c2"]["ip"], c["c3"]["ip"]]):
    x["ip"], x["trang_thai"], x["tinh"] = ip, "ok", True
tb2["dau_ghi"][0].update(ip=t.dg["ip"], tinh=True, kenh_dung=15, kenh_cua={ip: k for k, ip in t.dg["kenh"].items() if k > 12})
pa2 = D.lap_phuong_an(tb2, {"che_do": "qua_dau_ghi"})
kq2 = D.cai(tb2, pa2, dict(TK, mk_them=["mk_rieng"]), t, lambda s: None, ngu=ngu)
kt("C7: chạy lại trên hệ đã xong → không đổi IP, không thêm kênh", len(t.nk) == truoc and kq2["len_hinh"] == 15, str(t.nk[truoc:]))

# ---- C4: 4 cam trùng IP xuất xưởng
cam = [{"ip": "192.168.1.64", "pw": "mk_cam"} for _ in range(4)]
dg = {"ip": "192.168.1.250", "kenh": {}}
tb = {"modem": MODEM, "sau_dau_ghi": 0, "dau_ghi": [{"id": "dg", "ip": "192.168.1.250", "http": 80, "rtsp": 554, "hang": "hik", "kenh_tong": 8, "kenh_dung": 0, "kenh_cua": {}}],
      "cam": [{"id": f"k{i}", "ip": "192.168.1.64", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok"} for i in range(4)]}
t = TrinhGia(cam, dg); pa = D.lap_phuong_an(tb, {"che_do": "qua_dau_ghi"})
kq = D.cai(tb, pa, TK, t, lambda s: None, ngu=ngu)
kt("C4: 4 cam trùng IP → 4 IP riêng, 4 kênh, 4/4 lên", len({x["ip"] for x in cam}) == 4 and len(t.dg["kenh"]) == 4 and kq["len_hinh"] == 4, str([x["ip"] for x in cam]))

# ---- C5 + C6: cam cắm sau + cam hỏng hẳn
cam = [{"ip": "192.168.1.120", "pw": "mk_cam"}, {"ip": "192.168.1.121", "pw": "khong_ai_biet"}, {"ip": "192.168.1.130", "pw": "mk_cam", "co_mat": False}]
dg = {"ip": "192.168.1.250", "kenh": {}}
tb = {"modem": MODEM, "sau_dau_ghi": 0, "dau_ghi": [{"id": "dg", "ip": "192.168.1.250", "http": 80, "rtsp": 554, "hang": "hik", "kenh_tong": 8, "kenh_dung": 0, "kenh_cua": {}}],
      "cam": [{"id": "a", "ip": "192.168.1.120", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok"},
              {"id": "b", "ip": "192.168.1.121", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "sai_mk"}]}
t = TrinhGia(cam, dg); pa = D.lap_phuong_an(tb, {"che_do": "qua_dau_ghi", "so_du_kien": 3})
dem = [0]
def ngu_cam_sau(s):
    dem[0] += 1
    cam[2]["co_mat"] = True          # thợ cắm cam thứ 3 trong lúc app chờ vòng 2
kq = D.cai(tb, pa, TK, t, lambda s: None, ngu=ngu_cam_sau)
moi = [v for k, v in kq["cam"].items() if k.startswith("moi_")]
kt("C5: cam cắm sau → vòng 2 tự tìm, cấp IP + kênh, lên hình", len(moi) == 1 and moi[0]["tt"] == "ok" and moi[0]["kenh"] == 3 and cam[2]["ip"] == moi[0]["ip"], str(moi))
kt("C6: cam sai mật khẩu mãi → vẫn xong (không dừng), ghi rõ 'sai_mk'", kq["dung"] is None and kq["cam"]["b"]["tt"] == "sai_mk" and kq["len_hinh"] == 2 and kq["tong"] == 3,
   str((kq["dung"], kq["cam"]["b"], kq["len_hinh"], kq["tong"])))

# ---- C8: loại C
cam = [{"ip": "192.168.1.108", "pw": "mk_cam"} for _ in range(3)]
tb = {"modem": MODEM, "sau_dau_ghi": 0, "dau_ghi": [], "cam": [{"id": f"l{i}", "ip": "192.168.1.108", "http": 80, "rtsp": 554, "hang": "dahua", "trang_thai": "ok"} for i in range(3)]}
t = TrinhGia(cam, None); pa = D.lap_phuong_an(tb, {"che_do": "tung_cam"})
kq = D.cai(tb, pa, TK, t, lambda s: None, ngu=ngu)
kt("C8: cam lẻ → 6 luật modem, tên miền trên cam, 3/3 lên", len(t.luat) == 6 and t.ddns and t.ddns[0] == "cam" and kq["len_hinh"] == 3, str((len(t.luat), t.ddns, kq.get("len_hinh"))))

if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Cài tự động một địa điểm: đạt")
