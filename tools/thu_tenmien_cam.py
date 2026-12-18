# TÊN MIỀN TRÊN CAM KHÁC TÊN MIỀN APP LƯU CHO ĐIỂM — dựng từ nhật ký thật camlink_diem22_0951 (anh Huan 18/12/2026 09:53, ghim LiteMark 23 = TT08):
# cam đang chạy tt-nhavanhoabinhhoa (đúng theo file DDNS), app lưu tt-dauduongmy1 cho điểm → app vẫn ghi tên SAI lên ghim LiteMark,
# ngồi chờ 3–5 phút tên miền sai, và ghi "App đã làm trọn các bước" ngay dưới dòng ✖ DDNS.
#  C1  tên miền trên cam trỏ ĐÚNG IP của điểm → đó là tên miền của điểm: app tự nhận, trả tên cũ về kho, không hỏi, không chờ tên sai
#  C2  ghim LiteMark nhận tên miền ĐÚNG (tên trên cam), không nhận tên sai
#  C3  tên miền trên cam KHÔNG trỏ về điểm → chưa chắc: vẫn hỏi như cũ, KHÔNG ghi tên nào lên ghim LiteMark, không ghi "làm trọn"
#  C4  người dùng bấm "Lấy theo cam" → ghim LiteMark được ghi lại bằng tên trên cam
import os, sys, time, json, socket
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_trung import *          # noqa: F401,F403
import camlink_litemark as L
SAI, DUNG_TM, WAN = "tt-dauduongmy1.ddns.net", "tt-nhavanhoabinhhoa.ddns.net", "113.180.233.82"
IP = {SAI: "118.68.73.58", DUNG_TM: WAN}
socket.gethostbyname = lambda h: IP[h]
C.hoi_ip_ngoai = lambda: WAN
C.CHO_DDNS, C.NHIP_DDNS = 300, 15            # đúng giờ thật: bản cũ ngồi chờ đủ 5 phút tên miền sai
GUI = []
L._goi = lambda duong, du_lieu=None, cho=15: GUI.append((duong, du_lieu)) or {}
L.noi("tt", {"id": 7, "ten": "TT"})


def canh():
    del GUI[:]
    for c in CAM: c.tat()      # tắt cam lượt trước TRƯỚC khi dựng cam mới cùng IP
    del CAM[:]
    f = L._f("gan_tt.json")
    if os.path.exists(f): os.remove(f)
    du_an(1, kho_ddns=[{"no": 1, "ten": "Đầu đường Mỹ 1", "domain": SAI, "u": "u_sai", "p": "p_sai", "dung": "44", "toa_do": None, "so": 0},
                       {"no": 8, "ten": "TT08 Nhà văn hoá Bình Hoà", "domain": DUNG_TM, "u": "u_dung", "p": "p_dung", "dung": "", "toa_do": None, "so": 0}])
    da = K._doc_du_an("tt"); da["diem"]["44"].update(domain=SAI, u="u_sai", p="p_sai", lm_stt="23"); K._ghi_du_an("tt", da)
    sach(Cam("cam1", "127.0.8.200", HE_THONG, http=8080, rtsp=554), so=1)
    DDNS_GHI.append(DUNG_TM)                 # cam đang mang tên miền đúng (thợ cài tay)


def hang_cho(): return L._doc("gan_tt.json", {})


# ---------------- C1 + C2
canh(); t0 = time.time(); d = bam(); giay = time.time() - t0
x = K._doc_du_an("tt"); p = x["diem"]["44"]; kho = {k["domain"]: k.get("dung") for k in x["kho_ddns"]}
kt(f"C1: lượt cài chạy trọn — {d}", not d)
kt(f"C1: điểm nhận tên miền đang chạy trên cam, kèm đúng tài khoản của nó — {p['domain']} · {p.get('dom_nguon')}", (p["domain"], p["u"], p["p"]) == (DUNG_TM, "u_dung", "p_dung"))
kt(f"C1: kho: tên đúng đánh dấu đã dùng, tên sai trả về kho — {kho}", (kho[SAI], kho[DUNG_TM]) == ("", "44"))
kt("C1: không hỏi lại người dùng (hộp 'Cam đang dùng tên miền khác' không bật)", K.ten_mien_lech("tt", "44") == "")
kt(f"C1: không ngồi chờ tên miền sai ({giay:.0f} giây)", giay < 60 and not any("chờ tên miền" in l for l in nk))
kt(f"C1: không ghi gì lên cam — {DDNS_GHI}", DDNS_GHI == [DUNG_TM] and (CAM[0].ip, CAM[0].http, CAM[0].rtsp) == ("127.0.8.200", 8080, 554))
bc = {b["ngan"]: b for b in C.KQ_CUOI["bao_cao"]}
print("   NHẬT KÝ:", *[l for l in nk if "tên miền" in l.lower() or "làm trọn" in l], sep="\n    ")
kt(f"C1: báo cáo DDNS ✔ với tên miền đúng — {bc['Tên miền DDNS']['viec']}", bc["Tên miền DDNS"]["xong"] and DUNG_TM in bc["Tên miền DDNS"]["viec"] and C.KQ_CUOI["domain"] == DUNG_TM)
kt(f"C2: hàng chờ ghi lên ghim LiteMark 23 mang tên miền ĐÚNG — {hang_cho()}", hang_cho().get("23", {}).get("domain") == DUNG_TM and SAI not in json.dumps(hang_cho()))

# ---------------- C3: tên miền trên cam chưa trỏ về điểm → chưa chắc
canh(); IP[DUNG_TM] = "58.1.1.1"; C.CHO_DDNS = 2; C.NHIP_DDNS = 1
d = bam(); x = K._doc_du_an("tt")
kt(f"C3: chưa chắc thì không tự đổi, vẫn hỏi người dùng — {K.ten_mien_lech('tt', '44')}", x["diem"]["44"]["domain"] == SAI and json.loads(K.ten_mien_lech("tt", "44"))["cam"] == DUNG_TM)
kt(f"C3: KHÔNG ghi tên miền nào lên ghim LiteMark khi còn lệch — {hang_cho()}", not hang_cho() and not GUI)
kt("C3: DDNS còn ✖ thì không ghi 'App đã làm trọn các bước'", not any("làm trọn" in l for l in nk) and any("CÒN" in l and "CHƯA XONG" in l for l in nk))
K.bang_chung("tt", "44", C.LOG_CB)
kt(f"C3: lúc lấy bằng chứng cũng không gửi tên sai lên ghim — {GUI}", not GUI)

# ---------------- C4
kt("C4: bấm 'Lấy theo cam' → nhận", K.nhan_ten_mien_cam("tt", "44") == "")
kt(f"C4: ghim LiteMark 23 được ghi lại bằng tên trên cam — {hang_cho()} · {GUI}", (hang_cho().get("23") or (GUI and GUI[-1][1]) or {}).get("domain") == DUNG_TM)
het()
print(f"KẾT QUẢ: {G.dat} mục đạt — thu_tenmien_cam")
