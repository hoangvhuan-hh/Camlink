# SỐ CAM APP TỰ NÂNG QUA MỘT TÊN MIỀN KHÔNG CÒN LÀ CỦA ĐIỂM (anh Huan 18/12/2026 10:40, ghim 23 TT08: "chỉ có 1 cam và đã lên, app view 2 cam, báo 1 cam chưa lên").
# Dựng từ diễn biến thật: 09:51 cài TT08 chạy trọn với 1 cam; lúc đó app còn lưu tên miền tt-dauduongmy1 cho điểm; quét qua tên miền đó thấy 2 cam
# (của chỗ khác) → app tự nâng điểm lên 2 cam; sau đó tên miền của điểm được đổi về tt-nhavanhoabinhhoa nhưng số 2 còn nguyên (luật "chỉ nâng không hạ").
#  D1 tên miền của điểm đã đổi → số cam đếm qua tên miền cũ bị bỏ: điểm về 1 cam; sổ "cam đã cài" và lịch sử kiểm bỏ ô cam 2
#  D2 số cam nâng qua ĐÚNG tên miền hiện tại (thợ cài tay thêm cam) → giữ
#  D3 cam 2 có căn cứ đo TẠI CHỖ (MAC lúc cài) → giữ, dù có dòng nâng qua tên miền cũ (cam có thể đang mất điện)
#  D4 người dùng đã chốt tay → không đụng
#  D5 bấm "Lấy theo cam" (đổi tên miền) → bỏ ngay số cam đếm qua tên miền cũ
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_trung import *          # noqa: F401,F403
import camlink_tuxa as T
CU, MOI = "tt-dauduongmy1.ddns.net", "tt-nhavanhoabinhhoa.ddns.net"


def dung(dom_hc=None, luc_hc="09:58:10 18/12/2026", nguon=f"lấy theo tên miền đang có trên cam 18/12 10:20", cam2_tai_cho=False, tay=False, dom=MOI):
    du_an(1)
    da = K._doc_du_an("tt"); x = da["diem"]["44"]
    hc = {"luc": luc_hc, "ly_do": "Quét thấy thêm cam thật tại tên miền này: port 8081 Oryza MAC 11:22:33:44:55:66", "cu": 1, "moi": 2}
    if dom_hc: hc["domain"] = dom_hc
    x.update(domain=dom, so=2, so_thuc=2, lm_hien=1, goc={"so": 1, "bs": 0}, hieu_chinh=[hc], dom_nguon=nguon)
    if tay: x["so_tay"] = True
    da["ho_so"] = {"44": {"cam": [{"so": 1, "mac": "aa:aa:aa:aa:aa:01", "ok": True}] + ([{"so": 2, "mac": "aa:aa:aa:aa:aa:02", "ok": True}] if cam2_tai_cho else [])}}
    da["cam_ok"] = {"44": {"1": "app cài 18/12", "2": "thấy lên khi kiểm từ xa"}}
    K._ghi_du_an("tt", da)
    cam = lambda n, muc: {"so": n, "http": 8079 + n, "rtsp": 554, "muc": muc, "nhan": "x", "anh": "", "live": "rtsp://x"}
    T.ghi_lich_su(K.GOC, "tt", {"ma": "tt", "luc": "x", "diem": [{"stt": "44", "ten": "TT08", "domain": dom, "muc": "do", "tong": "1/2 cam đạt", "so": 2, "cam": [cam(1, "xanh"), cam(2, "do")]}]})


def xem():
    da = K._doc_du_an("tt"); x = da["diem"]["44"]
    p = next(p for p in T.doc_lich_su(K.GOC, "tt")["diem"] if p["stt"] == "44")
    return int(x["so"]), T.so_cam_biet(x, da["ho_so"]["44"], T.cam_theo_so_cap(da, "44"))[0], sorted(da["cam_ok"]["44"]), len(p["cam"]), p["tong"]


dung(); r = K.bo_so_cam_ten_mien_cu("tt")
print("   ", r, xem())
kt(f"D1: tên miền của điểm đã đổi sau lần đếm → điểm về 1 cam, sổ và lịch sử bỏ ô cam 2 — {xem()}", xem() == (1, 1, ["1"], 1, "ĐẠT") and r == ["44"])
kt("D1: chạy lại lần nữa không đổi gì thêm", K.bo_so_cam_ten_mien_cu("tt") == [] and xem()[0] == 1)
dung(dom_hc=MOI); K.bo_so_cam_ten_mien_cu("tt")
kt(f"D2: nâng qua đúng tên miền hiện tại → giữ 2 — {xem()[:2]}", xem()[:2] == (2, 2))
dung(nguon="nhập tay tại cột 10/12 08:00", luc_hc="09:58:10 18/12/2026"); K.bo_so_cam_ten_mien_cu("tt")
kt(f"D2: tên miền không đổi sau lần đếm → giữ 2 — {xem()[:2]}", xem()[:2] == (2, 2))
dung(cam2_tai_cho=True); K.bo_so_cam_ten_mien_cu("tt")
kt(f"D3: cam 2 có MAC đo tại chỗ lúc cài → giữ 2 — {xem()[:2]}", xem()[:2] == (2, 2))
dung(tay=True); K.bo_so_cam_ten_mien_cu("tt")
kt(f"D4: người dùng đã chốt tay → giữ — {xem()[0]}", xem()[0] == 2)
dung(dom_hc=CU, dom=CU, nguon="ghép theo file 05/12 09:00")
da = K._doc_du_an("tt"); da["kho_ddns"] = [{"no": 8, "ten": "TT08", "domain": MOI, "u": "u", "p": "p", "dung": "", "toa_do": None, "so": 0}]; K._ghi_du_an("tt", da)
C.TM_LECH = {"stt": "44", "cam": MOI, "app": CU}
kt("D5: bấm 'Lấy theo cam' nhận", K.nhan_ten_mien_cam("tt", "44") == "")
kt(f"D5: đổi tên miền xong, số cam đếm qua tên miền cũ bị bỏ ngay — {xem()}", xem()[:4] == (1, 1, ["1"], 1))
het()
print(f"KẾT QUẢ: {G.dat} mục đạt — thu_dem_lai_cam")
