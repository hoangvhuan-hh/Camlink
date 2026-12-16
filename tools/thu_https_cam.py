# 2.32.1 — CỔNG HTTPS CỦA CAM (anh Huan 16/12/2026, ảnh modem iGate XSW050 anh thêm tay): 443 → .200 · 4431 → .201 · 4432 → .202, ngoài bằng trong;
# 4433 là luật GW (trang modem) nên cam 4 dùng 4434. Cam nào không đổi được cổng thì ngoài vẫn đúng quy ước, trong trỏ vào cổng HTTPS cam đang dùng.
# LƯU Ý: lệnh đổi cổng HTTPS CHƯA thử trên cam thật. Việc này phụ: hỏng cũng không làm điểm thành "chưa xong".
# XSW: modem dựng theo ẢNH trang Virtual Server (chưa có mã trang thật) → thử cách điền ô, KHÔNG chứng minh vào được modem thật.
import os, sys, re, tempfile, threading, http.server, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_core as K; K.khoi_tao(tempfile.mkdtemp(prefix="camlink_https_"))
import camlink_dt as C, camlink_dotrang as DT
dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten, flush=True)
CAM = {}      # ip → {"HTTP","RTSP","HTTPS","tu_choi"}
class Ov:
    def __init__(s, ip, port, u, p): s.c = CAM[ip]
    def doc_port(s): return {k: v for k, v in s.c.items() if k in ("HTTP", "RTSP", "HTTPS") and v}
    def dat_https(s, p):
        s.c["lenh"] = s.c.get("lenh", 0) + 1
        if s.c.get("tu_choi"): raise RuntimeError("cam từ chối")
        s.c["HTTPS"] = p
C.Onvif = Ov; C.mo = lambda ip, p, cho=1: p in [CAM[ip].get(k) for k in ("HTTP", "RTSP", "HTTPS")]; C.cho_len = lambda ip, p, g=1: C.mo(ip, p); C.nen_tang = lambda ip, p: "oryza"
def diem(n, **sua):
    CAM.clear(); kq = []
    for i in range(n):
        CAM[f"192.168.1.{200 + i}"] = {"HTTP": 8080 + i, "RTSP": [554, 5541, 5542, 5543][i], "HTTPS": 443, **sua.get(f"c{i + 1}", {})}
        kq.append({"so": i + 1, "ip": f"192.168.1.{200 + i}", "http": 8080 + i, "rtsp": [554, 5541, 5542, 5543][i], "ok": True, "ghi": sua.get(f"g{i + 1}", [])})
    return C.https_cam(kq, "admin", "x", log=lambda x: None)
r = diem(4); kt("H1: đúng quy ước của anh Huan: 443 → .200, 4431 → .201, 4432 → .202, trong = ngoài; cam 4 né 4433 (GW) dùng 4434",
   r == [("Cam1", 443, "192.168.1.200", 443), ("Cam2", 4431, "192.168.1.201", 4431), ("Cam3", 4432, "192.168.1.202", 4432), ("Cam4", 4434, "192.168.1.203", 4434)], r)
kt("H2: cổng HTTPS trên cam đã đổi thật; cam 1 đúng sẵn thì không gửi lệnh nào", [CAM[f"192.168.1.{200 + i}"]["HTTPS"] for i in range(4)] == [443, 4431, 4432, 4434] and "lenh" not in CAM["192.168.1.200"])
r = diem(2, c2={"tu_choi": True}); kt("H3: cam 2 không cho đổi cổng → vẫn mở 4431 ở ngoài, trong trỏ 443", r[1] == ("Cam2", 4431, "192.168.1.201", 443), r)
r = diem(2, g2=["Đã đúng sẵn — giữ nguyên, không đổi gì"]); kt("H4: cam đang chạy tốt từ trước → không đụng vào cam, chỉ thêm luật", r[1] == ("Cam2", 4431, "192.168.1.201", 443) and "lenh" not in CAM["192.168.1.201"], r)
r = diem(3, c2={"HTTPS": 0}); kt("H5: anh Huan 16/12 13:39 — bao nhiêu cam thì bấy nhiêu luật: cam chưa bật HTTPS vẫn có luật đúng quy ước (ngoài = trong)", r == [("Cam1", 443, "192.168.1.200", 443), ("Cam2", 4431, "192.168.1.201", 4431), ("Cam3", 4432, "192.168.1.202", 4432)], r)
def hong(*a): raise RuntimeError("rớt mạng")
cu_mo, C.mo = C.mo, hong; r = diem(2); C.mo = cu_mo; kt("H5b: đang làm mà cam lỗi → luật của cam đó vẫn được thêm", [x[1] for x in r] == [443, 4431], r)

class Mdm:
    def __init__(s, hong=()): s.nat, s.hong = [], hong
    def them_nat(s, ten, port, ip, port_trong=None):
        if port in s.hong: return False, "cổng đang trỏ máy khác"
        s.nat.append((ten, port, ip, port_trong)); return True, ""
m = Mdm((4431,)); k = C.mo_luat_https([("Cam1", 443, "192.168.1.200", 443), ("Cam2", 4431, "192.168.1.201", 4431)], m, None, log=lambda x: None)
kt("H6: thêm luật qua trang modem; luật nào hỏng nói rõ luật đó", m.nat == [("Cam1", 443, "192.168.1.200", 443)] and k["mo"] == [443] and "4431" in k["ly_do"], k)

# ---- XSW: modem iGate XSW050-NS theo ảnh 16/12 — chọn Index, cổng đầu / cuối ngoài + trong, giao thức ALL; lưu đè lên đúng Index đang chọn
BANG = {}
class H(http.server.BaseHTTPRequestHandler):
    vao = False
    def log_message(self, *a): pass
    def tra(self, b): b = b.encode(); self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def xu(self):
        n = int(self.headers.get("Content-Length") or 0); q = dict(urllib.parse.parse_qsl(self.rfile.read(n).decode())); p = self.path.split("?")[0]
        if p == "/login.asp" and q.get("pw") == "Mk#12345": H.vao = True
        if not H.vao: return self.tra('<title>iGate XSW050-NS</title><form method="post" action="/login.asp">Username <input name="us"> Password <input type="password" name="pw"></form>')
        if p == "/nat.asp":
            if q.get("ipa"): BANG[int(q["idx"])] = (q["nm"], q["p1"], q["p2"], q["ipa"], q["l1"], q["l2"], q["pr"], q["itf"])
            return self.tra('<form method="post" action="/nat.asp"><table><tr><td>Interface Name</td><td>:</td><td><select name="itf"><option value="1">1_TR069_R_VID_4000</option><option value="2">2_INTERNET_R_VID_11</option></select></td></tr>'
                '<tr><td>Index</td><td>:</td><td><select name="idx">' + "".join(f"<option>{i}</option>" for i in range(16)) + '</select></td></tr><tr><td>Application</td><td>:</td><td><input name="nm"></td></tr>'
                '<tr><td>Protocol</td><td>:</td><td><select name="pr"><option>ALL</option><option>TCP</option><option>UDP</option></select></td></tr><tr><td>Start Port Number</td><td>:</td><td><input name="p1"></td></tr>'
                '<tr><td>End Port Number</td><td>:</td><td><input name="p2"></td></tr><tr><td>Local IP Address</td><td>:</td><td><input name="ipa"></td></tr><tr><td>Start Port Number (Local)</td><td>:</td><td><input name="l1"></td></tr>'
                '<tr><td>End Port Number (Local)</td><td>:</td><td><input name="l2"></td></tr></table></form><table><tr><td>Index</td><td>Port Number</td><td>Local IP Address</td></tr>'
                + "".join(f"<tr><td>{i}</td><td>{v[1]}-{v[2]}</td><td>{v[3]}</td><td>{v[4]}-{v[5]}</td><td>{v[6]}</td><td><input type=button value=DELETE></td></tr>" for i, v in sorted(BANG.items())) + "</table>")
        self.tra('<a href="/nat.asp">Advanced NAT</a>')
    do_GET = do_POST = xu
sv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=sv.serve_forever, daemon=True).start()
BANG[0] = ("Cam", "443", "443", "192.168.1.200", "443", "443", "ALL", "2")      # luật thợ thêm tay
x, loai, ly = DT.do_tim(f"127.0.0.1:{sv.server_port}", [("admin", "Mk#12345", "mật khẩu đã lưu")], lambda a: None)
kt("X1: vào được, tìm thấy trang Virtual Server", x is not None, (loai, ly))
print("   ô điền:", x.hs["them_nat"][0]["du_lieu"]); a = [x.them_nat("Cam2", 4431, "192.168.1.201"), x.them_nat("GW", 4433, "192.168.1.1", 443)]
kt("X2: mỗi luật một Index trống, KHÔNG ghi đè luật thợ thêm tay", all(i[0] for i in a) and BANG[0][3] == "192.168.1.200" and sorted(BANG) == [0, 1, 2], (a, BANG))
kt("X3: điền đủ cổng đầu/cuối, ngoài/trong, đúng đường INTERNET (không phải TR069)", BANG[1] == ("Cam2", "4431", "4431", "192.168.1.201", "4431", "4431", "TCP", "2") and BANG[2] == ("GW", "4433", "4433", "192.168.1.1", "443", "443", "TCP", "2"), BANG)
kt("X4: luật đã có thì không thêm lại; cổng đang trỏ máy khác thì không đụng", x.them_nat("Cam1", 443, "192.168.1.200")[0] and not x.them_nat("z", 443, "192.168.1.9")[0] and len(BANG) == 3, BANG)
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_https_cam · chưa thử trên cam và modem XSW050 thật")
