# CÀI TỪ XA ĐI TỪ ĐỊA CHỈ — anh Huan chốt 12/12/2026 (bản 2.23.0)
# Người hỗ trợ chỉ cầm 3 thứ khách gửi: địa chỉ (IP WAN / tên miền / link), user, mật khẩu cam — KHÔNG có dự án của khách trên máy.
# 6 tiêu chí "đạt khi" đã chốt:
#   1. Máy không có dự án nào: nhập địa chỉ → đi tới kết quả, không bị hỏi chọn dự án.            (H2, H4)
#   2. Dán link có cổng: app tự tách đúng địa chỉ và cổng.                                       (H1, H3)
#   3. Mật khẩu chỉ được gửi đi sau khi người dùng xác nhận đúng thiết bị.                        (H5)
#   4. Chọn "không lưu": sau lượt chạy, máy không còn mật khẩu cam đó.                            (H7)
#   5. Chọn lưu: điểm hiện ở Kiểm tra từ xa và Giám sát.                                          (H8, H9)
#   6. Đường cũ và cài tại chỗ không đổi.                                                         (thu_caixa + thu_giu_loai_a, H10)
# Thêm: H6 có tên miền thì nhập + chờ về đúng IP · H11 một IP nhiều cam, chỉ làm cam được tick · H12 chung khoá một-lượt.
# Cam giả dùng chung với thu_caixa (gialap_diem). Cam Oryza / Hikvision / Dahua thật qua WAN: CHƯA thử trên thiết bị thật.
import os, sys, time, json, threading, tempfile, socket, types
os.environ["CAMLINK_THU_NOI_BO"] = "1"
os.environ["CAMLINK_MAU_URL"] = ""
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_diem import *          # noqa: F401,F403
import gialap_diem as G
import camlink_core as K
import camlink_caixa as X
import gialap_onvif

WAN = "127.0.9.200"
MK_KHACH = "KhachGui#7731"          # mật khẩu cam khách gửi cho người hỗ trợ — KHÁC mặc định của máy
MK_DDNS = "DdnsKhach#55"
DOM = "khach-a.ddns.net"
X.CONG_WEB, X.CONG_RTSP, X.CONG_MODEM = (8080, 8081, 80), (554,), (80,)
C.nen_tang = lambda ip, port: "oryza" if any(c.ip == ip and c.http == port for c in CAM) else "khac"
K.lam_moi_so_cam = lambda *a, **k: None
K.lam_moi_so_ghim = lambda *a, **k: None

RS = []


def dung_canh(cong=(8080,), ddns_san=""):
    for sk in RS:
        try: sk.shutdown(socket.SHUT_RDWR)
        except OSError: pass
        sk.close()
    del RS[:]
    time.sleep(0.2)
    for c in CAM: c.tat()
    del CAM[:]
    lam_moi(*[Cam(f"cam{i + 1}", WAN, MK_KHACH, http=p, rtsp=554 if i == 0 else 5540 + i) for i, p in enumerate(cong)], so=len(cong))
    for c in CAM:
        for sk in c.__dict__.get("ds_rs", []):
            sk.close()
        c.ds_rs = []
    sk = socket.socket(); sk.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); sk.bind((WAN, 554)); sk.listen(8)
    RS.append(sk)
    threading.Thread(target=gialap_onvif._rtsp_phuc_vu, args=(types.SimpleNamespace(user="admin", pw=MK_KHACH), sk), daemon=True).start()
    del DDNS_GHI[:]
    if ddns_san:
        DDNS_GHI.append(ddns_san)


def may_moi():
    """Máy của người hỗ trợ: KHÔNG có dự án nào."""
    g = tempfile.mkdtemp(prefix="camlink_hotro_")
    K.khoi_tao(g)
    os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True); os.makedirs(os.path.join(K.GOC, "ketqua"), exist_ok=True)
    return g


def tim_chuoi(goc, chuoi):
    thay = []
    for thu_muc, _, tep in os.walk(goc):
        for t in tep:
            try:
                with open(os.path.join(thu_muc, t), "rb") as f:
                    if chuoi.encode() in f.read():
                        thay.append(os.path.relpath(os.path.join(thu_muc, t), goc))
            except OSError:
                pass
    return thay


C.doc_cai_dat = lambda: {"cam_user": "admin", "cam_pw": HE_THONG, "modem_user": "admin", "modem_pw": HE_THONG}
X.phan_giai_goc = X.phan_giai
X.phan_giai = lambda ten: WAN if ten in (DOM, "khach-b.ddns.net") else X.phan_giai_goc(ten)
X.NGU = lambda s: None

# ---------------- H1 tách địa chỉ
ca = {"113.161.20.5": ("113.161.20.5", 0), " http://113.161.20.5:8081/doc/page/login.asp ": ("113.161.20.5", 8081),
      "https://abc.ddns.net:8443": ("abc.ddns.net", 8443), "abc.ddns.net:8088": ("abc.ddns.net", 8088),
      "rtsp://admin@113.161.20.5:554/media/video1": ("113.161.20.5", 554), "ABC.DDNS.NET": ("abc.ddns.net", 0), "": ("", 0)}
sai = {k: X.tach_dia_chi(k) for k, v in ca.items() if X.tach_dia_chi(k) != v}
kt(f"H1: tách đúng địa chỉ và cổng từ IP, tên miền, link dán nguyên (http/https/rtsp, có đường dẫn, có user) — sai: {sai}", not sai)

# ---------------- H2 máy không có dự án: dò ra cửa
goc = may_moi()
dung_canh()
kt("H2: máy người hỗ trợ không có dự án nào", K.ds_du_an() == [])
nk1 = []
do = json.loads(K.tx_do(WAN, nk1.append))
print("   MÀN HÌNH DÒ:", do.get("cau"), "·", [c.get("nhan") for c in do.get("cam", [])])
kt(f"H2: nhập địa chỉ → app dò ra cam (cổng + hãng) mà không cần dự án — {do.get('cam')}",
   do.get("co_cua") is True and [c["port"] for c in do["cam"]] == [8080] and "Oryza" in do["cam"][0].get("nhan", "") and do.get("phien"))
kt("H2: địa chỉ lạ → không gán vào điểm nào của máy", not do.get("biet"))
do0 = json.loads(K.tx_do("127.0.9.99", nk1.append))
print("   MÀN HÌNH KHÔNG CỬA:", do0.get("cau"))
kt("H2: địa chỉ không mở cổng nào → nói thật không có cửa, không cho đi tiếp", do0.get("co_cua") is False and "tại chỗ" in do0.get("cau", "") and not do0.get("cam"))

# ---------------- H3 link có cổng lạ
dung_canh(cong=(9090,))
do = json.loads(K.tx_do(f"http://{WAN}:9090/doc/page/login.asp", nk1.append))
kt(f"H3: dán link có cổng ngoài danh sách quen (9090) → app dò đúng cổng đó và thấy cam — {do.get('cam')}", [c["port"] for c in do.get("cam", [])] == [9090] and do.get("host") == WAN)

# ---------------- H4 + H5: xác nhận rồi mới gửi mật khẩu, chạy trọn không cần dự án, không cần tên miền
dung_canh()
goc = may_moi()
tra = json.loads(K.tx_ho_tro("phien-bia", json.dumps([8080]), "admin", MK_KHACH, "", "", "", nk1.append))
kt(f"H5: chưa dò / chưa xác nhận thiết bị (phiên lạ) → app từ chối, KHÔNG gửi mật khẩu đi đâu — {tra.get('dung')}", tra.get("dung") == "chua_xac_nhan" and not tra.get("dat"))
do = json.loads(K.tx_do(WAN, nk1.append))
tra = json.loads(K.tx_ho_tro(do["phien"], json.dumps([]), "admin", MK_KHACH, "", "", "", nk1.append))
kt(f"H5: đã dò nhưng không tick thiết bị nào → từ chối, không gửi mật khẩu — {tra.get('dung')}", tra.get("dung") == "chua_xac_nhan")
del nk1[:]
tra = json.loads(K.tx_ho_tro(do["phien"], json.dumps([8080]), "admin", MK_KHACH, "", "", "", nk1.append))
print("   NHẬT KÝ:\n   " + "\n   ".join(nk1))
print("   MÀN HÌNH:", tra.get("cau"))
kt(f"H4: không dự án, không tên miền → vẫn đi tới kết quả: vào được cam + đo được web và hình từ ngoài — {tra.get('cam')}",
   tra.get("dat") is True and tra["cam"][0]["web"] and tra["cam"][0]["hinh"])
kt(f"H4: không có tên miền thì KHÔNG nhập gì lên cam, giữ nguyên IP/cổng cam — {DDNS_GHI}", DDNS_GHI == [] and CAM[0].doi_ip is False and (CAM[0].http, CAM[0].rtsp) == (8080, 554))
kt("H4: nhật ký và kết quả trả màn hình không chứa mật khẩu", MK_KHACH not in "\n".join(nk1) and MK_KHACH not in json.dumps(tra, ensure_ascii=False))
kt("H4: lượt hỗ trợ chưa tạo dự án nào khi người dùng chưa chọn lưu", K.ds_du_an() == [])
tra_sai = json.loads(K.tx_ho_tro(json.loads(K.tx_do(WAN, nk1.append))["phien"], json.dumps([8080]), "admin", "SaiHoanToan#9", DOM, "u", MK_DDNS, nk1.append))
print("   MÀN HÌNH SAI MK:", tra_sai.get("cau"))
kt(f"H4: sai mật khẩu cam → dừng ở bước đăng nhập, chưa ghi gì lên cam, câu báo nói 'vừa nhập' — {tra_sai.get('dung')}",
   tra_sai.get("dung") == "sai_pass_cam" and DDNS_GHI == [] and "vừa nhập" in tra_sai.get("cau", ""))

# ---------------- H6 có tên miền: nhập 1 lần, chờ về đúng IP
dung_canh()
goc = may_moi()
do = json.loads(K.tx_do(WAN, nk1.append))
tra = json.loads(K.tx_ho_tro(do["phien"], json.dumps([8080]), "admin", MK_KHACH, DOM, "u", MK_DDNS, nk1.append))
kt(f"H6: khách đưa tên miền → nhập lên cam đúng MỘT lần, chờ tên miền về đúng IP rồi mới đạt — {DDNS_GHI} · dns={tra.get('dns')}",
   DDNS_GHI == [DOM] and tra.get("dat") is True and tra.get("dns") is True)

# ---------------- H7 không lưu: máy không còn mật khẩu
nk_file = tra.get("nhat_ky", "")
kt(f"H7: lượt hỗ trợ có file nhật ký để gửi/soát — {os.path.basename(nk_file)}", os.path.exists(nk_file))
K.tx_bo()
con = tim_chuoi(goc, MK_KHACH) + tim_chuoi(goc, MK_DDNS)
kt(f"H7: chọn KHÔNG LƯU → trên máy không còn file nào chứa mật khẩu cam / mật khẩu DDNS của khách — {con}", con == [])
kt("H7: bộ nhớ của app cũng đã bỏ phiên (không lưu lại được nữa)", json.loads(K.tx_luu("", "Khách A", "", "Cổng chính")).get("loi"))
kt("H7: vẫn chưa có dự án nào", K.ds_du_an() == [])

# ---------------- H8 lưu thành dự án mới
dung_canh()
goc = may_moi()
do = json.loads(K.tx_do(WAN, nk1.append))
tra = json.loads(K.tx_ho_tro(do["phien"], json.dumps([8080]), "admin", MK_KHACH, DOM, "u", MK_DDNS, nk1.append))
luu = json.loads(K.tx_luu("", "Khách A - Xưởng gỗ", "", "Cổng chính"))
print("   MÀN HÌNH LƯU:", luu)
ds = K.ds_du_an()
kt(f"H8: lưu thành DỰ ÁN MỚI → dự án có 1 điểm, 1 cam — {ds}", len(ds) == 1 and ds[0][1] == "Khách A - Xưởng gỗ" and ds[0][2:] == ["1", "1"] and not luu.get("loi"))
ma, stt = luu.get("ma", ""), luu.get("stt", "")
da = K._doc_du_an(ma)
d = da["diem"][stt]
kt(f"H8: điểm mang tên miền của khách (ưu tiên tên miền, IP ghi kèm) — {d.get('domain')} · {da.get('cai_tu_xa', {}).get(stt, {}).get('host')}",
   d.get("domain") == DOM and da.get("cai_tu_xa", {}).get(stt, {}).get("host") == WAN)
kt("H8: tài khoản cam khách đưa lưu RIÊNG cho điểm, mặc định của máy không đổi", C.cd_diem(d, C.doc_cai_dat())["cam_pw"] == MK_KHACH and C.doc_cai_dat()["cam_pw"] == HE_THONG)
kt(f"H8: điểm được tính ĐÃ CÀI → Kiểm tra từ xa / Giám sát tự nhận — «{K.diem_da_cai(da, stt)}»", "đã cài" in K.diem_da_cai(da, stt))
chon = K.tuxa_chon_diem(ma)
chon = json.loads(chon) if isinstance(chon, str) else chon
print("   HỘP CHỌN ĐIỂM QUÉT:", str(chon)[:300])
kt("H8: hộp chọn điểm của Kiểm tra từ xa có điểm vừa lưu và tick sẵn", any(x.get("ten") == "Cổng chính" and x.get("tick") for x in chon))
do2 = json.loads(K.tx_do(DOM, nk1.append))
kt(f"H8: lần sau nhập lại địa chỉ đó → app nhận ra là điểm đã lưu, tự điền (không bắt chọn dự án) — {do2.get('biet')}",
   (do2.get("biet") or {}).get("ma") == ma and (do2.get("biet") or {}).get("stt") == stt)
do3 = json.loads(K.tx_do(WAN, nk1.append))
kt("H8: nhập bằng IP WAN đã ghi kèm cũng nhận ra đúng điểm", (do3.get("biet") or {}).get("stt") == stt)
K.tx_bo()

# ---------------- H9 lưu vào điểm của dự án có sẵn
dung_canh()
goc = may_moi()
K._ghi_du_an("xuong-b", {"ten": "Xưởng B", "diem": {"1": {"ten": "Kho", "so": 1, "domain": "", "u": "", "p": ""},
                                                     "2": {"ten": "Cổng", "so": 1, "domain": "cong-b.ddns.net", "u": "u", "p": "p"}}})
do = json.loads(K.tx_do(WAN, nk1.append))
tra = json.loads(K.tx_ho_tro(do["phien"], json.dumps([8080]), "admin", MK_KHACH, "khach-b.ddns.net", "u", MK_DDNS, nk1.append))
kt(f"H9: (chuẩn bị) lượt hỗ trợ đạt — {tra.get('dung')}", tra.get("dat") is True)
noi = json.loads(K.tx_ds_luu())
kt(f"H9: hộp 'lưu vào đâu' chỉ đưa ra điểm còn trống tên miền (Kho), không đưa điểm đang mang tên miền khác (Cổng) — {noi}",
   [x["ma"] for x in noi] == ["xuong-b"] and [d["stt"] for d in noi[0]["diem"]] == ["1"])
lech = json.loads(K.tx_luu("xuong-b", "", "2", ""))
print("   MÀN HÌNH LƯU LỆCH:", lech.get("loi"))
kt("H9: lưu vào điểm ĐÃ CÓ tên miền khác → từ chối, không ghi đè tên miền của điểm", bool(lech.get("loi")) and K._doc_du_an("xuong-b")["diem"]["2"]["domain"] == "cong-b.ddns.net")
luu = json.loads(K.tx_luu("xuong-b", "", "1", ""))
da = K._doc_du_an("xuong-b")
kt(f"H9: lưu vào điểm chưa có tên miền của dự án có sẵn → điểm nhận tên miền, tính đã cài, điểm khác giữ nguyên — {da['diem']['1'].get('domain')}",
   not luu.get("loi") and da["diem"]["1"]["domain"] == "khach-b.ddns.net" and "đã cài" in K.diem_da_cai(da, "1") and da["diem"]["2"] == {"ten": "Cổng", "so": 1, "domain": "cong-b.ddns.net", "u": "u", "p": "p"})
them = json.loads(K.tx_luu("xuong-b", "", "", "Nhà xe"))
kt(f"H9: phiên đã lưu rồi thì không lưu lần hai (tránh sinh điểm trùng) — {them.get('loi')}", bool(them.get("loi")) and len(K._doc_du_an("xuong-b")["diem"]) == 2)

# ---------------- H10 đường cũ: chọn điểm trong dự án vẫn chạy
dung_canh()
goc = may_moi()
K._ghi_du_an("tt2", {"ten": "Thử", "diem": {"44": {"ten": "TT44", "so": 1, "domain": DOM, "u": "u", "p": "p", "rieng": {"cam_pw": MK_KHACH}}}})
X.cai_goc = X.cai
X.cai = lambda PL, stt, host, u, p, log, **k: X.cai_goc(PL, stt, host, u, p, log, **dict(k, _phan_giai=lambda d: WAN, _ngu=lambda s: None, cho_dns=10))
tra = json.loads(K.cai_tu_xa("tt2", "44", WAN, nk1.append))
kt(f"H10: đường cũ (chọn điểm trong dự án rồi nhập IP WAN) vẫn chạy trọn như trước — {tra.get('dat')}", tra.get("dat") is True and DDNS_GHI == [DOM])
do = json.loads(K.tx_do(DOM, nk1.append))
kt(f"H10: nhập địa chỉ trùng tên miền một điểm trong dự án → app chỉ ra đúng điểm để đi đường cũ, tự điền — {do.get('biet')}",
   (do.get("biet") or {}).get("ma") == "tt2" and (do.get("biet") or {}).get("stt") == "44" and "TT44" in (do.get("biet") or {}).get("ten", ""))
X.cai = X.cai_goc

# ---------------- H11 một IP nhiều cam: chỉ làm cam được tick
dung_canh(cong=(8080, 8081))
goc = may_moi()
do = json.loads(K.tx_do(WAN, nk1.append))
kt(f"H11: một IP WAN có 2 cam (8080, 8081) → danh sách hiện đủ 2 cam để tick — {[c['port'] for c in do.get('cam', [])]}", [c["port"] for c in do.get("cam", [])] == [8080, 8081])
del nk1[:]
tra = json.loads(K.tx_ho_tro(do["phien"], json.dumps([8081]), "admin", MK_KHACH, "", "", "", nk1.append))
kt(f"H11: chỉ tick cam 8081 → app chỉ đăng nhập và kiểm cam 8081, không đụng cam 8080 — {[c['port'] for c in tra.get('cam', [])]}",
   [c["port"] for c in tra.get("cam", [])] == [8081] and not any("cổng 8080" in x and ("✔" in x or "✖" in x) and "Cam cổng" in x for x in nk1))
K.tx_bo()

# ---------------- H12 chung khoá một-lượt
K._ghi_du_an("tt2", {"ten": "Thử", "diem": {"44": {"ten": "TT44", "so": 1, "domain": DOM, "u": "u", "p": "p"}}})
do = json.loads(K.tx_do(WAN, nk1.append))
goc_chay = C.chay; C.chay = lambda *a, **k: time.sleep(1.2)
th = threading.Thread(target=lambda: K.chay("tt2", "44", "", "", lambda s: None, "bấm Cài điểm này")); th.start(); time.sleep(0.3)
tra = json.loads(K.tx_ho_tro(do["phien"], json.dumps([8080]), "admin", MK_KHACH, "", "", "", nk1.append))
th.join(); C.chay = goc_chay
kt(f"H12: đang cài một điểm tại chỗ → lượt hỗ trợ từ xa bị từ chối bằng một câu, không chạy chồng — {tra.get('dung')}", tra.get("dung") == "ban" and "Đang cài" in tra.get("cau", ""))

print(f"\nKẾT QUẢ: {G.dat} mục đạt — thu_hotro_tuxa · cam Oryza/Hikvision/Dahua thật qua WAN: chưa thử trên thiết bị thật")
