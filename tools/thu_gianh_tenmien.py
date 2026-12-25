# HAI ĐIỂM GIÀNH MỘT TÊN MIỀN (anh Huan 18/12/2026 13:01, điểm 42 TT12 và 43 TT13: "điểm 43 khi thì lên đúng 2 cam của điểm, khi lại lấy 1 cam của 42 qua").
# Đo được 18/12: tt-caubachdang2-loichinh → 14.167.203.55, đúng IP mà 17/12 tên miền tt-caubachdang2 trỏ tới → tên miền nhảy giữa hai modem.
# Dựng: cam ở modem điểm A khai NHẦM tên miền của điểm B → tên miền B lúc về modem B, lúc về modem A.
#  G1 tên miền B đang về modem A (cam mang MAC ghi lúc cài điểm A) → "TÊN MIỀN ĐANG BỊ ĐIỂM A GIÀNH", cam lạ không xanh, không ảnh (Giám sát không phát)
#  G2 không ghi MAC cam lạ vào dấu vết điểm B; điểm A không bị đụng
#  G3 Sửa từ xa: vào đúng cam khai nhầm ở modem A, ghi lại tên miền của A, ĐỌC LẠI đúng; cam khác không bị ghi
#  G4 sau khi sửa, tên miền B về lại modem B → điểm B lên đủ cam của nó, HOÀN THÀNH
#  G5 không có căn cứ MAC lúc cài (điểm cài tay) → app KHÔNG kết luận giành, không có nút ghi tên miền; cảnh báo vàng "cùng một cam ở hai tên miền" giữ như cũ
#  G6 điểm bình thường (cam đúng MAC) không bị báo
import os, sys, json, copy, tempfile, socket
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app/src/main/python"))
import camlink_tuxa as T
import camlink_litemark as L
C = T.C
dat = [0]
def kt(ten, dk, them=""):
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat[0] += 1; print("✓ " + ten)
TA, TB = "tt-a.ddns.net", "tt-b.ddns.net"
IPA, IPB = "14.0.0.1", "14.0.0.2"
# cam thật ở từng modem: (ip modem, cổng) → {mac, tm = tên miền cam đang khai}
CAM = {}
def dung(nham=True):
    CAM.clear()
    CAM.update({(IPA, 8080): {"mac": "AA:00:00:00:00:01", "tm": TA}, (IPA, 8081): {"mac": "AA:00:00:00:00:02", "tm": TB if nham else ""},
                (IPB, 8080): {"mac": "BB:00:00:00:00:01", "tm": TB}, (IPB, 8081): {"mac": "BB:00:00:00:00:02", "tm": ""}})
GIANH = [True]      # No-IP: cam nào báo sau cùng thì tên miền về modem đó; đang ở lượt cam khai nhầm (modem A) báo sau
def dns(d):
    giu = [ip for (ip, _), c in CAM.items() if c["tm"] == d]
    if not giu: raise OSError("không phân giải")
    if d == TB and IPA in giu and GIANH[0]: return IPA
    return IPB if d == TB and IPB in giu else giu[0]
GHI = []
def doc_tm(nt, ip, port, u, p): return CAM[(ip, int(port))]["tm"]
def nhap(host, http, cu, cp, dom, u, p):
    assert cp == "mk", "phải dùng mật khẩu cam của hệ thống"
    CAM[(host, int(http))]["tm"] = dom; GHI.append((host, int(http), dom, u)); return True, "DDNS đã nhập lại"
socket.gethostbyname = dns
C.ten_mien_tren_cam, T.nhap_ddns_qua = doc_tm, nhap
C.mo = lambda ip, p, cho=1: (ip, int(p)) in CAM
C.nen_tang = lambda ip, p: "oryza"
T.mang_dien_thoai_ok = lambda: True; T.cham = lambda *a, **k: "im_lang"; T.cham_tg = lambda *a, **k: ("im_lang", 1)
def kiem_diem(k, d, cd, anh_dir, ma, hs=None):
    ip = dns(d["domain"]); n = int(d["so"])
    cam = []
    for i in range(n):
        c = CAM.get((ip, 8080 + i))
        cam.append({"so": i + 1, "http": 8080 + i, "rtsp": [554, 5541][i], "web": f"http://{d['domain']}:{8080 + i}", "live": f"rtsp://admin:mk@{d['domain']}:{[554, 5541][i]}/",
                    "mac": c["mac"] if c else "", "anh": f"/tmp/{k}_{i}.jpg" if c else "", "muc": "xanh" if c else "do", "nhan": "Đạt" if c else "Không trả lời",
                    "nguyen_nhan": "", "viec": [], "sua": [], "t_http": "mo" if c else "im_lang", "khong_thay": not c})
    hong = [c for c in cam if c["muc"] != "xanh"]
    return {"stt": k, "so_hien": k, "ten": d["ten"], "domain": d["domain"], "ip": ip, "muc": "do" if hong else "xanh", "tong": "ĐẠT" if not hong else f"{n - len(hong)}/{n} cam đạt",
            "viec": [], "quet": {"so_quet": n - len(hong)}, "web_modem": "", "cam": cam, "so": n, "luc": "x"}
T.kiem_diem = kiem_diem
def du_an(co_hs=True):
    da = {"ten": "Thử", "diem": {"42": {"ten": "TT12", "domain": TA, "u": "ua", "p": "pa", "so": 2}, "43": {"ten": "TT13", "domain": TB, "u": "ub", "p": "pb", "so": 2}}, "ho_so": {}}
    if co_hs:
        da["ho_so"] = {"42": {"cam": [{"so": 1, "mac": "AA:00:00:00:00:01"}, {"so": 2, "mac": "aa:00:00:00:00:02"}]}, "43": {"cam": [{"so": 1, "mac": "BB:00:00:00:00:01"}, {"so": 2, "mac": "BB:00:00:00:00:02"}]}}
    return da
CD = {"cam_user": "admin", "cam_pw": "mk"}
g = tempfile.mkdtemp()
kiem = lambda da, chi=None: T.kiem_du_an(g, da, "thu", CD, lambda t: None, chi_diem=chi, tu_sua=False)

# ---------------- G1, G2
dung(); da = du_an(); r = kiem(da); d = {p["stt"]: p for p in r["diem"]}
b, a = d["43"], d["42"]
print("   ĐIỂM 43:", b["tong"], "·", b["cam"][0]["nguyen_nhan"][:230])
kt("G1: điểm 43 báo đúng tên: TÊN MIỀN ĐANG BỊ ĐIỂM 42 GIÀNH", b["tong"] == "TÊN MIỀN ĐANG BỊ ĐIỂM 42 GIÀNH" and b["muc"] == "do", b["tong"])
kt("G1: cam lạ không xanh, không ảnh → Giám sát không phát hình cam điểm 42 dưới tên điểm 43", all(c["muc"] != "xanh" and not c["anh"] for c in b["cam"]))
kt("G1: câu báo nói rõ căn cứ (MAC ghi lúc cài điểm 42) và có nút sửa", "AA:00:00:00:00:01" in json.dumps(b, ensure_ascii=False) and "lúc cài" in b["cam"][0]["nguyen_nhan"] and b["cam"][0]["sua"] == ["tra_ten_mien"])
kt("G2: điểm 42 vẫn đạt, không bị đụng", a["tong"] == "ĐẠT" and all(c["muc"] == "xanh" and c["anh"] for c in a["cam"]))
L.cap_nhat_vet(da, r)
kt("G2: MAC cam điểm 42 KHÔNG bị ghi vào dấu vết điểm 43", not [m for m in da["vet"].get("43", {}).get("mac", []) if m.startswith("AA")], da["vet"])
# ---------------- G3, G4
goc_cam = copy.deepcopy(CAM)
nk = []
r2 = T.sua_tat_ca(g, da, "thu", r, CD, nk.append, chi_diem=["43"])
print("   BÁO CÁO:", json.dumps(r2["bao_cao_sua"], ensure_ascii=False)[:600])
kt(f"G3: chỉ ghi lên ĐÚNG cam khai nhầm (modem điểm 42, cổng 8081), bằng tên miền + tài khoản No-IP của điểm 42 — {GHI}", GHI == [(IPA, 8081, TA, "ua")])
kt("G3: đọc lại trên cam đúng tên miền điểm 42; ba cam còn lại nguyên như cũ", CAM[(IPA, 8081)]["tm"] == TA and all(CAM[k] == goc_cam[k] for k in CAM if k != (IPA, 8081)))
d2 = {p["stt"]: p for p in r2["diem"]}
kt("G4: tên miền 43 về lại modem của nó → điểm 43 ĐẠT đủ 2 cam của chính nó", d2["43"]["tong"] == "ĐẠT" and [c["mac"] for c in d2["43"]["cam"]] == ["BB:00:00:00:00:01", "BB:00:00:00:00:02"], d2["43"])
kt("G4: báo cáo sửa HOÀN THÀNH, nêu cam nào đã sửa", r2["bao_cao_sua"][0]["ket_qua"] == "HOÀN THÀNH" and "8081" in json.dumps(r2["bao_cao_sua"], ensure_ascii=False))
# ---------------- G5: không có căn cứ MAC → không đoán
dung(); GIANH[0] = True; da = du_an(co_hs=False); r = kiem(da); d = {p["stt"]: p for p in r["diem"]}
kt("G5: chưa có MAC lúc cài của điểm nào → không kết luận giành tên miền", "GIÀNH" not in json.dumps(r["diem"], ensure_ascii=False) and "tra_ten_mien" not in json.dumps(r["diem"]) and all(c["anh"] for c in d["43"]["cam"]), d["43"]["tong"])
# ---------------- G6: bình thường
dung(nham=False); da = du_an(); r = kiem(da); d = {p["stt"]: p for p in r["diem"]}
kt("G6: hai điểm bình thường không bị báo", d["42"]["tong"] == d["43"]["tong"] == "ĐẠT" and "GIÀNH" not in json.dumps(r["diem"], ensure_ascii=False))
# G7 — dữ liệu thật 18/12 22:27 (file Excel anh Huan): điểm 3 TT25 quét đủ 3/3 cam mà bị báo "TÊN MIỀN ĐANG BỊ ĐIỂM 3 GIÀNH" — tự giành chính mình.
#      MAC đo lúc cài nằm trong hồ sơ của MỘT BẢN GHI CŨ CỦA CHÍNH ghim đó (LiteMark đánh số lại / điểm không còn trên LiteMark / cùng tên miền).
def thu7(cu, ip3=""):
    da7 = {"diem": {"3": dict({"ten": "TT25 (bản ghi cũ)", "so_lm": "3"}, **cu), "60": {"ten": "TT25", "so_lm": "3", "lm_stt": "3", "domain": "tt-25.ddns.net"},
                    "7": {"ten": "TT28", "so_lm": "7", "lm_stt": "7", "domain": "tt-28.ddns.net"}},
           "ho_so": {"3": {"cam": [{"so": i + 1, "mac": f"CC:00:00:00:00:0{i + 1}"} for i in range(3)]}}}
    p7 = {"stt": "60", "domain": "tt-25.ddns.net", "ip": "14.0.0.9", "muc": T.XANH, "tong": "ĐẠT", "viec": [], "cam": [{"so": i + 1, "mac": f"CC:00:00:00:00:0{i + 1}", "muc": T.XANH, "anh": "a.jpg"} for i in range(3)]}
    T.gianh_ten_mien(da7, [p7] + ([{"stt": "3", "domain": cu.get("domain", ""), "ip": ip3, "muc": T.XANH, "tong": "ĐẠT", "viec": [], "cam": []}] if ip3 else []))
    return p7
for ten, cu in (("điểm không còn trên LiteMark", {"lm_mat": True, "domain": "tt-cu.ddns.net"}), ("cùng tên miền", {"domain": "TT-25.ddns.net"}),
                ("cùng số ghim LiteMark", {"lm_stt": "3", "domain": "tt-cu.ddns.net"}), ("bản ghi cũ không có tên miền", {})):
    p7 = thu7(cu)
    kt(f"G7: MAC nằm ở bản ghi cũ của chính ghim này ({ten}) → không báo giành, cam giữ xanh và giữ ảnh", "gianh" not in p7 and p7["tong"] == "ĐẠT" and all(c["muc"] == T.XANH and c["anh"] for c in p7["cam"]))
p7 = thu7({"lm_stt": "9", "so_lm": "9", "domain": "tt-khac.ddns.net"}, ip3="14.0.0.9")
kt("G7: MAC thuộc một điểm KHÁC thật sự và hai tên miền đang về CÙNG một IP → vẫn báo giành như cũ", p7.get("gianh", {}).get("stt") == "3")
p7 = thu7({"lm_stt": "9", "so_lm": "9", "domain": "tt-khac.ddns.net"}, ip3="14.0.0.77")
kt("G8 (19/12, TT25 / TT43 thật): điểm kia ở IP khác → MAC nằm nhầm hồ sơ, không phải giành: giữ ĐẠT, giữ hình", "gianh" not in p7 and all(c["anh"] for c in p7["cam"]))

# G9 (25/12, anh Huan chốt + hồ sơ Tân Triều 2 TT43/TT14): CAM CÓ HÌNH = ĐẠT dù DDNS nào. MAC lệch hồ sơ mà KHÔNG chứng minh được điểm khác
#      thì chỉ là CẢNH BÁO "DDNS có thể chưa đúng điểm", KHÔNG hạ xuống CHƯA ĐẠT (trước đây hạ màu vàng → hồ sơ đếm chưa đạt).
dung(nham=False)
CAM[(IPA, 8081)]["mac"] = "ZZ:00:00:00:00:99"   # cam điểm 42 CÓ HÌNH nhưng MAC không nằm trong hồ sơ, không trùng điểm nào, IP riêng
da = du_an(); r = kiem(da); d = {p["stt"]: p for p in r["diem"]}
a = d["42"]
print("   G9 điểm 42:", a["tong"], "·", a["cam"][1].get("nguyen_nhan", "")[:120], "· canh_bao:", a["cam"][1].get("canh_bao"))
kt("G9: cam có hình + MAC lệch (không giành) → điểm VẪN ĐẠT, cam giữ xanh + giữ hình",
   a["tong"] == "ĐẠT" and all(c["muc"] == "xanh" and c["anh"] for c in a["cam"]), a["tong"])
kt("G9: vẫn CÓ cảnh báo để người đọc biết DDNS có thể chưa đúng điểm",
   any(c.get("canh_bao") for c in a["cam"]) and "chưa" in json.dumps(a["cam"][1], ensure_ascii=False).lower(), a["cam"][1].get("canh_bao"))

print(f"KẾT QUẢ: {dat[0]} mục đạt — thu_gianh_tenmien")
