# THU MẪU ĐẦU GHI (GĐ1 đầu ghi, 09/12/2026) — quy tắc 13: thiết bị giả phải dựng từ MẪU THẬT. App chưa có mẫu đầu ghi nào,
# nên nút "Thu mẫu" phải đọc thêm các trang CHỈ ĐỌC của đầu ghi Hik (ISAPI) / Dahua (CGI) / ONVIF (số kênh) để anh Huan bấm tại một xưởng có đầu ghi.
#  M1  file mẫu có trang danh sách kênh của đầu ghi Hik (/ISAPI/ContentMgmt/InputProxy/channels) và trạng thái kênh
#  M2  có trang của đầu ghi Dahua (RemoteDevice, getSystemInfo)
#  M3  chỉ ĐỌC: GET, hoặc ONVIF Get… (ONVIF đọc cũng đi bằng POST) — không lệnh Set/Create/Delete/Reboot nào
#  M4  mật khẩu cam không lọt vào file mẫu
import os, sys, json, tempfile, threading, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_core as K, camlink_dt as C

G = tempfile.mkdtemp(prefix="camlink_thumau_dg_")
K.khoi_tao(G)
MK = "MatKhauCam@9"
cd = C.doc_cai_dat(); cd.update(cam_user="admin", cam_pw=MK); C.ghi_cai_dat(cd)
DA_GOI = []


class DauGhi(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _tra(self):
        than = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode("utf-8", "ignore") if self.command != "GET" else ""
        DA_GOI.append((self.command, self.path, than))
        p = self.path
        if p.startswith("/ISAPI/ContentMgmt/InputProxy/channels/status"):
            b = "<InputProxyChannelStatusList><InputProxyChannelStatus><id>1</id><online>true</online></InputProxyChannelStatus></InputProxyChannelStatusList>"
        elif p.startswith("/ISAPI/ContentMgmt/InputProxy/channels"):
            b = "<InputProxyChannelList><InputProxyChannel><id>1</id><name>Cong chinh</name></InputProxyChannel></InputProxyChannelList>"
        elif "RemoteDevice" in p:
            b = "table.RemoteDevice.uuid_1.Address=192.168.1.108\n"
        elif "getSystemInfo" in p:
            b = "deviceType=NVR4216\n"
        else:
            b = f"trang {p} matkhau={MK}"     # thử xem app có che mật khẩu nếu thiết bị lỡ trả về
        self.send_response(200); self.end_headers(); self.wfile.write(b.encode())

    do_GET = _tra
    do_POST = _tra
    do_PUT = _tra


sv = ThreadingHTTPServer(("127.0.0.1", 0), DauGhi)
threading.Thread(target=sv.serve_forever, daemon=True).start()
cong = sv.server_address[1]
C.quet = lambda mang, bo_qua: {"127.0.0.1": cong}
C.ip_may = lambda: "127.0.0.9"
C._thu_modem = lambda *a, **k: None
zp = K.thu_mau("127.0.0.9", "127.0.0.254", lambda s: None)
ten = zipfile.ZipFile(zp).namelist() if zp else []
noi = "".join(zipfile.ZipFile(zp).read(n).decode("utf-8", "ignore") for n in ten) if zp else ""
hong = []


def kt(t, dk, them=""):
    print(("✓ " if dk else "✖ TRƯỢT: ") + t + (f" — {them}" if them and not dk else ""))
    if not dk:
        hong.append(t)


kt("M1: có danh sách kênh + trạng thái kênh đầu ghi Hik", any("InputProxy_channels_status" in n or "InputProxy_channels-status" in n or ("InputProxy" in n and "status" in n) for n in ten)
   and "<InputProxyChannelList>" in noi, str([n for n in ten if "InputProxy" in n]))
kt("M2: có trang đầu ghi Dahua (RemoteDevice, getSystemInfo)", "RemoteDevice.uuid_1" in noi and "deviceType=NVR4216" in noi)
import re as _re
ghi = [(m, p, _re.findall(r"<s:Body>\s*<(?:\w+:)?(\w+)", b)) for m, p, b in DA_GOI if m != "GET"]
kt("M3: chỉ đọc (GET / ONVIF Get…), không thay đổi thiết bị", DA_GOI and all(p.startswith("/onvif/") and t and all(x.startswith("Get") for x in t) for m, p, t in ghi), str(ghi[:5]))
kt("M4: không lộ mật khẩu cam trong file mẫu", MK not in noi)
sv.shutdown()
if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Thu mẫu đầu ghi: đạt")
