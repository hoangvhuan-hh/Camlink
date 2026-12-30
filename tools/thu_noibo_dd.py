# 30/12/2026 — anh Huan chốt 7 tiêu chí cho "cài qua đầu ghi" (khách hỏi 100 cam, không Internet, đầu ghi Dahua và Hikvision):
#  1 chạy được khi không có Internet và không có modem (chỉ đầu ghi + switch)
#  2 tìm hết cam trong mạng, cam trùng IP xuất xưởng được đặt IP riêng từng con
#  3 mỗi cam vào một kênh TRỐNG của đầu ghi Hik / Dahua; đọc lại đầu ghi xác nhận kênh có hình rồi mới ghi ✔
#  4 kênh đang có cam thì giữ nguyên, không ghi đè
#  5 cam không làm được thì không dừng cả lượt, cuối lượt liệt kê từng con kèm lý do
#  6 có thanh % và xuất danh sách: kênh, IP, model, số seri
#  7 luồng cài điểm ngoài đường (loại A) không đổi gì — canh ở thu_giu_loai_a; ở đây canh thêm: chế độ có modem của một địa điểm vẫn như cũ
# Đầu ghi Hik giả: gialap_daughi (theo dạng 6 đời thật). Đầu ghi Dahua giả: gialap_dahua (theo tài liệu HTTP API 3.26, CHƯA phải mẫu thật).
import os, sys, json, shutil, time
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import gialap_daughi as GD, gialap_dahua as GH
import camlink_diadiem as D, camlink_daughi as DG, camlink_core as K

G = os.path.join(__import__("tempfile").gettempdir(), "camlink_thu", "noibo"); shutil.rmtree(G, True); os.makedirs(G)
K.khoi_tao(G)
hong = []
dat = 0
def kt(t, dk, them=""):
    global dat
    print(("✓ " if dk else "✖ TRƯỢT: ") + t + (f" — {them}" if them and not dk else ""))
    if dk:
        dat += 1
    else:
        hong.append(t)


class MangGia:
    """Mạng nội bộ giả KHÔNG modem: cam = dict(ip, pw, co_mat, hinh); đầu ghi = dict(ip, tong, kenh{số: ip}). Gọi tới modem / tên miền / Internet là hỏng bài."""

    def __init__(self, cam, dg=None):
        self.cam, self.dg, self.nk, self.cam_modem = cam, dg, [], []

    def _o(self, ip):
        return [c for c in self.cam if c["ip"] == ip and c.get("co_mat", True)]

    def wifi_ok(self, gw):
        return False                                    # không có modem nào trả lời

    def modem_vao(self, *a):
        self.cam_modem.append("modem_vao"); return None, "không có modem"

    def modem_mo(self, *a):
        self.cam_modem.append("modem_mo"); return 0

    def kiem_ngoai(self, *a):
        self.cam_modem.append("kiem_ngoai"); return {}

    def dat_ddns(self, *a):
        self.cam_modem.append("dat_ddns"); return True

    def cam_trang_thai(self, ip, port, user, ds_pw):
        o = self._o(ip)
        if not o:
            return "khong_thay", None
        if not o[0].get("kich_hoat", True):
            return "chua_kich_hoat", None
        return ("ok", o[0]["pw"]) if o[0]["pw"] in ds_pw else ("sai_mk", None)

    def cam_kich_hoat(self, ip, port, pw, hang):
        return False                                    # đợt này chưa kích hoạt Hik / Dahua

    def cam_dat_ip(self, ip, port, user, pw, ip_moi):
        self._o(ip)[0]["ip"] = ip_moi; self.nk.append(("dat_ip", ip, ip_moi)); return True

    def dg_dat_ip(self, d, user, pw, ip_moi):
        self.nk.append(("dg_ip", ip_moi)); self.dg["ip"] = ip_moi; return True

    def dg_them_kenh(self, d_ip, d_port, user, pw, kenh, cam_ip, cam_user, cam_pw, hang):
        k = self.dg["kenh"]
        if k.get(kenh) not in (None, cam_ip):           # kênh đã có cam khác: trình thật tự lấy kênh trống và trả số kênh thật
            kenh = next(i for i in range(1, self.dg["tong"] + 1) if i not in k)
        k[kenh] = cam_ip; self.nk.append(("them_kenh", kenh, cam_ip)); return kenh

    def kenh_len_noi_bo(self, dg_ip, dg_http, dg_rtsp, kenh, user, pw):
        ip = self.dg["kenh"].get(kenh)
        return bool(dg_ip == self.dg["ip"] and ip and (str(ip).startswith("poe") or (self._o(ip) and self._o(ip)[0].get("hinh", True))))

    def cam_len(self, host, rtsp, user, pw):
        return bool(self._o(host)) and rtsp == 554

    def quet_moi(self, da_biet, user, pw):
        return []


TK = {"cam_user": "admin", "cam_pw": "mk_cam", "modem_user": "admin", "modem_pw": "", "domain": "", "ddns_u": "", "ddns_p": "", "mk_them": []}
ngu = lambda s: None

# ================= 1 · 2 · 3 · 4 · 5: bộ điều phối, không modem
def dung():
    cam = ([{"ip": "192.168.1.64", "pw": "mk_cam"} for _ in range(4)]                       # 4 cam trùng IP xuất xưởng
           + [{"ip": "192.168.1.130", "pw": "mk_cam"}, {"ip": "192.168.1.131", "pw": "mk_khac"}, {"ip": "192.168.1.132", "pw": "mk_cam", "hinh": False}]
           + [{"ip": "192.168.1.20", "pw": "mk_cam"}, {"ip": "192.168.1.21", "pw": "mk_cam"}])      # 2 cam ĐÃ nằm trong kênh 1, 2 của đầu ghi
    dg = {"ip": "192.168.1.10", "tong": 16, "kenh": {1: "192.168.1.20", 2: "192.168.1.21", 5: "192.168.1.99"}}   # kênh 5: cam khác đang chạy, app không thấy trên mạng
    tb = {"modem": {"ip": "192.168.1.1", "dhcp": None, "khong_co": True}, "sau_dau_ghi": 1, "tranh": [77],
          "dau_ghi": [{"id": "dg", "ip": "192.168.1.10", "http": 80, "rtsp": 554, "hang": "hik", "kenh_tong": 16, "kenh_dung": 3,
                       "kenh_cua": {"192.168.1.20": 1, "192.168.1.21": 2}, "kenh_trong": [3, 4] + list(range(6, 17))}],
          "cam": [{"id": f"x{i}", "ip": "192.168.1.64", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok", "model": "DS-2CD1023", "serial": f"SNX{i}"} for i in range(4)]
                 + [{"id": "a", "ip": "192.168.1.130", "http": 80, "rtsp": 554, "hang": "dahua", "trang_thai": "ok", "model": "DH-IPC", "serial": "SNA"},
                    {"id": "b", "ip": "192.168.1.131", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "sai_mk"},
                    {"id": "c", "ip": "192.168.1.132", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok", "model": "DS-2CD", "serial": "SNC"},
                    {"id": "k1", "ip": "192.168.1.20", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok", "model": "DS-2CD", "serial": "SNK1"},
                    {"id": "k2", "ip": "192.168.1.21", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok", "model": "DS-2CD", "serial": "SNK2"}]}
    return MangGia(cam, dg), tb

t, tb = dung()
pa = D.lap_phuong_an(tb, {"che_do": "qua_dau_ghi", "noi_bo": True})
kt("P1: phương án nội bộ — không có luật modem nào, không thu hẹp DHCP", pa.get("noi_bo") is True and pa["modem_luat"] == [] and pa["tom_tat"]["cong_mo"] == 0 and not pa["dhcp_moi"], str(pa.get("modem_luat"))[:120])
kt("P2: đầu ghi giữ nguyên IP (nội bộ không cần đổi)", pa["dau_ghi"][0]["ip_moi"] == "192.168.1.10" and "doi_ip" not in pa["dau_ghi"][0]["viec"], str(pa["dau_ghi"][0]))
kenh_moi = sorted(c["kenh"] for c in pa["cam"] if "them_vao_dau_ghi" in c["viec"])
kt("P3: cam mới chỉ được xếp vào kênh TRỐNG (3, 4, 6, 7…) — không đụng kênh 5 đang có cam", kenh_moi == [3, 4, 6, 7, 8, 9, 10], str(kenh_moi))
kt("P4: IP cấp mới tránh địa chỉ đang có máy khác dùng (.77)", all(D._duoi(c["ip_moi"]) != 77 for c in pa["cam"]) and len({c["ip_moi"] for c in pa["cam"]}) == len(pa["cam"]), str([c["ip_moi"] for c in pa["cam"]]))
nk, td = [], []
kq = D.cai(tb, pa, TK, t, nk.append, tien_do=lambda p, c="": td.append(p), ngu=ngu, v2_lan=1)
kt("N1: không modem, không Internet → KHÔNG dừng ở 'wifi' / 'modem', chạy trọn", kq["dung"] is None and kq.get("noi_bo") is True, str((kq.get("dung"), kq.get("cau"))))
kt("N1: không gọi modem, không đặt tên miền, không kiểm từ ngoài", t.cam_modem == [], str(t.cam_modem))
kt("N2: 4 cam trùng IP xuất xưởng → 4 IP riêng", len({c["ip"] for c in t.cam[:4]}) == 4 and all(c["ip"] != "192.168.1.64" for c in t.cam[:4]), str([c["ip"] for c in t.cam[:4]]))
kt("N3: cam đăng nhập được đều vào kênh trống của đầu ghi", sorted(k for k in t.dg["kenh"] if k not in (1, 2, 5)) == [3, 4, 6, 7, 8, 9] or len([k for k in t.dg["kenh"] if k not in (1, 2, 5)]) == 6, str(t.dg["kenh"]))
kt("N4: kênh 1, 2, 5 đang có cam giữ nguyên", t.dg["kenh"][1] == "192.168.1.20" and t.dg["kenh"][2] == "192.168.1.21" and t.dg["kenh"][5] == "192.168.1.99", str(t.dg["kenh"]))
kt("N4: cam đã ở trong đầu ghi không bị đổi IP, không thêm lại", not [x for x in t.nk if x[-1] in ("192.168.1.20", "192.168.1.21") or x[1] in ("192.168.1.20", "192.168.1.21")], str(t.nk))
kt("N5: cam sai mật khẩu không làm dừng lượt, được liệt kê kèm lý do", kq["chua_duoc"].get("b") == "sai_mk" and kq["cam"]["a"]["tt"] == "ok", str(kq["chua_duoc"]))
kt("N3: cam vào kênh nhưng đầu ghi chưa có hình → KHÔNG tính là lên (không ghi ✔)", kq["cam"]["c"]["tt"] == "ok" and kq["cam"]["c"]["len"] is False and kq["cam"]["a"]["len"] is True, str(kq["cam"]["c"]))
kt("N3: tổng kết đếm đúng số kênh có hình (5 cam mới + 2 cam cũ + 1 cam sau đầu ghi không kiểm được ở đây)", kq["len_hinh"] >= 7 and kq["tong"] == 10, f"{kq.get('len_hinh')}/{kq.get('tong')}")
kt("N3: nhật ký ghi ✔ từng cam kèm số kênh, chỉ cho cam có hình", any("✔" in s and "kênh" in s and kq["cam"]["a"]["ip"] in s for s in nk) and not any("✔" in s and kq["cam"]["c"]["ip"] + " " in s for s in nk), str([s for s in nk if "✔" in s][:4]))
kt("N6: có tiến độ % tăng dần tới 100", td and td[-1] == 100 and td == sorted(td), str(td))

# ---- 100 cam, 1 đầu ghi 128 kênh, 20 cam trùng IP
cam = [{"ip": "192.168.1.64", "pw": "mk_cam"} for _ in range(20)] + [{"ip": f"192.168.1.{100 + i}", "pw": "mk_cam"} for i in range(80)]
dg = {"ip": "192.168.1.10", "tong": 128, "kenh": {}}
tb100 = {"modem": {"ip": "192.168.1.1", "dhcp": None, "khong_co": True}, "sau_dau_ghi": 0,
         "dau_ghi": [{"id": "dg", "ip": "192.168.1.10", "http": 80, "rtsp": 554, "hang": "dahua", "kenh_tong": 128, "kenh_dung": 0, "kenh_cua": {}, "kenh_trong": list(range(1, 129))}],
         "cam": [{"id": f"t{i}", "ip": "192.168.1.64", "http": 80, "rtsp": 554, "hang": "dahua", "trang_thai": "ok"} for i in range(20)]
                + [{"id": f"r{i}", "ip": f"192.168.1.{100 + i}", "http": 80, "rtsp": 554, "hang": "dahua", "trang_thai": "ok"} for i in range(80)]}
t100 = MangGia(cam, dg)
pa100 = D.lap_phuong_an(tb100, {"che_do": "qua_dau_ghi", "noi_bo": True, "so_du_kien": 100})
t0 = time.time()
kq100 = D.cai(tb100, pa100, TK, t100, lambda s: None, ngu=ngu, v2_lan=1)
kt("N7: 100 cam (20 con trùng IP) → 100 IP riêng, 100 kênh, 100/100 có hình trên đầu ghi", len({c["ip"] for c in cam}) == 100 and len(t100.dg["kenh"]) == 100 and kq100["len_hinh"] == 100 and not pa100["loi"],
   f"{len({c['ip'] for c in cam})} IP · {len(t100.dg['kenh'])} kênh · {kq100.get('len_hinh')} lên · {pa100['loi']}")

# ---- chế độ có modem của một địa điểm vẫn như cũ
t, tb = dung()
pa_cu = D.lap_phuong_an(tb, {"che_do": "qua_dau_ghi"})
kq_cu = D.cai(tb, pa_cu, TK, t, lambda s: None, ngu=ngu)
kt("N8: không bật nội bộ mà không thấy modem → vẫn dừng 'wifi' như trước, chưa đụng thiết bị", kq_cu["dung"] == "wifi" and not t.nk and len(pa_cu["modem_luat"]) == 3, str((kq_cu.get("dung"), len(pa_cu["modem_luat"]))))

# ================= 3 · 4: đầu ghi Hik (giả theo dạng thật) — không ghi đè kênh đang có cam
hk = GD.DauGhiGia("DS-7608NI-K2", kenh_ip_toi_da=8, user="admin", pw="Abc@12345",
                  kenh=[{"id": 1, "ten": "c1", "ip": "192.168.1.20"}, {"id": 2, "ten": "c2", "ip": "192.168.1.21"}, {"id": 5, "ten": "c5", "ip": "192.168.1.99"}])
hk.cho_ghi = True; hk.roi = {2}; hk.bat("127.0.7.80", 8080)
h = DG.doc("127.0.7.80", 8080, "admin", "Abc@12345", "192.168.1")
kt("H1: đọc đầu ghi Hik ra danh sách kênh TRỐNG (3, 4, 6, 7, 8)", h and h.get("kenh_trong") == [3, 4, 6, 7, 8], str(h and h.get("kenh_trong")))
r = DG.them_kenh("127.0.7.80", 8080, "admin", "Abc@12345", 5, "192.168.1.201", "admin", "mk_cam", "hik")
co = {k["id"]: k["ip"] for k in hk.kenh}
kt("H2: bảo thêm vào kênh 5 đang có cam khác → app KHÔNG ghi đè, tự lấy kênh trống và trả số kênh thật", co.get(5) == "192.168.1.99" and r == 3 and co.get(3) == "192.168.1.201", f"trả {r} · {co}")
r2 = DG.them_kenh("127.0.7.80", 8080, "admin", "Abc@12345", 7, "192.168.1.201", "admin", "mk_cam", "hik")
kt("H3: cam đã có trong đầu ghi → không thêm lần hai, trả đúng kênh đang giữ", r2 == 3 and sum(1 for k in hk.kenh if k["ip"] == "192.168.1.201") == 1, f"trả {r2}")
noi = DG.kenh_noi("127.0.7.80", 8080, "admin", "Abc@12345")
kt("H4: đọc lại trạng thái kênh từ đầu ghi Hik: kênh 2 đang rớt, kênh 1 và 3 đang nối", noi.get(2) is False and noi.get(1) is True and noi.get(3) is True, str(noi))
hk.tat()

# ---- trình nói chuyện với thiết bị thật, chế độ nội bộ: xác nhận kênh có hình = đầu ghi báo đang nối + mở được luồng hình (không hỏi Internet)
import camlink_dd_trinh as TR, camlink_tuxa as T, camlink_dt as C
hk2 = GD.DauGhiGia("DS-7608NI-K2", kenh_ip_toi_da=8, user="admin", pw="Abc@12345", kenh=[{"id": 1, "ten": "c1", "ip": "192.168.1.20"}, {"id": 2, "ten": "c2", "ip": "192.168.1.21"}])
hk2.roi = {2}; hk2.bat("127.0.7.84", 8084)
hoi = []
rtsp_cu, ngoai_cu = T.rtsp_describe, C.hoi_ip_ngoai
T.rtsp_describe = lambda h, p, d, u, m, *a, **k: (hoi.append((h, p, d)), (200, ""))[1]
C.hoi_ip_ngoai = lambda *a, **k: (_ for _ in ()).throw(AssertionError("nội bộ mà đi hỏi IP ngoài"))
tr = TR.TrinhThat("192.168.1.1", "hik"); tr.noi_bo = True; tr.cho_kenh = 0
kt("T1: kênh đầu ghi báo đang nối + mở được luồng hình → có hình; hỏi thẳng IP đầu ghi trong mạng, không hỏi Internet",
   tr.kenh_len_noi_bo("127.0.7.84", 8084, 554, 1, "admin", "Abc@12345") is True and hoi and hoi[-1][0] == "127.0.7.84" and "/Streaming/Channels/102" in hoi[-1][2], str(hoi[-2:]))
kt("T2: kênh đầu ghi báo đang rớt → KHÔNG tính là có hình dù đường hình vẫn trả lời", tr.kenh_len_noi_bo("127.0.7.84", 8084, 554, 2, "admin", "Abc@12345") is False)
T.rtsp_describe, C.hoi_ip_ngoai = rtsp_cu, ngoai_cu
hk2.tat()

# ================= 3 · 4: đầu ghi Dahua (giả theo tài liệu HTTP API 3.26)
dh = GH.nvr8(user="admin", pw="Abc@12345"); dh.bat("127.0.7.81", 8081)
h = DG.doc("127.0.7.81", 8081, "admin", "Abc@12345", "192.168.1")
kt("D1: nhận ra đầu ghi Dahua: hãng, model, 8 kênh, 4 kênh đang dùng", bool(h) and h.get("la_dau_ghi") is True and h.get("hang") == "dahua" and "NVR4108" in h.get("model", "") and h["kenh_tong"] == 8 and h["kenh_dung"] == 4, str(h)[:300])
kt("D1: 2 cam PoE sau đầu ghi, 2 cam LAN có kênh 3 và 6, kênh trống 4, 5, 7, 8", bool(h) and h["sau_dau_ghi"] == 2 and h["kenh_cua"] == {"192.168.1.120": 3, "192.168.1.125": 6} and h["kenh_trong"] == [4, 5, 7, 8], str(h)[:300])
kt("D1: đọc được model + số seri từng kênh (cho danh sách bàn giao)", bool(h) and any(x.get("serial") == "SNPOE1" and x.get("kenh") == 1 for x in h.get("kenh_ct", [])), str(h and h.get("kenh_ct"))[:200])
kt("D1: lúc đọc không có lệnh ghi nào tới đầu ghi", not dh.them and not any("addCamera" in p for _, p in dh.goi))
kt("D2: sai mật khẩu đầu ghi Dahua → báo 'sai_mk', không coi là thiết bị lạ", (DG.doc("127.0.7.81", 8081, "admin", "SAI", "192.168.1") or {}).get("trang_thai") == "sai_mk")
r = DG.them_kenh("127.0.7.81", 8081, "admin", "Abc@12345", 4, "192.168.1.201", "admin", "mk_cam", "dahua")
di = dh.them[-1][1] if dh.them else {}
kt("D3: thêm cam Dahua vào kênh 4 → đúng lệnh addCameraByGroup (Private, cổng 37777), đọc lại thấy đúng kênh 4", r == 4 and dh.kenh.get(3, {}).get("ip") == "192.168.1.201" and di.get("ProtocolType") == "Private" and di.get("Port") == 37777 and di.get("Password") == "mk_cam", f"trả {r} · {di}")
r = DG.them_kenh("127.0.7.81", 8081, "admin", "Abc@12345", 6, "192.168.1.202", "admin", "mk_cam", "oryza")
di = dh.them[-1][1]
kt("D4: bảo thêm vào kênh 6 đang có cam (dù cam đó đang rớt) → KHÔNG ghi đè, lấy kênh trống; cam hãng khác đi ONVIF", dh.kenh[5]["ip"] == "192.168.1.125" and r in (5, 7, 8) and di.get("ProtocolType") == "Onvif", f"trả {r} · {di}")
kt("D4: 4 kênh có sẵn từ đầu vẫn nguyên", [dh.kenh[i]["ip"] for i in (0, 1, 2, 5)] == ["10.1.1.65", "10.1.1.66", "192.168.1.120", "192.168.1.125"])
tbq = D.quet_mang("admin", "Abc@12345", lambda s: None, gw=None, may="127.0.7.77", _quet=lambda mang, bo: {"127.0.7.81": 8081}, _do_onvif=lambda: {}, noi_bo=True)
kt("Q1: quét mạng không modem (lấy dải theo IP điện thoại) nhận ra đầu ghi Dahua, mang đủ kênh trống + seri từng kênh, đánh dấu 'không có modem'",
   len(tbq["dau_ghi"]) == 1 and tbq["dau_ghi"][0]["hang"] == "dahua" and tbq["dau_ghi"][0].get("kenh_trong") is not None and tbq["dau_ghi"][0].get("kenh_ct")
   and tbq["modem"].get("khong_co") is True and tbq["modem"]["ip"] == "127.0.7.1" and 77 in tbq.get("tranh", []), str(tbq)[:300])
noi = DG.kenh_noi("127.0.7.81", 8081, "admin", "Abc@12345")
kt("D5: đọc lại trạng thái kênh từ đầu ghi Dahua: kênh 6 rớt, kênh 4 vừa thêm đang nối", noi.get(6) is False and noi.get(4) is True and noi.get(1) is True, str(noi))
dh.tat()
# đầu ghi đếm kênh từ 0 ở lệnh thêm (tài liệu không rõ) → app tự nhận ra sau lần thêm đầu, không bao giờ đè kênh đang có cam
dh0 = GH.nvr8(user="admin", pw="Abc@12345", goc_them=0, liet_ke_trong=False); dh0.bat("127.0.7.82", 8082)
r_a = DG.them_kenh("127.0.7.82", 8082, "admin", "Abc@12345", 4, "192.168.1.211", "admin", "mk_cam", "dahua")
r_b = DG.them_kenh("127.0.7.82", 8082, "admin", "Abc@12345", 5, "192.168.1.212", "admin", "mk_cam", "dahua")
kt("D6: đầu ghi đếm kênh lệch 1 so với tài liệu → app trả đúng số kênh THẬT đã đọc lại, 2 cam vào 2 kênh khác nhau",
   dh0.kenh.get(r_a - 1, {}).get("ip") == "192.168.1.211" and dh0.kenh.get(r_b - 1, {}).get("ip") == "192.168.1.212" and r_a != r_b, f"{r_a}, {r_b} · {sorted(dh0.kenh)}")
kt("D6: không kênh nào đang có cam bị đè", [dh0.kenh[i]["ip"] for i in (0, 1, 2, 5)] == ["10.1.1.65", "10.1.1.66", "192.168.1.120", "192.168.1.125"], str({i: k["ip"] for i, k in dh0.kenh.items()}))
dh0.tat()
# chỉ còn một kênh trống kẹp giữa hai kênh đang chạy, chưa biết đầu ghi đếm từ mấy → không liều
dh1 = GH.DahuaGia(tong=4, kenh={0: {"ip": "192.168.1.31"}, 1: {"ip": "192.168.1.32"}, 3: {"ip": "192.168.1.34"}}, user="admin", pw="Abc@12345"); dh1.bat("127.0.7.83", 8083)
DG._LECH.clear()
try:
    DG.them_kenh("127.0.7.83", 8083, "admin", "Abc@12345", 3, "192.168.1.221", "admin", "mk_cam", "dahua"); loi = ""
except Exception as e:
    loi = str(e)
kt("D7: chưa chắc cách đầu ghi đếm kênh mà kênh kế bên đang có cam → DỪNG, không ghi, báo rõ để thêm tay", bool(loi) and not dh1.them and "kênh" in loi, loi or "không báo lỗi")
dh1.tat()

# ================= 1 · 5 · 6: đi như người dùng qua các hàm màn hình gọi (dd_*)
class TrinhDD(MangGia):
    khong_modem = True
    def ngu(self, s):
        pass
    def quet_gia(self):
        return json.loads(json.dumps(self.tb))
t, tb = dung(); t.__class__ = TrinhDD; t.tb = tb
D._TRINH = t
ma = D.dd_tao("Xưởng may A", "B", "mk_cam", 10)
pa_m = json.loads(D.dd_quet(ma, "192.168.1.77", "", None))
chu = json.dumps(pa_m, ensure_ascii=False)
kt("U1: điện thoại không có cổng mạng (gateway trống) vẫn quét được, app tự nhận 'không modem' — không hỏi", pa_m.get("noi_bo") is True and pa_m["so_cam"] == 10, chu[:200])
kt("U2: màn Phương án nói rõ chỉ xem tại chỗ, không còn dòng mở cổng modem / tên miền", "Không" in chu and "Mở trên modem" not in chu and "Tên miền" not in chu, str(pa_m.get("dong")))
kq_m = json.loads(D.dd_cai(ma, "192.168.1.77", "", None))
kt("U3: bấm cài → xong, không màn dừng WiFi / modem; kết quả ghi rõ là nội bộ", kq_m.get("dung") in (None, "null") and kq_m.get("noi_bo") is True and kq_m["len_hinh"] >= 7, str(kq_m)[:300])
kt("U4: cam chưa xong được liệt kê từng con kèm lý do, câu chữ không nhắc 'từ ngoài'", any("192.168.1.131" in x and "sai mật khẩu" in x for x in kq_m["con"]) and not any("từ ngoài" in x for x in kq_m["con"]), str(kq_m["con"]))
f = D.dd_danh_sach(ma)
import openpyxl
ws = openpyxl.load_workbook(f).active
hang = [[str(c.value or "") for c in r] for r in ws.iter_rows()]
phang = " | ".join(" ".join(r) for r in hang)
dau = next((r for r in hang if "Kênh" in r and "IP" in r), [])
kt("U5: xuất danh sách Excel có cột Kênh, IP, Model, Số seri, Trạng thái", all(x in dau for x in ("Kênh", "IP", "Model", "Số seri", "Trạng thái")), str(dau))
r130 = next((r for r in hang if "SNA" in r), [])
kt("U5: mỗi cam một dòng: IP sau khi cài, kênh thật trên đầu ghi, model, seri", bool(r130) and "DH-IPC" in r130 and any(x.startswith("192.168.1.") for x in r130) and "192.168.1.130" not in r130 and r130[dau.index("Kênh")].isdigit(), str(r130))
r131 = next((r for r in hang if "192.168.1.131" in r), [])
kt("U5: cam chưa xong cũng có dòng, ghi lý do, và KHÔNG ghi số kênh (nó chưa nằm trong kênh nào)", bool(r131) and any("sai mật khẩu" in x for x in r131) and r131[dau.index("Kênh")] == "", str(r131))
kt("U5: tên hãng viết đủ (Hikvision / Dahua), không in mã nội bộ", "Dahua" in r130 and "hik" not in phang.split("Trạng thái")[-1].split())
kt("U5: danh sách không chứa mật khẩu", "mk_cam" not in phang and "mk_khac" not in phang)
kt("U6: dự án có modem tạo trước đây không bị coi là nội bộ", D.lap_phuong_an(tb, {"che_do": "qua_dau_ghi"}).get("noi_bo") in (None, False))
D._TRINH = None

if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print(f"KẾT QUẢ: {dat} mục đạt — thu_noibo_dd")
