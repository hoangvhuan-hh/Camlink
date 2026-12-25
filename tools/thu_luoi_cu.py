# 25/12 19:35 — anh Huan CHỐT LẠI sau bản 2.39.0: "không được động vào dữ liệu gốc làm mất hình ảnh đã cài trước đó".
# 2.39.0 tôi cho ẨN bản ghi kiểm cũ của điểm không còn / đã đổi tên miền → điểm 43 (2 cam đang lên) mất view. SAI: hình đã cài là của người dùng,
# app không tự ẩn, tự bỏ; chỉ người dùng xóa (nút Xóa khung). Bài này canh: hình cũ luôn còn hiện, file lịch sử không bị ghi đè.
# Bối cảnh cũ — 25/12 (anh Huan, điểm 42 TT12 / 43 TT13 Tân Triều 2): TT13 KHÔNG còn tên miền trong dự án (tên miền đã chuyển cho TT12),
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

f_ls = T._f_lich_su(G, ma)
goc = open(f_ls, encoding="utf-8").read()
r = json.loads(K.tuxa_gan_nhat(ma))
stt = [p["stt"] for p in r["diem"]]
kt("L1: điểm còn đúng tên miền (TT12) có trong kết quả gần nhất", "42" in stt)
kt("L2: hình đã cài của điểm KHÔNG còn tên miền trong hồ sơ (TT13) vẫn được giữ, đủ 2 cam", len(((r.get("ngoai_luot") or {}).get("43") or {}).get("cam") or []) == 2)
kt("L3: hình đã cài của điểm đã đổi tên miền (TT14) vẫn được giữ", "45" in stt)
T.ghi_lich_su(G, ma, dict(ls, diem=[p42, p43, dict(p45)], ngoai_luot={}))      # TT13 nằm trong lượt kiểm gần nhất
goc = open(f_ls, encoding="utf-8").read()
g = json.loads(K.giam_sat_ds(ma))
kt("L4: lưới Giám sát vẫn hiện TT13 với 2 ô cam có link xem", any(p["ten"] == "TT13" and sum(1 for c in p["cam"] if c.get("live")) == 2 for p in g["diem"]))
kt("L5: đọc để hiện KHÔNG ghi đè file lịch sử gốc", open(f_ls, encoding="utf-8").read() == goc)
print(f"KẾT QUẢ: {dat} mục đạt — thu_luoi_cu")
