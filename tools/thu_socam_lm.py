# SỐ CAM THEO GHIM LITEMARK, LẤY MỚI NGAY TRƯỚC KHI CÀI — anh Huan chốt 08/12/2026:
#  S1  LiteMark đã đánh số lại (thật: Tân Triều 2 đánh số lại 14:37 06/12): CamLink điểm "43" (ghim TT12, 1 cam) — nay ghim số 43 trên LiteMark
#      là TT40 (3 cam), TT12 thành ghim 50 và sửa thành 2 cam → trước khi cài app lấy ĐÚNG 2 cam của TT12 (theo mã, không theo số)
#  S2  ghim không mang mã → ghép theo toạ độ (≤ 30 m)
#  S3  LiteMark không trả lời (mất mạng 4G tại điểm) → giữ số cũ, không văng, ghi rõ lý do
#  S4  số cam tối đa mỗi điểm: mặc định = số cam lớn nhất của các điểm trong dự án; anh đặt tay thì theo anh; không quá 6 (số suất IP/cổng app cấp)
import os, sys, json, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_core as K, camlink_litemark as L

K.khoi_tao(tempfile.mkdtemp(prefix="camlink_socam_"))
os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True)
hong = []
def kt(ten, dk):
    print(("✓ " if dk else "✖ TRƯỢT: ") + ten)
    if not dk:
        hong.append(ten)

da = {"ten": "Cam an ninh tân triều 2", "nguon": "litemark", "litemark": {"id": "f7ee50e5bc5a4c2b"},
      "diem": {"43": {"ten": "TT12", "lm_ten": "TT12", "lm_stt": "43", "so": 1, "domain": "tt-12.ddns.net"},
               "44": {"ten": "Điểm 44", "lm_ten": "", "lm_stt": "44", "so": 1, "domain": "tt-15.ddns.net"}},
      "toa_do": {"43": [11.029142, 106.816184], "44": [11.038327, 106.814903]}}
K._ghi_du_an("tt2", da)
LM = {"ten": "Cam an ninh tân triều 2", "diem": [
    {"stt": 43, "ten": "TT40", "lat": 10.967055, "lng": 106.85396, "so_camera": 3, "so_camera_bs": 0},
    {"stt": 50, "ten": "TT12", "lat": 11.029150, "lng": 106.816190, "so_camera": 2, "so_camera_bs": 0},
    {"stt": 12, "ten": "", "lat": 11.038330, "lng": 106.814910, "so_camera": 3, "so_camera_bs": 1}]}
L._goi = lambda duong, *a, **k: LM if duong.endswith("/diem") else {}
nk = []
so = K.lam_moi_so_cam("tt2", "43", nk.append)
d2 = K._doc_du_an("tt2")
kt(f"S1: LiteMark đánh số lại → lấy đúng 2 cam của TT12 (nay là ghim 50) — {so} · {nk[-1:]}", so == 2 and d2["diem"]["43"]["so"] == 2
   and str(d2["diem"]["43"]["lm_stt"]) == "50")
so = K.lam_moi_so_cam("tt2", "44", nk.append)
kt(f"S2: ghim không mang mã → ghép theo toạ độ, 3 cam trong đó 1 biển số = 3 (không cộng hai lần, anh Huan 16/12) — {so}", so == 3 and K._doc_du_an("tt2")["diem"]["44"]["so"] == 3)
def _loi(*a, **k):
    raise OSError("không có mạng")
L._goi = _loi
nk.clear()
so = K.lam_moi_so_cam("tt2", "43", nk.append)
kt(f"S3: LiteMark không trả lời → giữ số cũ, không văng — {so} · {nk}", so is None and K._doc_du_an("tt2")["diem"]["43"]["so"] == 2 and nk)
kt(f"S4: tối đa mặc định = số cam lớn nhất trong dự án (3) — {K.so_cam_toi_da('tt2')}", K.so_cam_toi_da("tt2") == 3)
K.dat_so_cam_toi_da("tt2", 5)
kt("S4: anh đặt tay 5 → dùng 5", K.so_cam_toi_da("tt2") == 5)
K.dat_so_cam_toi_da("tt2", 9)
kt("S4: đặt 9 → chặn ở 6 (số suất IP/cổng app cấp được)", K.so_cam_toi_da("tt2") == 6)
if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Số cam theo ghim LiteMark + tối đa mỗi điểm: đạt")
