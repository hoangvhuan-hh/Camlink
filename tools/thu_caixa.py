# CÀI TỪ XA KHI CÓ IP WAN — anh Huan giao 11/12/2026 (bản 2.20.0, giai đoạn 1)
# Từ ngoài chỉ vào được thứ modem đã mở cổng. Bài này soát: app DÒ CỬA trước (chỉ đọc), có cổng tới cam thì khai báo + nhập tên miền
# qua cổng đó mà KHÔNG đổi IP / cổng của cam (đổi là tự cắt đường của mình), rồi chờ tên miền về đúng IP WAN mới ghi ✔.
# Không có cửa → nói thật "cần người tại chỗ một lần". Chỉ có cửa modem → báo đúng tình trạng, KHÔNG đăng nhập modem mò.
# Cam giả / modem giả dùng chung với các bài cài tại chỗ (gialap_diem). Phần modem thật, cam Oryza thật: chưa thử trên thiết bị thật.
#  X1 dò cửa: thấy cam (cổng web + cổng xem hình)      X2 dò cửa: chỉ thấy trang modem      X3 không có cửa
#  X4 cài trọn đường: nhập tên miền 1 lần, cam giữ nguyên IP/cổng, CHỜ tên miền về đúng IP rồi mới ✔
#  X5 tên miền không về → không ✔                       X6 cam mang tên miền điểm khác → dừng, không ghi
#  X7 chỉ có cửa modem → dừng, không đăng nhập modem    X8 sai mật khẩu cam → dừng ở bước đăng nhập cam, không ghi
#  X9 đang cài một điểm thì không khởi động được lượt cài từ xa (chung khoá một-lượt)
import os, sys, time, json, threading, tempfile, socket, types
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_diem import *          # noqa: F401,F403
import gialap_diem as G
import camlink_core as K
import camlink_caixa as X
import gialap_onvif

WAN = "127.0.8.200"                 # "IP WAN" của điểm: modem đã mở sẵn 8080 → web cam, 554 → hình
DOM, DOM_KHAC = "tt-thu-2.ddns.net", "tt-diem-khac.ddns.net"
X.CONG_WEB, X.CONG_RTSP, X.CONG_MODEM = (8080, 80), (554,), (80, 8080)      # bài thử chỉ dò vài cổng cho nhanh
C.nen_tang = lambda ip, port: "oryza" if any(c.ip == ip and c.http == port for c in CAM) else "khac"      # gialap_diem coi mọi thứ là Oryza; dò cửa cần phân biệt cam với trang modem


RS = []


def dung_canh(ddns_san=""):
    for sk in RS:
        try: sk.shutdown(socket.SHUT_RDWR)
        except OSError: pass
        sk.close()
    del RS[:]
    time.sleep(0.2)
    for c in CAM: c.tat()
    del CAM[:]
    lam_moi(Cam("cam1", WAN, HE_THONG, http=8080, rtsp=554), so=1)
    # cam giả của gialap_diem chỉ MỞ cổng RTSP chứ không trả hình; kiểm từ ngoài cần DESCRIBE thật → gắn bộ trả lời RTSP của gialap_onvif
    for sk in CAM[0].__dict__.get("ds_rs", []):
        sk.close()
    sk = socket.socket(); sk.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); sk.bind((WAN, 554)); sk.listen(8)
    CAM[0].ds_rs = []; RS.append(sk)
    threading.Thread(target=gialap_onvif._rtsp_phuc_vu, args=(types.SimpleNamespace(user="admin", pw=HE_THONG), sk), daemon=True).start()
    C.PHU_LY["44"].update(domain=DOM, so=1)
    C.PHU_LY["45"] = {"ten": "TT-khác", "domain": DOM_KHAC, "u": "u", "p": "p", "so": 1}
    if ddns_san:
        DDNS_GHI.append(ddns_san)


def cai(host=WAN, pw=HE_THONG, dns=None, cho_dns=20):
    del nk[:]
    return X.cai(C.PHU_LY, "44", host, "admin", pw, nk.append, _phan_giai=dns or (lambda d: WAN), _ngu=lambda s: None, cho_dns=cho_dns)


# ---------------- X1–X3 dò cửa (chỉ đọc)
dung_canh()
lan0 = Modem.lan
c = X.do_cua(WAN, nk.append)
kt(f"X1: dò cửa thấy cam ở cổng web 8080 và cổng xem hình 554 — {c}", [x["port"] for x in c["cam"]] == [8080] and c["rtsp"] == [554] and not c["modem"])
c = X.do_cua(GW, nk.append)
kt(f"X2: dò cửa ở địa chỉ chỉ có trang modem → nhận ra modem, không coi là cam — {c}", [x["port"] for x in c["modem"]] == [80] and not c["cam"])
kt(f"X2: dò cửa không đăng nhập modem lần nào (vẫn {lan0} lần)", Modem.lan == lan0)
c = X.do_cua("127.0.8.99", nk.append)
kt(f"X3: địa chỉ không mở cổng nào → không có cửa — {c}", not c["cam"] and not c["modem"] and not c["rtsp"])
kq = cai(host="127.0.8.99")
print("   MÀN HÌNH:", kq.get("cau"))
kt(f"X3: không có cửa → dừng, nói rõ cần người tại chỗ một lần — {kq.get('dung')}", kq.get("dung") == "khong_cua" and "tại chỗ" in kq.get("cau", "") and not kq.get("dat"))

# ---------------- X4 cài trọn đường
dung_canh()
goi = []


def dns_cham(d):      # tên miền vừa nhập: 2 lượt đầu còn trỏ IP cũ, lượt 3 mới về đúng IP WAN
    goi.append(d)
    return "203.0.113.9" if len(goi) < 3 else WAN


kq = cai(dns=dns_cham)
print("   NHẬT KÝ:\n   " + "\n   ".join(nk))
kt(f"X4: nhập tên miền của điểm lên cam đúng MỘT lần — {DDNS_GHI}", DDNS_GHI == [DOM])
kt("X4: cam giữ nguyên IP và cổng (không tự cắt đường)", (CAM[0].ip, CAM[0].http, CAM[0].rtsp) == (WAN, 8080, 554) and CAM[0].doi_ip is False)
kt(f"X4: chờ tới khi tên miền về đúng IP WAN rồi mới kết luận — hỏi DNS {len(goi)} lượt", len(goi) >= 3 and kq.get("dns") is True)
kt(f"X4: ĐẠT khi đã đo được: web cam + hình (RTSP) vào được từ ngoài — {kq.get('cam')}", kq.get("dat") is True and kq["cam"][0]["web"] and kq["cam"][0]["hinh"])
kt("X4: nhật ký đủ 4 bước, không dòng nào chứa mật khẩu", all(any(f"Bước {i}/4" in x for x in nk) for i in (1, 2, 3, 4)) and not any(HE_THONG in x for x in nk))
kq2 = cai()
kt(f"X4: chạy lại lần nữa → tên miền đã đúng sẵn, không ghi lại — {DDNS_GHI}", kq2.get("dat") is True and DDNS_GHI == [DOM])

# ---------------- X5 tên miền không về
dung_canh()
kq = cai(dns=lambda d: "203.0.113.9", cho_dns=10)
print("   MÀN HÌNH:", kq.get("cau"))
kt(f"X5: tên miền không về đúng IP → KHÔNG ghi đạt, nói rõ tên miền đang trỏ đâu — {kq.get('dung')}", kq.get("dat") is False and kq.get("dung") == "dns" and "203.0.113.9" in kq.get("cau", ""))

# ---------------- X6 sai điểm
dung_canh(ddns_san=DOM_KHAC)
kq = cai()
print("   MÀN HÌNH:", kq.get("cau"))
kt(f"X6: cam mang tên miền của điểm khác → dừng 'sai_diem', không ghi gì — {DDNS_GHI}", kq.get("dung") == "sai_diem" and "TT-khác" in kq.get("cau", "") and DDNS_GHI == [DOM_KHAC])

# ---------------- X7 chỉ có cửa modem
dung_canh()
lan0 = Modem.lan
kq = cai(host=GW)
print("   MÀN HÌNH:", kq.get("cau"))
kt(f"X7: chỉ thấy trang modem → dừng 'chi_modem', không đăng nhập modem (vẫn {lan0} lần) — {kq.get('dung')}", kq.get("dung") == "chi_modem" and Modem.lan == lan0 and not kq.get("dat"))

# ---------------- X8 sai mật khẩu cam
dung_canh()
kq = cai(pw="SaiHoanToan#9")
print("   MÀN HÌNH:", kq.get("cau"))
kt(f"X8: sai mật khẩu cam → dừng ở bước đăng nhập cam, không ghi tên miền — {kq.get('dung')} · {DDNS_GHI}", kq.get("dung") == "sai_pass_cam" and DDNS_GHI == [] and "SaiHoanToan#9" not in json.dumps(kq, ensure_ascii=False) + "".join(nk))

# ---------------- X9 chung khoá một-lượt với cài tại chỗ
K.khoi_tao(tempfile.mkdtemp(prefix="camlink_caixa_"))
os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True); os.makedirs(os.path.join(K.GOC, "ketqua"), exist_ok=True)
K._ghi_du_an("tt2", {"ten": "Thử", "diem": {"44": {"ten": "TT44", "so": 1, "domain": DOM, "u": "u", "p": "p"}}})
K.lam_moi_so_cam = lambda *a, **k: None
C.doc_cai_dat = lambda: {"cam_user": "admin", "cam_pw": HE_THONG, "modem_user": "admin", "modem_pw": HE_THONG}
goc = C.chay; C.chay = lambda *a, **k: time.sleep(1.2)
th = threading.Thread(target=lambda: K.chay("tt2", "44", "", "", lambda s: None, "bấm Cài điểm này")); th.start(); time.sleep(0.3)
thay = []
tra = K.cai_tu_xa("tt2", "44", WAN, thay.append)
th.join(); C.chay = goc
kt(f"X9: đang cài một điểm → lượt cài từ xa bị từ chối, báo một câu — {thay}", str(tra).startswith("BAN|") and len(thay) == 1)
dung_canh()
X.cai_goc = X.cai
X.cai = lambda PL, stt, host, u, p, log, **k: X.cai_goc(PL, stt, host, u, p, log, _phan_giai=lambda d: WAN, _ngu=lambda s: None, cho_dns=10)
tra = json.loads(K.cai_tu_xa("tt2", "44", WAN, thay.append))
kt(f"X9: lõi chạy trọn qua cửa K.cai_tu_xa, trả kết quả cho màn hình + lưu nhật ký — {tra.get('dat')} · {tra.get('nhat_ky', '')[-40:]}", tra.get("dat") is True and os.path.exists(tra.get("nhat_ky", "")))

print(f"\nKẾT QUẢ: {G.dat} mục đạt — thu_caixa")
