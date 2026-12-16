# MỞ APP LÀ TỰ DÒ DDNS — anh Huan 16/12/2026 18:07: "mỗi lần load hệ thống thì ping trên DDNS xem đã ra được chưa, tổng hợp cả cài thủ công và cài máy;
# có số cam cài và DDNS ra được thì tự đưa hình cam vào hệ thống; chỉ load lại trên cam đã cài đặt".
import os, sys, json, time, socket, threading, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_core as K; K.khoi_tao(tempfile.mkdtemp(prefix="camlink_ddns_"))
import camlink_tuxa as T, camlink_dt as C
dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten, flush=True)
K.luu_cai_dat("admin", "Thu@12345", "admin", "Thu@12345")
DNS = {"tay": "127.0.9.1", "may": "127.0.9.2", "moi": "127.0.9.3", "web": "127.0.9.4", "cho1": "127.0.9.9", "cho2": "127.0.9.9", "cho3": "127.0.9.9", "cu": "127.0.9.5"}
K.tra_dns = lambda dom: DNS.get(dom.split(".")[0], "")
goi_dns = []
def nghe(ip, port, dap):      # máy giả: trả lời RTSP / HTTP thật qua socket
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind((ip, port)); s.listen(20)
    def chay():
        while True:
            try: c, _ = s.accept()
            except OSError: return
            try: c.settimeout(1); c.recv(400); c.sendall(dap)
            except OSError: pass
            c.close()
    threading.Thread(target=chay, daemon=True).start(); return s
R = b"RTSP/1.0 200 OK\r\nCSeq: 1\r\n\r\n"; H = b"HTTP/1.1 200 OK\r\nContent-Length: 0\r\n\r\n"
may = {("127.0.9.1", 1554): R, ("127.0.9.1", 5541): R, ("127.0.9.2", 1554): R, ("127.0.9.4", 8080): H, ("127.0.9.9", 1554): R, ("127.0.9.5", 1554): R}
C.RTSP = [1554] + list(C.RTSP[1:])      # 554 cần quyền root, bài thử dùng 1554
o = {k: nghe(*k, v) for k, v in may.items()}
d = lambda ten, dom, so, **k: {"ten": ten, "domain": dom and dom + ".ddns.net", "so": so, "lm_hien": so, "so_lm": ten[2:], "lm_stt": ten[2:], **k}
ma = "tan-trieu-2"
K._ghi_du_an(ma, {"ten": "Tân Triều 2", "nguon": "litemark", "litemark": {"id": "x"}, "toa_do": {}, "da_xong": {"2": "15/12"}, "ho_so": {"2": {"cam": [{"so": 1, "ok": True}, {"so": 2, "ok": True}]}},
    "diem": {"1": d("TT01", "tay", 2), "2": d("TT02", "may", 2), "3": d("TT03", "moi", 1), "4": d("TT04", "web", 1), "5": d("TT05", "cho1", 1), "6": d("TT06", "cho2", 1), "7": d("TT07", "cho3", 1), "8": d("TT08", "", 1), "9": d("TT09", "cu", 3, lm_mat=True)}})
T.mang_dien_thoai_ok = lambda cho=4: True
quet = []
def kiem(goc, da, m, cd, log=print, chi_diem=None, **k):
    quet.append(sorted(chi_diem))
    return {"luc": "16/12/2026 18:10", "diem": [{"stt": s, "ten": da["diem"][s]["ten"], "domain": da["diem"][s]["domain"], "muc": "xanh" if s != "4" else "do",
        "cam": [{"so": i + 1, "http": 8080 + i, "muc": "xanh" if s != "4" and not (s == "2" and i == 1) else "do", "live": f"rtsp://x/{s}/{i}"} for i in range(da["diem"][s]["so"])]} for s in chi_diem]}
T.kiem_du_an = kiem
t0 = time.time(); r = json.loads(K.do_ddns(ma)); lau = time.time() - t0
td = json.loads(K.tien_do_du_an(ma))
kt("A1: dự án chưa từng quét lần nào vẫn tự dò được, xong trong ít giây", r["mang"] and lau < 15, (r, lau))
kt("A2: đếm gộp cài tay (TT01: 2 cam) + cài máy (TT02: 2 cam, 1 đang mất) → đã cài 4/10", (td["da_cai"], td["tong"]) == (4, 10), td)
kt("A3: cam đang lên lúc này = 3", td["dang_len"] == 3 and r["len"] == 3, (td, r))
kt("B1: tên miền chưa cài (3 tên cùng trỏ một IP) không bị tính, dù IP đó có máy trả lời", not {"5", "6", "7"} & set(sum(quet, [])), quet)
kt("B2: điểm không còn trên LiteMark, điểm chưa có tên miền: không dò", not {"8", "9"} & set(sum(quet, [])))
kt("B3: cổng web có trả lời mà chưa rõ là cam → vào cam kiểm kỹ rồi mới tính; không phải cam thì không cộng", "4" in quet[0] and next(x for x in json.loads(K.chi_tiet_tien_do(ma)) if x["stt"] == "4")["cai"] == 0)
gs = json.loads(K.giam_sat_ds(ma))
kt("C1: hình cam cài tay + cài máy tự vào Giám sát, không phải bấm quét", sorted(p["stt"] for p in gs["diem"]) == ["1", "2"] and all(any(c["live"] for c in p["cam"]) for p in gs["diem"]), gs)
kt("C2: điểm chưa cài không hiện ô đen trong Giám sát", "4" not in [p["stt"] for p in gs["diem"]])
kt("D1: điểm lỗi theo lần dò này: TT02 đang mất 1 cam", td["diem_loi"] == 1 and [(x["stt"], x["tong"]) for x in json.loads(K.diem_loi_tat_ca())] == [("2", "1/2 cam đang lên")], K.diem_loi_tat_ca())
n = len(quet); K.do_ddns(ma); kt("E1: mở lại app trong 90 giây → không dò lại", len(quet) == n)
K.do_ddns(ma, True); kt("E2: dò lại: điểm đã có hình thì KHÔNG vào cam nữa, chỉ điểm chưa rõ", not {"1", "2"} & set(sum(quet[n:], [])), quet[n:])
o[("127.0.9.3", 1554)] = nghe("127.0.9.3", 1554, R); K.do_ddns(ma, True)
td = json.loads(K.tien_do_du_an(ma)); kt("F1: thợ vừa cài tay TT03 → lần mở sau tự thành 5/10 và có hình", td["da_cai"] == 5 and "3" in [p["stt"] for p in json.loads(K.giam_sat_ds(ma))["diem"]], td)
for s in o.values(): s.shutdown(socket.SHUT_RDWR); s.close()
K.do_ddns(ma, True); td = json.loads(K.tien_do_du_an(ma)); kt("F2: cả xã mất điện → đang lên 0 nhưng đã cài vẫn 5/10", (td["da_cai"], td["dang_len"], td["diem_loi"]) == (5, 0, 3), td)
T.mang_dien_thoai_ok = lambda cho=4: False
r = json.loads(K.do_ddns(ma, True)); td2 = json.loads(K.tien_do_du_an(ma)); kt("G1: điện thoại không có mạng → giữ số cũ, không báo lỗi oan", not r["mang"] and td2["luc"] == td["luc"])
T.mang_dien_thoai_ok = lambda cho=4: True
K._DANG_CAI.update(ma=ma, stt="3"); n = len(quet); kt("G2: đang cài điểm thì không dò chen vào", not json.loads(K.do_ddns(ma, True))["mang"] and len(quet) == n); K._DANG_CAI.clear()
J = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/java/vn/vinalite/camlink/")
m, g = (open(J + f + ".kt", encoding="utf-8").read() for f in ("MainActivity", "GiamSatActivity"))
kt("M1: mở app và mở Giám sát đều tự dò; Giám sát tự thêm điểm vừa có hình", '"do_ddns"' in m and '"do_ddns"' in g and '"giam_sat_ds"' in m and '"giam_sat_ds"' in g)
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_do_ddns · máy giả, chưa thử qua 4G thật")
os._exit(0)
