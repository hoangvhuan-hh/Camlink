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

    def trang(self, p):
        if p.startswith("/ISAPI/System/deviceInfo"):
            return (f'<DeviceInfo version="1.0" {NS}><deviceName>{self.ten}</deviceName><deviceID>48453236-0000</deviceID>'
                    f'<model>{self.model}</model><serialNumber>{self.model}0000</serialNumber><macAddress>52:a7:c0:00:00:10</macAddress>'
                    f'<firmwareVersion>V4.30.097</firmwareVersion><deviceType>{self.loai}</deviceType><telecontrolID>255</telecontrolID></DeviceInfo>')
        if p.startswith("/ISAPI/System/capabilities"):
            return (f'<DeviceCap version="2.0" {NS}><SysCap><VideoCap><videoInputPortNums>{self.analog}</videoInputPortNums></VideoCap></SysCap>'
                    f'<RacmCap><inputProxyNums>{self.toi_da}</inputProxyNums></RacmCap></DeviceCap>')
        if p.rstrip("/") == "/ISAPI/ContentMgmt/InputProxy/channels":
            return f'<InputProxyChannelList version="1.0" {NS} size="{len(self.kenh)}">' + "".join(_kenh_ip(k) for k in self.kenh) + "</InputProxyChannelList>"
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
                import base64
                tk = self.headers.get("Authorization", "")
                dung = tk.startswith("Digest") or tk == "Basic " + base64.b64encode(f"{gia.user}:{gia.pw}".encode()).decode()
                if not tk.startswith(("Basic", "Digest")):
                    self.send_response(401); self.send_header("WWW-Authenticate", 'Basic realm="DS"'); self.end_headers(); return
                if not dung:
                    self.send_response(401); self.send_header("WWW-Authenticate", 'Basic realm="DS"'); self.end_headers(); return
                b = gia.trang(self.path)
                if b is None:
                    self.send_response(403); self.end_headers(); return
                self.send_response(200); self.send_header("Content-Type", "application/xml"); self.end_headers(); self.wfile.write(b.encode())

            def do_PUT(self):
                gia.goi.append(("PUT", self.path)); self.send_response(403); self.end_headers()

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
