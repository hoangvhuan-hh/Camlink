# CamLink — ĐỌC đầu ghi (GĐ1 một địa điểm, 09/12/2026). CHỈ ĐỌC: không có lệnh ghi nào ở file này.
# Hik và các hãng dán nhãn Hik (ISAPI). Dạng dữ liệu theo 6 đời đầu ghi Hik thật (xem tools/gialap_daughi.py).
# Dahua: chờ mẫu thật (nút Thu mẫu đã đọc sẵn các trang Dahua).
import re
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
        return {"la_dau_ghi": None, "trang_thai": "sai_mk", "ip": ip, "port": port}
    if ma != 200 or "<DeviceInfo" not in x:
        return None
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
    """Thêm (hoặc sửa) kênh `kenh` của đầu ghi trỏ tới cam LAN `cam_ip`. Cam Hik đi giao thức HIKVISION cổng 8000, hãng khác đi ONVIF cổng 80."""
    co = ds_kenh(ip, port, user, pw)
    if co.get(int(kenh)) == cam_ip:
        return True
    gt, cong = ("HIKVISION", 8000) if hang == "hik" else ("ONVIF", 80)
    than = (f'<?xml version="1.0" encoding="UTF-8"?><InputProxyChannel version="1.0" {NS_HIK}><id>{int(kenh)}</id><name>Cam {int(kenh)}</name>'
            f'<sourceInputPortDescriptor><proxyProtocol>{gt}</proxyProtocol><addressingFormatType>ipaddress</addressingFormatType>'
            f'<ipAddress>{cam_ip}</ipAddress><managePortNo>{cong}</managePortNo><srcInputPort>1</srcInputPort>'
            f'<userName>{cam_user}</userName><password>{_x(cam_pw)}</password><streamType>auto</streamType></sourceInputPortDescriptor>'
            f'<enableAnr>false</enableAnr></InputProxyChannel>')
    d = _Isapi(ip, port, user, pw)
    if int(kenh) in co:
        ma, t = _ghi(d, "PUT", f"/ISAPI/ContentMgmt/InputProxy/channels/{int(kenh)}", than)
    else:
        ma, t = _ghi(d, "POST", "/ISAPI/ContentMgmt/InputProxy/channels", than)
    if ma != 200:
        raise RuntimeError(f"đầu ghi từ chối thêm kênh {kenh} (mã {ma}): {_the(t, 'statusString') or t[:80]}")
    return ds_kenh(ip, port, user, pw).get(int(kenh)) == cam_ip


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
