# SERVER CANH CAM — ĐỌC BIỂN SỐ + THEO DÕI BIỂN SỐ (2.42.0). Server THẬT (HTTPS, kho mã hoá) + nguồn hình giả + mắt giả + máy đọc biển giả + Telegram giả.
# Máy đọc biển giả trả đúng dạng máy thật trả (chữ, độ chắc, bề rộng, ô biển); phần lọc / gộp / báo là mã thật. Không gọi ra ngoài.
import http.server, json, os, sys, tempfile, threading, time
GOC = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(GOC, "../app/src/main/python"), os.path.join(GOC, "../maychu_cam")]
import numpy as np
import camlink_viec as V, camlink_server as S, maychu as M
dat = 0
def kt(ten, dk):
    global dat
    if not dk: raise SystemExit("✖ TRƯỢT: " + ten)
    dat += 1; print("✓", ten, flush=True)
def cho(dk, giay=10):
    t = time.time()
    while time.time() - t < giay:
        if dk(): return time.time() - t
        time.sleep(.05)
    return None
TIN = []
class Tele(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        b = self.rfile.read(int(self.headers.get("Content-Length") or 0)); TIN.append((time.time(), self.path, b))
        d = json.dumps({"ok": True, "result": {}}).encode(); self.send_response(200); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)
    do_GET = do_POST
tl = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Tele); threading.Thread(target=tl.serve_forever, daemon=True).start()
M.TELE = f"http://127.0.0.1:{tl.server_port}"
chu = lambda: [b.decode("utf-8", "replace") for _, p, b in TIN if "send" in p]
BIEN = {}        # số cam → biển xe đang chạy qua cam đó ("" = không có xe)
RONG = {}        # số cam → bề rộng hình server xin
HONG = set()     # số cam mà máy đọc biển sẽ văng lỗi
GOI = [0]
XE_RONG = {}     # số cam → bề ngang ô xe (mặc định 200 điểm ảnh)
class NguonGia(M.Nguon):
    def mo(self):
        self.i = int(self.url.split("@cam")[1].split(".")[0]); RONG[self.i] = self.rong; return 320, 180
    def doc(self):
        time.sleep(.25 - time.time() % .25); a = np.zeros((180, 320, 3), np.uint8); a[0, 0, 0] = self.i; return a
    def dong(self): pass
class MatGia:
    def quet(self, anh):
        i = int(anh[0, 0, 0])
        if isinstance(BIEN.get(i), list):      # bãi đông xe: xe thứ k nằm ở hàng k, càng về sau càng nhỏ dần (vẫn đủ to để đọc)
            return [{"lop": "motorcycle", "do_tin": .8, "x1": 10, "x2": 10 + 300 - 20 * k, "y1": 30 * k, "y2": 30 * k + 28} for k in range(len(BIEN[i]))]
        xe = [{"lop": "car", "do_tin": .8, "x1": 60, "x2": 60 + XE_RONG.get(i, 200), "y1": 60, "y2": 140}] if BIEN.get(i) else []
        return xe + [{"lop": "person", "do_tin": .9, "x1": 10, "x2": 30, "y1": 60, "y2": 140}]
class DocGia:
    def doc(self, anh, hop):
        GOI[0] += 1; i = int(anh[0, 0, 0])
        if i in HONG: raise RuntimeError("máy đọc biển hỏng")
        b = BIEN.get(i)
        if isinstance(b, list): b = b[int(round((hop[1]) / 30))]
        return [dict({"tin": .97, "rong": 120, "hop": [130, 110, 190, 130]}, **(b if isinstance(b, dict) else {"chu": b}))] if b else []
LAN = [{"vung": [[0, .3], [1, .3], [1, .9], [0, .9]], "huong": [[.8, .45], [.2, .45]]}]
luat = V.tao("duong", [{"loai": "nguoc_chieu"}], LAN)
def cam(i): return {"ma": f"duan|{i}|1", "ten": "Cam 1", "diem": f"TT{i:02d}", "rtsp": f"rtsp://admin:MatKhauCam@cam{i}.vidu:554/ch1", "ban_do": "https://maps.google.com/?q=11,107", "luat": luat}
d = tempfile.mkdtemp(prefix="camlink_bien_")
KHOA = "khoa-bi-mat-32-ky-tu-cho-bai-thu"
def mo(lop_bien=DocGia, thu_muc=None):
    s = M.MayChu(thu_muc or d, KHOA, MatGia, NguonGia, so_luong=2, chua=5, lop_bien=lop_bien); s.khoi_dong = 1; s.chay(0); return s
def loi(f, *a, **k):
    try: f(*a, **k); return ""
    except S.LoiServer as e: return str(e)
s = mo(); ma = S.ma_noi("127.0.0.1", s.cong, s.khoa)
S.goi(ma, "POST", "/tele", {"token": "123:ABC"}) if False else None
s.kho["tele"] = {"token": "123:ABC", "chat": -100123, "noi": "Nhóm canh cam"}
S.goi(ma, "POST", "/cam", {"cho_phep": True, "cam": [cam(1), cam(2), cam(3)]})

# ---- P: danh sách theo dõi
kt("P1: lúc đầu danh sách trống, server nói có máy đọc biển", S.goi(ma, "GET", "/bien") == {"ds": [], "co_may_doc": True})
kt("P2: chưa theo dõi biển nào → xin hình 1280, KHÔNG gọi máy đọc biển (không đọc biển của ai)", cho(lambda: len(RONG) == 3) is not None and set(RONG.values()) == {1280} and (BIEN.update({2: "51F99999"}), time.sleep(1.5), GOI[0])[2] == 0)
e = loi(S.goi, ma, "POST", "/bien", {"ds": [{"bien": "abc"}]})
kt("P3: biển nhập sai dạng → từ chối, nói rõ", "chưa đúng" in e and S.goi(ma, "GET", "/bien")["ds"] == [])
e = loi(S.goi, ma, "POST", "/bien", {"ds": [{"bien": f"59U1{10000 + i}"} for i in range(201)]})
kt("P4: quá 200 biển → từ chối", "200" in e)
RONG.clear()
r = S.goi(ma, "POST", "/bien", {"ds": [{"bien": "59u1-161.24", "ghi_chu": "xe tải vàng"}, {"bien": "30A 339.18"}, {"bien": "59U116124"}]})
kt("P5: nhận, chuẩn hoá, bỏ trùng, in đẹp", [(x["bien"], x["hien"], x["ghi_chu"]) for x in r["ds"]] == [("30A33918", "30A-339.18", ""), ("59U116124", "59U1-161.24", "xe tải vàng")])
kt("P6: có biển theo dõi → server nối lại cam, xin hình 1920 để biển đủ to", cho(lambda: len(RONG) == 3 and set(RONG.values()) == {1920}, 15) is not None)

# ---- Q: xe đi qua
time.sleep(1.2); t0 = time.time()
kt("Q1: biển NGOÀI danh sách đang chạy ở cam 2 → máy có đọc nhưng không tin nào, không ghi gì", GOI[0] > 0 and not chu() and not [x for x in s.nhat_ky if x["loai"].startswith("bien")])
BIEN[1] = "59U116124"; t0 = time.time()
g = cho(lambda: any("59U1-161.24" in x for x in chu()), 10)
tin = next((x for x in chu() if "59U1-161.24" in x), "")
kt(f"Q2: xe đang theo dõi tới cam 1 → tin Telegram trong 10 giây (đo {g and round(g, 1)} giây)", g is not None)
kt("Q3: tin có điểm, cam, ghi chú, bản đồ và ảnh", all(x in tin for x in ("XE ĐANG THEO DÕI", "TT01", "Cam 1", "xe tải vàng", "maps.google.com")) and any("sendPhoto" in p for _, p, _ in TIN))
nk = [x for x in s.nhat_ky if x["loai"] == "bien_trung"]
kt("Q4: ghi vào nhật ký để app kéo về màn Cảnh báo (kèm biển, ảnh)", len(nk) == 1 and nk[0]["bien"] == "59U116124" and nk[0]["diem"] == "TT01" and "59U1-161.24" in nk[0]["noi_dung"] and os.path.getsize(os.path.join(d, "anh", nk[0]["anh"])) > 500)
kt("Q5: app kéo /canhbao thấy tin này", any(x["loai"] == "bien_trung" for x in S.goi(ma, "GET", "/canhbao?tu=0")["ds"]))
time.sleep(2)
kt("Q6: xe còn trong hình → không báo dồn", len([x for x in s.nhat_ky if x["loai"] == "bien_trung"]) == 1)
BIEN[1] = ""; BIEN[3] = "59U116124"
kt("Q7: cùng xe tới cam 3 → báo tiếp ở cam 3", cho(lambda: any(x["diem"] == "TT03" for x in s.nhat_ky if x["loai"] == "bien_trung"), 10) is not None)
r = S.goi(ma, "GET", "/bien/lotrinh?b=59u1-161.24")["ds"]
kt("Q8: lộ trình của biển: TT01 rồi TT03, theo giờ", [x["diem"] for x in r] == ["TT01", "TT03"] and r[0]["luc"] < r[1]["luc"])
BIEN[3] = ""; BIEN[2] = "30A33978"
kt("Q9: biển lệch 1 ký tự ở cam 2 → tin 'gần giống, cần người xem'", cho(lambda: any("GẦN GIỐNG" in x and "30A-339.78" in x and "30A-339.18" in x for x in chu()), 10) is not None and [x["loai"] for x in s.nhat_ky if x["diem"] == "TT02"] == ["bien_gan"])
BIEN[2] = {"chu": "30A33918", "rong": 40}; n = len(chu()); time.sleep(1.5)
kt("Q10: biển theo dõi nhưng quá nhỏ (40 điểm ảnh) → không đoán, không báo", len(chu()) == n)
c2 = next(x for x in S.goi(ma, "GET", "/cam")["ds"] if x["diem"] == "TT02")
kt("Q11: danh sách cam nói rõ tình trạng đọc biển của từng cam", "bien" in c2 and c2["bien"]["ma"] in ("bien_nho", "doc_duoc") and c2["bien"]["chu"])
r = S.goi(ma, "GET", "/bien")["ds"]
kt("Q12: danh sách theo dõi kèm lần thấy gần nhất", next(x for x in r if x["bien"] == "59U116124")["lan_cuoi"]["diem"] == "TT03" and next(x for x in r if x["bien"] == "30A33918")["lan_cuoi"] is None)

# ---- U: tốn sức server (CI máy Intel 30/12: bật đọc biển là server đuối — ô xe nhỏ cũng đem đi tìm biển, và sức chứa không tính phần đọc biển)
BIEN[2] = ""; time.sleep(.6); XE_RONG[2] = 90; BIEN[2] = "30A33918"; s.cam["duan|2|1"].theo.so.clear(); n = GOI[0]; time.sleep(1.5)
c2 = next(x for x in S.goi(ma, "GET", "/cam")["ds"] if x["diem"] == "TT02")
kt("U1: xe nhỏ trong hình (ô xe 90 điểm ảnh → biển chừng 27) → KHÔNG gọi máy đọc, vẫn nói rõ 'biển quá nhỏ'", GOI[0] == n and c2["bien"]["ma"] == "bien_nho" and "27" in c2["bien"]["chu"])
BIEN[2] = ""; XE_RONG.clear()
BIEN[3] = ["51F11111", "51F22222", "51F33333", "51F44444", "30A33918"]; s.cam["duan|3|1"].theo.bao.clear(); n = len([x for x in s.nhat_ky if x["diem"] == "TT03"])
g = cho(lambda: len([x for x in s.nhat_ky if x["diem"] == "TT03" and x["bien"] == "30A33918" and x["loai"] == "bien_trung"]) == 1, 10)
kt(f"U1b: bãi 5 xe cùng lúc, xe đang theo dõi là xe NHỎ NHẤT → vẫn tới lượt đọc và báo trong 10 giây (đo {g and round(g, 1)} giây)", g is not None)
BIEN[3] = ""
cu = S.goi(ma, "GET", "/bien")["ds"]; S.goi(ma, "POST", "/bien", {"ds": []}); cho(lambda: set(RONG.values()) == {1280}, 15)
s.chua_co_dinh, s.nmc, s.t_bien, s.nhan = None, 0.4, 0.2, 2
e = loi(S.goi, ma, "POST", "/bien", {"ds": cu})
kt(f"U2: server không đủ sức vừa canh 3 cam vừa đọc biển → TỪ CHỐI bật, nói kham được mấy cam — {e}", "đọc biển số" in e and "1 cam" in e and "bỏ bớt cam hoặc nâng server" in e and S.goi(ma, "GET", "/bien")["ds"] == [] and set(RONG.values()) == {1280})
s.t_bien = 0.001; RONG.clear()
r = S.goi(ma, "POST", "/bien", {"ds": cu})
kt("U3: đủ sức → nhận, và số cam canh được tính lại có phần đọc biển (4)", len(r["ds"]) == 2 and S.goi(ma, "GET", "/suc")["chua"] == 4 and cho(lambda: len(RONG) == 3 and set(RONG.values()) == {1920}, 15) is not None)
s.chua_co_dinh = s.chua = 5

# ---- T: app (lõi thật) nói chuyện với server
import camlink_core as K, camlink_aiserver as R
os.environ["CAMLINK_THU_NOI_BO"] = "1"; K.khoi_tao(tempfile.mkdtemp(prefix="camlink_bienapp_"))
J = lambda f, *a: json.loads(f(*a))
kt("T1: app chưa nối server → nói chưa nối, không văng", J(R.bien_json) == {"ok": True, "noi": False})
J(R.noi_json, ma)
r = J(R.bien_json)
kt("T2: app thấy đúng danh sách đang theo dõi + lần thấy gần nhất có giờ đọc được", r["noi"] and [x["hien"] for x in r["ds"]] == ["30A-339.18", "59U1-161.24"] and r["ds"][1]["lan_cuoi"]["diem"] == "TT03" and ":" in r["ds"][1]["lan_cuoi"]["gio"])
r = J(R.bien_them_json, "xyz", "")
kt("T3: app thêm biển sai dạng → báo ngay, không gửi", r["ok"] is False and "chưa đúng" in r["loi"])
r = J(R.bien_them_json, "51f-999.99", "xe trắng")
kt("T4: app thêm một biển → danh sách có 3, giữ nguyên 2 biển cũ + ghi chú cũ", r["ok"] and [x["bien"] for x in r["ds"]] == ["30A33918", "51F99999", "59U116124"] and r["ds"][2]["ghi_chu"] == "xe tải vàng")
r = J(R.bien_xoa_json, "51F99999")
kt("T5: app bỏ một biển → còn 2", r["ok"] and [x["bien"] for x in r["ds"]] == ["30A33918", "59U116124"])
r = J(R.bien_lo_trinh_json, "59U1-161.24")
kt("T6: app xem lộ trình: tiêu đề in đẹp, từng dòng có điểm · cam · giờ", r["hien"] == "59U1-161.24" and [x["diem"] for x in r["ds"]] == ["TT01", "TT03"] and all(x["gio"] and x["chu"] for x in r["ds"]))
r = J(R.keo_json)
kt("T7: màn Cảnh báo của app nhận tin biển số như mọi cảnh báo khác (có ảnh)", any(x["loai"] == "bien_trung" and "59U1-161.24" in x["noi_dung"] for x in r["moi"]) and any(x.get("loai") == "bien_trung" and x.get("anh") and os.path.getsize(x["anh"]) > 500 for x in K._ai_log_het("duan")))

# ---- R: không làm hỏng thứ đang chạy
BIEN[2] = ""; HONG.add(1); BIEN[1] = "30A33918"; time.sleep(1.5)
q = S.goi(ma, "GET", "/suc")
kt("R1: máy đọc biển văng lỗi ở cam 1 → server vẫn quét đủ nhịp, cam khác vẫn canh", q["quet"] > 2 and not q["duoi"] and next(x for x in S.goi(ma, "GET", "/cam")["ds"] if x["diem"] == "TT01")["tt"] == "canh")
HONG.clear(); BIEN[1] = ""
with open(os.path.join(d, "kho.bin"), "rb") as f: tho = f.read()
kt("R2: danh sách biển nằm trong kho mã hoá, không nằm thô trên đĩa", b"59U116124" not in tho and b"xe t" not in tho)
s.tat(); RONG.clear(); s = mo(); ma = S.ma_noi("127.0.0.1", s.cong, s.khoa)
kt("R3: server khởi động lại → còn nguyên danh sách, cam mở lại ở 1920", [x["bien"] for x in S.goi(ma, "GET", "/bien")["ds"]] == ["30A33918", "59U116124"] and cho(lambda: len(RONG) == 3 and set(RONG.values()) == {1920}, 15) is not None)
RONG.clear(); S.goi(ma, "POST", "/bien", {"ds": []})
kt("R4: xoá hết danh sách → cam về lại 1280, thôi đọc biển", cho(lambda: len(RONG) == 3 and set(RONG.values()) == {1280}, 15) is not None and (time.sleep(.6), GOI.__setitem__(0, 0), BIEN.update({1: "59U116124"}), time.sleep(1.2), GOI[0])[4] == 0)
s.tat()
# ---- S: server chưa cài phần đọc biển
def KhongCo(): raise ImportError("No module named 'fast_plate_ocr'")
d3 = tempfile.mkdtemp(); s = mo(KhongCo, d3); ma = S.ma_noi("127.0.0.1", s.cong, s.khoa)
kt("S1: server chưa cài phần đọc biển → nói rõ, không nhận danh sách", S.goi(ma, "GET", "/bien")["co_may_doc"] is False and "chưa cài" in loi(S.goi, ma, "POST", "/bien", {"ds": [{"bien": "59U116124"}]}))
S.goi(ma, "POST", "/cam", {"cho_phep": True, "cam": [cam(1)]})
kt("S2: … nhưng vẫn canh cam bình thường", cho(lambda: S.goi(ma, "GET", "/cam")["ds"][0]["tt"] == "canh", 10) is not None)
s.tat()
print(f"\nKẾT QUẢ thu_maychu_bien: {dat} mục đạt")
