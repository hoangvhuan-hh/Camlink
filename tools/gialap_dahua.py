# Đầu ghi Dahua giả — ⚠ DỰNG THEO TÀI LIỆU "Dahua HTTP API 3.26" (mục 4.6.24 addCameraByGroup, 4.6.25 getCameraAll, getCameraState),
# CHƯA phải mẫu thật hiện trường (anh Huan 09/12/2026: phần chưa có mẫu thì hoàn thiện trước, có mẫu thì thay / thử lại).
# Thứ tài liệu KHÔNG nói rõ được làm thành công tắc để bài thử đi cả hai nhánh:
#   liet_ke_trong  getCameraAll có liệt kê kênh trống hay không
#   goc_them       addCameraByGroup đếm uniqueChannel từ 1 (như bảng tham số) hay từ 0 (như ví dụ getCameraAll)
#   co_state       đời cũ không có /cgi-bin/api/LogicDeviceManager/getCameraState
# CHỜ THAY bằng file Thu mẫu từ đầu ghi Dahua thật.
import json, hashlib, re, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class DahuaGia:
    def __init__(self, model="DHI-NVR4108HS-4KS2/L", lop="NVR", tong=8, kenh=None, user="admin", pw="x", liet_ke_trong=True, goc_them=1, co_state=True):
        self.model, self.lop, self.tong = model, lop, tong
        self.kenh = dict(kenh or {})          # {chỉ số từ 0: {"ip", "giao_thuc", "model", "sn", "mac", "noi"}}
        self.user, self.pw, self.sn = user, pw, "7K0DAHUAGIA001"
        self.liet_ke_trong, self.goc_them, self.co_state = liet_ke_trong, goc_them, co_state
        self.goi, self.them = [], []

    def xac_thuc(self, h):
        tk = h.headers.get("Authorization", "")
        if not tk.startswith("Digest"):
            return False
        g = dict(re.findall(r'(\w+)="?([^",]+)"?', tk))
        m = lambda x: hashlib.md5(x.encode()).hexdigest()
        ha1 = m(f"{self.user}:Login to {self.sn}:{self.pw}")
        ha2 = m(h.command + ":" + str(g.get("uri")))
        return g.get("username") == self.user and g.get("response") == m(ha1 + ":n0nce:" + ha2)

    def _cam_all(self):
        ra = []
        for i in range(self.tong):
            k = self.kenh.get(i)
            if not k and not self.liet_ke_trong:
                continue
            k = k or {}
            ra.append({"ControlID": str(5000 + i), "Name": f"CAM {i + 1}", "Enable": bool(k), "DeviceID": f"uuid:{i}" if k else "", "Type": "Remote", "VideoStream": "Main",
                       "Channel": 0, "UniqueChannel": i,
                       "DeviceInfo": {"Enable": bool(k), "EncryptStream": 0, "Address": k.get("ip", ""), "Port": k.get("cong", 37777), "UserName": "admin" if k else "",
                                      "Password": "******" if k else "", "ProtocolType": k.get("giao_thuc", "Private"), "VideoInputChannels": 1,
                                      "DeviceType": k.get("model", ""), "SerialNo": k.get("sn", ""), "Mac": k.get("mac", ""), "HttpPort": 80, "RtspPort": 554}})
        return {"camera": ra}

    def _state(self):
        return {"states": [{"channel": i, "connectionState": ("Connected" if self.kenh[i].get("noi", True) else "Unconnect") if i in self.kenh else "Empty",
                            "capsState": True} for i in range(self.tong)]}

    def bat(self, host="127.0.0.1", port=0):
        gia = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _tra(self, ma, chu=b"", kieu="text/plain"):
                self.send_response(ma)
                if ma == 401:
                    self.send_header("WWW-Authenticate", f'Digest realm="Login to {gia.sn}", nonce="n0nce"')
                self.send_header("Content-Type", kieu); self.end_headers()
                self.wfile.write(chu if isinstance(chu, bytes) else chu.encode())

            def do_GET(self):
                gia.goi.append(("GET", self.path))
                if not self.path.startswith("/cgi-bin/"):
                    return self._tra(404)
                if not gia.xac_thuc(self):
                    return self._tra(401)
                p = self.path
                if "magicBox.cgi?action=getDeviceType" in p:
                    return self._tra(200, f"type={gia.model}\r\n")
                if "magicBox.cgi?action=getDeviceClass" in p:
                    return self._tra(200, f"class={gia.lop}\r\n")
                if "magicBox.cgi?action=getSerialNo" in p:
                    return self._tra(200, f"sn={gia.sn}\r\n")
                if "getProductDefinition" in p and "MaxRemoteInputChannels" in p:
                    return self._tra(200, f"table.MaxRemoteInputChannels={gia.tong}\r\n")
                if "LogicDeviceManager.cgi?action=getCameraAll" in p:
                    return self._tra(200, json.dumps(gia._cam_all()), "application/json")
                return self._tra(400, "Error\r\nBad Request!\r\n")

            def do_POST(self):
                than = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "ignore")
                gia.goi.append(("POST", self.path))
                if not gia.xac_thuc(self):
                    return self._tra(401)
                p = self.path
                if p.startswith("/cgi-bin/api/LogicDeviceManager/getCameraState"):
                    if not gia.co_state:
                        return self._tra(404)
                    return self._tra(200, json.dumps(gia._state()), "application/json")
                if "LogicDeviceManager.cgi?action=addCameraByGroup" in p:
                    y = json.loads(than or "{}")
                    ra = []
                    for g in y.get("group", []):
                        di, cs = g.get("DeviceInfo") or {}, []
                        for c in g.get("cameras", []):
                            i = int(c.get("uniqueChannel")) - gia.goc_them
                            if not 0 <= i < gia.tong:
                                cs.append({"uniqueChannel": c.get("uniqueChannel"), "failedCode": 1}); continue
                            gia.kenh[i] = {"ip": di.get("Address"), "giao_thuc": di.get("ProtocolType"), "cong": di.get("Port"), "noi": True, "mk": di.get("Password")}
                            gia.them.append((i, dict(di)))
                            cs.append({"uniqueChannel": c.get("uniqueChannel"), "failedCode": 0})
                        ra.append({"deviceID": "uuid:moi", "cameras": cs})
                    return self._tra(200, json.dumps({"group": ra}), "application/json")
                return self._tra(400, "Error\r\nBad Request!\r\n")

        self.sv = ThreadingHTTPServer((host, port), H)
        threading.Thread(target=self.sv.serve_forever, daemon=True).start()
        self.ip, self.port = self.sv.server_address
        return self

    def tat(self):
        self.sv.shutdown(); self.sv.server_close()


def nvr8(**k):
    """NVR 8 kênh: kênh 1–2 cam PoE (mạng riêng của đầu ghi 10.1.1.x), kênh 3 cam LAN đang chạy, kênh 6 cam LAN đang rớt, còn lại trống."""
    kenh = {0: {"ip": "10.1.1.65", "model": "DH-IPC-HFW1230S", "sn": "SNPOE1", "mac": "3c:ef:8c:00:00:01"},
            1: {"ip": "10.1.1.66", "model": "DH-IPC-HFW1230S", "sn": "SNPOE2", "mac": "3c:ef:8c:00:00:02"},
            2: {"ip": "192.168.1.120", "model": "DH-IPC-HDW2431T", "sn": "SNLAN3", "mac": "3c:ef:8c:00:00:03"},
            5: {"ip": "192.168.1.125", "model": "DH-IPC-HDW2431T", "sn": "SNLAN6", "mac": "3c:ef:8c:00:00:06", "noi": False}}
    return DahuaGia(kenh=kenh, **k)
