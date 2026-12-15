# SERVER CANH CAM 24/7 (2.30.0) — chạy server THẬT (HTTPS, hàng đợi, kho mã hoá) với nguồn hình giả + mắt giả + Telegram giả. Không gọi ra ngoài.
import http.server, io, json, os, sys, tempfile, threading, time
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
# ---- Telegram giả
TIN = []
class Tele(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        b = self.rfile.read(int(self.headers.get("Content-Length") or 0)); TIN.append((time.time(), self.path, b))
        o = {"ok": True, "result": [{"message": {"chat": {"id": -100123, "title": "Nhóm canh cam"}}}] if "getUpdates" in self.path else {}}
        if "/botSAI/" in self.path: o = {"ok": False, "description": "Unauthorized"}
        d = json.dumps(o).encode(); self.send_response(200 if o["ok"] else 401); self.send_header("Content-Length", str(len(d))); self.end_headers(); self.wfile.write(d)
    do_GET = do_POST
tl = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Tele); threading.Thread(target=tl.serve_forever, daemon=True).start()
M.TELE = f"http://127.0.0.1:{tl.server_port}"
chu = lambda: [b.decode("utf-8", "replace") for _, p, b in TIN if "send" in p]
# ---- nguồn giả: khung 320×180, điểm ảnh (0,0) mang số thứ tự giây để mắt giả biết xe đang ở đâu
TAT = set()      # các cam đang "mất hình"
class NguonGia(M.Nguon):
    def mo(self):
        if self.url in TAT: raise OSError("cam không trả lời")
        self.t0 = time.time(); return 320, 180
    def doc(self):
        if self.url in TAT: return None
        time.sleep(.25 - time.time() % .25); a = np.zeros((180, 320, 3), np.uint8); a[0, 0, 0] = min(255, int((time.time() - self.t0) * 20)); return a
    def dong(self): pass
class MatGia:
    cham = 0.002
    def quet(self, anh):
        time.sleep(self.cham); q = anh[0, 0, 0] / 20; x = .05 + .12 * q
        if x > .95: return []
        return [{"lop": "car", "do_tin": .8, "x1": (x - .06) * 320, "x2": (x + .06) * 320, "y1": .4 * 180, "y2": .5 * 180}]
LAN = [{"vung": [[0, .3], [1, .3], [1, .6], [0, .6]], "huong": [[.8, .45], [.2, .45]]}]
luat = V.tao("duong", [{"loai": "nguoc_chieu"}], LAN)
def cam(i, u=None): return {"ma": f"duan|{i}|1", "ten": "Cam 1", "diem": f"TT{i:02d}", "rtsp": u or f"rtsp://admin:MatKhauCam@cam{i}.vidu:554/ch1", "ban_do": "https://maps.google.com/?q=11,107", "luat": luat}
d = tempfile.mkdtemp(prefix="camlink_mc_")
def mo_server(chua=3, khoa="khoa-bi-mat-32-ky-tu-cho-bai-thu"):
    s = M.MayChu(d, khoa, MatGia, NguonGia, so_luong=2, chua=chua); s.khoi_dong = 1; s.chay(0); return s
s = mo_server(); ma = S.ma_noi("127.0.0.1", s.cong, s.khoa)
# ---- N: nối
kt("N1: app nối đúng server bằng mã nối", S.goi(ma, "GET", "/suc")["chua"] == 3)
def loi(f, *a, **k):
    try: f(*a, **k); return ""
    except S.LoiServer as e: return str(e)
d2 = tempfile.mkdtemp(); s2 = M.MayChu(d2, "khoa-khac-cua-ke-gia-mao-000000000", MatGia, NguonGia, so_luong=1, chua=1); s2.chay(0)
e = loi(S.goi, S.ma_noi("127.0.0.1", s2.cong, s.khoa), "GET", "/suc")
kt(f"N2: máy khác đứng giả địa chỉ server → app KHÔNG gửi khoá, KHÔNG gửi tài khoản cam — {e}", "không phải server" in e and s2.nhan_khoa == 0); s2.tat()
e = loi(S.goi, "linh tinh", "GET", "/suc"); kt(f"N3: dán sai mã nối → nói rõ — {e}", "Mã nối" in e)
import ssl, http.client
def tho(duong, khoa=""):
    c = http.client.HTTPSConnection("127.0.0.1", s.cong, context=ssl._create_unverified_context(), timeout=5); c.request("GET", duong, headers={"X-Khoa": khoa}); r = c.getresponse(); return r.status, r.read()
kt(f"N4: không có khoá / sai khoá → không xem được gì; dò liên tục thì bị chặn — {(x := [tho('/cam', 'sai')[0] for _ in range(12)])}", x[0] == 401 and x[-1] == 429)
s.sai.clear()
# ---- C: bật cam, sức chứa
e = loi(S.goi, ma, "POST", "/cam", {"cam": [cam(1)]}); kt(f"C1: chưa xác nhận được chủ cam cho phép → không nhận — {e}", "cho phép" in e and S.goi(ma, "GET", "/suc")["dang"] == 0)
e = loi(S.goi, ma, "POST", "/cam", {"cho_phep": True, "cam": [cam(1, "file:///etc/passwd")]}); kt(f"C2: địa chỉ không phải luồng cam → từ chối — {e}", "rtsp" in e)
e = loi(S.goi, ma, "POST", "/cam", {"cho_phep": True, "cam": [dict(cam(1), luat=V.tao('duong', [{'loai': 'nguoc_chieu'}], []))]}); kt(f"C2b: việc thiếu làn / mũi tên → từ chối, nói thiếu gì — {e}", "mũi tên" in e)
t0 = time.time(); r = S.goi(ma, "POST", "/cam", {"cho_phep": True, "cam": [cam(1), cam(2)]}); kt(f"C3: bật 2 cam → {r['dang']}/{r['chua']}", r["dang"] == 2 and r["chua"] == 3)
e = loi(S.goi, ma, "POST", "/cam", {"cho_phep": True, "cam": [cam(i) for i in range(3, 24)]})
kt(f"C4 (anh Huan 15/12): quá sức → TỪ CHỐI, nói bỏ bớt hoặc nâng server, không bật cam nào dở dang — {e}", "bỏ bớt cam hoặc nâng server" in e and "20 cam" in e and S.goi(ma, "GET", "/suc")["dang"] == 2)
# ---- T: Telegram
e = loi(S.goi, ma, "POST", "/tele", {"token": "SAI"}); kt(f"T1: sai mã bot → báo ngay — {e}", "bot" in e)
S.goi(ma, "POST", "/tele", {"token": "123:ABC"}); r = S.goi(ma, "POST", "/tele/thu"); kt(f"T2: tự tìm nhóm nhận + gửi thử tới nơi — {r}", r["noi"] == "Nhóm canh cam" and any("GỬI THỬ" in x for x in chu()))
S.goi(ma, "POST", "/cam/tat", {"ma": ["duan|1|1", "duan|2|1"]}); TIN.clear()
t0 = time.time(); S.goi(ma, "POST", "/cam", {"cho_phep": True, "cam": [cam(1)]})
gui = cho(lambda: any("NGƯỢC CHIỀU" in x for x in chu()), 14); moc = S.goi(ma, "GET", "/canhbao")["ds"]
tre = next(t for t, p, b in TIN if "sendPhoto" in p) - moc[0]["luc"]
kt(f"T3: xe chạy ngược chiều → tin Telegram kèm ảnh, trễ {tre:.1f} giây từ lúc phát hiện (≤ 10)", gui is not None and tre <= 10 and b"\xff\xd8\xff" in next(b for _, p, b in TIN if "sendPhoto" in p))
x = next(x for x in chu() if "NGƯỢC CHIỀU" in x); kt("T4: tin đủ việc · điểm · cam · giờ · chi tiết · bản đồ", all(q in x for q in ("TT01", "Cam 1", "Ô tô, làn 1", "maps.google", "-100123")))
TIN.clear(); c = s.cam["duan|1|1"]; q0 = len(s.nhat_ky)
for i in range(4): s._bao(c, {"loai": "nguoc_chieu", "ten": "Xe đi ngược chiều", "noi_dung": "Ô tô, làn 1", "luc": moc[0]["luc"] + 12 * i + 1}, np.zeros((180, 320, 3), np.uint8), {})
time.sleep(1); a4 = len(chu()); s._bao(c, {"loai": "nguoc_chieu", "ten": "Xe đi ngược chiều", "noi_dung": "Ô tô, làn 1", "luc": moc[0]["luc"] + 70}, np.zeros((180, 320, 3), np.uint8), {})
cho(lambda: len(chu()) > a4, 4); kt(f"T4b: vi phạm liên tục → Telegram tối đa 1 tin/phút mỗi việc mỗi cam, tin sau ghi đã dồn mấy lần; nhật ký vẫn đủ — {a4} tin, nhật ký +{len(s.nhat_ky) - q0}", a4 == 0 and "thêm 4 lần" in chu()[-1] and len(s.nhat_ky) - q0 >= 5)
from PIL import Image
a = Image.open(io.BytesIO(S.goi(ma, "GET", "/anh/" + moc[0]["anh"], tho=True))).convert("RGB")
kt(f"T5: app mở được ảnh cảnh báo, có khung đỏ quanh xe — {a.size}", any(p[0] > 180 and p[1] < 110 and p[2] < 110 for p in a.resize((320, 180)).tobytes("raw", "RGB") and [a.getpixel((x, y)) for x in range(320) for y in range(180)]))
kt("T6: không mò được file khác qua đường ảnh", [tho(x, s.khoa)[0] for x in ("/anh/..%2fkho.bin", "/anh/../kho.bin", "/kho.bin")] == [404] * 3)
# ---- B: bảo mật
het = b"".join(open(os.path.join(g, f), "rb").read() for g, _, fs in os.walk(d) for f in fs)
kt("B1: trên đĩa không có mật khẩu cam / mã bot dạng đọc được", b"MatKhauCam" not in het and b"123:ABC" not in het and b"cam1.vidu" not in het)
kt("B2: server không trả mật khẩu cam ra ngoài", "MatKhauCam" not in json.dumps(S.goi(ma, "GET", "/cam")) and "ABC" not in json.dumps(S.goi(ma, "GET", "/suc")))
# ---- R: rớt, đuối, khởi động lại
M.MAT_HINH = 2; TIN.clear(); TAT.add(cam(1)["rtsp"])
kt("R1: cam mất hình → báo 1 tin, không nhắn dồn", cho(lambda: any("MẤT HÌNH" in x for x in chu()), 8) is not None and (time.sleep(3), sum("MẤT HÌNH" in x for x in chu()))[1] == 1)
TAT.clear(); kt("R2: cam có hình lại → báo", cho(lambda: any("CÓ HÌNH LẠI" in x for x in chu()), 15) is not None)
TIN.clear(); s.do_moi = 3; MatGia.cham = .9; S.goi(ma, "POST", "/cam", {"cho_phep": True, "cam": [cam(2), cam(3)]})
kt("R3 (anh Huan 15/12): server đuối → báo, nói bỏ bớt cam hoặc nâng server; đồng hồ ghi đuối", cho(lambda: any("KHÔNG THEO KỊP" in x and "bỏ bớt cam hoặc nâng server" in x for x in chu()), 15) is not None and S.goi(ma, "GET", "/suc")["duoi"])
MatGia.cham = .002; TIN.clear(); kt("R4: hết đuối → báo lại bình thường", cho(lambda: any("THEO KỊP LẠI" in x for x in chu()), 15) is not None)
s.tat(); TIN.clear(); s = mo_server(); ma = S.ma_noi("127.0.0.1", s.cong, s.khoa)
kt("R5: server tắt rồi bật lại → tự canh tiếp đủ 3 cam, giữ nhật ký + nơi gửi", cho(lambda: sum(c["tt"] == "canh" for c in S.goi(ma, "GET", "/cam")["ds"]) == 3) is not None and len(S.goi(ma, "GET", "/canhbao")["ds"]) >= 1 and S.goi(ma, "GET", "/suc")["tele"] == "Nhóm canh cam")
# ---- X: dọn
f = os.path.join(d, "anh", moc[0]["anh"]); cu = time.time() - 8 * 86400; os.utime(f, (cu, cu)); s.don_dep()
kt("X1: ảnh quá 7 ngày tự xoá", not os.path.exists(f))
S.goi(ma, "POST", "/cam/tat", {"ma": [f"duan|{i}|1" for i in (1, 2, 3)]}); kt("X2: tắt cam → server xoá luôn tài khoản cam đó", S.goi(ma, "GET", "/suc")["dang"] == 0 and s.kho["cam"] == {})
s.tat(); print(f"\nKẾT QUẢ: {dat} mục đạt — thu_maychu_cam · nguồn hình + mắt + Telegram giả, chưa chạy trên server thuê thật"); os._exit(0)
