# MỘT LÚC MỘT LƯỢT CÀI + KIỂM ĐÚNG ĐIỂM — anh Huan chốt 10/12/2026 (bản 2.18.2)
# Dựng từ nhật ký thật camlink_cam-an-ninh-tan-trieu-2_diem26_1911.txt (TT06, 10/12): hai lượt cài chạy chồng nhau —
# lượt điểm 26 (TT06, tt-xangtanbinh-lanbuoi) và lượt điểm 27 (TT04, tt-xangtanbinh) trên CÙNG modem của TT06:
# "Bước 3/6" in hai lần, dòng so tên miền lấy tên miền điểm 27, nhật ký lưu thành camlink_diem27_1911.txt.
#  M1  đang cài một điểm thì lượt cài thứ hai bị TỪ CHỐI ngay ở lõi, không đụng nhật ký / kết quả của lượt đang chạy
#  M2  lượt trước xong (kể cả văng lỗi) thì cài tiếp được
#  D1  cam tại chỗ đang mang tên miền của điểm KHÁC trong dự án → DỪNG trước khi cấu hình, báo đúng điểm của cam, không ghi gì lên cam,
#      không mời ghi đè (không đặt TM_LECH)
#  D2  kể cả khi người dùng đã bấm "Ghi tên miền app lên cam" từ trước → vẫn dừng, không ghi
#  D3  cài ĐÚNG điểm (26) trên chính cam đó → không báo sai điểm (đi tiếp như nhật ký thật: thiếu 1 cam)
#  D4  cam mang tên miền KHÔNG thuộc điểm nào → giữ cách cũ (hỏi chọn tên miền), không báo sai điểm
#  G1  nhật ký ghi nguồn khởi động lượt cài ở dòng đầu
import os, sys, time, json, threading, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_diem import *          # noqa: F401,F403 — modem + cam giả, C = camlink_dt
import camlink_core as K
import gialap_diem as G

LANBUOI, TT04 = "tt-xangtanbinh-lanbuoi.ddns.net", "tt-xangtanbinh.ddns.net"


def dung_canh(ten_mien_cam):
    """Như nhật ký: 1 cam Oryza đã đúng sẵn .200 / 8080 / 554, đang mang tên miền `ten_mien_cam`; điểm ghi 2 cam; modem sai mật khẩu."""
    for c in CAM: c.tat()      # tắt cam lượt trước TRƯỚC khi dựng cam mới cùng IP
    del CAM[:]
    lam_moi(Cam("cam1", "127.0.8.200", HE_THONG, http=8080, rtsp=554), so=2)
    C.PHU_LY["26"] = {"ten": "TT06", "domain": LANBUOI, "u": "u", "p": "p", "so": 2, "so_lm": "29"}
    C.PHU_LY["27"] = {"ten": "TT04", "domain": TT04, "u": "u", "p": "p", "so": 2}
    Modem.pw = "ThoDatRieng#1"
    if ten_mien_cam:
        DDNS_GHI.append(ten_mien_cam)
    C.GHI_DE_DDNS = False


# ---------------- D1
dung_canh(LANBUOI)
C.chay("27", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
d = dung()
kt(f"D1: cài điểm 27 trên cam của TT06 → dừng 'sai_diem' — {d.get('buoc')}/{d.get('loai')}", d.get("loai") == "sai_diem" and d.get("buoc") == "cau_hinh")
kt(f"D1: câu báo nêu đúng điểm của cam (TT06) và điểm đang cài (TT04) — {d.get('cau', '')[:110]}", "TT06" in d.get("cau", "") and "TT04" in d.get("cau", ""))
kt(f"D1: trả về điểm đúng để màn hình chuyển sang — {d.get('dung_diem')}", str(d.get("dung_diem")) == "26")
kt(f"D1: không ghi tên miền nào lên cam — {DDNS_GHI}", DDNS_GHI == [LANBUOI])
kt("D1: không mời ghi đè (TM_LECH trống)", not C.TM_LECH)
# đi thử như người dùng (quy tắc 8): đúng những gì hộp "CHƯA XONG" sẽ hiện — một câu, một nút chuyển điểm, không có lời mời ghi đè
man = json.loads(K.buoc_dung())
print("   HỘP HIỆN: ⚠ CHƯA XONG — còn: cấu hình cam\n   ", man["cau"], "\n    [Chuyển sang " + man["dung_ten"] + "]  [Đóng]")
kt("D1 (màn hình): hộp có đủ dữ liệu cho nút 'Chuyển sang TT06', câu báo không mời ghi đè, không bật hộp 'Cam đang dùng tên miền khác'",
   man["loai"] == "sai_diem" and man["dung_diem"] == "26" and man["dung_ten"] == "TT06" and "ghi đè" not in man["cau"].lower() and K.ten_mien_lech("x", "27") == "")
kt("D1: cam giữ nguyên IP / cổng", (CAM[0].ip, CAM[0].http, CAM[0].rtsp) == ("127.0.8.200", 8080, 554))

# ---------------- D2
dung_canh(LANBUOI)
C.GHI_DE_DDNS = True
C.chay("27", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt(f"D2: đã bấm 'ghi đè' từ trước vẫn dừng sai điểm, không ghi — {dung().get('loai')} · {DDNS_GHI}", dung().get("loai") == "sai_diem" and DDNS_GHI == [LANBUOI])
C.GHI_DE_DDNS = False

# ---------------- D3
dung_canh(LANBUOI)
C.chay("26", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt(f"D3: cài đúng điểm 26 → không báo sai điểm (như nhật ký thật: thiếu cam) — {dung().get('loai')}", dung().get("loai") == "thieu_cam")

# ---------------- D4
dung_canh("ten-mien-la.ddns.net")
C.chay("27", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt(f"D4: tên miền trên cam không thuộc điểm nào → cách cũ (hỏi chọn), không báo sai điểm — {dung().get('loai')} · {C.TM_LECH}",
   dung().get("loai") != "sai_diem" and C.TM_LECH.get("cam") == "ten-mien-la.ddns.net")

# ---------------- M1 / M2 / G1 — khoá ở lõi (camlink_core.chay)
K.khoi_tao(tempfile.mkdtemp(prefix="camlink_motluot_"))
os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True)
os.makedirs(os.path.join(K.GOC, "ketqua"), exist_ok=True)
ma = "tt2"
K._ghi_du_an(ma, {"ten": "Cam an ninh tân triều 2", "diem": {
    "26": {"ten": "TT06", "so": 2, "domain": LANBUOI, "u": "u", "p": "p"},
    "27": {"ten": "TT04", "so": 2, "domain": TT04, "u": "u", "p": "p"}}})
K.lam_moi_so_cam = lambda *a, **k: None
C.doc_cai_dat = lambda: {"cam_user": "admin", "cam_pw": HE_THONG, "modem_user": "admin", "modem_pw": HE_THONG}
goi = []


def chay_gia(stt, *a, **k):      # lượt cài "thật" được thay bằng lượt giả chạy 1,5 giây — chỉ để soát khoá
    goi.append(stt)
    C.log(f"=== Điểm {stt} ===")
    time.sleep(1.5)
    C.log(f"xong {stt}")
    if stt == "vang":
        raise RuntimeError("văng giữa lượt")


chay_that = C.chay
C.chay = chay_gia
nk1, nk2, kq = [], [], {}
t1 = threading.Thread(target=lambda: kq.update(a=K.chay(ma, "26", "127.0.8.9", GW, nk1.append, "bấm Cài điểm này")))
t1.start(); time.sleep(0.4)
kt(f"M1: lõi biết đang cài điểm nào — «{K.dang_cai()}»", K.dang_cai() == "26")
kq["b"] = K.chay(ma, "27", "127.0.8.9", GW, nk2.append, "tự cài theo GPS")
t1.join()
kt(f"M1: lượt thứ hai bị từ chối — trả «{kq['b']}»", str(kq["b"]).startswith("BAN"))
kt(f"M1: chỉ MỘT lượt cài thật sự chạy — {goi}", goi == ["26"])
kt(f"M1: nhật ký lượt đang chạy không lẫn dòng của lượt bị từ chối — {C.NHAT_KY}", any("Điểm 26" in x for x in C.NHAT_KY) and "xong 26" in C.NHAT_KY and not any("27" in x for x in C.NHAT_KY))
kt(f"M1: lượt bị từ chối được báo rõ đang cài điểm nào — {nk2}", any("đang cài" in x.lower() and "TT06" in x for x in nk2))
kt(f"G1: nhật ký ghi nguồn khởi động — {C.NHAT_KY[:2]}", any(x.startswith("Khởi động: bấm Cài điểm này") for x in C.NHAT_KY[:2]))
kt("M2: xong lượt thì lõi hết bận", K.dang_cai() == "")
del goi[:]
K.chay(ma, "27", "127.0.8.9", GW, nk2.append, "cài lại")
kt(f"M2: lượt trước xong → cài tiếp được — {goi}", goi == ["27"])
# lượt văng lỗi giữa chừng cũng phải nhả khoá
da = K._doc_du_an(ma); da["diem"]["vang"] = {"ten": "TTxx", "so": 1, "domain": "", "u": "", "p": ""}; K._ghi_du_an(ma, da)
try:
    K.chay(ma, "vang", "127.0.8.9", GW, nk2.append, "cài lại")
except Exception:
    pass
kt("M2: lượt văng lỗi vẫn nhả khoá", K.dang_cai() == "")
C.chay = chay_that

print(f"\nKẾT QUẢ: {G.dat} mục đạt — thu_motluot")
