# 2.35.1 — anh Huan 19/12/2026 12:04: "dữ liệu xuất ra app đang đổ sai ddns tùm lum… điểm 3 trên app là modathanhphu, trên file lại là ngabadongkhoi".
# Gốc (đọc từ ảnh báo cáo + màn app): báo cáo PDF / Excel đánh số điểm bằng SỐ NỘI BỘ của CamLink ("Điểm 3. TT25"), còn màn app và LiteMark
# dùng SỐ GHIM LiteMark (TT25 là điểm 2, điểm 3 là TT43). Tên miền không sai; hai tài liệu gọi cùng một điểm bằng hai số. Ngay trong một dòng
# báo cáo còn lẫn cả hai ("Điểm 3. TT25 … modem của điểm 3. TT43").
# Đạt khi: mọi thứ người dùng đọc (hồ sơ PDF, Excel kiểm tra, Excel khảo sát, phiếu, bản đồ, nhật ký cài) ghi số điểm theo LiteMark, xếp theo số đó.
# Kèm: "tên miền bị điểm khác giành" chỉ được kết luận khi hai tên miền đang về CÙNG một IP (TT25 / TT43 ở hai IP khác nhau mà vẫn bị báo).
import os, sys, json, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/"); sys.path.insert(0, R + "python")
import camlink_core as K
import camlink_tuxa as T
import camlink_hoso as H
G = tempfile.mkdtemp(prefix="camlink_sodiem_"); K.khoi_tao(G); os.makedirs(K._thu_muc_du_an(), exist_ok=True); os.makedirs(os.path.join(G, "ketqua"), exist_ok=True); dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten)
# số nội bộ → (tên, số ghim LiteMark, tên miền) đúng như dự án Tân Triều 2 của anh Huan
BANG = {"1": ("TT24", "1", "tt-quanlau757"), "2": ("TT26", "4", "tt-ngabadenvang"), "3": ("TT25", "2", "tt-ngabadongkhoi"), "4": ("TT43", "3", "tt-modathanhphu"), "6": ("TT50", "46", "tt-duongso7kcn")}
K._ghi_du_an("tt", {"ten": "TT2", "nguon": "litemark", "litemark": {"id": "x"}, "toa_do": {k: [11.0 + int(k) / 1000, 106.8] for k in BANG},
                    "diem": {k: {"ten": t, "so_lm": s, "lm_stt": s, "lm_hien": 1, "so": 1, "bs": 0, "domain": d + ".ddns.net", "u": "u", "p": "p"} for k, (t, s, d) in BANG.items()}})
da = K._doc_du_an("tt")
cam = lambda dom, muc="xanh": [{"so": 1, "muc": muc, "http": 8080, "rtsp": 554, "web": f"http://{dom}:8080", "live": "rtsp://x", "user": "admin", "pass": "x", "nhan": "", "viec": [], "bang_chung": []}]
kq = {"du_an": "TT2", "ma": "tt", "luc": "19/12/2026 12:00", "dat": 4, "tong_cam": 5, "diem": [
    {"stt": k, "so_hien": s, "ten": t, "domain": d + ".ddns.net", "ip": f"14.0.0.{k}", "muc": "xanh", "tong": "ĐẠT", "viec": [], "cam": cam(d + ".ddns.net"), "lat": 11.0, "lng": 106.8, "map": "https://maps"} for k, (t, s, d) in BANG.items()]}
T.ghi_lich_su(G, "tt", kq)
dung = [("1", "TT24"), ("2", "TT25"), ("3", "TT43"), ("4", "TT26"), ("46", "TT50")]
# ---- hồ sơ PDF
m = H.du_lieu(G, "tt")
kt("D1: hồ sơ hệ thống camera: số điểm theo LiteMark, xếp theo số đó (TT25 là điểm 2, TT43 là điểm 3)", [(d.get("so_hien"), d["ten"]) for d in m["diem"]] == dung, [(d.get("so_hien"), d["ten"]) for d in m["diem"]])
src = open(R + "python/camlink_hoso.py", encoding="utf-8").read()
kt("D2: trang PDF in số điểm theo LiteMark ở cả bảng tổng lẫn tiêu đề từng điểm", 'P(p["stt"], 9)' not in src and 'Điểm {_xml(p["stt"])}' not in src and src.count('p["so_hien"]') >= 2)
# ---- Excel kiểm tra từ xa
import openpyxl
wb = openpyxl.load_workbook(T.xuat_excel(G, kq))
cot = lambda ws, dau: [(str(r[0]), r[1]) for r in ws.iter_rows(min_row=dau, values_only=True) if r[0] is not None]
kt("D3: Excel kiểm tra: cột No của tờ chi tiết theo LiteMark, xếp theo số", cot(wb["Kiem tra tu xa"], 3) == dung, cot(wb["Kiem tra tu xa"], 3))
kt("D4: Excel kiểm tra: tờ Tổng hợp cũng vậy", cot(wb["Tong hop"], 4) == dung, cot(wb["Tong hop"], 4))
wb = openpyxl.load_workbook(T.xuat_khao_sat_hieu_chinh(G, da, kq))
kt("D5: Excel khảo sát hiệu chỉnh: cột No theo LiteMark, xếp theo số", cot(wb.active, 3) == dung, cot(wb.active, 3))
# ---- phiếu, bản đồ
p25 = next(p for p in kq["diem"] if p["ten"] == "TT25")
kt("D6: phiếu báo sự cố ghi 'Điểm 2: TT25'", "Điểm 2: TT25" in T.phieu_bao_mang(kq, p25), T.phieu_bao_mang(kq, p25)[:120])
kt("D7: bản đồ ghi 'Điểm 2. TT25'", "Điểm 2. TT25" in open(T.ban_do_html(kq, G), encoding="utf-8").read())
dt = open(R + "python/camlink_dt.py", encoding="utf-8").read()
kt("D8: nhật ký lượt cài mở đầu bằng số điểm theo LiteMark", '=== Điểm {stt}:' not in dt and "=== Điểm {so_hien}" in dt)
# ---- báo giành
ho_so = {"4": {"cam": [{"so": i + 1, "mac": f"78:CE:A5:00:8B:5{i}"} for i in range(3)]}}      # MAC 3 cam của TT25 nằm trong hồ sơ lượt cài của TT43
def thu(ip43):
    ds = [{"stt": "3", "so_hien": "2", "domain": "tt-ngabadongkhoi.ddns.net", "ip": "14.167.203.25", "muc": T.XANH, "tong": "ĐẠT", "viec": [], "cam": [{"so": i + 1, "mac": f"78:CE:A5:00:8B:5{i}", "muc": T.XANH, "anh": "a.jpg"} for i in range(3)]},
          {"stt": "4", "so_hien": "3", "domain": "tt-modathanhphu.ddns.net", "ip": ip43, "muc": T.XANH, "tong": "ĐẠT", "viec": [], "cam": [{"so": 1, "mac": "78:CE:A5:00:8B:99", "muc": T.XANH, "anh": "b.jpg"}]}]
    T.gianh_ten_mien(dict(da, ho_so=ho_so), ds); return ds[0]
p = thu("14.167.203.77")
kt("D9: TT25 và TT43 ở HAI IP khác nhau → không phải giành tên miền: TT25 giữ ĐẠT, giữ hình (dữ liệu thật 19/12)", "gianh" not in p and p["tong"] == "ĐẠT" and all(c["anh"] for c in p["cam"]), p["tong"])
p = thu("14.167.203.25")
kt("D10: hai tên miền về CÙNG một IP → vẫn báo giành như cũ, gọi điểm kia bằng số LiteMark (điểm 3)", p.get("gianh", {}).get("stt") == "4" and "ĐIỂM 3 GIÀNH" in p["tong"], p["tong"])
p = thu("")
kt("D11: chưa biết tên miền điểm kia đang về đâu → không kết luận giành", "gianh" not in p)
print(f"KẾT QUẢ: {dat} mục đạt — thu_so_diem")
