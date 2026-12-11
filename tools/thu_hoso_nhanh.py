# 2.21.1 — MỤC "HỒ SƠ HỆ THỐNG CAMERA HIỆN TẠI" PHẢI NHANH (anh Huan chốt 11/12/2026 23:21)
#  Thật: bấm mục Hồ sơ → chờ rất lâu không thấy gì, các mục khác trong tab Thêm cũng chậm → tưởng app không chạy, không xuất được file.
#  Gốc (đọc code + đo): (1) mở mục là vẽ lại PDF của MỌI dự án rồi mới hiện danh sách, không báo gì; (2) "file vừa bị ghi lại" bị coi là
#  "dữ liệu đổi" (file dự án ghi lại mỗi 10 phút khi làm mới số ghim) → gần như lần nào cũng vẽ; (3) ảnh cam nhét nguyên cỡ gốc → PDF hàng chục MB;
#  (4) các mục tab Thêm gọi lõi trên luồng màn hình, phải chờ lúc hồ sơ đang vẽ.
#  Đạt khi:
#   Q1  mở mục Hồ sơ: 0 lần vẽ PDF, danh sách vẫn đủ dự án + số cam đạt
#   Q2  bấm một dự án: chỉ vẽ dự án ĐÓ; mở lại khi dữ liệu không đổi (kể cả file nguồn vừa bị ghi lại): 0 lần vẽ; dữ liệu đổi thật: vẽ lại
#   Q3  Tân Triều 80 cam ảnh 2560×1440: PDF ≤ 3 MB, vẽ nhanh hơn cách cũ (ảnh gốc) trong cùng lượt đo; ảnh trong PDF còn ≥ 600 px
#   Q4  đang lập hồ sơ có tiến độ i/N; bấm lần hai không chạy trùng
#   Q5  làm mới số ghim mà không đổi gì → không ghi lại file dự án
#   Q6  app ghi giờ từng bước lập hồ sơ vào ketqua/camlink_hoso_gio.txt
#   Q7  màn hình: mục Hồ sơ dùng ho_so_mo + tiến độ; Theo dõi / Sơ đồ / Gửi kết quả / Dự án gọi lõi ở luồng nền
# Chạy: python3 tools/thu_hoso_nhanh.py
import os, sys, json, shutil, tempfile, time, threading, re
os.environ["CAMLINK_THU_NOI_BO"] = "1"
GOC_KHO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(GOC_KHO, "app/src/main/python"))
G = os.path.join(tempfile.gettempdir(), "camlink_thu", "hoso_nhanh"); shutil.rmtree(G, True); os.makedirs(G + "/ketqua")
import camlink_core as K, camlink_dt as C, camlink_tuxa as T, camlink_hoso as H, camlink_litemark as L
from PIL import Image
K.khoi_tao(G)
cd = C.doc_cai_dat(); cd.update(cam_user="admin", cam_pw="PassCam@1"); C.ghi_cai_dat(cd)

hong = []
def kt(ten, dk, them=""):
    print(("✓ " if dk else "✖ TRƯỢT: ") + ten + (f"   [{them}]" if them and not dk else ""))
    if not dk:
        hong.append(ten)

# ảnh cỡ cam 4MP thật (2560×1440, vài trăm KB) — dựng một lần rồi chép cho từng cam
ANH_GOC = os.path.join(G, "goc.jpg")
Image.effect_noise((2560, 1440), 9).convert("RGB").save(ANH_GOC, "JPEG", quality=75)

def du_an(ten, n_diem, so_cam, da_cai):
    ma = K._ma(K._ten_tu_file(ten + ".xlsx"))
    dd = {str(i): {"ten": f"Điểm {i}", "domain": f"{ma[:6]}{i}.ddns.net", "u": "u", "p": "p", "so": so_cam} for i in range(1, n_diem + 1)}
    K._ghi_du_an(ma, {"ten": ten, "diem": dd, "toa_do": {str(i): [11.0 + i * 0.001, 106.8] for i in range(1, n_diem + 1)},
                       "da_xong": {str(i): "x" for i in da_cai}, "ho_so": {}})
    ds = []
    for i in da_cai:
        cams = []
        for n in range(so_cam):
            f = os.path.join(G, "ketqua", f"tuxa_{ma}_{i}_p{8080 + n}.jpg"); shutil.copy(ANH_GOC, f)
            cams.append({"so": n + 1, "http": 8080 + n, "rtsp": 554 if n == 0 else 5540 + n, "muc": "xanh", "nhan": "ĐẠT", "user": "admin", "pass": "PassCam@1",
                         "anh": f, "anh_url": f"http://{ma[:6]}{i}.ddns.net:{8080 + n}/anh.jpg"})
        ds.append({"stt": str(i), "ten": f"Điểm {i}", "domain": f"{ma[:6]}{i}.ddns.net", "muc": "xanh", "tong": "ĐẠT", "cam": cams})
    T.ghi_lich_su(G, ma, {"luc": "15:33:10 11/12/2026", "diem": ds})
    return ma

# dữ liệu giống máy anh Huan: Tân Triều 48 điểm × 4 cam, mới lắp 20 điểm (80 cam) · Phú Lý 11 điểm × 2 cam đã xong · Tà Lài 2 điểm
tt = du_an("Cam an ninh tan trieu 2", 48, 4, range(1, 21))
pl = du_an("Camera Xa Phu Ly", 11, 2, range(1, 12))
tl = du_an("Ta Lai mo rong", 2, 1, range(1, 3))

ve = []                      # mỗi lần lõi vẽ PDF ghi lại mã dự án
_ve_goc = H.ve_pdf
def _dem(m, duong, *a, **k):
    ve.append(m["ma"]); return _ve_goc(m, duong, *a, **k)
H.ve_pdf = _dem

# ================= Q1: mở mục Hồ sơ — hiện danh sách ngay, không vẽ gì
t0 = time.time(); ds = json.loads(K.ho_so_ds()); g_ds = time.time() - t0
kt("Q1a: mở mục Hồ sơ KHÔNG vẽ PDF nào (trước: vẽ cả 3 dự án rồi mới hiện danh sách)", ve == [], ve)
kt("Q1b: danh sách vẫn đủ 3 dự án đã cài, đúng số cam đạt (Tân Triều 80/192 · Phú Lý 22/22 · Tà Lài 2/2)",
   {x["ma"]: (x["dat"], x["cam"]) for x in ds} == {tt: (80, 192), pl: (22, 22), tl: (2, 2)}, [(x.get("ten"), x.get("dat"), x.get("cam")) for x in ds])
kt("Q1c: dòng chưa có file nói rõ 'chưa lập' (can_ve) để màn hình ghi 'bấm để lập', không giả là đã có", all(x.get("can_ve") is True and x.get("tep") == "" for x in ds), ds)

# ================= Q2: bấm một dự án — chỉ vẽ dự án đó; không đổi thì không vẽ lại
mo = getattr(K, "ho_so_mo", None)
kt("Q2-: lõi có ho_so_mo(ma) và ho_so_tien_do()", callable(mo) and callable(getattr(K, "ho_so_tien_do", None)))
if not callable(mo):
    print(f"\nKẾT QUẢ: HỎNG {len(hong)} mục (chưa có ho_so_mo)"); sys.exit(1)
r = json.loads(mo(pl))
kt("Q2a: bấm Phú Lý → chỉ vẽ Phú Lý, trả đường file PDF", ve == [pl] and r.get("tep") and os.path.exists(r["tep"]) and not r.get("loi"), (ve, r))
ve.clear(); r2 = json.loads(mo(pl))
kt("Q2b: bấm lại, dữ liệu không đổi → 0 lần vẽ, mở file ngay", ve == [] and r2.get("tep") == r["tep"], ve)
time.sleep(1.1)
os.utime(os.path.join(K._thu_muc_du_an(), pl + ".json")); os.utime(T._f_lich_su(G, pl))      # file nguồn bị ghi lại (làm mới số ghim, Giám sát…) nhưng nội dung y nguyên
ve.clear(); mo(pl); ds2 = {x["ma"]: x for x in json.loads(K.ho_so_ds())}
kt("Q2c: file dự án + file lịch sử vừa bị ghi lại mà NỘI DUNG không đổi → vẫn 0 lần vẽ (trước: vẽ lại)", ve == [] and ds2[pl]["can_ve"] is False and ds2[pl]["tep"], (ve, ds2[pl]))
da = K._doc_du_an(pl); da["toa_do"]["8"] = [11.5, 107.9]; K._ghi_du_an(pl, da)
kt("Q2d: dữ liệu đổi THẬT (sửa toạ độ ghim 8) → danh sách báo cần lập lại", {x["ma"]: x for x in json.loads(K.ho_so_ds())}[pl]["can_ve"] is True)
ve.clear(); r3 = json.loads(mo(pl))
kt("Q2e: … bấm vào là vẽ lại đúng 1 lần, file mang toạ độ mới", ve == [pl] and b"destination=11.500000,107.900000" in open(r3["tep"], "rb").read(), ve)
ls = json.load(open(T._f_lich_su(G, pl), encoding="utf-8")); ls["diem"][5]["cam"][0].update(muc="do", nhan="Mất kết nối", anh=""); ls["diem"][5]["muc"] = "do"
T.ghi_lich_su(G, pl, ls); ve.clear(); K.ho_so_tu_dong(pl)
kt("Q2f: sau lượt kiểm có cam rớt → hồ sơ TỰ cập nhật như anh Huan chốt 26/11 (1 lần vẽ)", ve == [pl], ve)
ve.clear(); K.ho_so_tu_dong(pl)
kt("Q2g: lượt kiểm kế tiếp kết quả y nguyên → tự động KHÔNG vẽ lại (không chiếm máy vô ích)", ve == [], ve)
open(H.tep(G, pl) + ".ban", "w").write("2.12.22"); ve.clear(); mo(pl)
kt("Q2h: file do bản app CŨ vẽ → vẫn vẽ lại (giữ bài học 27/11)", ve == [pl], ve)

# ================= Q3: Tân Triều 80 cam ảnh 2560×1440 — file nhẹ, vẽ nhanh hơn cách cũ
m = H.du_lieu(G, tt)
os.makedirs(G + "/do"); f_cu = os.path.join(G, "do", "cu.pdf"); f_moi = os.path.join(G, "do", "moi.pdf")      # ảnh nhỏ / QR dựng sẵn nằm ở G/anh_nho → lượt đầu thật sự chưa có gì sẵn
try:
    _ve_goc(m, os.path.join(G, "do", "nong.pdf"), rong_anh=0)      # làm nóng (nạp thư viện PDF) để hai lượt đo công bằng
    t0 = time.time(); _ve_goc(m, f_cu, rong_anh=0); g_cu = time.time() - t0      # cách cũ: ảnh gốc
    t0 = time.time(); _ve_goc(m, f_moi); g_moi = time.time() - t0                 # cách mới, lượt ĐẦU (chưa có ảnh nhỏ sẵn)
    t0 = time.time(); _ve_goc(m, f_moi); g_moi2 = time.time() - t0                # cách mới, lượt sau
    mb_cu, mb_moi = os.path.getsize(f_cu) / 1e6, os.path.getsize(f_moi) / 1e6
    print(f"   đo: cách cũ {g_cu:.2f}s · {mb_cu:.1f} MB   |   cách mới lượt đầu {g_moi:.2f}s, lượt sau {g_moi2:.2f}s · {mb_moi:.1f} MB   |   mở danh sách {g_ds * 1000:.0f} ms")
    kt("Q3a: PDF Tân Triều 80 cam ≤ 3 MB (cách cũ ≥ 20 MB)", mb_moi <= 3 and mb_cu >= 20, (mb_moi, mb_cu))
    kt("Q3b: vẽ nhanh hơn cách cũ ngay trong cùng lượt đo (cả lượt đầu lẫn lượt sau)", g_moi < g_cu and g_moi2 < g_cu, (g_cu, g_moi, g_moi2))
    rong = [int(x) for x in re.findall(rb"/Width (\d+)", open(f_moi, "rb").read())]
    kt("Q3c: ảnh cam trong PDF còn ≥ 600 px ngang (ô in 44 mm → trên 340 điểm/inch, nhìn rõ) và không còn ảnh 2560 px", rong and max(rong) <= 700 and sum(1 for x in rong if x >= 600) >= 80, sorted(set(rong)))
    kt("Q3d: ảnh GỐC trên máy không bị đụng tới (QR vẫn mở ảnh cam cỡ gốc; các màn khác vẫn dùng ảnh gốc)",
       Image.open(m["diem"][0]["cam"][0]["anh"]).size == (2560, 1440) and all(c["qr"].endswith("/anh.jpg") for p in m["diem"][:20] for c in p["cam"]))
    kt("Q3e: ảnh nhỏ KHÔNG nằm trong ketqua/ (không lẫn vào file gửi kết quả)", not [f for f in os.listdir(G + "/ketqua") if "nho" in f.lower()], os.listdir(G + "/ketqua")[:5])
except TypeError as e:
    kt("Q3: ve_pdf nhận rong_anh (0 = ảnh gốc như cũ, mặc định thu nhỏ)", False, e)

# ================= Q4: tiến độ + không chạy trùng
ve.clear(); td = []; kq = {}
def chay(ten):
    kq[ten] = json.loads(mo(tt))
a = threading.Thread(target=chay, args=("a",)); a.start()
time.sleep(0.05)
b = threading.Thread(target=chay, args=("b",)); b.start()      # bấm lần hai khi lần một đang chạy
while a.is_alive():
    td.append(json.loads(K.ho_so_tien_do())); time.sleep(0.02)
a.join(); b.join(); cuoi = json.loads(K.ho_so_tien_do())
dang = [x for x in td if x.get("chay")]
kt("Q4a: đang lập hồ sơ thì hỏi được tiến độ: đang chạy, đúng dự án, có tổng N > 0 và phần trăm", dang and all(x["ma"] == tt and x["n"] > 0 and 0 <= x["phan_tram"] <= 100 for x in dang), td[:3])
kt("Q4b: tiến độ thật sự nhích lên (ít nhất 3 mức khác nhau), không đứng yên rồi nhảy 100%", len({x["phan_tram"] for x in dang}) >= 3, sorted({x["phan_tram"] for x in dang}))
kt("Q4c: xong thì báo hết chạy", cuoi.get("chay") is False, cuoi)
kt("Q4d: bấm lần hai lúc đang chạy → KHÔNG vẽ trùng (vẽ đúng 1 lần), lần hai được báo 'đang lập' hoặc nhận luôn file vừa xong",
   ve == [tt] and kq["a"].get("tep") and (kq["b"].get("ban") or kq["b"].get("tep")), (ve, kq.get("b")))

# ================= Q5: làm mới số ghim không đổi gì → không ghi lại file dự án
da = K._doc_du_an(tl); da["litemark"] = {"id": "ct1"}; K._ghi_du_an(tl, da)
goi = []
L._goi = lambda duong, **k: (goi.append(duong), {"diem": []})[1]
f_da = os.path.join(K._thu_muc_du_an(), tl + ".json")
K.lam_moi_so_ghim(tl, lambda s: None, ep=True); t1 = os.path.getmtime(f_da); nd1 = open(f_da, encoding="utf-8").read()
time.sleep(1.1); n_goi = len(goi)
K.lam_moi_so_ghim(tl, lambda s: None, ep=True)
kt("Q5a: làm mới số ghim, LiteMark trả về không đổi gì → file dự án KHÔNG bị ghi lại", os.path.getmtime(f_da) == t1 and open(f_da, encoding="utf-8").read() == nd1 and len(goi) == n_goi + 1)
n_goi = len(goi); K.lam_moi_so_ghim(tl, lambda s: None)
kt("Q5b: vẫn giữ nhịp tối đa 10 phút/lần (gọi lại ngay thì không hỏi LiteMark nữa)", len(goi) == n_goi, len(goi) - n_goi)

# ================= Q6: ghi giờ từng bước
f_gio = os.path.join(G, "ketqua", "camlink_hoso_gio.txt")
nd = open(f_gio, encoding="utf-8").read() if os.path.exists(f_gio) else ""
dong = [x for x in nd.splitlines() if tt in x]
kt("Q6a: mỗi lần lập hồ sơ ghi một dòng vào ketqua/camlink_hoso_gio.txt: dự án, số cam, giây từng bước (ảnh, mã QR, dựng trang), cỡ file",
   dong and all(k in dong[-1] for k in ("cam", "ảnh", "QR", "dựng trang", "MB", "tổng")), nd[-300:])
kt("Q6b: file ghi giờ không chứa mật khẩu và không phình mãi (giữ ≤ 60 dòng)", "PassCam@1" not in nd and len(nd.splitlines()) <= 60)

# ================= Q7: màn hình
kt_ = open(os.path.join(GOC_KHO, "app/src/main/java/vn/vinalite/camlink/MainActivity.kt"), encoding="utf-8").read()
td_ = open(os.path.join(GOC_KHO, "app/src/main/java/vn/vinalite/camlink/TheoDoi.kt"), encoding="utf-8").read()
def than(src, ten):      # thân hàm Kotlin 'fun ten(' tới hàm kế tiếp
    i = src.index("fun " + ten + "(")
    j = re.search(r"\n    (?:private |override |@)", src[i + 10:])
    return src[i:i + 10 + (j.start() if j else len(src))]
hs = than(kt_, "hoSoNghiemThu") + (than(kt_, "lapHoSo") if "fun lapHoSo(" in kt_ else "")
kt("Q7a: mục Hồ sơ: bấm dự án gọi ho_so_mo ở luồng nền + hỏi ho_so_tien_do để hiện %, hộp tiến độ không bấm ra ngoài được (chặn bấm trùng)",
   "ho_so_mo" in hs and "ho_so_tien_do" in hs and "setCancelable(false)" in hs and "thread" in hs)
kt("Q7b: dòng chưa có / đã cũ ghi rõ 'bấm để lập', không im lặng", "bấm để lập" in hs or "bấm để cập nhật" in hs)
for ten, src in (("moSoDoGanNhat", kt_), ("guiKetQua", kt_), ("dungTrangDuAn", kt_), ("danhSach", td_)):
    t = than(src, ten)
    goi_loi = [x.start() for x in re.finditer(r"callAttr\(|\bds\(\)", t)]
    kt(f"Q7c: {ten} gọi lõi ở luồng nền (không giữ luồng màn hình)", goi_loi and "thread" in t and t.index("thread") < goi_loi[0], t[:160])

print(f"\nKẾT QUẢ: {'ĐẠT' if not hong else 'HỎNG ' + str(len(hong)) + ' mục'} — {'đủ' if not hong else 'còn trượt'} trên thiết bị giả; màn hình chưa thử trên thiết bị thật")
sys.exit(1 if hong else 0)
