# CamLink — ĐỌC đầu ghi (GĐ1 một địa điểm, 09/12/2026). CHỈ ĐỌC: không có lệnh ghi nào ở file này.
# Hik và các hãng dán nhãn Hik (ISAPI). Dạng dữ liệu theo 6 đời đầu ghi Hik thật (xem tools/gialap_daughi.py).
# Dahua: chờ mẫu thật (nút Thu mẫu đã đọc sẵn các trang Dahua).
import os, re
import requests
from requests.auth import HTTPBasicAuth, HTTPDigestAuth

requests.packages.urllib3.disable_warnings()


def _the(xml, ten):
    m = re.search(rf"<(?:\w+:)?{ten}>([^<]*)</(?:\w+:)?{ten}>", xml or "")
    return m.group(1).strip() if m else ""


def _khoi(xml, ten):
    return re.findall(rf"<(?:\w+:)?{ten}\b[^>]*>(.*?)</(?:\w+:)?{ten}>", xml or "", re.S)


class _Isapi:
    def __init__(self, ip, port, user, pw, cho=5):
        self.goc, self.user, self.pw, self.cho = f"http://{ip}:{port}", user, pw, cho
        self.auth = None

    def get(self, p):
        """Trả (mã, chữ). Tự chọn Digest/Basic theo đúng lời mời của thiết bị."""
        r = requests.get(self.goc + p, timeout=self.cho, auth=self.auth, verify=False)
        if r.status_code == 401 and self.auth is None:
            moi = r.headers.get("WWW-Authenticate", "")
            self.auth = HTTPDigestAuth(self.user, self.pw) if "digest" in moi.lower() else HTTPBasicAuth(self.user, self.pw)
            r = requests.get(self.goc + p, timeout=self.cho, auth=self.auth, verify=False)
        return r.status_code, r.text


def doc(ip, port, user, pw, mang_modem):
    """Đọc 1 thiết bị Hik. None = không phải Hik / không có ISAPI.
    Trả: la_dau_ghi, loai, model, ten, kenh_tong, kenh_dung, sau_dau_ghi (PoE + analog + cam ngoài mạng modem),
         lan (IP cam LAN đầu ghi đang dùng), kenh_cua {ip: kênh}, trang_thai ("ok" | "sai_mk")."""
    d = _Isapi(ip, port, user, pw)
    try:
        ma, x = d.get("/ISAPI/System/deviceInfo")
    except requests.RequestException:
        return None
    if ma == 401:
        return {"la_dau_ghi": None, "trang_thai": "sai_mk", "ip": ip, "port": port, "hang": "hik"}
    if ma != 200 or "<DeviceInfo" not in x:
        return doc_dahua(ip, port, user, pw, mang_modem)      # 30/12: không phải Hik → thử nhận đầu ghi Dahua (None nếu cũng không phải)
    loai, ten, model = _the(x, "deviceType"), _the(x, "deviceName"), _the(x, "model")
    la = loai.upper() in ("NVR", "DVR", "HVR", "XVR") or bool(re.search(r"video recorder|net dvr|\bnvr\b|\bdvr\b", ten, re.I))
    out = {"la_dau_ghi": la, "loai": loai or ("NVR" if la else "IPC"), "model": model, "ten": ten, "trang_thai": "ok", "ip": ip, "port": port,
           "kenh_tong": 0, "kenh_dung": 0, "sau_dau_ghi": 0, "lan": [], "kenh_cua": {}, "hang": "hik"}
    if not la:
        return out
    try:
        _, cap = d.get("/ISAPI/System/capabilities")
    except requests.RequestException:
        cap = ""
    so_ip = int(_the(cap, "inputProxyNums") or 0)
    so_analog = int(_the(cap, "videoInputPortNums") or 0)
    kenh = []
    try:
        ma, x = d.get("/ISAPI/ContentMgmt/InputProxy/channels")
        if ma == 200:
            for k in _khoi(x, "InputProxyChannel"):
                kenh.append({"kenh": int(_the(k, "id") or 0), "ip": _the(k, "ipAddress"), "mode": _the(k, "connMode").lower(),
                             "giao_thuc": _the(k, "proxyProtocol"), "cong": int(_the(k, "managePortNo") or 0)})
    except requests.RequestException:
        pass
    analog = 0
    if so_analog:
        try:
            ma, x = d.get("/ISAPI/System/Video/inputs/channels")
            if ma == 200:
                analog = sum(1 for k in _khoi(x, "VideoInputChannel") if _the(k, "videoInputEnabled") != "false")
        except requests.RequestException:
            pass
    tien_to = mang_modem.rstrip(".") + "."
    for k in kenh:
        cung_mang = k["ip"].startswith(tien_to)
        la_poe = k["mode"] == "plugplay" or (not k["mode"] and not cung_mang)
        if la_poe or not cung_mang:
            out["sau_dau_ghi"] += 1
        else:
            out["lan"].append(k["ip"])
            out["kenh_cua"][k["ip"]] = k["kenh"]
    # DVR: kênh analog là kênh 1..n, kênh IP đánh số tiếp theo sau analog
    out["sau_dau_ghi"] += analog
    out["kenh_tong"] = so_analog + so_ip if so_analog else (so_ip or len(kenh))
    out["kenh_dung"] = analog + len(kenh)
    if not so_analog and out["kenh_tong"]:      # 30/12: kênh TRỐNG thật (số kênh không nhất thiết liền nhau) — cam mới chỉ được xếp vào đây
        da = {k["kenh"] for k in kenh}
        out["kenh_trong"] = [i for i in range(1, out["kenh_tong"] + 1) if i not in da]
    return out


# ------------------------------------------------------------------ GHI vào đầu ghi Hik (ISAPI)
# ⚠ Viết theo tài liệu ISAPI của hãng, CHƯA có mẫu thật (anh Huan 09/12/2026: hoàn thiện trước, có lỗi thì thu mẫu rồi sửa).
# Mỗi lệnh ghi đều ĐỌC LẠI để xác nhận; không xác nhận được thì trả False (cam đó sang vòng 2 / báo "chưa vào đầu ghi").
NS_HIK = 'xmlns="http://www.hikvision.com/ver20/XMLSchema"'


def _ghi(d, cach, p, than):
    if d.auth is None:
        d.get("/ISAPI/System/deviceInfo")
    r = requests.request(cach, d.goc + p, data=than.encode(), timeout=d.cho + 5, auth=d.auth, verify=False, headers={"Content-Type": "application/xml"})
    return r.status_code, r.text


def ds_kenh(ip, port, user, pw):
    """{kênh: ip cam} đang có trong đầu ghi (đọc)."""
    d = _Isapi(ip, port, user, pw)
    ma, x = d.get("/ISAPI/ContentMgmt/InputProxy/channels")
    if ma != 200:
        raise RuntimeError(f"đầu ghi trả mã {ma} khi đọc danh sách kênh")
    return {int(_the(k, "id") or 0): _the(k, "ipAddress") for k in _khoi(x, "InputProxyChannel")}


def them_kenh(ip, port, user, pw, kenh, cam_ip, cam_user, cam_pw, hang=""):
    """Thêm cam LAN `cam_ip` vào kênh `kenh` của đầu ghi. Cam Hik đi giao thức HIKVISION cổng 8000, hãng khác đi ONVIF cổng 80.
    30/12 (anh Huan: kênh đang có cam thì giữ nguyên): kênh `kenh` đang có cam KHÁC → không ghi đè, tự lấy kênh trống. Cam đã có trong đầu ghi → không thêm lần hai.
    Trả SỐ KÊNH THẬT cam đang nằm (đã đọc lại từ đầu ghi), False nếu đọc lại không thấy. Đầu ghi Dahua → them_kenh_dahua."""
    if _la_dahua(ip, port):
        return them_kenh_dahua(ip, port, user, pw, kenh, cam_ip, cam_user, cam_pw, hang)
    co = ds_kenh(ip, port, user, pw)
    da_co = next((k for k, v in co.items() if v == cam_ip), None)
    if da_co:
        return da_co
    d = _Isapi(ip, port, user, pw)
    kenh = int(kenh)
    if kenh in co:
        try:
            tong = int(_the(d.get("/ISAPI/System/capabilities")[1], "inputProxyNums") or 0)
        except requests.RequestException:
            tong = 0
        trong = [k for k in range(1, (tong or max(co) + 1) + 1) if k not in co]
        if not trong:
            raise RuntimeError(f"đầu ghi hết kênh trống (kênh {kenh} đang có cam khác {co[kenh]} — app không ghi đè)")
        kenh = trong[0]
    gt, cong = ("HIKVISION", 8000) if hang == "hik" else ("ONVIF", 80)
    than = (f'<?xml version="1.0" encoding="UTF-8"?><InputProxyChannel version="1.0" {NS_HIK}><id>{kenh}</id><name>Cam {kenh}</name>'
            f'<sourceInputPortDescriptor><proxyProtocol>{gt}</proxyProtocol><addressingFormatType>ipaddress</addressingFormatType>'
            f'<ipAddress>{cam_ip}</ipAddress><managePortNo>{cong}</managePortNo><srcInputPort>1</srcInputPort>'
            f'<userName>{cam_user}</userName><password>{_x(cam_pw)}</password><streamType>auto</streamType></sourceInputPortDescriptor>'
            f'<enableAnr>false</enableAnr></InputProxyChannel>')
    ma, t = _ghi(d, "POST", "/ISAPI/ContentMgmt/InputProxy/channels", than)
    if ma != 200:
        raise RuntimeError(f"đầu ghi từ chối thêm kênh {kenh} (mã {ma}): {_the(t, 'statusString') or t[:80]}")
    return kenh if ds_kenh(ip, port, user, pw).get(kenh) == cam_ip else False


# ------------------------------------------------------------------ ĐẦU GHI DAHUA (và hãng dán nhãn Dahua: KBVision…) — 30/12/2026
# ⚠ Viết theo tài liệu "Dahua HTTP API 3.26" (4.6.24 addCameraByGroup · 4.6.25 getCameraAll · getCameraState), CHƯA có mẫu thật, CHƯA thử trên đầu ghi thật.
# Tài liệu không nói rõ hai điều → mã xử lý cả hai khả năng và luôn ĐỌC LẠI rồi mới tin:
#   · getCameraAll có liệt kê kênh trống không;  · uniqueChannel của lệnh thêm đếm từ 1 (bảng tham số) hay từ 0 (ví dụ getCameraAll / getCameraState).
# Số kênh app dùng và hiện ra: đếm từ 1 (kênh 1 = UniqueChannel 0), khớp đường xem hình /cam/realmonitor?channel=1.
_DH = {}          # (ip, port) → có phải thiết bị Dahua không
_LECH = {}        # (ip, port) → 0 | 1: lệnh thêm của đầu ghi này đếm kênh lệch bao nhiêu so với số kênh app (học được sau lần thêm đầu tiên)


def _la_dahua(ip, port):
    k = (ip, int(port))
    if k not in _DH:
        try:
            r = requests.get(f"http://{ip}:{port}/cgi-bin/magicBox.cgi?action=getDeviceType", timeout=4, verify=False)
            _DH[k] = (r.status_code == 401 and "login to" in r.headers.get("WWW-Authenticate", "").lower()) or (r.status_code == 200 and r.text.strip().startswith("type="))
        except requests.RequestException:
            return False
    return _DH[k]


class _Dahua:
    def __init__(self, ip, port, user, pw, cho=6):
        self.goc, self.auth, self.cho = f"http://{ip}:{port}", HTTPDigestAuth(user, pw), cho

    def get(self, p):
        r = requests.get(self.goc + p, timeout=self.cho, auth=self.auth, verify=False)
        return r.status_code, r.text

    def json(self, cach, p, than=None):
        r = requests.request(cach, self.goc + p, timeout=self.cho + 5, auth=self.auth, verify=False, **({"json": than} if than is not None else {}))
        try:
            return r.status_code, r.json()
        except ValueError:
            return r.status_code, {}


def _dh_gia_tri(chu, khoa):
    m = re.search(rf"(?m)^(?:table\.)?{khoa}\s*=\s*(.*?)\s*$", chu or "")
    return m.group(1) if m else ""


def _dh_kenh(d):
    """(tổng số kênh, {kênh từ 1: {"ip", "noi": True|False|None, "model", "serial", "mac", "giao_thuc"}}) — chỉ kênh ĐANG CÓ thiết bị."""
    ds = {}
    ma, j = d.json("GET", "/cgi-bin/LogicDeviceManager.cgi?action=getCameraAll")
    if ma == 401:
        raise PermissionError("sai mật khẩu đầu ghi")
    co_ds = ma == 200 and isinstance(j.get("camera"), list)
    for c in (j.get("camera") or []) if co_ds else []:
        di = c.get("DeviceInfo") or {}
        u = c.get("UniqueChannel")
        dia_chi = str(di.get("Address") or "").strip()
        if u is None or c.get("Type") not in (None, "", "Remote") or not dia_chi or di.get("Enable") is False:
            continue
        ds[int(u) + 1] = {"ip": dia_chi, "noi": None, "model": di.get("DeviceType") or "", "serial": di.get("SerialNo") or "", "mac": di.get("Mac") or "",
                          "giao_thuc": di.get("ProtocolType") or ""}
    tong = 0
    try:
        ma, j = d.json("POST", "/cgi-bin/api/LogicDeviceManager/getCameraState", {"uniqueChannels": [-1]})
    except requests.RequestException:
        ma, j = 0, {}
    if ma == 200 and isinstance(j.get("states"), list):
        tong = len(j["states"])
        for st in j["states"]:
            k, tt = int(st.get("channel", -1)) + 1, st.get("connectionState")
            if k < 1:
                continue
            if tt == "Empty":
                ds.pop(k, None)
            elif k in ds:
                ds[k]["noi"] = tt == "Connected"
            else:      # kênh có thiết bị mà danh sách cam từ xa không ghi (kênh analog / kênh nội bộ) → vẫn là kênh ĐANG DÙNG
                ds[k] = {"ip": "", "noi": tt == "Connected", "model": "", "serial": "", "mac": "", "giao_thuc": ""}
    if not tong:
        try:
            tong = int(_dh_gia_tri(d.get("/cgi-bin/magicBox.cgi?action=getProductDefinition&name=MaxRemoteInputChannels")[1], "MaxRemoteInputChannels") or 0)
        except (requests.RequestException, ValueError):
            tong = 0
    if not co_ds and not tong:
        raise RuntimeError("đầu ghi Dahua đời này không trả danh sách kênh qua mạng (không có LogicDeviceManager)")
    return max([tong] + list(ds)), ds


def doc_dahua(ip, port, user, pw, mang_modem):
    """Đọc 1 thiết bị Dahua (CHỈ ĐỌC). None = không phải Dahua. Trả cùng dạng doc() + hang="dahua", kenh_trong, kenh_ct."""
    if not _la_dahua(ip, port):
        return None
    d = _Dahua(ip, port, user, pw)
    try:
        ma, x = d.get("/cgi-bin/magicBox.cgi?action=getDeviceType")
    except requests.RequestException:
        return None
    if ma == 401:
        return {"la_dau_ghi": None, "trang_thai": "sai_mk", "ip": ip, "port": port, "hang": "dahua"}
    if ma != 200:
        return None
    model = _dh_gia_tri(x, "type")
    try:
        lop = _dh_gia_tri(d.get("/cgi-bin/magicBox.cgi?action=getDeviceClass")[1], "class")
    except requests.RequestException:
        lop = ""
    la = bool(re.search(r"NVR|XVR|HCVR|DVR|HVR|NVS|IVSS|EVS", (lop + " " + model).upper())) and not re.search(r"^IPC|^SD\b", lop.upper())
    out = {"la_dau_ghi": la, "loai": lop or ("NVR" if la else "IPC"), "model": model, "ten": model, "trang_thai": "ok", "ip": ip, "port": port,
           "kenh_tong": 0, "kenh_dung": 0, "sau_dau_ghi": 0, "lan": [], "kenh_cua": {}, "hang": "dahua"}
    if not la:
        return out
    try:
        tong, ds = _dh_kenh(d)
    except (requests.RequestException, RuntimeError, PermissionError):
        return out          # đầu ghi đời cũ không cho đọc kênh: vẫn nhận là đầu ghi, phương án sẽ báo "hết kênh" thay vì đoán
    tien_to = mang_modem.rstrip(".") + "."
    for k, v in sorted(ds.items()):
        if v["ip"].startswith(tien_to):
            out["lan"].append(v["ip"]); out["kenh_cua"][v["ip"]] = k
        else:
            out["sau_dau_ghi"] += 1
    out["kenh_tong"], out["kenh_dung"] = tong, len(ds)
    out["kenh_trong"] = [k for k in range(1, tong + 1) if k not in ds]
    out["kenh_ct"] = [{"kenh": k, "ip": v["ip"], "model": v["model"], "serial": v["serial"], "mac": v["mac"]} for k, v in sorted(ds.items())]
    return out


def them_kenh_dahua(ip, port, user, pw, kenh, cam_ip, cam_user, cam_pw, hang="", cam_http=80):
    """Thêm cam vào một kênh TRỐNG của đầu ghi Dahua (ưu tiên kênh `kenh`), đọc lại, trả số kênh thật. Không bao giờ nhắm vào kênh đang có thiết bị.
    Chưa biết đầu ghi đếm kênh lệch hay không thì chỉ dùng kênh trống mà kênh kế sau nó cũng trống (lệch 1 vẫn không đè ai); không có chỗ như vậy → dừng, báo thêm tay."""
    d = _Dahua(ip, port, user, pw)
    tong, ds = _dh_kenh(d)
    da_co = next((k for k, v in ds.items() if v["ip"] == cam_ip), None)
    if da_co:
        return da_co
    trong = [k for k in range(1, tong + 1) if k not in ds]
    if not trong:
        raise RuntimeError(f"đầu ghi hết kênh trống ({tong} kênh đều đang có thiết bị)")
    ung = ([int(kenh)] if int(kenh) in trong else []) + [k for k in trong if k != int(kenh)]
    khoa = (ip, int(port))
    lech = _LECH.get(khoa)
    if lech is None:
        chon = next((k for k in ung if k + 1 in trong or k + 1 > tong), None)
        if chon is None:
            raise RuntimeError(f"chưa chắc cách đầu ghi này đếm số kênh, mà kênh trống ({', '.join(map(str, trong))}) nằm sát kênh đang có cam → app không ghi; thêm tay cam {cam_ip} vào kênh trống trên đầu ghi")
    else:
        chon = ung[0]
    rieng = hang == "dahua"
    tb = {"UserName": cam_user, "Password": cam_pw, "ProtocolType": "Private" if rieng else "Onvif", "Port": 37777 if rieng else int(cam_http),
          "HttpPort": int(cam_http), "RtspPort": 554, "Address": cam_ip}

    def gui(so):
        ma, j = d.json("POST", "/cgi-bin/LogicDeviceManager.cgi?action=addCameraByGroup", {"group": [{"DeviceInfo": tb, "cameras": [{"uniqueChannel": so}]}]})
        if ma != 200:
            raise RuntimeError(f"đầu ghi từ chối thêm kênh {chon} (mã {ma})")
        return next((k for k, v in _dh_kenh(d)[1].items() if v["ip"] == cam_ip), None)

    that = gui(chon - (lech or 0))
    if that is None and lech is None and chon > 1 and chon - 1 in trong:      # gửi theo tài liệu (đếm từ 1) không ăn → thử một lần theo cách đếm từ 0, vẫn chỉ vào kênh trống
        that = gui(chon - 1)
    if that is None:
        raise RuntimeError(f"đầu ghi nhận lệnh nhưng đọc lại không thấy cam {cam_ip} ở kênh nào")
    if lech is None:
        _LECH[khoa] = 0 if that == chon else 1
    return that


def kenh_noi(ip, port, user, pw):
    """{kênh: True đang nối | False đang rớt} đọc từ chính đầu ghi (Hik: InputProxy/channels/status · Dahua: getCameraState). Không đọc được → {} (người gọi tự kiểm bằng hình)."""
    try:
        if _la_dahua(ip, port):
            return {k: v["noi"] for k, v in _dh_kenh(_Dahua(ip, port, user, pw))[1].items() if v["noi"] is not None}
        ma, x = _Isapi(ip, port, user, pw).get("/ISAPI/ContentMgmt/InputProxy/channels/status")
        if ma != 200:
            return {}
        return {int(_the(k, "id") or 0): _the(k, "online").lower() == "true" for k in _khoi(x, "InputProxyChannelStatus") if _the(k, "online")}
    except (requests.RequestException, RuntimeError, PermissionError, ValueError):
        return {}


def dat_ip_isapi(ip, port, user, pw, ip_moi, gw):
    """Đặt IP tĩnh cho thiết bị Hik qua ISAPI (đọc cấu hình hiện tại → chỉ thay IP, kiểu tĩnh, cổng ra)."""
    d = _Isapi(ip, port, user, pw)
    p = "/ISAPI/System/Network/interfaces/1/ipAddress"
    ma, x = d.get(p)
    if ma != 200 or "<IPAddress" not in x:
        raise RuntimeError(f"không đọc được cấu hình mạng (mã {ma})")
    x = re.sub(r"<addressingType>[^<]*</addressingType>", "<addressingType>static</addressingType>", x, count=1)
    x = re.sub(r"<ipAddress>[^<]*</ipAddress>", f"<ipAddress>{ip_moi}</ipAddress>", x, count=1)
    x = re.sub(r"(<DefaultGateway>\s*<ipAddress>)[^<]*(</ipAddress>)", rf"\g<1>{gw}\g<2>", x, count=1)
    ma, t = _ghi(d, "PUT", p, x)
    if ma != 200:
        raise RuntimeError(f"thiết bị từ chối đổi IP (mã {ma}): {_the(t, 'statusString') or t[:80]}")
    return True


def _x(v):
    return str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ------------------------------------------------------------------ THU MẪU TỪ XA (chỉ GET) — 2.18.1
TRANG_MAU = ["/ISAPI/System/deviceInfo", "/ISAPI/System/capabilities", "/SDK/activateStatus",
             "/ISAPI/ContentMgmt/InputProxy/channels", "/ISAPI/ContentMgmt/InputProxy/channels/status", "/ISAPI/ContentMgmt/InputProxy/channels/capabilities",
             "/ISAPI/ContentMgmt/InputProxy/capabilities", "/ISAPI/ContentMgmt/InputProxy/search", "/ISAPI/System/Video/inputs/channels",
             "/ISAPI/System/Network/interfaces", "/ISAPI/System/Network/interfaces/1/ipAddress", "/ISAPI/System/Network/interfaces/1/capabilities",
             "/ISAPI/Security/adminAccesses", "/ISAPI/System/Network/ports", "/ISAPI/System/Network/DDNS", "/ISAPI/System/Network/DDNS/1",
             "/ISAPI/System/Network/DDNS/capabilities", "/ISAPI/System/Network/UPnP", "/ISAPI/System/Network/UPnP/ports/status",
             "/ISAPI/Streaming/channels", "/ISAPI/Streaming/status", "/ISAPI/System/Network/extension", "/ISAPI/System/Network/PPPoE/1/status",
             "/ISAPI/System/time", "/ISAPI/Security/userCheck", "/ISAPI/ContentMgmt/PoE", "/ISAPI/System/Network/PoE", "/ISAPI/System/workingstatus?format=json"]


def thu_mau_tu_xa(host, port, user, pw, thu_muc, log=print):
    """Đọc các trang CHỈ ĐỌC của một đầu ghi Hik qua tên miền:cổng → file zip (đã che mật khẩu). Sai mật khẩu → trả "" và báo."""
    import zipfile, time
    d = _Isapi(host, int(port), user, pw, cho=20)
    try:
        ma, x = d.get("/ISAPI/System/deviceInfo")
    except requests.RequestException as e:
        log(f"✖ Không kết nối được {host}:{port} — {str(e)[:80]}")
        return ""
    if ma == 401:
        log("✖ Sai user hoặc mật khẩu đầu ghi — không thu mẫu.")
        return ""
    if ma != 200:
        log(f"✖ {host}:{port} trả mã {ma} — có thể không phải đầu ghi Hik.")
        return ""
    zp = os.path.join(thu_muc, f"camlink_mau_tuxa_{time.strftime('%Y%m%d_%H%M%S')}.zip")

    def che(t):
        for bi_mat in {pw, requests.utils.quote(pw, safe="")}:
            if bi_mat:
                t = t.replace(bi_mat, "***")
        return re.sub(r"(<password>)[^<]*(</password>)", r"\1***\2", t)

    ds = list(TRANG_MAU)
    for k in _khoi(d.get("/ISAPI/ContentMgmt/InputProxy/channels")[1], "InputProxyChannel")[:64]:
        i = _the(k, "id")
        if i:
            ds += [f"/ISAPI/ContentMgmt/InputProxy/channels/{i}", f"/ISAPI/ContentMgmt/InputProxy/channels/{i}/status"]
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc_truoc.txt", f"Thu mẫu TỪ XA (chỉ GET) {host}:{port} lúc {time.strftime('%d/%m/%Y %H:%M')}\n")
        for i, p in enumerate(ds, 1):
            try:
                ma, t = d.get(p)
            except requests.RequestException as e:
                ma, t = 0, str(e)[:200]
            ten = re.sub(r"[^A-Za-z0-9]+", "_", p.replace("/ISAPI/", "")).strip("_")
            z.writestr(f"{ten}.txt", f"GET {p}\nMÃ {ma}\n\n{che(t)[:300000]}")
            log(f"  {i}/{len(ds)} {p} → {ma}")
    log(f"✔ Xong: {os.path.basename(zp)}")
    return zp
