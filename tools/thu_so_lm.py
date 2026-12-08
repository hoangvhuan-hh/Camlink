# SỐ ĐIỂM HIỆN THEO LITEMARK — anh Huan chốt 08/12/2026 19:02:
#  Thật: đứng ở TT06 (10.999316, 106.806622), LiteMark báo "điểm 29 (TT06)", CamLink hộp "Xác nhận trước khi cài" báo "điểm 26: TT06"
#  (CamLink giữ số lúc nhận dự án; LiteMark đã đánh số lại). Số 29 bên CamLink lại là TT01 → thợ dễ chọn nhầm.
#  L1  lấy lại số ghim LiteMark cho MỌI điểm (ghép theo mã TT, không có mã thì toạ độ ≤ 30 m) → hộp xác nhận cài hiện "điểm 29: TT06"
#  L2  Kiểm tra từ xa (hộp chọn điểm) + kết quả Giám sát mang số hiện "29" cho điểm TT06
#  L3  tên miền, khoá lịch sử (số nội bộ "26") KHÔNG đổi
#  L4  LiteMark không trả lời → giữ số đã lấy lần trước, không văng
import os, sys, json, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_core as K, camlink_litemark as L, camlink_tuxa as T

K.khoi_tao(tempfile.mkdtemp(prefix="camlink_solm_"))
os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True)
hong = []
def kt(ten, dk):
    print(("✓ " if dk else "✖ TRƯỢT: ") + ten)
    if not dk:
        hong.append(ten)

ma = "tt2"
# dữ liệu thật trong kết quả quét 07/12 (tools/mau/lichsu_hong_tantrieu_0712.json): điểm 26 = TT06 · 29 = TT01
da = {"ten": "Cam an ninh tân triều 2", "nguon": "litemark", "litemark": {"id": "f7ee50e5bc5a4c2b"},
      "diem": {"26": {"ten": "TT06", "lm_ten": "TT06", "lm_stt": "26", "so": 1, "domain": "tt-xangtanbinh-lanbuoi.ddns.net", "u": "admin", "p": "x"},
               "29": {"ten": "TT01", "lm_ten": "TT01", "lm_stt": "29", "so": 1, "domain": "tt-binhy-phaphiep.ddns.net", "u": "admin", "p": "x"},
               "30": {"ten": "Điểm 30", "lm_ten": "", "so": 1, "domain": "tt-30.ddns.net", "u": "admin", "p": "x"}},
      "toa_do": {"26": [10.999330, 106.806640], "29": [11.010000, 106.820000], "30": [11.020000, 106.830000]}}
K._ghi_du_an(ma, da)
LM = {"ten": "Cam an ninh tân triều 2", "diem": [
    {"stt": 29, "ten": "TT06", "lat": 10.999330, "lng": 106.806640, "so_camera": 1, "so_camera_bs": 0},
    {"stt": 1, "ten": "TT01", "lat": 11.010000, "lng": 106.820000, "so_camera": 1, "so_camera_bs": 0},
    {"stt": 7, "ten": "", "lat": 11.020050, "lng": 106.830050, "so_camera": 1, "so_camera_bs": 0}]}
L._goi = lambda duong, *a, **k: LM if duong.endswith("/diem") else {}

nk = []
K.lam_moi_so_ghim(ma, nk.append, ep=True)
t26, t29, t30 = K.ten_diem(ma, "26"), K.ten_diem(ma, "29"), K.ten_diem(ma, "30")
kt(f"L1: hộp xác nhận cài TT06 hiện số LiteMark 29 — «{t26}»", "điểm 29: TT06" in t26)
kt(f"L1: CamLink '29' (TT01) hiện số LiteMark 1, không còn trùng số với TT06 — «{t29}»", "điểm 1: TT01" in t29)
kt(f"L1: ghim không mã → ghép toạ độ ≤ 30 m → số 7 — «{t30}»", "điểm 7:" in t30)

# L2 — hộp chọn điểm (Kiểm tra từ xa) và kết quả cho Giám sát
T.cham = lambda *a, **k: "dong"
ds = {x["stt"]: x for x in json.loads(K.tuxa_chon_diem(ma))}
kt(f"L2: hộp chọn điểm mang số hiện 29 cho TT06 — {ds.get('26', {}).get('so_hien')}", ds.get("26", {}).get("so_hien") == "29")
T.ghi_lich_su(K.GOC, ma, {"luc": "08/12 18:00", "du_an": da["ten"], "diem": [{"stt": "26", "ten": "TT06", "domain": "tt-xangtanbinh-lanbuoi.ddns.net", "cam": []}]})
gs = json.loads(K.tuxa_gan_nhat(ma))
kt(f"L2: kết quả cho Giám sát mang số hiện 29 — {gs['diem'][0].get('so_hien')}", gs["diem"][0].get("so_hien") == "29")
kq = {"diem": [{"stt": "26", "ten": "TT06"}]}
K.gan_so_hien(ma, kq)
kt(f"L2: kết quả quét mới (Kiểm tra từ xa → Giám sát) mang số hiện 29 — {kq['diem'][0].get('so_hien')}", kq["diem"][0].get("so_hien") == "29")

# L3
d2 = K._doc_du_an(ma)
kt("L3: tên miền + khoá nội bộ giữ nguyên ('26' vẫn là tt-xangtanbinh-lanbuoi)", d2["diem"]["26"]["domain"] == "tt-xangtanbinh-lanbuoi.ddns.net"
   and set(d2["diem"]) == {"26", "29", "30"})

# L4
def _loi(*a, **k):
    raise OSError("không có mạng")
L._goi = _loi
nk.clear()
K.lam_moi_so_ghim(ma, nk.append, ep=True)
kt(f"L4: LiteMark không trả lời → giữ số lần trước (29), không văng — «{K.ten_diem(ma, '26')}»", "điểm 29: TT06" in K.ten_diem(ma, "26"))
if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Số điểm hiện theo LiteMark: đạt")
