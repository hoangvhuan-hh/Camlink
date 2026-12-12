# LÀM HẾT PHẦN CÒN LẠI MỘT LƯỢT — anh Huan giao 11/12/2026 (bản 2.21.0). Mỗi nhóm một mục, chạy trên mạng giả trong bộ nhớ.
# Lớp nói chuyện với thiết bị thật (đầu ghi, modem) dùng lại trình sẵn có; phần này CHƯA thử trên thiết bị thật.
#  R1 2–4 đầu ghi: mỗi đầu ghi một bộ cổng, hết kênh đầu ghi 1 thì cam sang đầu ghi 2, cài + kiểm hình đúng đầu ghi của từng cam
#  R2 cam hãng lạ nhập tay (không ONVIF): app không đụng vào cam, chỉ mở cổng modem và kiểm từ ngoài
#  R3 loại E "chỉ giám sát hệ có sẵn": nhập tên miền + cổng → có lưới Giám sát, không cài gì; kiểm lại được hình từng kênh
#  R4 loại D chuỗi chi nhánh: gom địa điểm theo chuỗi, có tổng số cam lên / tổng
#  R5 nhà mạng thay modem → một nút mở lại toàn bộ cổng từ phương án đã lưu, không đụng cam / đầu ghi
#  R6 hồ sơ theo kênh (PDF) + dữ liệu hồ sơ không chứa mật khẩu
#  R7 IP WAN modem là địa chỉ nội bộ → nhận ra "2 lớp modem/router", khác với IP dùng chung của nhà mạng
#  R8 cài từ xa đạt → điểm được ghi là đã cài (Kiểm tra từ xa tự nhận), không đạt thì không ghi
#  R9 chính sách quyền riêng tư có trong app, nói đủ: thu gì, không thu gì, ai nhận, cách tắt
import os, sys, json, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
GOC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(GOC, "..", "app", "src", "main", "python"))
import camlink_core as K
import camlink_diadiem as D
import camlink_dt as C

dat = 0


def kt(ten, dk):
    global dat
    if not dk:
        print("✖ TRƯỢT:", ten); sys.exit(1)
    dat += 1; print("✓", ten)


class Mang:
    """Mạng giả: cam {ip, pw, co_mat}; đầu ghi {ip: {"kenh": {số: ip cam}}}; modem {luat}."""
    def __init__(self, cam, dg, modem_pw="mk_modem"):
        self.cam, self.dg, self.modem_pw, self.luat, self.nk, self.ddns = cam, dg, modem_pw, [], [], None
    def _o(self, ip): return [c for c in self.cam if c["ip"] == ip and c.get("co_mat", True)]
    def wifi_ok(self, gw): return True
    def modem_vao(self, gw, user, pw, log): return ({"ok": 1}, "") if pw == self.modem_pw else (None, "Sai user hoặc mật khẩu modem")
    def cam_trang_thai(self, ip, port, user, ds_pw):
        self.nk.append(("hoi_cam", ip))
        o = self._o(ip)
        return ("khong_thay", None) if not o else (("ok", o[0]["pw"]) if o[0]["pw"] in ds_pw else ("sai_mk", None))
    def cam_kich_hoat(self, *a): return True
    def cam_dat_ip(self, ip, port, user, pw, ip_moi): self._o(ip)[0]["ip"] = ip_moi; self.nk.append(("dat_ip", ip, ip_moi)); return True
    def dg_dat_ip(self, d, user, pw, ip_moi):
        self.dg[ip_moi] = self.dg.pop(d["ip"]); self.nk.append(("dg_ip", d["ip"], ip_moi)); return True
    def dg_them_kenh(self, d_ip, d_port, user, pw, kenh, cam_ip, cam_user, cam_pw, hang):
        self.dg[d_ip]["kenh"][kenh] = cam_ip; self.nk.append(("them_kenh", d_ip, kenh, cam_ip)); return True
    def dat_ddns(self, loai, ip, port, user, pw, hang, dom, du, dp): self.ddns = (loai, ip, dom); return True
    def modem_mo(self, m, luat, log):
        for l in luat:
            if l["ngoai"] not in [x["ngoai"] for x in self.luat]: self.luat.append(dict(l))
        return len(luat)
    def kiem_ngoai(self, dom, luat, log): return {l["ngoai"]: any(x["ngoai"] == l["ngoai"] for x in self.luat) for l in luat}
    def kenh_len(self, dom, rtsp_ngoai, kenh, user, pw):
        l = [x for x in self.luat if x["ngoai"] == rtsp_ngoai]
        d = self.dg.get(l[0]["trong_ip"]) if l else None
        ip = (d or {"kenh": {}})["kenh"].get(kenh)
        return bool(ip and (str(ip).startswith("poe") or self._o(ip)))
    def cam_len(self, dom, rtsp_ngoai, user, pw):
        l = [x for x in self.luat if x["ngoai"] == rtsp_ngoai]
        return bool(l and self._o(l[0]["trong_ip"]))
    def quet_moi(self, *a): return []
    def ngu(self, s): pass


TK = {"cam_user": "admin", "cam_pw": "mk_cam", "modem_user": "admin", "modem_pw": "mk_modem", "domain": "xuong.ddns.net", "ddns_u": "u", "ddns_p": "p", "mk_them": []}
MODEM = {"ip": "192.168.1.1", "dhcp": [2, 150]}

# ---------------- R1: 2 đầu ghi (đầu ghi 1 còn 1 kênh trống, đầu ghi 2 trống hẳn) + 3 cam mới trên mạng modem
cam = [{"ip": f"192.168.1.{d}", "pw": "mk_cam"} for d in (30, 31, 32)]
tb = {"modem": MODEM, "sau_dau_ghi": 0, "cong_ngoai_dang_dung": [],
      "dau_ghi": [{"id": "dg1", "ip": "192.168.1.64", "http": 80, "rtsp": 554, "hang": "hik", "kenh_tong": 4, "kenh_dung": 3, "kenh_cua": {}},
                  {"id": "dg2", "ip": "192.168.1.65", "http": 80, "rtsp": 554, "hang": "hik", "kenh_tong": 8, "kenh_dung": 0, "kenh_cua": {}}],
      "cam": [{"id": f"c{i}", "ip": c["ip"], "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok"} for i, c in enumerate(cam)]}
pa = D.lap_phuong_an(tb, {})
chia = [(c["dau_ghi"], c["kenh"]) for c in pa["cam"]]
kt(f"R1: hết kênh đầu ghi 1 thì cam sang đầu ghi 2 — {chia}", chia == [("dg1", 4), ("dg2", 1), ("dg2", 2)] and not pa["loi"])
cg = [(d["http_ngoai"], d["rtsp_ngoai"]) for d in pa["dau_ghi"]]
kt(f"R1: mỗi đầu ghi một bộ cổng riêng, không trùng — {cg}", len({p for x in cg for p in x}) == 4)
m = Mang(cam, {"192.168.1.64": {"kenh": {1: "poe1", 2: "poe2", 3: "poe3"}}, "192.168.1.65": {"kenh": {}}})
kq = D.cai(tb, pa, TK, m, lambda s: None, v2_cho=0, ngu=m.ngu)
them = sorted((x[1], x[2]) for x in m.nk if x[0] == "them_kenh")
ip2 = pa["dau_ghi"][1]["ip_moi"]; ip1 = pa["dau_ghi"][0]["ip_moi"]
kt(f"R1: cam được thêm vào ĐÚNG đầu ghi của nó — {them}", them == sorted([(ip1, 4), (ip2, 1), (ip2, 2)]))
kt(f"R1: cả 3 cam lên hình qua đúng cổng đầu ghi của mình, hai đầu ghi đều được đặt IP — {kq['len_hinh']}/{kq['tong']}",
   kq["len_hinh"] == 3 and kq["dung"] is None and len([x for x in m.nk if x[0] == "dg_ip"]) == sum(d["ip"] != d["ip_moi"] for d in pa["dau_ghi"]))

# ---------------- R2: cam hãng lạ nhập tay
cam = [{"ip": "192.168.1.77", "pw": "khong-ai-biet"}]
tb = {"modem": MODEM, "sau_dau_ghi": 0, "dau_ghi": [], "cong_ngoai_dang_dung": [],
      "cam": [{"id": "tay1", "ip": "192.168.1.77", "http": 81, "rtsp": 8554, "hang": "tay", "trang_thai": "tay", "tay": True}]}
pa = D.lap_phuong_an(tb, {})
c0 = pa["cam"][0]
kt(f"R2: cam nhập tay giữ nguyên IP, không có việc nào trên cam, có cổng riêng — {c0['ip_moi']} · {c0['viec']} · {c0['http_ngoai']}/{c0['rtsp_ngoai']}",
   c0["ip_moi"] == "192.168.1.77" and c0["viec"] == [] and c0["mo_cong"])
m = Mang(cam, {})
kq = D.cai(tb, pa, dict(TK, domain=""), m, lambda s: None, v2_cho=0, ngu=m.ngu)
trong = sorted((l["trong_ip"], l["trong_cong"]) for l in m.luat)
kt(f"R2: app không hỏi / không đổi gì trên cam nhập tay, chỉ mở cổng modem tới đúng cổng thợ nhập — {trong}",
   not [x for x in m.nk if x[0] in ("hoi_cam", "dat_ip")] and trong == [("192.168.1.77", 81), ("192.168.1.77", 8554)] and kq["len_hinh"] == 1)

# ---------------- kho địa điểm tạm cho R3–R6
K.khoi_tao(tempfile.mkdtemp(prefix="camlink_mr_"))
D._TRINH = None

# ---------------- R3: loại E — chỉ giám sát hệ có sẵn
ma_e = D.dd_tao_giam_sat("Kho Long An", "kho-la.ddns.net", "admin", "mk_khach", "dau_ghi", 8000, 554, 6, "hik")
gs = json.loads(D.dd_giam_sat(ma_e))
so_kenh = sum(len(d["cam"]) for d in gs["diem"])
kt(f"R3: loại E có ngay lưới Giám sát {so_kenh} kênh theo tên miền + cổng đã nhập", so_kenh == 6 and ":554/Streaming/Channels/101" in gs["diem"][0]["cam"][0]["live"] and "kho-la.ddns.net" in gs["diem"][0]["cam"][0]["live"])
ds = json.loads(D.dd_ds())
kt(f"R3: danh sách ghi rõ là 'chỉ giám sát', không mời cài — {[(x['ten'], x['loai'], x['tom_tat']) for x in ds]}", ds[0]["loai"] == "E" and "giám sát" in ds[0]["tom_tat"])
D._RTSP = lambda host, port, duong, u, p: (200 if "/Channels/3" not in duong else 401, "", "")
kqe = json.loads(D.dd_kiem_giam_sat(ma_e))
gs = json.loads(D.dd_giam_sat(ma_e))
muc = [c["muc"] for d in gs["diem"] for c in d["cam"]]
kt(f"R3: kiểm lại từng kênh — 5 kênh lên, kênh 3 không lên được đánh dấu đỏ — {kqe} · {muc}", kqe["len_hinh"] == 5 and kqe["tong"] == 6 and muc == ["xanh", "xanh", "do", "xanh", "xanh", "xanh"])
ma_e2 = D.dd_tao_giam_sat("Nhà anh Ba", "nha-ba.ddns.net", "admin", "mk", "cam_le", 8080, 554, 2, "")
gs2 = json.loads(D.dd_giam_sat(ma_e2))
kt("R3: loại E kiểu cam lẻ: mỗi cam một cổng liên tiếp", [c["http"] for c in gs2["diem"][0]["cam"]] == [8080, 8081] and ":555" not in gs2["diem"][0]["cam"][0]["live"])

# ---------------- R4: chuỗi chi nhánh
D.dd_dat(ma_e, "chuoi", "Chuỗi kho ABC"); D.dd_dat(ma_e2, "chuoi", "")
ma_b = D.dd_tao("Kho Tiền Giang", "B", "mk_cam", 4); D.dd_dat(ma_b, "chuoi", "Chuỗi kho ABC")
ch = json.loads(D.dd_chuoi())
print("   MÀN DANH SÁCH:", ch)
kt(f"R4: gom theo chuỗi, có số địa điểm + số cam lên / tổng; địa điểm lẻ nằm riêng — {[(c['ten'], c['so_dia_diem'], c['len'], c['tong']) for c in ch]}",
   ch[0]["ten"] == "Chuỗi kho ABC" and ch[0]["so_dia_diem"] == 2 and (ch[0]["len"], ch[0]["tong"]) == (5, 6) and ch[-1]["ten"] == "" and ch[-1]["so_dia_diem"] == 1)

# ---------------- R5: thay modem → mở lại toàn bộ cổng
cam = [{"ip": "192.168.1.30", "pw": "mk_cam"}, {"ip": "192.168.1.31", "pw": "mk_cam"}]
tb = {"modem": MODEM, "sau_dau_ghi": 0, "dau_ghi": [], "cong_ngoai_dang_dung": [],
      "cam": [{"id": f"c{i}", "ip": c["ip"], "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok", "tinh": True} for i, c in enumerate(cam)]}
da = D._doc(ma_b); da["tb"], da["tk"] = tb, dict(TK, domain=""); da["pa"] = D.lap_phuong_an(tb, {}); D._ghi(ma_b, da)
m = Mang(cam, {}); D._TRINH = m
json.loads(D.dd_cai(ma_b))
so_luat = len(m.luat)
m2 = Mang(cam, {}); D._TRINH = m2          # modem mới tinh: chưa có luật nào, cam vẫn như cũ
r = json.loads(D.dd_mo_lai_cong(ma_b))
print("   MÀN HÌNH:", r["cau"])
kt(f"R5: modem mới → mở lại đủ {so_luat} cổng từ phương án đã lưu, kiểm từ ngoài đạt — {r}", r["mo"] == so_luat == len(m2.luat) and r["ngoai_ok"] is True)
kt("R5: không hỏi, không đổi gì trên cam / đầu ghi", not [x for x in m2.nk if x[0] in ("hoi_cam", "dat_ip", "dg_ip", "them_kenh")])
m3 = Mang(cam, {}, modem_pw="mat-khau-modem-moi"); D._TRINH = m3
r = json.loads(D.dd_mo_lai_cong(ma_b))
kt(f"R5: modem mới khác mật khẩu → dừng hỏi mật khẩu modem, chưa mở gì — {r['dung']}", r["dung"] == "modem" and not m3.luat)
# R5b (2.22.0): cam cắm SAU được vòng 2 tìm ra và mở thêm cổng — các cổng đó phải được lưu vào phương án, không thì thay modem xong cam đó mất hình
class MangCamSau(Mang):
    def quet_moi(self, biet, u, mk): return [{"id": "c_sau", "ip": "192.168.1.40", "http": 80, "rtsp": 554, "hang": "hik"}] if "192.168.1.40" not in biet else []
cam = [{"ip": "192.168.1.30", "pw": "mk_cam"}, {"ip": "192.168.1.40", "pw": "mk_cam"}]
tb = {"modem": MODEM, "sau_dau_ghi": 0, "dau_ghi": [], "cong_ngoai_dang_dung": [],
      "cam": [{"id": "c0", "ip": "192.168.1.30", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok", "tinh": True}]}
da = D._doc(ma_b); da["tb"], da["tk"] = tb, dict(TK, domain=""); da["pa"] = D.lap_phuong_an(tb, {"so_du_kien": 2}); D._ghi(ma_b, da)
luat_dau = len(da["pa"]["modem_luat"])
m = MangCamSau(cam, {}); D._TRINH = m
r = json.loads(D.dd_cai(ma_b))
kt(f"R5b: lượt cài tìm ra cam cắm sau ở vòng 2 và mở thêm 2 cổng cho nó — modem có {len(m.luat)} luật (phương án đầu {luat_dau})", len(m.luat) == luat_dau + 2 and r["len_hinh"] == 2)
luu = D._doc(ma_b)["pa"]["modem_luat"]
kt(f"R5b: 2 cổng thêm ở vòng 2 được LƯU vào phương án ({len(luu)} luật), không lưu trùng khi cài lại", len(luu) == luat_dau + 2 and len({l["ngoai"] for l in luu}) == len(luu))
m2 = Mang(cam, {}); D._TRINH = m2
r = json.loads(D.dd_mo_lai_cong(ma_b))
kt(f"R5b: thay modem → mở lại ĐỦ cả cổng của cam cắm sau ({r['mo']} cổng), kiểm từ ngoài đạt", r["mo"] == luat_dau + 2 == len(m2.luat) and r["ngoai_ok"] is True)
D._TRINH = m; json.loads(D.dd_cai(ma_b))
kt("R5b: cài lại lần nữa không làm phương án phình thêm luật trùng", len(D._doc(ma_b)["pa"]["modem_luat"]) == luat_dau + 2)
D._TRINH = None

# ---------------- R6: hồ sơ theo kênh
dl = D.dd_ho_so_du_lieu(ma_e)
print("   HỒ SƠ:", dl["tieu_de"], "·", dl["dong"][0], "…", len(dl["dong"]), "dòng")
kt("R6: hồ sơ loại có đầu ghi: mỗi kênh một dòng, có trạng thái đo gần nhất", len(dl["dong"]) == 6 and dl["dong"][2][-1] == "chưa lên" and dl["dong"][0][-1] == "đang lên")
kt("R6: dữ liệu hồ sơ không chứa mật khẩu nào", "mk_khach" not in json.dumps(dl, ensure_ascii=False))
f = D.dd_ho_so(ma_e)
kt(f"R6: xuất được file PDF hồ sơ theo kênh — {os.path.basename(f)} ({os.path.getsize(f)} byte)", f.endswith(".pdf") and open(f, "rb").read(4) == b"%PDF")

# ---------------- R7: 2 lớp modem / router
kieu = [C.kieu_ip_wan(x) for x in ("192.168.100.5", "10.0.0.7", "172.20.1.1", "100.72.3.4", "113.161.20.5", "")]
kt(f"R7: IP WAN nội bộ → 'nat_kep', 100.64/10 → 'cgnat', IP thật → '' — {kieu}", kieu == ["nat_kep", "nat_kep", "nat_kep", "cgnat", "", ""])
kt("R7: câu báo cho 2 lớp nói rõ việc cần làm ở thiết bị phía trước", "phía trước" in C.cau_ip_wan("192.168.100.5") and C.cau_ip_wan("113.161.20.5") == "" and "IP dùng chung" in C.cau_ip_wan("100.72.3.4"))

# ---------------- R8: cài từ xa đạt → ghi điểm đã cài
os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True)
K._ghi_du_an("tt2", {"ten": "Thử", "diem": {"44": {"ten": "TT44", "so": 1, "domain": "tt-thu.ddns.net", "u": "u", "p": "p"},
                                             "45": {"ten": "TT45", "so": 1, "domain": "tt-thu45.ddns.net", "u": "u", "p": "p"}}})
C.doc_cai_dat = lambda: {"cam_user": "admin", "cam_pw": "mk_cam", "modem_user": "admin", "modem_pw": ""}
import camlink_caixa as X
X.cai = lambda PL, stt, host, u, p, log, **k: ({"dat": True, "dung": "", "cau": "đạt", "cam": [{"port": 8080, "nt": "oryza", "web": True, "hinh": 554}]} if stt == "44"
                                              else {"dat": False, "dung": "dns", "cau": "chưa", "cam": []})
json.loads(K.cai_tu_xa("tt2", "44", "113.161.20.5", lambda s: None)); json.loads(K.cai_tu_xa("tt2", "45", "113.161.20.6", lambda s: None))
da = K._doc_du_an("tt2")
kt(f"R8: cài từ xa đạt → điểm 44 được ghi đã cài (kèm cổng thật), điểm 45 chưa đạt thì không ghi — {K.diem_da_cai(da, '44')} · «{K.diem_da_cai(da, '45')}»",
   K.diem_da_cai(da, "44").startswith("đã cài") and K.diem_da_cai(da, "45") == "" and da["cai_tu_xa"]["44"]["cam"][0]["port"] == 8080)

# ---------------- R9: chính sách quyền riêng tư
cs = K.chinh_sach()
print("   CHÍNH SÁCH (đầu):", cs[:160].replace("\n", " "))
kt("R9: chính sách trong app nói đủ: thu gì, không thu gì, ai nhận, lưu ở đâu, cách tắt, liên hệ",
   all(x in cs for x in ("Công ty TNHH VINA LITE", "KHÔNG", "che mật khẩu", "Gửi mẫu cấu hình về CamLink", "xoá", "Cloudflare")) and "mk_" not in cs)

print(f"\nKẾT QUẢ: {dat} mục đạt — thu_mr")
