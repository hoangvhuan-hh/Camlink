# 2.15.0 — QUY TRÌNH CÀI 6 BƯỚC anh Huan chốt 04/12/2026: WiFi → modem → cam → cấu hình cam → mở port → kiểm từ ngoài.
# Lỗi bước nào DỪNG ở bước đó (sai mật khẩu → hỏi nhập lại), không chạy hết rồi mới gom lỗi.
# Riêng modem (anh Huan 04/12 22:08): sai user/mật khẩu modem thì báo ngay nhưng VẪN cài xong cam, cuối lượt tổng kết + hỏi nhập lại;
# lần cài lại chỉ làm việc còn tồn (mở port), cam / DDNS đã đúng giữ nguyên.
# Dựng theo NHẬT KÝ THẬT điểm 44 Tân Triều (03/12 18:08, camlink_cam-an-ninh-tan-trieu-2_diem44_1808.txt):
#   - modem VNPT AX3000 từ chối mật khẩu đã lưu → app vẫn chạy cam rồi mới báo ✖ (phải dừng ở bước 2, chưa đụng cam)
#   - cam Oryza đổi IP .181 → .200 xong, RTSP 554 "chưa mở" sau 3 giây mà nhật ký vẫn ghi "✔ Cam 1 xong"
#     (chưa biết RTSP lên chậm hay phải khởi động lại → thử CẢ HAI giả thuyết)
#   - tên miền mới cấp còn trỏ IP lúc tạo (58.187.119.15), vài phút sau mới về đúng IP điểm 14.161.93.131 (Google DNS 04/12)
# Modem giả theo mẫu thật login.cmd của AX3000 (25/11); cam giả theo mẫu thật UNV Tà Lài (25/11).
# Chạy: sudo python3 tools/thu_buoc.py   (mở cổng 80/554 trên 127.0.8.x)
import sys, os, re, json, time, base64, hashlib, socket, threading, http.server, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import rsa
pub, priv = rsa.newkeys(1024)
md5 = lambda x: hashlib.md5(x.encode()).hexdigest()
HE_THONG = "HeThong@2026"
GW = "127.0.8.1"


class Cam:
    """Cam giả (LAPI UNV + ONVIF). Đổi port/IP thì cổng nghe đổi theo như cam thật.
    rtsp_tre: sau khi đổi IP, RTSP mở chậm bấy nhiêu giây · rtsp_kd: sau khi đổi IP, RTSP chỉ mở lại khi khởi động lại · rtsp_hong: RTSP không bao giờ mở lại."""
    def __init__(self, ten, ip, pw, rtsp_tre=0, rtsp_kd=False, rtsp_hong=False):
        self.ten, self.ip, self.http, self.rtsp = ten, ip, 80, 554
        self.pw = {"admin": pw}
        self.rtsp_tre, self.rtsp_kd, self.rtsp_hong = rtsp_tre, rtsp_kd, rtsp_hong
        self.ddns = {"Enable": 0, "UsedType": 0, "Number": 2, "DDNSs": [
            {"Type": 0, "TypeName": "DynDNS", "ServerName": "members.dyndns.org", "UserName": "", "DeviceDomain": ""},
            {"Type": 1, "TypeName": "NO-IP", "ServerName": "dynupdate.no-ip.com", "UserName": "", "DeviceDomain": ""}]}
        self.ddns_pw, self.sv, self.rs, self.so_kd, self.doi_ip = None, None, None, 0, False
        self.mo(True)

    def mo(self, rtsp_ngay):
        cam = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self): cam.xu(self, "GET")
            def do_PUT(self): cam.xu(self, "PUT")
            def do_POST(self): cam.xu(self, "POST")
        self.sv = http.server.ThreadingHTTPServer((self.ip, self.http), H)
        threading.Thread(target=self.sv.serve_forever, daemon=True).start()
        self.rs = None
        if rtsp_ngay:
            self.mo_rtsp()

    def mo_rtsp(self):
        s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((self.ip, self.rtsp)); s.listen(8); self.rs = s

    def doi(self, ip=None, http=None, khoi_dong=False):
        def lam():
            time.sleep(0.4)
            sv, rs = self.sv, self.rs
            threading.Thread(target=sv.shutdown, daemon=True).start(); time.sleep(0.2); sv.server_close()
            if rs: rs.close()
            if ip and ip != self.ip: self.ip, self.doi_ip = ip, True
            if http: self.http = http
            if khoi_dong: self.so_kd += 1; time.sleep(1.5)
            if self.rtsp_hong and self.doi_ip:
                return self.mo(False)
            if self.rtsp_kd and self.doi_ip and not khoi_dong:
                return self.mo(False)            # RTSP chỉ lên sau khi khởi động lại
            if self.rtsp_tre and self.doi_ip and not khoi_dong:
                self.mo(False)
                threading.Timer(self.rtsp_tre, self.mo_rtsp).start()
                return
            self.mo(True)
        threading.Thread(target=lam, daemon=True).start()

    def tra(self, h, ma, than, kieu="application/json", hd=None):
        b = than.encode() if isinstance(than, str) else json.dumps(than).encode()
        h.send_response(ma)
        for k, v in (hd or {}).items(): h.send_header(k, v)
        h.send_header("Content-Type", kieu); h.send_header("Content-Length", str(len(b))); h.end_headers(); h.wfile.write(b)

    def digest_ok(self, h, cach):
        m = dict(re.findall(r'(\w+)="?([^",]+)"?', h.headers.get("Authorization", "")))
        pw = self.pw.get(m.get("username"))
        if not pw: return False
        ha1, ha2 = md5(f"{m['username']}:unv:{pw}"), md5(f"{cach}:{m.get('uri')}")
        dung = md5(f"{ha1}:{m.get('nonce')}:{m.get('nc')}:{m.get('cnonce')}:{m.get('qop')}:{ha2}") if m.get("qop") else md5(f"{ha1}:{m.get('nonce')}:{ha2}")
        return dung == m.get("response")

    def onvif_ok(self, than):
        u = re.search(r"<Username>(.*?)</Username>", than); dg = re.search(r"PasswordDigest\">(.*?)<", than)
        nonce = re.search(r"Base64Binary\">(.*?)<", than); cr = re.search(r"<Created[^>]*>(.*?)<", than)
        if not (u and dg and nonce and cr and u.group(1) in self.pw): return False
        return base64.b64encode(hashlib.sha1(base64.b64decode(nonce.group(1)) + cr.group(1).encode() + self.pw[u.group(1)].encode()).digest()).decode() == dg.group(1)

    def xu(self, h, cach):
        p = h.path.split("?")[0]
        n = int(h.headers.get("Content-Length") or 0); tho = h.rfile.read(n).decode("utf-8", "replace") if n else ""
        if p.startswith("/onvif/"):
            bao = lambda x: self.tra(h, 200, f'<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"><s:Body>{x}</s:Body></s:Envelope>', "application/soap+xml")
            if "GetSystemDateAndTime" in tho:
                t = time.gmtime()
                return bao(f"<UTCDateTime><Time><Hour>{t.tm_hour}</Hour><Minute>{t.tm_min}</Minute><Second>{t.tm_sec}</Second></Time>"
                           f"<Date><Year>{t.tm_year}</Year><Month>{t.tm_mon}</Month><Day>{t.tm_mday}</Day></Date></UTCDateTime>")
            if not self.onvif_ok(tho):
                return self.tra(h, 400, '<s:Envelope><s:Body><s:Fault><s:Reason><s:Text>Sender not Authorized</s:Text></s:Reason></s:Fault></s:Body></s:Envelope>', "application/soap+xml")
            if "GetDeviceInformation" in tho: return bao("<Manufacturer>Oryza Systems</Manufacturer><Model>ORZ-ITS52Z120-AAJBMIR80-S1</Model><SerialNumber>S1</SerialNumber><FirmwareVersion>1</FirmwareVersion>")
            if "GetNetworkInterfaces" in tho: return bao(f'<NetworkInterfaces token="eth0"><Info><HwAddress>78:ce:a5:00:8b:{self.ten[-1]}a</HwAddress></Info></NetworkInterfaces>')
            if "GetNetworkProtocols" in tho:
                return bao(f"<NetworkProtocols><Name>HTTP</Name><Enabled>true</Enabled><Port>{self.http}</Port></NetworkProtocols>"
                           f"<NetworkProtocols><Name>RTSP</Name><Enabled>true</Enabled><Port>{self.rtsp}</Port></NetworkProtocols>")
            if "SetNetworkProtocols" in tho:
                c = dict(re.findall(r"Name>(\w+)</.*?Port>(\d+)<", tho, re.S))
                bao("<ok/>")
                if int(c["HTTP"]) != self.http: self.doi(http=int(c["HTTP"]))
                return
            if "SetNetworkInterfaces" in tho:
                bao("<RebootNeeded>false</RebootNeeded>"); return self.doi(ip=re.search(r"Address>([\d.]+)<", tho).group(1))
            if "SystemReboot" in tho: bao("<Message>Rebooting</Message>"); return self.doi(khoi_dong=True)
            return bao("<ok/>")
        return self.tra(h, 404, "nf", "text/html")

    def tat(self):
        try:
            threading.Thread(target=self.sv.shutdown, daemon=True).start(); time.sleep(0.2); self.sv.server_close()
            if self.rs: self.rs.close()
        except Exception:
            pass


class Modem:
    pw, sai, khoa, nat, lan = HE_THONG, 0, False, [], 0


class HM(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def tra(self, b):
        b = b.encode(); self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.tra('<p>AX3000 Wireless Dual-Band GPON ONT</p><script src="login.js"></script>')
    def do_POST(self):
        than = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("latin-1"); ten = self.path.split("/cgi-bin/luci/")[-1]
        q = dict(x.split("=", 1) for x in than.split("&") if "=" in x)
        if ten == "login.cmd":
            Modem.lan += 1
            if Modem.khoa: return self.tra('{"status":"fail","numberLogin":"3","timeoutLogin":"180"}')
            if q.get("pass") == Modem.pw: Modem.sai = 0; return self.tra('{"status":"OK","sessionKey":"777","firstlog":"0"}')
            Modem.sai += 1
            if Modem.sai >= 3: Modem.khoa = True
            return self.tra('{"status":"fail","numberLogin":"%d","timeoutLogin":"%d"}' % (Modem.sai, 180 if Modem.khoa else 0))
        if ten == "logout.cmd": return self.tra('{"status":"OK"}')
        if q.get("sessionKey") != "777": return self.tra('{"status":"fail authen"}')
        if ten == "natvirtualserver.json":
            st = {}
            if q.get("action") == "add":
                e = q["eStart"].rstrip(","); i_ = q["iStart"].rstrip(","); Modem.nat.append(f'{q["serviceName"]}|{e}|{e}|TCP|{i_}|{i_}|{q["srvAddr"]}|{q["dstWanIf"]}'); st = {"status": "OK"}
            return self.tra(json.dumps(json.dumps({**st, "enblNat": "1", "scVrtSrv": Modem.nat, "wanInterfaceInfoRoute": "tr069_veip0.2/veip0.2|internet_veip0.11/veip0.11",
                                                   "ethIpAddress": GW, "ethSubnetMask": "255.255.255.0", "glbEntryCt": len(Modem.nat)})))
        self.tra('{"status":"OK"}')


threading.Thread(target=http.server.ThreadingHTTPServer((GW, 80), HM).serve_forever, daemon=True).start()
import camlink_dt as C
import camlink_oryza, camlink_unv
RA = tempfile.mkdtemp(prefix="camlink_thu_buoc_")
C.thu_muc_ra = lambda: RA
C.tu_thu_mau = lambda *a: None
C.upnp_tim = lambda: None                      # modem VNPT AX3000 thật: UPnP tắt
C.pass_modem_yeu = lambda u, p: False
C.hoi_ip_ngoai = lambda: ""                    # bài thử không gọi Internet thật (riêng lượt tên miền gắn hàm giả)
# Cam Oryza thật (điểm 44): app đi nhánh Oryza — khai báo / DDNS Oryza thay bằng hàm giả, phần đổi port/IP/RTSP đi ONVIF thật vào cam giả
camlink_unv.la_unv = lambda ip, port: False
camlink_oryza.da_khai_bao = lambda ip, port: True
DDNS_GHI = []
camlink_oryza.dat_ddns = lambda ip, port, u, p, dom, du, dp, thu=True: (DDNS_GHI.append(dom), f"DDNS đã nhập (No-IP {dom}) · thử kết nối No-IP: ĐẠT")[1]
C.ten_mien_tren_cam = lambda *a: DDNS_GHI[-1] if DDNS_GHI else ""      # như cam thật: đọc lại tên miền đã ghi
C.nen_tang = lambda ip, port: "oryza"
C.CHO_RTSP = 12                                # thật: 90 giây
os.environ["CAMLINK_MAY"] = "127.0.8.9"; C.GW = GW
C.PHU_LY.clear(); C.PHU_LY["44"] = {"ten": "TT15", "domain": "tt-thu-2.ddns.net", "u": "ddnsuser", "p": "ddnspass", "so": 1}
nk = []
C.LOG_CB = lambda x: None if x.startswith("TIEN_DO ") else nk.append(x)
dat = 0
CAM = []


def kt(ten, dk):
    global dat
    if not dk:
        print("\n".join(nk[-50:])); raise SystemExit("✖ TRƯỢT: " + ten)
    dat += 1; print("✓", ten, flush=True)


def lam_moi(*cams, so=None):
    for c in CAM: c.tat()
    del CAM[:]; CAM.extend(cams)
    time.sleep(0.5)
    del nk[:]; del DDNS_GHI[:]
    Modem.lan, Modem.sai, Modem.khoa, Modem.nat, Modem.pw = 0, 0, False, [], HE_THONG
    C.PHU_LY["44"]["so"] = so or len(cams)
    C.CHUM["cam"], C.CHUM["modem"] = [], []


def dung():
    return dict(getattr(C, "DUNG", {}) or {})


# ---------- B1: modem SAI mật khẩu (điểm 44) → báo ngay ở bước 2, VẪN cài xong cam, cuối lượt hỏi nhập lại mật khẩu modem
c1 = Cam("cam1", "127.0.8.181", HE_THONG)
lam_moi(c1)
Modem.pw = "ThoVnpt#44"
C.chay("44", "admin", HE_THONG, "admin", HE_THONG)
d, k = dung(), C.KQ_CUOI
i_bao = next((i for i, l in enumerate(nk) if "Bước 2/6" in l and "⚠" in l), 10 ** 6)
i_quet = next((i for i, l in enumerate(nk) if "Quét mạng tìm cam" in l), -1)
kt("B1: báo NGAY ở bước 2 (trước khi quét cam) là sai mật khẩu modem", i_bao < i_quet)
kt("B1: vẫn cài xong cam (.200 / 8080 / 554 ĐẠT, DDNS đã nhập)", (c1.ip, c1.http) == ("127.0.8.200", 8080) and DDNS_GHI == ["tt-thu-2.ddns.net"]
   and len(k.get("cam", [])) == 1 and k["cam"][0]["ok"])
kt("B1: cuối lượt dừng ở modem, loại sai mật khẩu, bắt nhập lại; chưa mở port nào", d.get("buoc") == "modem" and d.get("loai") == "sai_pass"
   and "nhập lại" in d.get("cau", "") and not Modem.nat)
kt("B1: modem không bị khoá (còn lượt cho người dùng nhập lại)", not Modem.khoa and Modem.lan <= 2)
kt("B1: tổng kết: ✔ WiFi, đăng nhập cam, cấu hình cam · ✖ chỉ 1 việc là đăng nhập modem; có bảng port cần mở",
   [b["ngan"] for b in k.get("bao_cao", []) if not b["xong"]] == ["Đăng nhập modem"]
   and {"WiFi", "Đăng nhập cam", "Cấu hình cam"} <= {b["ngan"] for b in k["bao_cao"] if b["xong"]} and len(k.get("luat", [])) == 2)

import camlink_core as CORE
tt = CORE.tom_tat_dung()
kt("B1: hộp tổng kết ghi ✔ các bước đã xong, ✖ đăng nhập modem kèm việc cần làm, cam đã cài 1/1", "✔ Cấu hình cam" in tt and "✖ Đăng nhập modem — " in tt
   and "nhập lại" in tt and "Cam đã cài: 1/1" in tt and "Sửa modem từ xa" not in tt)

# ---------- B2: nhập lại ĐÚNG mật khẩu modem, cài lại → chỉ làm việc còn tồn: mở port. Cam, DDNS giữ nguyên
nk.clear()
C.chay("44", "admin", HE_THONG, "admin", "ThoVnpt#44")
d, k = dung(), C.KQ_CUOI
kt("B2: không còn dừng, cam 'đã đúng sẵn — giữ nguyên', DDNS không ghi lại", not d and k["cam"][0]["ok"] and DDNS_GHI == ["tt-thu-2.ddns.net"]
   and any("đã đúng sẵn (IP" in l for l in nk))
kt("B2: modem có đủ 2 luật mở port của cam + luật HTTPS 443", sorted((int(x.split("|")[1]), x.split("|")[6]) for x in Modem.nat if "|8098|" not in x) == [(443, "127.0.8.200"), (554, "127.0.8.200"), (8080, "127.0.8.200")])

kt("B8: điểm KHÔNG được tính 'đã cài xong' khi lượt dừng ở modem (trước đây chữ 'thử No-IP: ĐẠT' làm app tưởng đã cài)",
   not CORE.da_cai_xong({"cam": [{"ok": True}]}, {"buoc": "modem"}) and CORE.da_cai_xong(C.KQ_CUOI, C.DUNG))
C.DUNG.update(buoc="modem", loai="sai_pass", cau="x")
kt("B8: màn hình đọc được bước dừng (buoc_dung)", json.loads(CORE.buoc_dung())["buoc"] == "modem")
C.DUNG.clear()
kt("B8: chạy trọn thì buoc_dung rỗng", CORE.buoc_dung() == "")

# ---------- B3: 2 cam, cam 2 SAI mật khẩu → dừng ở bước CAM, chưa cấu hình cam nào, chưa mở port
c1, c2 = Cam("cam1", "127.0.8.50", HE_THONG), Cam("cam2", "127.0.8.51", "MatKhauLa!1")
lam_moi(c1, c2)
C.chay("44", "admin", HE_THONG, "admin", HE_THONG)
d = dung()
kt("B3: dừng ở bước CAM, sai mật khẩu, chỉ đúng cam 127.0.8.51", d.get("buoc") == "cam" and d.get("loai") == "sai_pass" and d.get("ip") == "127.0.8.51")
kt("B3: chưa cấu hình cam nào (cam 1 vẫn .50 / 80), chưa nhập DDNS, chưa mở port", (c1.ip, c1.http) == ("127.0.8.50", 80) and not DDNS_GHI and not Modem.nat)

# ---------- B4: RTSP lên CHẬM 6 giây sau khi đổi IP (giả thuyết 1 của điểm 44) → app chờ, ra ĐẠT, không khởi động lại
c1 = Cam("cam1", "127.0.8.181", HE_THONG, rtsp_tre=6)
lam_moi(c1)
C.chay("44", "admin", HE_THONG, "admin", HE_THONG)
k = C.KQ_CUOI
kt("B4: RTSP lên chậm vẫn ĐẠT, không phải khởi động lại cam", not dung() and k["cam"][0]["ok"] and c1.so_kd == 0)

# ---------- B5: RTSP chỉ mở sau khi KHỞI ĐỘNG LẠI (giả thuyết 2) → app khởi động lại cam rồi kiểm, ra ĐẠT
c1 = Cam("cam1", "127.0.8.181", HE_THONG, rtsp_kd=True)
lam_moi(c1)
C.chay("44", "admin", HE_THONG, "admin", HE_THONG)
k = C.KQ_CUOI
kt("B5: app tự khởi động lại cam, RTSP mở, ĐẠT", not dung() and k["cam"][0]["ok"] and c1.so_kd >= 1)

# ---------- B6: RTSP KHÔNG BAO GIỜ mở → dừng ở bước cấu hình cam, nhật ký KHÔNG được ghi "✔ Cam 1 xong"
c1 = Cam("cam1", "127.0.8.181", HE_THONG, rtsp_hong=True)
lam_moi(c1)
C.chay("44", "admin", HE_THONG, "admin", HE_THONG)
d = dung()
kt("B6: dừng ở bước CẤU HÌNH CAM, nói rõ RTSP chưa mở", d.get("buoc") == "cau_hinh" and "RTSP" in d.get("cau", ""))
kt("B6: không còn dòng '✔ Cam 1 xong' khi RTSP chưa mở", not any("✔ Cam 1 xong" in l for l in nk) and not C.KQ_CUOI["cam"][0]["ok"])
# đổi 17/12 (anh Huan, điểm 42): cam đã giữ IP thì cổng modem mở sẵn luôn, cam lên là xem được từ ngoài, không phải cài lại
kt("B6: cổng modem của cam đã mở sẵn 8080 + 554", sum(1 for x in Modem.nat if x.startswith("cam1")) == 2)

# ---------- B7: tên miền MỚI còn trỏ IP lúc tạo, ~3 giây sau mới về IP điểm (như điểm 44) → app chờ rồi báo ĐÚNG, không cảnh báo sai
c1 = Cam("cam1", "127.0.8.181", HE_THONG)
lam_moi(c1)
C.hoi_ip_ngoai = lambda: "14.161.93.131"
_goc_ghbn = socket.gethostbyname
t_dd = [None]


def _gia(ten):
    if ten == "tt-thu-2.ddns.net":
        if t_dd[0] is None: t_dd[0] = time.time()
        return "14.161.93.131" if time.time() - t_dd[0] > 3 else "58.187.119.15"
    return _goc_ghbn(ten)


socket.gethostbyname = _gia
C.CHO_DDNS, C.NHIP_DDNS = 30, 1
C.chay("44", "admin", HE_THONG, "admin", HE_THONG)
socket.gethostbyname = _goc_ghbn
C.hoi_ip_ngoai = lambda: ""
k = C.KQ_CUOI
ten_mien = next((b for b in k.get("bao_cao", []) if b["ngan"] == "Tên miền DDNS"), {})
kt("B7: chờ tên miền về đúng IP điểm rồi báo ✔, không in cảnh báo 'cần 14.161.93.131'",
   ten_mien.get("xong") and not any("⚠" in l and "cần 14.161.93.131" in l for l in nk) and any("tt-thu-2.ddns.net → 14.161.93.131" in l for l in nk))

# ---------- B9 (05/12, ảnh tem 2 modem thật Tân Triều: iGate GW040-NSv2 + iGate XSW050-NS, tem in "Username: admin / Password: admin"):
#            modem còn mật khẩu in trên tem → app vào được bằng khoá thứ 2 (mật khẩu trên tem), mở đủ port, không phải hỏi
c1 = Cam("cam1", "127.0.8.181", HE_THONG)
lam_moi(c1)
Modem.pw = "admin"
C.chay("44", "admin", HE_THONG, "admin", HE_THONG)
k = C.KQ_CUOI
kt("B9: modem còn mật khẩu trên tem (admin/admin) → vào được, không dừng, mở đủ 2 luật cam",
   not dung() and k["cam"][0]["ok"] and sorted(int(x.split("|")[1]) for x in Modem.nat if "|8098|" not in x) == [443, 554, 8080])
kt("B9: chỉ thử đúng 2 khoá (đã lưu → trên tem), modem không khoá; nhật ký GIỮ tên AX3000 và thêm iGate ('VNPT AX3000 / iGate'), ghi rõ vào bằng mật khẩu trên tem",
   Modem.lan <= 3 and not Modem.khoa and any("VNPT AX3000 / iGate" in l and "tem" in l and "✔" in l for l in nk))

# ---------- B10 (2.16.0): nhà mạng dùng IP CHUNG (CGNAT) — modem báo IP WAN 100.64.x khác IP nhìn từ ngoài → mở port vô ích:
#             phát hiện NGAY bước 2, vẫn cài xong cam, KHÔNG thêm luật port nào, cuối lượt báo đúng 1 dòng
GOI = []
_goc_tim, _goc_goi = C.upnp_tim, C.upnp_goi
C.upnp_tim = lambda: ("http://127.0.8.1:5000/ctl", "urn:schemas-upnp-org:service:WANIPConnection:1")
C.upnp_goi = lambda igd, hd, ts: (GOI.append(hd), (200, "<NewExternalIPAddress>100.64.12.5</NewExternalIPAddress>"))[1]
C.hoi_ip_ngoai = lambda: "14.161.93.131"
c1 = Cam("cam1", "127.0.8.181", HE_THONG)
lam_moi(c1)
C.chay("44", "admin", HE_THONG, "admin", HE_THONG)
d, k = dung(), C.KQ_CUOI
i_cg = next((i for i, l in enumerate(nk) if "Bước 2/6" in l and "IP chung" in l), 10 ** 6)
i_quet = next((i for i, l in enumerate(nk) if "Quét mạng tìm cam" in l), -1)
kt("B10: phát hiện IP chung (CGNAT) ngay bước 2, trước khi quét cam", i_cg < i_quet)
kt("B10: vẫn cài xong cam; KHÔNG thêm luật port nào (cả trang modem lẫn UPnP)", k["cam"][0]["ok"] and not Modem.nat and "AddPortMapping" not in GOI)
kt("B10: cuối lượt dừng ở modem loại 'cgnat', câu báo nêu 2 IP và cách xem từ xa (mã P2P của cam)", d.get("loai") == "cgnat" and "100.64.12.5" in d.get("cau", "")
   and "14.161.93.131" in d.get("cau", "") and "P2P" in d.get("cau", ""))
# B12 (GĐ3 2.17.0): câu báo nói "mã P2P ghi trong hồ sơ điểm" thì kết quả PHẢI mang hãng + số serial thật đọc từ cam (ONVIF), và câu báo nêu luôn mã đó
_sr = "S1"      # cam giả (dựng theo Oryza thật) trả SerialNumber S1
kt("B12: IP chung → mỗi cam trong kết quả có hãng + serial đọc từ cam, câu báo nêu đúng serial", k["cam"][0].get("serial") == _sr
   and k["cam"][0].get("hang") == "Oryza Systems" and "serial S1" in d.get("cau", ""))
# B11: IP WAN công cộng trùng IP nhìn từ ngoài → KHÔNG phải CGNAT, chạy bình thường
GOI.clear()
C.upnp_goi = lambda igd, hd, ts: (GOI.append(hd), (200, "<NewExternalIPAddress>14.161.93.131</NewExternalIPAddress>" if hd == "GetExternalIPAddress" else "ok"))[1]
c1 = Cam("cam1", "127.0.8.181", HE_THONG)
lam_moi(c1)
C.CHO_DDNS = 1
C.chay("44", "admin", HE_THONG, "admin", HE_THONG)
kt("B11: IP WAN = IP nhìn từ ngoài → không báo CGNAT, mở port bình thường", dung().get("loai") != "cgnat" and not any("IP chung" in l for l in nk))
C.upnp_tim, C.upnp_goi, C.hoi_ip_ngoai = _goc_tim, _goc_goi, (lambda: "")

for c in CAM: c.tat()
print(f"\n✓ Quy trình 6 bước (dừng đúng bước, RTSP, tên miền) theo nhật ký thật điểm 44: {dat}/{dat} đạt")
