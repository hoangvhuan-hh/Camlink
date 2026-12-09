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
