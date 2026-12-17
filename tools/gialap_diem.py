# HẠ TẦNG ĐIỂM GIẢ dùng chung (tách từ thu_buoc.py 08/12/2026, thu_buoc giữ nguyên bản riêng):
# modem VNPT AX3000 giả theo mẫu thật login.cmd (25/11) · cam giả ONVIF theo nhật ký thật Oryza điểm 44 (03/12) + LAPI UNV Tà Lài.
# Thêm: cam đặt cổng web bất kỳ (http=), đổi được cổng RTSP qua SetNetworkProtocols như cam thật.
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
    def __init__(self, ten, ip, pw, rtsp_tre=0, rtsp_kd=False, rtsp_hong=False, http=80, rtsp=554):
        self.ten, self.ip, self.http, self.rtsp = ten, ip, http, rtsp
        self.pw = {"admin": pw}
        self.rtsp_tre, self.rtsp_kd, self.rtsp_hong = rtsp_tre, rtsp_kd, rtsp_hong
        self.ddns = {"Enable": 0, "UsedType": 0, "Number": 2, "DDNSs": [
            {"Type": 0, "TypeName": "DynDNS", "ServerName": "members.dyndns.org", "UserName": "", "DeviceDomain": ""},
            {"Type": 1, "TypeName": "NO-IP", "ServerName": "dynupdate.no-ip.com", "UserName": "", "DeviceDomain": ""}]}
        self.ddns_pw, self.sv, self.rs, self.so_kd, self.doi_ip = None, None, None, 0, False
        self.mo(True)

    def mo(self, rtsp_ngay):
        cam = self
        if getattr(self, "da_tat", False):      # bài thử đã tắt cam này: luồng đổi IP / khởi động lại đến muộn không được mở lại cổng
            return

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self): cam.xu(self, "GET")
            def do_PUT(self): cam.xu(self, "PUT")
            def do_POST(self): cam.xu(self, "POST")
        for _ in range(30):      # cam giả của lượt thử trước có thể chưa nhả cổng xong
            try:
                self.sv = http.server.ThreadingHTTPServer((self.ip, self.http), H)
                self.__dict__.setdefault("ds_sv", []).append(self.sv)
                break
            except OSError:
                time.sleep(0.2)
        else:
            raise OSError(f"cổng {self.ip}:{self.http} vẫn bận")
        threading.Thread(target=self.sv.serve_forever, daemon=True).start()
        self.rs = None
        if rtsp_ngay:
            self.mo_rtsp()

    def mo_rtsp(self):
        if getattr(self, "da_tat", False):      # hẹn giờ RTSP đến sau khi bài thử đã tắt cam: không mở lại (từng làm bài sau thấy 554 mở sẵn)
            return
        s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        for _ in range(30):
            try:
                s.bind((self.ip, self.rtsp)); self.__dict__.setdefault("ds_rs", []).append(s); break
            except OSError:
                time.sleep(0.2)
        s.listen(8); self.rs = s

    def doi(self, ip=None, http=None, khoi_dong=False, rtsp=None):
        khoa = self.__dict__.setdefault("khoa_doi", threading.Lock())

        def lam():
            with khoa:
                lam0()

        def lam0():
            time.sleep(0.4)
            sv, rs = self.sv, self.rs
            threading.Thread(target=sv.shutdown, daemon=True).start(); time.sleep(0.2); sv.server_close()
            if rs: rs.close()
            if ip and ip != self.ip: self.ip, self.doi_ip = ip, True
            if http: self.http = http
            if rtsp: self.rtsp = rtsp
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
                them = "".join(f"<NetworkProtocols><Name>HTTPS</Name><Enabled>true</Enabled><Port>{p}</Port></NetworkProtocols>" for p in sorted(getattr(self, "cong_ban", ())))
                return bao(f"<NetworkProtocols><Name>HTTP</Name><Enabled>true</Enabled><Port>{self.http}</Port></NetworkProtocols>"
                           f"<NetworkProtocols><Name>RTSP</Name><Enabled>true</Enabled><Port>{self.rtsp}</Port></NetworkProtocols>" + them)
            if "SetNetworkProtocols" in tho:
                c = dict(re.findall(r"Name>(\w+)</.*?Port>(\d+)<", tho, re.S))
                ban = set(getattr(self, "cong_ban", ()))      # cổng dịch vụ khác TRONG cam đang giữ (như cam PTZ điểm 38: "Port in use")
                if ban & {int(v) for v in c.values()}:
                    return self.tra(h, 400, '<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"><s:Body><s:Fault><s:Reason><s:Text>Port in use</s:Text></s:Reason></s:Fault></s:Body></s:Envelope>', "application/soap+xml")
                bao("<ok/>")
                if int(c["HTTP"]) != self.http or int(c.get("RTSP", self.rtsp)) != self.rtsp:
                    self.doi(http=int(c["HTTP"]), rtsp=int(c.get("RTSP", self.rtsp)))
                return
            if "SetNetworkInterfaces" in tho:
                bao("<RebootNeeded>false</RebootNeeded>"); return self.doi(ip=re.search(r"Address>([\d.]+)<", tho).group(1))
            if "SystemReboot" in tho: bao("<Message>Rebooting</Message>"); return self.doi(khoi_dong=True)
            return bao("<ok/>")
        return self.tra(h, 404, "nf", "text/html")

    def tat(self):
        self.da_tat = True
        time.sleep(2)      # chờ luồng đổi IP / khởi động lại đang dở (nếu có) chạy xong
        for sv in self.__dict__.get("ds_sv", []):
            try:
                threading.Thread(target=sv.shutdown, daemon=True).start(); time.sleep(0.05); sv.server_close()
            except Exception:
                pass
        for r in self.__dict__.get("ds_rs", []):
            try:
                r.close()
            except Exception:
                pass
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
    C.CAP.clear(); C.MO_SOM.clear()      # mỗi kịch bản là một điểm mới: sổ cấp IP bắt đầu trống (app nạp theo điểm)
    for c in CAM: c.tat()
    del CAM[:]; CAM.extend(cams)
    time.sleep(0.5)
    del nk[:]; del DDNS_GHI[:]
    Modem.lan, Modem.sai, Modem.khoa, Modem.nat, Modem.pw = 0, 0, False, [], HE_THONG
    C.PHU_LY["44"]["so"] = so or len(cams)
    C.CHUM["cam"], C.CHUM["modem"] = [], []


def dung():
    return dict(getattr(C, "DUNG", {}) or {})
