"""2.17.0 — GĐ2: MODEM ĐỜI LẠ — app tự đọc trang modem như người dùng, rồi LƯU CÁCH LÀM thành hồ sơ thao tác (DỮ LIỆU) để lần sau đi thẳng.
Thang bậc: trình có sẵn → hồ sơ thao tác trong kho → DÒ trang (form HTML: tìm ô mật khẩu, tìm mục NAT / Virtual Server / Chuyển tiếp cổng,
điền, lưu, ĐỌC LẠI bảng xác nhận) → AI (máy chủ giữ khoá, app che mật khẩu trước khi gửi) → không được thì trả None (bước 2 báo, cam vẫn cài).
Hồ sơ thao tác chỉ gồm các bước get/post có ô điền + chỗ đọc lại — không có code (luật Google Play / Apple 2.5.2).

LƯU Ý (quy tắc 13): 3 modem giả dưới đây KHÔNG dựng từ mẫu thật — chưa có mẫu modem đời lạ nào ngoài hiện trường. Chúng dựng theo
3 kiểu giao diện phổ biến (form HTML tiếng Anh; form HTML tiếng Việt; trang chỉ chạy bằng JavaScript gọi API JSON) để thử LOGIC dò và
đường ống AI; AI ở đây là máy chủ giả trả lời theo kịch bản → bài này thử đường ống, KHÔNG chứng minh độ thông minh của AI thật.
Có mẫu thật đời lạ thì thêm modem giả dựng từ mẫu đó vào bài này."""
import os, sys, json, re, time, tempfile, threading, http.server, urllib.parse
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "src", "main", "python"))
import camlink_core as K
K.khoi_tao(tempfile.mkdtemp(prefix="camlink_dotrang_"))
import camlink_modem as M
import camlink_thietbi as TB
import camlink_dotrang as DT
ok = 0


def kt(ten, dk, them=""):
    global ok
    if not dk:
        print("✖ TRƯỢT:", ten, them); sys.exit(1)
    ok += 1; print("✓", ten, flush=True)


class Gia:
    """Ba kiểu giao diện modem đời lạ. 'form_en': form HTML tiếng Anh (khung + menu); 'form_vi': form tiếng Việt;
    'spa': trang chỉ có JavaScript, đăng nhập và NAT qua API JSON (dò form không làm được)."""
    def __init__(self, kieu, pw="Xxx#999", ten="OmniGate X1"):
        self.kieu, self.pw, self.nat, self.so_lan, self.phien, self.ten = kieu, pw, [], 0, set(), ten


def lam_sv(gia, ip):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def tra(self, ma, than, kieu="text/html", hd=None):
            b = than.encode(); self.send_response(ma)
            for k, v in (hd or {}).items(): self.send_header(k, v)
            self.send_header("Content-Type", kieu); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

        def vao_roi(self):
            c = self.headers.get("Cookie", "")
            return any(f"sid={s}" in c for s in gia.phien)

        def bang(self):
            return "".join(f"<tr><td>{n}</td><td>{e}</td><td>{i}</td><td>{ip_}</td></tr>" for n, e, i, ip_ in gia.nat)

        def xu(self, cach):
            u = urllib.parse.urlparse(self.path); p = u.path
            n = int(self.headers.get("Content-Length") or 0); than = self.rfile.read(n).decode() if n else ""
            q = dict(urllib.parse.parse_qsl(u.query)); q.update(dict(urllib.parse.parse_qsl(than)))
            g = gia
            if g.kieu == "form_en":
                if p in ("/", "/index.htm") and not self.vao_roi():
                    return self.tra(200, '<html><title>NetLink NL-500 Router</title><form method="post" action="/login.cgi">'
                                         'User <input name="usr" type="text"> Pass <input name="pwd" type="password"><input type="submit" value="Login"></form></html>')
                if p == "/login.cgi":
                    g.so_lan += 1
                    if q.get("usr") == "admin" and q.get("pwd") == g.pw:
                        sid = str(len(g.phien) + 1000); g.phien.add(sid)
                        return self.tra(302, "", hd={"Location": "/index.htm", "Set-Cookie": f"sid={sid}; Path=/"})
                    return self.tra(200, '<form method="post" action="/login.cgi"><input name="usr"><input name="pwd" type="password"></form>Wrong password')
                if not self.vao_roi():
                    return self.tra(302, "", hd={"Location": "/"})
                if p == "/index.htm":
                    return self.tra(200, '<frameset><frame src="/menu.htm"><frame src="/status.htm"></frameset>')
                if p == "/menu.htm":
                    return self.tra(200, '<a href="/status.htm">Status</a> <a href="/wan.htm">WAN</a> <a href="/wifi.htm">Wireless</a> '
                                         '<a href="/adv.htm">Advanced</a> <a href="/logout.cgi">Logout</a>')
                if p == "/adv.htm":
                    return self.tra(200, '<a href="/dmz.htm">DMZ</a> <a href="/vsrv.htm">NAT Forwarding - Virtual Servers</a> <a href="/ddns.htm">DDNS</a>')
                if p == "/vsrv.htm":
                    return self.tra(200, '<h3>Virtual Servers</h3><table>' + self.bang() + '</table><form method="post" action="/vsrv_add.cgi">'
                                         'Service Name <input name="svc"> External Port <input name="ext_port"> Internal Port <input name="int_port"> '
                                         'Internal IP <input name="lan_ip"> Protocol <select name="proto"><option>TCP</option><option>UDP</option><option>ALL</option></select> '
                                         '<input type="checkbox" name="enable" value="1"> Enable <input type="submit" value="Save"></form>')
                if p == "/vsrv_add.cgi":
                    if q.get("ext_port") and q.get("lan_ip"):
                        g.nat.append((q.get("svc", ""), q["ext_port"], q.get("int_port", q["ext_port"]), q["lan_ip"]))
                    return self.tra(302, "", hd={"Location": "/vsrv.htm"})
                if p == "/logout.cgi":
                    return self.tra(200, "bye")
                return self.tra(200, f"<p>{p}</p>")
            if g.kieu == "form_vi":
                if p == "/" and not self.vao_roi():
                    return self.tra(200, '<title>Bộ phát Viet-Net VN-200</title><form action="/dangnhap" method="POST">Tài khoản <input name="taikhoan"> '
                                         'Mật khẩu <input type="password" name="matkhau"><button>Đăng nhập</button></form>')
                if p == "/dangnhap":
                    g.so_lan += 1
                    if q.get("matkhau") == g.pw:
                        sid = str(len(g.phien) + 2000); g.phien.add(sid)
                        return self.tra(302, "", hd={"Location": "/trangchu", "Set-Cookie": f"sid={sid}"})
                    return self.tra(200, "Sai mật khẩu <input type=password name=matkhau>")
                if not self.vao_roi():
                    return self.tra(302, "", hd={"Location": "/"})
                if p in ("/", "/trangchu"):
                    return self.tra(200, '<ul><li><a href="/thongtin">Thông tin</a></li><li><a href="/caidat/mang">Mạng</a></li>'
                                         '<li><a href="/caidat/chuyentiep">Chuyển tiếp cổng</a></li><li><a href="/dangxuat">Đăng xuất</a></li></ul>')
                if p == "/caidat/chuyentiep":
                    return self.tra(200, '<h2>Chuyển tiếp cổng</h2><table>' + self.bang() + '</table><form action="/caidat/chuyentiep/them" method="post">'
                                         'Tên <input name="ten_quy_tac"> Cổng ngoài <input name="cong_ngoai"> Cổng trong <input name="cong_trong"> '
                                         'Địa chỉ IP <input name="dia_chi_ip"> Giao thức <select name="giao_thuc"><option>TCP</option><option>UDP</option></select>'
                                         '<button>Lưu</button></form>')
                if p == "/caidat/chuyentiep/them":
                    g.nat.append((q.get("ten_quy_tac", ""), q.get("cong_ngoai"), q.get("cong_trong"), q.get("dia_chi_ip")))
                    return self.tra(302, "", hd={"Location": "/caidat/chuyentiep"})
                return self.tra(200, p)
            # spa: trang chỉ có JS; API JSON
            if p == "/":
                return self.tra(200, f'<html><title>{g.ten}</title><div id="app"></div><script src="/app.js"></script></html>')
            if p == "/app.js":
                return self.tra(200, 'fetch("/api/v1/auth",{method:"POST",body:JSON.stringify({u:U,p:P})});fetch("/api/v1/portmap")', "application/javascript")
            if p == "/api/v1/auth":
                g.so_lan += 1
                if q.get("p") == g.pw:
                    sid = str(len(g.phien) + 3000); g.phien.add(sid)
                    return self.tra(200, '{"ok":true}', "application/json", {"Set-Cookie": f"sid={sid}"})
                return self.tra(200, '{"ok":false,"err":"bad password"}', "application/json")
            if not self.vao_roi():
                return self.tra(401, '{"err":"login"}', "application/json")
            if p == "/api/v1/portmap":
                if cach == "POST" and q.get("ext"):
                    g.nat.append((q.get("name", ""), q["ext"], q.get("int", q["ext"]), q.get("host")))
                return self.tra(200, json.dumps({"rules": [{"name": a, "ext": b, "int": c, "host": d} for a, b, c, d in g.nat]}), "application/json")
            return self.tra(404, "{}", "application/json")

        def do_GET(self): self.xu("GET")
        def do_POST(self): self.xu("POST")
    sv = http.server.ThreadingHTTPServer((ip, 80), H)
    threading.Thread(target=sv.serve_forever, daemon=True).start()
    return sv


nk = []
log = nk.append


def luat(gia):
    return sorted((e, ip_) for _, e, _, ip_ in gia.nat)


# ---------- D1: form HTML tiếng Anh (khung + menu nhiều tầng) — vào được, tìm đúng trang Virtual Servers, thêm 2 luật, đọc lại xác nhận
A = Gia("form_en"); lam_sv(A, "127.0.9.1")
m = M.chuan_bi("127.0.9.1", "admin", "Xxx#999", log)
kt("D1: modem đời lạ (form HTML) → app tự đăng nhập", m is not None and M.KET.get("loai") == "", nk[-6:])
k1 = m.them_nat("cam1", 8080, "192.168.1.200")
k2 = m.them_nat("cam1_rtsp", 554, "192.168.1.200")
kt("D1: tìm đúng trang 'NAT Forwarding - Virtual Servers' qua menu, thêm đủ 2 luật, ĐỌC LẠI bảng thấy đủ",
   k1[0] and k2[0] and luat(A) == [("554", "192.168.1.200"), ("8080", "192.168.1.200")], (k1, k2, A.nat))

# ---------- D2: cách làm đã được LƯU thành hồ sơ thao tác (dữ liệu) → lượt sau đi thẳng, không dò lại
hs = TB.nhan_dien("thao_tac", '<title>NetLink NL-500 Router</title>')
kt("D2: lưu hồ sơ thao tác cho đời 'NetLink NL-500', hồ sơ chỉ là dữ liệu hợp lệ", hs and hs["trinh"] == "thao_tac" and TB.hop_le(hs)[0], hs)
A.nat.clear(); nk.clear()
m = M.chuan_bi("127.0.9.1", "admin", "Xxx#999", log)
kt("D2: lượt sau theo hồ sơ (không dò), vẫn thêm được luật", m is not None and any("theo hồ sơ" in l for l in nk) and not any("dò trang" in l for l in nk)
   and m.them_nat("cam1", 8080, "192.168.1.200")[0] and luat(A) == [("8080", "192.168.1.200")], nk[-5:])

# ---------- D3: form tiếng Việt ("Chuyển tiếp cổng", "Cổng ngoài", "Địa chỉ IP")
B = Gia("form_vi"); lam_sv(B, "127.0.9.2")
m = M.chuan_bi("127.0.9.2", "admin", "Xxx#999", log)
kt("D3: modem giao diện tiếng Việt → vào được, thêm luật vào 'Chuyển tiếp cổng', đọc lại đúng",
   m is not None and m.them_nat("cam1", 8080, "192.168.1.200")[0] and luat(B) == [("8080", "192.168.1.200")], B.nat)

# ---------- D4: sai mật khẩu → trả None, KET loại 'sai' (để bước 2 hỏi nhập lại), không thử quá 2 khoá
C2 = Gia("form_vi", pw="KhacHan#9"); lam_sv(C2, "127.0.9.3")
m = M.chuan_bi("127.0.9.3", "admin", "Xxx#999", log)
kt("D4: sai mật khẩu ở modem đời lạ → None, loại 'sai', số lần đăng nhập ≤ 2", m is None and M.KET.get("loai") == "sai" and C2.so_lan <= 2, (M.KET, C2.so_lan))

# ---------- D5: trang chỉ chạy JavaScript (dò form không làm được) → chưa cấu hình AI: None, loại 'chua_biet'
S = Gia("spa"); lam_sv(S, "127.0.9.4")
DT.AI_URL = ""
m = M.chuan_bi("127.0.9.4", "admin", "Xxx#999", log)
kt("D5: trang chỉ có JavaScript, chưa bật AI → None, loại 'chua_biet' (cam vẫn cài, bước 2 báo)", m is None and M.KET.get("loai") == "chua_biet", M.KET)

# ---------- D6: bật AI (máy chủ giả theo kịch bản) → AI điều khiển từng bước, app che mật khẩu, đọc lại xác nhận, lưu hồ sơ
GUI = []
KICH_BAN = [
    {"lam": "get", "duong": "/app.js"},
    {"lam": "post", "duong": "/api/v1/auth", "du_lieu": {"u": "{user}", "p": "{pw}"}, "muc": "dang_nhap"},
    {"lam": "post", "duong": "/api/v1/portmap", "du_lieu": {"name": "{ten}", "ext": "{port}", "int": "{port}", "host": "{ip}"}, "muc": "them_nat"},
    {"lam": "xong", "doc_nat": {"duong": "/api/v1/portmap"}},
]


class AI(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"])).decode()); GUI.append(b)
        buoc = KICH_BAN[min(len(b.get("lich_su", [])), len(KICH_BAN) - 1)]
        out = json.dumps(buoc).encode(); self.send_response(200); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)


threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.9.9", 8099), AI).serve_forever, daemon=True).start()
DT.AI_URL = "http://127.0.9.9:8099/buoc"
m = M.chuan_bi("127.0.9.4", "admin", "Xxx#999", log)
kt("D6: AI điều khiển → app đăng nhập được trang chỉ có JavaScript", m is not None and M.KET.get("loai") == "", nk[-6:])
kt("D6: AI tìm cách thêm luật, app thêm & ĐỌC LẠI xác nhận", m.them_nat("cam1", 8080, "192.168.1.200")[0] and luat(S) == [("8080", "192.168.1.200")], S.nat)
kt("D6: mật khẩu thật KHÔNG bao giờ gửi lên máy chủ AI (chỉ gửi chỗ giữ {pw})", GUI and not any("Xxx#999" in json.dumps(g) for g in GUI))
hs = TB.nhan_dien("thao_tac", '<title>OmniGate X1</title>')
kt("D6: cách làm AI tìm ra được lưu thành hồ sơ thao tác (dữ liệu hợp lệ) cho 'OmniGate X1'", hs and TB.hop_le(hs)[0] and hs.get("them_nat"), hs)

# ---------- D7: AI trả bước KHÔNG nằm trong bộ bước cho phép (giống code) → app không chạy, không lưu hồ sơ
KICH_BAN[:] = [{"lam": "chay", "ma": "import os"}]
S2 = Gia("spa", ten="OmniGate X9 (đời khác, chưa học)"); lam_sv(S2, "127.0.9.5")
m = M.chuan_bi("127.0.9.5", "admin", "Xxx#999", log)
kt("D7: AI trả bước lạ ('chay') → app bỏ, trả None, không lưu hồ sơ", m is None and not S2.phien)

print(f"\n✓ GĐ2 modem đời lạ (dò như người + AI + hồ sơ thao tác): {ok}/{ok} đạt")
