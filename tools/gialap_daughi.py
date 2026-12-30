# Đầu ghi Hik giả (ISAPI) — dựng theo DẠNG dữ liệu thật của 6 đời đầu ghi Hik do người dùng công khai (đã che IP/serial):
#   DS-7608NXI-I2 (NVR, kênh PoE "plugplay") · DS-7616NI-K2 (NVR, không có connMode) · DS-7616NI-Q2/16P (NVR, lẫn "manual" + "plugplay")
#   DS-7732NI-M4 (NVR 32 kênh, giao thức HIKVISION + ONVIF) · iDS-7204HUHI-M1/E, iDS-7208HQHI-M1 (DVR, kênh analog ở /System/Video/inputs/channels)
# Số kênh tối đa: /ISAPI/System/capabilities → DeviceCap/RacmCap/inputProxyNums (IP), DeviceCap/SysCap/VideoCap/videoInputPortNums (analog).
# Đầu ghi không hỗ trợ trang nào thì trả 403 (như mẫu thật: DVR trả InputProxy rỗng, NVR trả 403 ở Video/inputs).
# CHỜ THAY bằng file Thu mẫu từ đầu ghi hiện trường (quy tắc 13) — phần GHI (thêm kênh, DDNS) chưa có mẫu, không giả lập ở đây.
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NS = 'xmlns="http://www.hikvision.com/ver20/XMLSchema"'


def _kenh_ip(k):
    """k: dict id, ten, ip, cong, giao_thuc, mode (None = đầu ghi không ghi connMode)."""
    mode = f"<connMode>{k['mode']}</connMode>" if k.get("mode") else ""
    return (f'<InputProxyChannel version="1.0" {NS}><id>{k["id"]}</id><name>{k["ten"]}</name>'
            f'<sourceInputPortDescriptor><proxyProtocol>{k.get("giao_thuc", "HIKVISION")}</proxyProtocol>'
            f'<addressingFormatType>ipaddress</addressingFormatType><ipAddress>{k["ip"]}</ipAddress>'
            f'<managePortNo>{k.get("cong", 8000)}</managePortNo><srcInputPort>1</srcInputPort><userName>admin</userName>{mode}'
            f'<streamType>auto</streamType><deviceID></deviceID></sourceInputPortDescriptor><enableAnr>false</enableAnr></InputProxyChannel>')


class DauGhiGia:
    def __init__(self, model, loai="NVR", ten="Network Video Recorder", kenh_ip_toi_da=16, kenh_analog=0, kenh=None, user="admin", pw="x"):
        self.model, self.loai, self.ten = model, loai, ten
        self.toi_da, self.analog = kenh_ip_toi_da, kenh_analog
        self.kenh = list(kenh or [])
        self.user, self.pw = user, pw
        self.goi = []
        self.cho_ghi, self.mk_kenh, self.ddns = False, {}, {}
        self.mang = {"ip": "192.168.1.64", "kieu": "dynamic", "gw": "192.168.1.1"}

    def xac_thuc(self, h):
        """Digest như đầu ghi Hik thật (không qop): response = md5(md5(user:realm:pw):nonce:md5(METHOD:uri))."""
        import hashlib, re as _re
        tk = h.headers.get("Authorization", "")
        if not tk.startswith("Digest"):
            return False
        g = dict(_re.findall(r'(\w+)="?([^",]+)"?', tk))
        m = lambda x: hashlib.md5(x.encode()).hexdigest()
        ha1 = m(self.user + ":DS:" + self.pw)
        ha2 = m(h.command + ":" + str(g.get("uri")))
        return g.get("username") == self.user and g.get("response") == m(ha1 + ":n0nce:" + ha2)

    def trang(self, p):
        if p.startswith("/ISAPI/System/deviceInfo"):
            return (f'<DeviceInfo version="1.0" {NS}><deviceName>{self.ten}</deviceName><deviceID>48453236-0000</deviceID>'
                    f'<model>{self.model}</model><serialNumber>{self.model}0000</serialNumber><macAddress>52:a7:c0:00:00:10</macAddress>'
                    f'<firmwareVersion>V4.30.097</firmwareVersion><deviceType>{self.loai}</deviceType><telecontrolID>255</telecontrolID></DeviceInfo>')
        if p.startswith("/ISAPI/System/capabilities"):
            return (f'<DeviceCap version="2.0" {NS}><SysCap><VideoCap><videoInputPortNums>{self.analog}</videoInputPortNums></VideoCap></SysCap>'
                    f'<RacmCap><inputProxyNums>{self.toi_da}</inputProxyNums></RacmCap></DeviceCap>')
        if p.rstrip("/") == "/ISAPI/ContentMgmt/InputProxy/channels/status":      # ⚠ theo tài liệu ISAPI, chưa có mẫu thật
            roi = getattr(self, "roi", set())
            return (f'<InputProxyChannelStatusList version="1.0" {NS}>' + "".join(
                f'<InputProxyChannelStatus version="1.0" {NS}><id>{k["id"]}</id><online>{"false" if k["id"] in roi else "true"}</online></InputProxyChannelStatus>'
                for k in self.kenh) + "</InputProxyChannelStatusList>")
        if p.rstrip("/") == "/ISAPI/ContentMgmt/InputProxy/channels":
            return f'<InputProxyChannelList version="1.0" {NS} size="{len(self.kenh)}">' + "".join(_kenh_ip(k) for k in self.kenh) + "</InputProxyChannelList>"
        if p.startswith("/ISAPI/System/Network/interfaces/1/ipAddress"):
            return (f'<IPAddress version="1.0" {NS}><ipVersion>v4</ipVersion><addressingType>{self.mang["kieu"]}</addressingType>'
                    f'<ipAddress>{self.mang["ip"]}</ipAddress><subnetMask>255.255.255.0</subnetMask>'
                    f'<DefaultGateway><ipAddress>{self.mang["gw"]}</ipAddress></DefaultGateway></IPAddress>')
        if p.startswith("/ISAPI/System/Network/DDNS/1"):
            return (f'<DDNS version="1.0" {NS}><id>1</id><enabled>{self.ddns.get("enabled", "false")}</enabled><provider>NO-IP</provider>'
                    f'<deviceDomainName>{self.ddns.get("ten", "")}</deviceDomainName><userName>{self.ddns.get("user", "")}</userName><password></password></DDNS>')
        if p.startswith("/ISAPI/System/Video/inputs/channels"):
            if not self.analog:
                return None
            return (f'<VideoInputChannelList version="1.0" {NS}>' + "".join(
                f'<VideoInputChannel version="1.0" {NS}><id>{i}</id><inputPort>{i}</inputPort><videoInputEnabled>true</videoInputEnabled>'
                f'<name>Camera {i:02d}</name><videoFormat>PAL</videoFormat><resDesc>1920*1080(1080P)P25</resDesc></VideoInputChannel>'
                for i in range(1, self.analog + 1)) + "</VideoInputChannelList>")
        return None

    def bat(self, host="127.0.0.1", port=0):
        gia = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                gia.goi.append(("GET", self.path))
                if not gia.xac_thuc(self):
                    self.send_response(401); self.send_header("WWW-Authenticate", 'Digest realm="DS", nonce="n0nce"'); self.end_headers(); return
                b = gia.trang(self.path)
                if b is None:
                    self.send_response(403); self.end_headers(); return
                self.send_response(200); self.send_header("Content-Type", "application/xml"); self.end_headers(); self.wfile.write(b.encode())

            def do_PUT(self):
                import re as _re
                gia.goi.append((self.command, self.path))
                than = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "ignore")
                if not gia.xac_thuc(self):
                    self.send_response(401); self.send_header("WWW-Authenticate", 'Digest realm="DS", nonce="n0nce"'); self.end_headers(); return
                if not gia.cho_ghi:
                    self.send_response(403); self.end_headers(); return
                lay = lambda t: (_re.search(rf"<{t}>([^<]*)</{t}>", than) or [None, ""])[1]
                p = self.path
                if "/InputProxy/channels" in p:      # ⚠ theo tài liệu ISAPI, chưa có mẫu thật
                    k = {"id": int(lay("id")), "ten": lay("name"), "ip": lay("ipAddress"), "cong": int(lay("managePortNo") or 0),
                         "giao_thuc": lay("proxyProtocol"), "mode": "manual"}
                    if len(gia.kenh) >= gia.toi_da and not any(x["id"] == k["id"] for x in gia.kenh):
                        self.send_response(400); self.end_headers(); self.wfile.write(b"<ResponseStatus><statusString>Channel full</statusString></ResponseStatus>"); return
                    gia.kenh = [x for x in gia.kenh if x["id"] != k["id"]] + [k]
                    gia.mk_kenh[k["id"]] = lay("password")
                elif p.startswith("/ISAPI/System/Network/interfaces/1/ipAddress"):
                    gia.mang.update(ip=lay("ipAddress"), kieu=lay("addressingType"))
                elif p.startswith("/ISAPI/System/Network/DDNS/1"):
                    gia.ddns = {"enabled": lay("enabled"), "ten": lay("deviceDomainName"), "user": lay("userName")}
                else:
                    self.send_response(403); self.end_headers(); return
                self.send_response(200); self.end_headers(); self.wfile.write(b"<ResponseStatus><statusString>OK</statusString></ResponseStatus>")

            do_POST = do_PUT

        self.sv = ThreadingHTTPServer((host, port), H)
        threading.Thread(target=self.sv.serve_forever, daemon=True).start()
        self.ip, self.port = self.sv.server_address
        return self

    def tat(self):
        self.sv.shutdown(); self.sv.server_close()


# Mẫu theo 6 đời thật (IP trong mẫu thật đã bị che → ở đây dùng IP PoE mặc định của Hik 192.168.254.x và IP LAN modem 192.168.1.x)
def q2_16p():          # DS-7616NI-Q2/16P: 7 kênh PoE plugplay + 2 cam LAN thêm tay (manual)
    k = [{"id": i, "ten": f"Kenh {i}", "ip": f"192.168.254.{i + 1}", "mode": "plugplay"} for i in range(1, 8)]
    k += [{"id": 8, "ten": "Cong sau", "ip": "192.168.1.64", "mode": "manual"}, {"id": 9, "ten": "Kho", "ip": "192.168.1.65", "mode": "manual"}]
    return DauGhiGia("DS-7616NI-Q2/16P", kenh_ip_toi_da=16, kenh=k)


def m4_32():           # DS-7732NI-M4: 18 kênh, HIKVISION + ONVIF, không ghi connMode
    k = [{"id": i, "ten": f"Cam {i}", "ip": f"192.168.1.{100 + i}", "giao_thuc": "ONVIF" if i > 15 else "HIKVISION", "cong": 80 if i > 15 else 8000}
         for i in range(1, 19)]
    return DauGhiGia("DS-7732NI-M4", ten="NVR", kenh_ip_toi_da=32, kenh=k)


def dvr_7208():        # iDS-7208HQHI-M1: DVR 8 kênh analog + 2 kênh IP trống
    return DauGhiGia("iDS-7208HQHI-M1(A)/S(C)", loai="DVR", ten="Embedded Net DVR", kenh_ip_toi_da=10, kenh_analog=8)


def nxi_7608():        # DS-7608NXI-I2/8P: 4 kênh PoE plugplay
    return DauGhiGia("DS-7608NXI-I2/8P/S", ten="nvr", kenh_ip_toi_da=8,
                     kenh=[{"id": i, "ten": f"Cam {i}", "ip": f"192.168.254.{i + 1}", "mode": "plugplay"} for i in range(1, 5)])
