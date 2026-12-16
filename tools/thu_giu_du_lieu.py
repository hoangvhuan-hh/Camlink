# 2.32.2 — anh Huan 16/12/2026 11:01–11:05: (1) vị trí + tên điểm LiteMark ↔ CamLink trật nhau; (2) thêm DDNS phải LƯU vào danh sách trước rồi mới cài, cài hỏng không mất;
# (3) tên miền đã cài phải ra khỏi danh sách chờ (nhà văn hoá Bình Hoà); (4) ngoài 150 m không được lên danh sách chờ. "An toàn tuyệt đối dữ liệu".
# DNS thật tra 16/12: tên miền chưa cài đều trỏ chung một IP (nơi bên cấp tạo), tên miền đã cài trỏ IP riêng. IP trong bài này là IP giả.
import os, sys, json, glob, tempfile, threading, copy
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_core as K, camlink_dt as C, camlink_litemark as L
G = tempfile.mkdtemp(prefix="camlink_giu_"); K.khoi_tao(G); os.makedirs(K._thu_muc_du_an(), exist_ok=True); dat = 0; im = lambda *a: None
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten, flush=True)
TD = lambda i: [10.95 + i * .004, 106.80]      # mỗi điểm cách nhau ~440 m
def du_an(n=6, **them):
    d = {"ten": "Tân Triều", "nguon": "litemark", "diem": {str(i): {"ten": f"TT{i:02d} Chỗ {i}", "domain": "", "u": "", "p": "", "so": 1, "lm_stt": str(i), "lm_tay": str(i), "lm_ten": f"TT{i:02d} Chỗ {i}", "lm_chac": True} for i in range(1, n + 1)},
         "toa_do": {str(i): TD(i) for i in range(1, n + 1)}, "toa_do_goc": {str(i): TD(i) for i in range(1, n + 1)}, "da_xong": {}, "ho_so": {}, "kho_ddns": [], "litemark": {"id": "ct1", "ten": "Tân Triều", "ghim": {}}}
    d.update(them); K._ghi_du_an("tt", d); L.noi("tt", {"id": "ct1", "ten": "Tân Triều"})
doc = lambda: K._doc_du_an("tt")
kho = lambda: {k["domain"]: k for k in doc()["kho_ddns"]}

# ---------- 1. Lưu trước, cài sau
du_an(); K.dat_ten_mien_tay("tt", "2", "moi-2.ddns.net", "u2", "p2"); k = kho()
kt("L1: nhập tay → vào DANH SÁCH của dự án kèm user/pass, đánh dấu đang ở điểm 2", k["moi-2.ddns.net"]["u"] == "u2" and k["moi-2.ddns.net"]["p"] == "p2" and k["moi-2.ddns.net"]["dung"] == "2", k)
K.dat_ten_mien_tay("tt", "2", "khac.ddns.net", "x", "y"); K.dat_ten_mien_tay("tt", "3", "moi-2.ddns.net"); d = doc()["diem"]["3"]
kt("L2: lần sau chỉ cần tên miền, user/pass app tự điền từ danh sách", (d["u"], d["p"]) == ("u2", "p2"), d)
# lượt cài đọc dự án lúc bắt đầu, vài phút sau mới ghi lại
du_an(); cai = doc(); K.dat_ten_mien_tay("tt", "4", "giua-chung.ddns.net", "u4", "p4"); K.dan_ten_mien("tt", "dan-them.ddns.net\nu5\np5")
cai["ho_so"]["1"] = {"luc": "x", "cam": []}; cai["diem"]["1"]["rieng"] = {"cam_pw": "z"}; K._ghi_du_an("tt", cai); d = doc()
kt("L3: cài (hỏng hay xong) ghi lại sau cùng → tên miền thêm giữa chừng còn nguyên, kết quả cài cũng còn", d["diem"]["4"]["domain"] == "giua-chung.ddns.net" and d["diem"]["4"]["p"] == "p4" and "dan-them.ddns.net" in kho() and d["ho_so"]["1"]["luc"] == "x" and d["diem"]["1"]["rieng"], d["diem"]["4"])
def nhieu(i):
    for _ in range(8): K.dan_ten_mien("tt", f"luong{i}-{_}.ddns.net\nu\np")
ts = [threading.Thread(target=nhieu, args=(i,)) for i in range(6)]; [t.start() for t in ts]; [t.join() for t in ts]
kt("L4: 6 luồng cùng thêm 48 tên miền → đủ 48, file không hỏng", sum(1 for x in kho() if x.startswith("luong")) == 48, len(kho()))
a, b = doc(), doc(); a["diem"]["5"].update(domain="a.ddns.net", u="ua", p="pa"); b["diem"]["5"].update(domain="b.ddns.net", u="ub", p="pb"); K._ghi_du_an("tt", a); K._ghi_du_an("tt", b); d = doc()["diem"]["5"]
kt("L5: hai nơi cùng sửa một điểm → không trộn tên miền này với mật khẩu kia; cái bị thay vẫn nằm trong danh sách", (d["domain"], d["u"], d["p"]) == ("b.ddns.net", "ub", "pb") and kho()["a.ddns.net"]["p"] == "pa", d)
d = doc(); d["kho_ddns"] = []; d["diem"]["5"].update(domain="", u="", p=""); K._ghi_du_an("tt", d)
kt("L6: code nào lỡ xoá sạch danh sách → app giữ lại đủ tên miền + user/pass", kho()["b.ddns.net"]["p"] == "pb" and kho()["dan-them.ddns.net"]["u"] == "u5" and not kho()["b.ddns.net"]["dung"], len(kho()))
bs = glob.glob(os.path.join(G, "sao_luu", "tt", "*.json")); kt("L7: trước mỗi thay đổi tên miền / vị trí / tên điểm đều có bản sao lưu, không giữ quá 40 bản", 1 <= len(bs) <= 40 and all(json.load(open(b, encoding="utf-8"))["diem"] for b in bs), len(bs))
f = os.path.join(K._thu_muc_du_an(), "tt.json"); goc_replace = os.replace
def dut(a, b):
    if b.endswith("tt.json"): raise OSError("mất điện giữa chừng")
    return goc_replace(a, b)
truoc = open(f, encoding="utf-8").read(); os.replace = dut
try: K.dat_ten_mien_tay("tt", "6", "dut.ddns.net")
except OSError: pass
os.replace = goc_replace; kt("L8: ghi đứt giữa chừng → file cũ còn nguyên", open(f, encoding="utf-8").read() == truoc)
du_an(kho_ddns=[{"no": "1", "ten": "x", "domain": "da-dan.ddns.net", "u": "u", "p": "p", "toa_do": None, "dung": "", "so": 0}]); d = doc(); d, _ = L.ghep_ddns(d, [{"no": "1", "ten": "TT03", "ma": "TT03", "domain": "file.ddns.net", "u": "", "p": "", "toa_do": None, "dung": "", "so": 0, "bs": 0}], im); K._ghi_du_an("tt", d)
kt("L9: nạp file tên miền mới → tên miền đã dán trước đó vẫn còn", {"da-dan.ddns.net", "file.ddns.net"} <= set(kho()), list(kho()))
r = json.loads(K.dan_ten_mien("tt", "mot-cai.ddns.net\nuu\npp")); kt("L10: dán đúng một tên miền → app biết là cái nào để gán ngay cho điểm đang đứng", r["i_moi"] >= 0 and doc()["kho_ddns"][r["i_moi"]]["domain"] == "mot-cai.ddns.net", r)
r = json.loads(K.dan_ten_mien("tt", "mot-cai.ddns.net\nuu\npp")); kt("L11: dán lại cái đã lưu mà chưa dùng → cũng gán được ngay, không bắt đi tìm", r["them"] == 0 and r["i_moi"] >= 0, r)

# ---------- 2. Danh sách chờ: chỉ ≤ 150 m, loại cái đang chạy
def kho_tt(*ds): return [{"no": str(i + 1), "ma": m, "ten": t, "domain": dm, "u": "u", "p": "p", "toa_do": td, "dung": "", "so": 1, "bs": 0} for i, (m, t, dm, td) in enumerate(ds)]
KHO = kho_tt(("TT02", "Đối diện NVH", "nvh.ddns.net", None), ("TT03", "Nhà văn hoá", "nhavanhoa.ddns.net", None), ("", "nvh 1", "nvh1.ddns.net", TD(2)), ("TT05", "Cua hương lộ", "cua.ddns.net", TD(5)), ("", "Tầm cao 1", "tamcao1.ddns.net", None), ("", "gần", "gan120.ddns.net", [TD(2)[0] + .00108, 106.80]), ("", "xa", "xa170.ddns.net", [TD(2)[0] + .00153, 106.80]))
du_an(kho_ddns=copy.deepcopy(KHO)); ten = lambda s: [x["domain"] for x in json.loads(K.ung_vien_ten_mien("tt", s))]
v = ten("2"); kt("D1: chỉ hiện tên miền trong 150 m; không có toạ độ thì lấy theo ghim cùng mã TT, không biết ở đâu thì KHÔNG hiện", set(v) == {"nvh.ddns.net", "nvh1.ddns.net", "gan120.ddns.net"}, v)
u = json.loads(K.ung_vien_gps("tt", "2", *TD(2))); kt("D2: màn chọn lúc cài cùng một luật 150 m, tối đa 3 cái", {x["domain"] for x in u["ds"]} == set(v), u)
IP = {"nvh": "9.9.9.9", "nhavanhoa": "1.1.1.8", "nvh1": "1.1.1.7", "cua": "9.9.9.9", "tamcao1": "9.9.9.9", "gan120": "9.9.9.9", "xa170": "9.9.9.9"}
K.tra_dns = lambda dm: IP.get(dm.split(".")[0], ""); K.ip_cho_dung = lambda: ""
s = json.loads(K.soat_ten_mien("tt")); v = ten("2")
kt("D3: tên miền trỏ IP riêng = đã cài ở đâu đó → ra khỏi danh sách chờ (nhà văn hoá Bình Hoà, nvh 1)", set(s["dang_chay"]) == {"nhavanhoa.ddns.net", "nvh1.ddns.net"} and v == ["nvh.ddns.net", "gan120.ddns.net"] and "nhavanhoa.ddns.net" not in ten("3"), (s, v))
t = {x["domain"]: x for x in json.loads(K.tat_ca_ten_mien("tt", "2"))}; kt("D4: 'Xem tất cả' vẫn có, ghi rõ đang chạy ở IP nào", t["nvh1.ddns.net"]["chay_ip"] == "1.1.1.7" and t["nvh.ddns.net"]["chay_ip"] == "", t["nvh1.ddns.net"])
K.ip_cho_dung = lambda: "1.1.1.7"; K.soat_ten_mien("tt"); v = ten("2"); kt("D5: tên miền đang trỏ về CHÍNH modem chỗ đứng → không loại, đó là của điểm này", "nvh1.ddns.net" in v, v); K.ip_cho_dung = lambda: ""
K.tra_dns = lambda dm: ""; K.soat_ten_mien("tt"); K.tra_dns = lambda dm: IP.get(dm.split(".")[0], "")
d = doc(); kt("D6: mất mạng, không tra được DNS → giữ kết luận lần trước, không coi là chưa dùng", any(k.get("dang_chay") for k in d["kho_ddns"]))
K.soat_ten_mien("tt"); IP["nvh1"] = "9.9.9.9"; K.soat_ten_mien("tt"); kt("D7: tên miền về lại IP chung (gỡ cam) → hiện lại", "nvh1.ddns.net" in ten("2"))
IP.update({k: "9.9.9.%d" % i for i, k in enumerate(IP)}); du_an(kho_ddns=kho_tt(("TT02", "a", "nvh.ddns.net", None))); s = json.loads(K.soat_ten_mien("tt")); kt("D8: chỉ một tên miền, không có gì để so → không đoán bừa là đã cài", s["dang_chay"] == [], s)

TD8 = [TD(2)[0] + .001, 106.80]      # TT03 chỉ cách TT02 110 m, như TT07 – TT08 ở Bình Hoà
du_an(kho_ddns=kho_tt(("TT02", "Đối diện NVH", "nvh.ddns.net", None), ("TT03", "Nhà văn hoá", "nhavanhoa.ddns.net", None), ("TT05", "c", "cua.ddns.net", None))); d = doc(); d["toa_do"]["3"] = TD8; K._ghi_du_an("tt", d)
IP.update(nvh="9.9.9.9", nhavanhoa="1.1.1.8", cua="9.9.9.9"); K.soat_ten_mien("tt"); u = json.loads(K.ung_vien_gps("tt", "3", *TD8))
kt("D9: đứng ở TT03, gần đó chỉ còn tên miền của TT02 → không TỰ LẤY của điểm khác", u["tu_lay"] == -1 and "nhavanhoa.ddns.net" not in [x["domain"] for x in u["ds"]], u)
K.ip_cho_dung = lambda: "1.1.1.8"; K.soat_ten_mien("tt"); u = json.loads(K.ung_vien_gps("tt", "3", *TD8)); kt("D10: đang ở WiFi của chính modem đang mang tên miền đó → đưa lên đầu và tự lấy đúng nó", u["ds"][0]["domain"] == "nhavanhoa.ddns.net" and doc()["kho_ddns"][u["tu_lay"]]["domain"] == "nhavanhoa.ddns.net", u); K.ip_cho_dung = lambda: ""

# ---------- 3. Đồng bộ LiteMark: số ghim đổi, vị trí sửa, tên sửa, thêm / bớt ghim
def ghim(i, ten=None, td=None, so=None, **k): return {"stt": so or i, "ten": ten if ten is not None else f"TT{i:02d} Chỗ {i}", "lat": (td or TD(i))[0], "lng": (td or TD(i))[1], "so_camera": 1, **k}
def lm(ds): L._goi = lambda duong, du=None, cho=15: {"ten": "Tân Triều", "diem": copy.deepcopy(ds)}
def san():
    du_an(da_xong={"3": "x"}, ho_so={"3": {"luc": "a", "wan": "1.1.1.3", "cam": [{"so": 1, "mac": "AA"}]}}); d = doc()
    for i in range(1, 7): d["diem"][str(i)].update(domain=f"d{i}.ddns.net", u=f"u{i}", p=f"p{i}")
    K._ghi_du_an("tt", d)
khoa = lambda: {s: (x["domain"], x["u"], x["p"]) for s, x in doc()["diem"].items() if x.get("domain")}
san(); truoc = khoa(); lm([ghim(i, so=7 - i) for i in range(1, 7)]); r = json.loads(K.lm_dong_bo("tt", im)); d = doc()
kt("S1: LiteMark đánh số lại ngược hoàn toàn → vị trí, tên, tên miền từng điểm không trật", all(d["toa_do"][str(i)] == TD(i) and d["diem"][str(i)]["ten"].startswith(f"TT{i:02d}") and d["diem"][str(i)]["lm_stt"] == str(7 - i) for i in range(1, 7)) and khoa() == truoc, d["toa_do"])
san(); d = doc(); d["toa_do"] = {str(i): TD(7 - i) for i in range(1, 7)}; [d["diem"][str(i)].update(lm_ten=f"TT{7 - i:02d} Chỗ {7 - i}") for i in range(1, 7)]; K._ghi_du_an("tt", d); lm([ghim(i) for i in range(1, 7)]); K.lm_dong_bo("tt", im); d = doc()
kt("S2: dữ liệu ĐÃ trật sẵn trên máy anh Huan → đồng bộ lại là đúng chỗ, tên miền giữ nguyên", all(d["toa_do"][str(i)] == TD(i) for i in range(1, 7)) and khoa() == truoc, d["toa_do"])
san(); moi = [10.9605, 106.8010]; lm([ghim(1), ghim(2, ten="TT02 Cổng chợ mới"), ghim(3, td=moi)] + [ghim(i) for i in (4, 5, 6)] + [ghim(7, ten="TT70 Điểm bổ sung")]); r = json.loads(K.lm_dong_bo("tt", im)); d = doc()
kt("S3: LiteMark sửa tên, dời ghim, thêm ghim → CamLink theo đúng, điểm mới được thêm, hồ sơ cài điểm 3 còn nguyên", d["diem"]["2"]["ten"] == "TT02 Cổng chợ mới" and d["toa_do"]["3"] == moi and d["ho_so"]["3"]["cam"] and d["diem"]["7"]["ten"] == "TT70 Điểm bổ sung" and d["toa_do"]["7"] == TD(7) and khoa() == truoc, d["diem"].get("7"))
kt("S3b: nói rõ đã đổi gì", r["doi_ten"] and r["doi_vi_tri"] and r["them"] == ["TT70 Điểm bổ sung"], r)
san(); lm([ghim(i) for i in (1, 2, 4, 5, 6)]); r = json.loads(K.lm_dong_bo("tt", im)); d = doc(); kt("S4: LiteMark xoá ghim → CamLink KHÔNG xoá điểm, chỉ báo", "3" in d["diem"] and d["ho_so"].get("3") and khoa() == truoc and any("TT03" in g for g in r["ghi_chu"]), r["ghi_chu"])
for ten, ds in (("trả về rỗng", []), ("trả về công trình khác", [{"stt": i, "ten": f"PL{i:02d}", "lat": 11.3 + i * .01, "lng": 107.1} for i in range(1, 7)])):
    san(); goc = json.dumps(doc(), sort_keys=True); lm(ds)
    try: K.lm_dong_bo("tt", im); loi = ""
    except RuntimeError as e: loi = str(e)
    kt(f"S5: LiteMark {ten} → không đổi gì, báo lỗi", loi and json.dumps(doc(), sort_keys=True) == goc, loi)
san(); lm([ghim(1), ghim(2), ghim(3, ten="TT03 A"), {**ghim(3, ten="TT03 B", td=[10.99, 106.9]), "stt": 8}, ghim(4), ghim(5), ghim(6)]); r = json.loads(K.lm_dong_bo("tt", im)); d = doc()
kt("S6: hai ghim trùng mã TT03 → chọn ghim ở đúng chỗ cũ, không chọn bừa", d["toa_do"]["3"] == TD(3), d["toa_do"]["3"])
du_an(); d = doc(); [d["diem"][s].update(ten=f"Điểm {s}", lm_ten="") for s in d["diem"]]; K._ghi_du_an("tt", d); lm([ghim(i, ten="", so=7 - i) for i in range(1, 7)]); K.lm_dong_bo("tt", im); d = doc()
kt("S7: ghim không đặt tên, số đảo ngược → ghép theo vị trí, không tin chữ 'Điểm 5'", all(d["toa_do"][str(i)] == TD(i) for i in range(1, 7)), d["toa_do"])
san(); lm([ghim(i, so=7 - i, ten=f"TT{i:02d} Tên mới {i}") for i in range(1, 7)]); K._SO_LM_LUC.clear(); K.lam_moi_so_ghim("tt", im, ep=True); d = doc()
kt("S8: mở app là tự đồng bộ tên + vị trí + số, không cần bấm", d["diem"]["4"]["ten"] == "TT04 Tên mới 4" and d["diem"]["4"]["so_lm"] == "3" and khoa() == truoc, d["diem"]["4"])
kq = K.gan_so_hien("tt", {"diem": [{"stt": "4", "ten": "tên cũ", "lat": 1, "lng": 1, "map": "cu"}]})["diem"][0]; kt("S9: màn Kiểm tra / Giám sát hiện tên + vị trí mới dù chưa quét lại", kq["ten"] == "TT04 Tên mới 4" and [kq["lat"], kq["lng"]] == TD(4) and str(TD(4)[0])[:6] in kq["map"], kq)
L._ghi("gan_tt.json", {"4": {"domain": "d4.ddns.net"}}); lm([ghim(i) for i in range(1, 7)]); d = doc(); K._SO_LM_LUC.clear()
gui = []; L._goi = (lambda g: lambda duong, du=None, cho=15: (gui.append(duong), (_ for _ in ()).throw(RuntimeError("mất mạng")))[1] if duong.endswith("/gan") else g(duong))(L._goi); L._ghi("gan_tt.json", {"3": {"domain": "d4.ddns.net"}}); K.lam_moi_so_ghim("tt", im, ep=True)
kt("S10: tin 'đã cài' đang chờ gửi được đổi theo số ghim mới, không gửi nhầm điểm", list(L._doc("gan_tt.json", {})) == ["4"], L._doc("gan_tt.json", {}))
san(); d = doc(); d["kho_ddns"] = kho_tt(("TT05", "", "d2.ddns.net", TD(5))); K._ghi_du_an("tt", d); lm([ghim(i) for i in range(1, 7)]); r = json.loads(K.lm_dong_bo("tt", im))
kt("S11: tên miền của TT05 (theo file bên cấp) đang nằm ở TT02 → báo để xem, KHÔNG tự đổi", any("d2.ddns.net" in g for g in r["ghi_chu"]) and khoa() == truoc, r["ghi_chu"])

J = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/java/vn/vinalite/camlink/MainActivity.kt"), encoding="utf-8").read()
kt("M1: nút là 'Lưu vào danh sách', không còn 'Lưu và cài'; lưu xong mới tới bước cài", "Lưu vào danh sách" in J and '"Lưu và cài"' not in J and "Đã lưu" in J)
kt("M2: soát tên miền đã cài trước khi hiện danh sách, chạy nền", "soat_ten_mien" in J and "soatTenMien(ma)" in J)
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_giu_du_lieu · dữ liệu dựng theo lời anh Huan + DNS thật, chưa chạy trên máy anh Huan")
