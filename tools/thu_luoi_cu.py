# 25/12 (anh Huan, điểm 42 TT12 / 43 TT13 Tân Triều 2): TT13 KHÔNG còn tên miền trong dự án (tên miền đã chuyển cho TT12),
# nhưng lưới Giám sát vẫn hiện 2 ô cam cũ của TT13 lấy từ lịch sử 18/12 — link xem trùng link cam TT12 nên hình TT12 hiện dưới tên TT13.
# Mẫu dựng theo file thật 25/12 17:49 (TT12 = tt-caubachdang2, TT13 cột Domain trống). Tên miền là tên giả, không gọi mạng.
import os, sys, json, shutil, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../app/src/main/python'))
import camlink_core as K, camlink_tuxa as T
G = os.path.join(tempfile.gettempdir(), "camlink_thu", "luoicu"); shutil.rmtree(G, True); os.makedirs(G + "/ketqua")
K.khoi_tao(G)
dat = 0
def kt(ten, dk):
    global dat
    assert dk, "HỎNG: " + ten
    dat += 1; print("✓", ten)

ma = "tt2"
DOM = "tt-cau-gia.ddns.net"
def cam(dom, so): return {"so": so, "http": 8079 + so, "rtsp": 554, "muc": "xanh", "nhan": "Đạt", "anh": "a.jpg",
                          "live": f"rtsp://u:p@{dom}:554/snl/live/1/1", "web": f"http://{dom}:{8079 + so}"}
da = {"ten": "TT2", "diem": {"42": {"ten": "TT12", "domain": DOM, "so": 1, "bs": 0, "u": "", "p": ""},
                             "43": {"ten": "TT13", "domain": "", "so": 2, "bs": 0, "u": "", "p": ""},      # tên miền đã chuyển sang TT12
                             "45": {"ten": "TT14", "domain": "tt-xr-gia.ddns.net", "so": 1, "bs": 0, "u": "", "p": ""}}}
K._ghi_du_an(ma, da)
p42 = {"stt": "42", "ten": "TT12", "domain": DOM, "muc": "xanh", "tong": "ĐẠT", "cam": [cam(DOM, 1)]}
p43 = {"stt": "43", "ten": "TT13", "domain": DOM, "muc": "xanh", "tong": "ĐẠT", "cam": [cam(DOM, 1), cam(DOM, 2)]}      # bản ghi cũ 18/12
p45 = {"stt": "45", "ten": "TT14", "domain": "tt-cu-gia.ddns.net", "muc": "xanh", "tong": "ĐẠT", "cam": [cam("tt-cu-gia.ddns.net", 1)]}   # tên miền điểm đã đổi
ls = {"du_an": "TT2", "luc": "25/12/2026 17:49", "dat": 1, "tong_cam": 1, "diem": [p42, dict(p45)], "ngoai_luot": {"43": p43}}
T.ghi_lich_su(G, ma, ls)

r = json.loads(K.tuxa_gan_nhat(ma))
stt = [p["stt"] for p in r["diem"]]
kt("L1: điểm còn đúng tên miền (TT12) vẫn có trong kết quả gần nhất", "42" in stt)
kt("L2: bản ghi cũ của điểm KHÔNG còn tên miền (TT13) bị loại khỏi phần ngoài lượt — không hiện cam cũ dưới tên điểm này",
   "43" not in (r.get("ngoai_luot") or {}) and "43" not in stt)
kt("L3: bản ghi mang tên miền CŨ của điểm (điểm đã đổi tên miền) cũng bị loại — chờ kiểm lại theo tên miền mới", "45" not in stt)
live = [c["live"] for p in r["diem"] + list((r.get("ngoai_luot") or {}).values()) for c in p["cam"]]
kt("L4: không còn hai ô cam của hai điểm khác nhau dùng chung một link xem", len(live) == len(set(live)))

# điểm vẫn giữ tên miền nhưng nằm ở phần ngoài lượt (không quét lần gần nhất) thì GIỮ
ls2 = {"du_an": "TT2", "luc": "x", "dat": 0, "tong_cam": 0, "diem": [], "ngoai_luot": {"42": p42, "43": p43}}
T.ghi_lich_su(G, ma, ls2)
r2 = json.loads(K.tuxa_gan_nhat(ma))
kt("L5: điểm ngoài lượt mà tên miền còn đúng thì giữ nguyên (không lọc oan)", "42" in (r2.get("ngoai_luot") or {}) and "43" not in (r2.get("ngoai_luot") or {}))
g = K.giam_sat_ds(ma)
kt("L6: lưới Giám sát không còn điểm TT13", '"TT13"' not in g)
print(f"KẾT QUẢ: {dat} mục đạt — thu_luoi_cu")
