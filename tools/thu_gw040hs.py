# 2.35.0 — MODEM iGate GW040-HS (anh Huan 18/12/2026 19:54: mẫu thu tại TT36 + ảnh trang Virtual Server anh thêm tay; chốt 19/12 08:28).
# Mẫu thật: "/" trả 401 + JavaScript chuyển sang /cgi-bin/login.asp; trang đăng nhập (tools/mau/modem_igate_gw040hs_login.html, nguyên văn) đặt cookie
# base64("uid =<user>; psw=<pass>") rồi POST; trang ghi "var again = 3" = còn 3 lần thử. /cgi-bin/luci trả 404 (app từng nhận nhầm là OpenWrt).
# CHƯA CÓ mẫu HTML trang Virtual Server (app chưa vào được) → trang NAT của modem giả dưới đây dựng theo ẢNH (bố cục, bảng Rule có dòng N/A),
# TÊN Ô LÀ TỰ ĐẶT. Đạt khi (anh Huan chốt): (1) gọi đúng tên, không gọi OpenWrt; (2) đăng nhập bằng khoá đã lưu, tối đa 2 khoá;
# (3) thêm luật vào dòng trống, không ghi đè, đúng quy ước anh thêm tay, đọc lại thấy mới ✔; (4) không tìm ra trang NAT thì nói rõ + thu mẫu trang đã đăng nhập.
import os, sys, re, json, base64, threading, http.server, urllib.parse, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
G = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(G, "..", "app/src/main/python"))
import camlink_modem as M
import camlink_dotrang as DT
import camlink_thietbi as TB
dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten)
LOGIN = open(os.path.join(G, "mau", "modem_igate_gw040hs_login.html"), encoding="utf-8").read()
CHUYEN = '<HTML><HEAD><TITLE>Login</TITLE><script language=javascript>top.location.replace("/cgi-bin/login.asp");</script></HEAD><body></body></HTML>'
MK = "Mk#Modem1"
S = {"vao": False, "con": 3, "thu": [], "bang": {}, "co_nat": True, "goi": []}
def trang_nat():
    hang = "".join(f"<tr><td>{i}</td><td>{v[0]}</td><td>{v[0]}</td><td>{v[1]}</td><td>{v[2]}</td><td>{v[2]}</td><td><img src='/edit.gif'></td></tr>" if (v := S["bang"].get(i)) else
                   f"<tr><td>{i}</td><td>N/A</td><td>N/A</td><td>N/A</td><td>N/A</td><td>N/A</td><td><img src='/edit.gif'></td></tr>" for i in range(max(5, max(S["bang"], default=0) + 1)))
    return ('<html><body><form name="VSForm" method="post" action="/cgi-bin/adv_nat_virsvr.asp"><input type="hidden" name="SaveFlag" value="1"><table>'
            '<tr><td>Virtual Server for</td><td>:</td><td>Single IPs Account/ WAN1</td></tr>'
            '<tr><td>Index</td><td>:</td><td><select name="vs_idx">' + "".join(f"<option>{i}</option>" for i in range(32)) + '</select></td></tr>'
            '<tr><td>Application</td><td>:</td><td><input name="vs_app" size=6><select name="vs_app_sel"><option value="">--</option><option>FTP</option></select></td></tr>'
            '<tr><td>Protocol</td><td>:</td><td><select name="vs_pro"><option>TCP</option><option>UDP</option><option>ALL</option></select></td></tr>'
            '<tr><td>Start Port Number</td><td>:</td><td><input name="vs_sp"></td></tr><tr><td>End Port Number</td><td>:</td><td><input name="vs_ep"></td></tr>'
            '<tr><td>Local IP Address</td><td>:</td><td><input name="vs_lip"></td></tr>'
            '<tr><td>Start Port Number(Local)</td><td>:</td><td><input name="vs_lsp"></td></tr><tr><td>End Port Number(Local)</td><td>:</td><td><input name="vs_lep"></td></tr></table></form>'
            '<table><tr><td>Rule</td><td>Start Port</td><td>End Port</td><td>Local IP Address</td><td>Start Port Local</td><td>End Port Local</td><td>Edit</td></tr>' + hang + '</table></body></html>')
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def tra(self, b, ma=200):
        b = b.encode(); self.send_response(ma); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def xu(self):
        n = int(self.headers.get("Content-Length") or 0); q = dict(urllib.parse.parse_qsl(self.rfile.read(n).decode())); p = self.path.split("?")[0]
        S["goi"].append((self.command, p, bool(self.headers.get("Authorization"))))
        if p == "/cgi-bin/luci": return self.tra("<HTML><HEAD><TITLE>404 Not Found</TITLE></HEAD>\n<BODY><H1>404 Not Found</H1>\nThe requested URL /cgi-bin/luci was not found on this server.\n</BODY></HTML>", 404)
        if p == "/cgi-bin/login.asp":
            if self.command == "POST":
                ck = dict(x.strip().split("=", 1) for x in (self.headers.get("Cookie") or "").split(";") if "=" in x)
                try: tk = base64.b64decode(ck.get("base64", "")).decode()
                except Exception: tk = ""
                S["thu"].append(tk)
                if S["con"] > 0 and tk == f"uid =admin; psw={MK}" and q.get("Auth_LoginID") == "admin" and q.get("Auth_Password") == MK:
                    S["vao"] = True
                    return self.tra('<html><head><script>top.location.replace("/cgi-bin/index.asp");</script></head></html>')
                S["con"] = max(0, S["con"] - 1)
            return self.tra(LOGIN.replace("var again = 3;", f"var again = {S['con']};"))
        if not S["vao"]: return self.tra(CHUYEN, 401)
        if p == "/": return self.tra(CHUYEN, 401)      # trường hợp khó nhất: trang gốc không cho biết đã đăng nhập hay chưa
        if p == "/cgi-bin/index.asp": return self.tra('<html><frameset rows="100,*"><frame src="/cgi-bin/top.asp"><frame src="/cgi-bin/status.asp"></frameset></html>')
        if p == "/cgi-bin/top.asp": return self.tra('<a href="/cgi-bin/status.asp">Status</a> <a href="/cgi-bin/home_wan.asp">Interface Setup</a> <a href="/cgi-bin/home_wireless.asp">Wireless</a> <a href="/cgi-bin/adv_nat_top.asp">Advanced Setup NAT</a> <a href="/cgi-bin/logout.cgi">Logout</a> <a href="/cgi-bin/tools_reboot.asp">Restart</a>')
        if p == "/cgi-bin/adv_nat_top.asp": return self.tra('NAT Status : Enable <a href="/cgi-bin/adv_nat_dmz.asp">DMZ</a>' + (' <a href="/cgi-bin/adv_nat_virsvr.asp">Virtual Server</a>' if S["co_nat"] else ""))
        if p == "/cgi-bin/adv_nat_virsvr.asp" and S["co_nat"]:
            if self.command == "POST" and q.get("vs_lip") and q.get("SaveFlag") == "1":
                S["bang"][int(q["vs_idx"])] = (q["vs_sp"], q["vs_lip"], q["vs_lsp"], q.get("vs_pro"), q.get("vs_app"), q["vs_ep"], q["vs_lep"])
            return self.tra(trang_nat())
        if p in ("/cgi-bin/logout.cgi", "/cgi-bin/tools_reboot.asp"): S["nguy"] = p
        if p in ("/cgi-bin/home_wan.asp", "/cgi-bin/home_wireless.asp"): return self.tra('<form><input name="pppoe_user" value="khach123"><input type="password" name="pppoe_pw" value="BiMatPPPoE"></form>')
        self.tra("<html>ok</html>")
    do_GET = do_POST = xu
sv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=sv.serve_forever, daemon=True).start()
GW = f"127.0.0.1:{sv.server_port}"
def moi(con=3, bang=None, co_nat=True, giu_hs=False):
    if not giu_hs: TB._TAI.clear()      # mặc định: như lần đầu gặp modem này (chưa có hồ sơ đã học)
    S.update(vao=False, con=con, thu=[], bang=dict(bang or {}), co_nat=co_nat, goi=[]); S.pop("nguy", None); nk.clear()
nk = []
log = lambda t: nk.append(t)
TB_GOC = json.dumps(TB.xuat()) if hasattr(TB, "xuat") else None

# ---- (1) không nhận nhầm OpenWrt
moi(); o = M.Owrt(GW, "admin", MK)
kt("W1: trang /cgi-bin/luci trả 404 → KHÔNG phải modem OpenWrt/LuCI", o.nhan_ra() is False)
# ---- (2) đăng nhập
moi(); m = M.chuan_bi(GW, "admin", MK, log)
print("   ", [l.strip()[:120] for l in nk])
kt("W2: vào được bằng khoá đã lưu, nhật ký gọi đúng tên iGate GW040-HS, không có chữ OpenWrt", m is not None and any("iGate GW040-HS" in l and "✔" in l for l in nk) and not any("OpenWrt" in l for l in nk), nk)
kt("W3: đăng nhập đúng MỘT lần, đúng cách của trang (cookie base64 'uid =…; psw=…' + POST)", S["thu"] == [f"uid =admin; psw={MK}"] and S["con"] == 3, S["thu"])
kt("W4: không gửi mật khẩu kiểu khác (Basic) lên modem này", not any(a for _, _, a in S["goi"]), [g for g in S["goi"] if g[2]])
kt("W5: không mở trang đăng xuất / khởi động lại khi đi tìm trang mở port", "nguy" not in S)
# ---- (3) thêm luật theo quy ước anh Huan thêm tay
luat = [("Cam1", 8080, "192.168.1.200"), ("Cam1r", 554, "192.168.1.200"), ("Cam1s", 443, "192.168.1.200"), ("Cam2", 8081, "192.168.1.201"), ("Cam2r", 5541, "192.168.1.201"), ("Cam2s", 4431, "192.168.1.201")]
kq = [m.them_nat(*x) for x in luat]
print("   bảng modem:", {i: v[:3] for i, v in sorted(S["bang"].items())})
kt("W6: 6 luật như ảnh anh Huan (8080/554/443 → .200, 8081/5541/4431 → .201), mỗi luật một dòng, đọc lại thấy mới ✔", all(k[0] for k in kq) and {i: v[:3] for i, v in S["bang"].items()} ==
   {0: ("8080", "192.168.1.200", "8080"), 1: ("554", "192.168.1.200", "554"), 2: ("443", "192.168.1.200", "443"), 3: ("8081", "192.168.1.201", "8081"), 4: ("5541", "192.168.1.201", "5541"), 5: ("4431", "192.168.1.201", "4431")}, kq)
kt("W7: TCP, cổng đầu = cổng cuối, ngoài = trong", all(v[3] == "TCP" and v[0] == v[5] and v[2] == v[6] for v in S["bang"].values()), S["bang"])
moi(bang={0: ("8080", "192.168.1.200", "8080", "TCP", "tay", "8080", "8080"), 2: ("9000", "192.168.1.50", "9000", "TCP", "khac", "9000", "9000")}); m = M.chuan_bi(GW, "admin", MK, log)
a = [m.them_nat("Cam1", 8080, "192.168.1.200"), m.them_nat("Cam2", 8081, "192.168.1.201"), m.them_nat("x", 9000, "192.168.1.201")]
kt("W8: luật thợ thêm tay giữ nguyên; luật mới vào dòng TRỐNG (dòng N/A), không ghi đè; cổng đang trỏ máy khác thì không đụng",
   a[0][0] and a[1][0] and not a[2][0] and S["bang"][0][4] == "tay" and S["bang"][2][1] == "192.168.1.50" and S["bang"][1][:3] == ("8081", "192.168.1.201", "8081"), (a, S["bang"]))
# ---- giới hạn số lần thử (modem cho 3 lần)
moi(); m = M.chuan_bi(GW, "admin", "sai1", log, them=[("admin", "sai2", "mật khẩu dự phòng 1"), ("admin", "sai3", "mật khẩu dự phòng 2"), ("admin", MK, "mật khẩu dự phòng 3")])
print("   ", [l.strip()[:150] for l in nk if "✖" in l or "còn" in l])
kt("W9: sai mật khẩu → thử tối đa 2 khoá rồi dừng, chừa lại 1 lần cho người (modem còn 1 lần thử)", m is None and len(S["thu"]) == 2 and S["con"] == 1 and M.KET.get("loai") == "sai", (S["thu"], S["con"], dict(M.KET)))
moi(con=1); m = M.chuan_bi(GW, "admin", MK, log)
kt("W10: modem chỉ còn 1 lần thử → app KHÔNG thử, báo rõ lý do", m is None and S["thu"] == [] and any("còn 1 lần" in l for l in nk), nk)
moi(con=0); m = M.chuan_bi(GW, "admin", MK, log)
kt("W11: modem đang khoá đăng nhập → app không thử, báo đang khoá", m is None and S["thu"] == [] and any("khoá" in l for l in nk), nk)
# ---- (4) không tìm ra trang NAT
moi(co_nat=False); m = M.chuan_bi(GW, "admin", MK, log)
print("   ", [l.strip()[:150] for l in nk][-3:])
kt("W12: đăng nhập được mà không thấy trang mở port → nói rõ, không báo sai mật khẩu", m is None and M.KET.get("loai") != "sai" and any("không thấy form mở port" in l for l in nk), (dict(M.KET), nk))
d = tempfile.mkdtemp(prefix="camlink_gw040_")
moi(); n = DT.thu_trang(GW, [("admin", MK, "mật khẩu đã lưu")], lambda ten, nd: open(os.path.join(d, ten), "w", encoding="utf-8").write(nd))
ds = sorted(os.listdir(d)); tat = "".join(open(os.path.join(d, f), encoding="utf-8").read() for f in ds)
print("   mẫu thu:", ds)
kt("W13: Thu mẫu: lưu các trang ĐÃ đăng nhập (có trang Virtual Server) để gửi về; không lộ mật khẩu; chỉ đọc, không thêm luật nào", n >= 3 and any("virsvr" in f for f in ds) and "vs_lip" in tat and MK not in tat
   and base64.b64encode(f"uid =admin; psw={MK}".encode()).decode() not in tat and S["bang"] == {} and len(S["thu"]) == 1 and "nguy" not in S, ds)
kt("W13b: Thu mẫu KHÔNG mở, KHÔNG lưu trang WAN / WiFi (có mật khẩu PPPoE, WiFi của khách) và không mở lại trang đăng nhập", "BiMatPPPoE" not in tat and "khach123" not in tat
   and not any(p in ("/cgi-bin/home_wan.asp", "/cgi-bin/home_wireless.asp") for _, p, _ in S["goi"]) and not any(p == "/cgi-bin/login.asp" for _, p, _ in S["goi"][S["goi"].index(("POST", "/cgi-bin/login.asp", False)) + 1:]), [g for g in S["goi"] if "wan" in g[1] or "login" in g[1]])
import zipfile, io, camlink_dt as C
moi(); b = io.BytesIO()
with zipfile.ZipFile(b, "w") as z: C._thu_modem(z, "192.168.1.1_80", "http://" + GW, ("admin", MK))
ten = zipfile.ZipFile(b).namelist(); nd = "".join(zipfile.ZipFile(b).read(n).decode("utf-8", "replace") for n in ten)
kt("W18: nút Thu mẫu thiết bị: gói mẫu có trang Virtual Server đã đăng nhập, không có mật khẩu, không nhận nhầm OpenWrt", any("virsvr" in n for n in ten) and MK not in nd and '"nhan_ra_luci": false' in nd and len(S["thu"]) == 1, ten)
moi(); b = io.BytesIO()
with zipfile.ZipFile(b, "w") as z: C._thu_modem(z, "192.168.1.1_80", "http://" + GW, ("admin", MK), khong_dn=True)
kt("W19: lượt cài vừa bị modem từ chối → Thu mẫu không đăng nhập thêm lần nào", S["thu"] == [], S["thu"])
# ---- lần sau gặp lại modem này: chạy theo hồ sơ đã học, vẫn giữ giới hạn số lần thử
moi(); m = M.chuan_bi(GW, "admin", MK, log); m.them_nat("Cam1", 8080, "192.168.1.200")
hs = TB.nhan_dien("thao_tac", LOGIN)
kt("W14: thêm luật đọc lại đúng → app lưu cách làm của iGate GW040-HS; lần sau đi thẳng theo hồ sơ", bool(hs) and "GW040-HS" in hs.get("ten", "") and "{pw}" not in json.dumps(hs.get("mat_khau_tem", [])) and MK not in json.dumps(hs, ensure_ascii=False), hs)
moi(giu_hs=True); m = M.chuan_bi(GW, "admin", MK, log)
kt("W15: lần sau: vào theo hồ sơ, một lần đăng nhập, thêm luật được ngay", m is not None and len(S["thu"]) == 1 and any("theo hồ sơ" in l for l in nk) and m.them_nat("Cam2", 8081, "192.168.1.201")[0], nk)
moi(giu_hs=True); m = M.chuan_bi(GW, "admin", "sai1", log, them=[("admin", "sai2", "dự phòng 1"), ("admin", MK, "dự phòng 2")])
kt("W16: theo hồ sơ mà sai mật khẩu → vẫn tối đa 2 lần thử, modem còn 1 lần", m is None and len(S["thu"]) == 2 and S["con"] == 1, (S["thu"], S["con"]))
moi(con=1, giu_hs=True); m = M.chuan_bi(GW, "admin", MK, log)
kt("W17: theo hồ sơ, modem còn 1 lần thử → không thử", m is None and S["thu"] == [], S["thu"])
print(f"KẾT QUẢ: {dat} mục đạt — thu_gw040hs · trang đăng nhập là mẫu thật; trang Virtual Server dựng theo ảnh (tên ô tự đặt) — chưa thử trên modem GW040-HS thật")
