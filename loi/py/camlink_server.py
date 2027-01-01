"""App nói chuyện với server canh cam (maychu_cam) — 2.30.0. Chỉ dùng thư viện có sẵn của Python.

Mã nối = địa chỉ + khoá chung. Server dùng chứng chỉ tự tạo nên app tự kiểm: server phải chứng minh nó biết khoá
VÀ đang cầm đúng chứng chỉ của đường nối này, rồi app mới gửi khoá / tài khoản cam đi.
"""
import base64
import hashlib
import hmac
import http.client
import json
import re
import secrets
import ssl

DAU = "CAMLINK1."
CONG = 8443


class LoiServer(Exception):
    pass


def tao_khoa():
    return secrets.token_urlsafe(32)


def ma_noi(ip, cong, khoa):
    return DAU + base64.urlsafe_b64encode(f"{ip}:{cong}|{khoa}".encode()).decode().rstrip("=")


def doc_ma(ma):
    try:
        s = str(ma).strip()
        if not s.startswith(DAU):
            raise ValueError
        s = s[len(DAU):]
        noi, khoa = base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)).decode().split("|", 1)
        ip, cong = noi.rsplit(":", 1)
        if not re.fullmatch(r"[A-Za-z0-9.\-]+", ip) or len(khoa) < 20:
            raise ValueError
        return ip, int(cong), khoa
    except (ValueError, UnicodeDecodeError):
        raise LoiServer("Mã nối không đúng. Chép lại nguyên mã bắt đầu bằng CAMLINK1.")


def chung_minh(khoa, n, van_tay):
    return hmac.new(khoa.encode(), (n + "|" + van_tay).encode(), hashlib.sha256).hexdigest()


def goi(ma, cach, duong, than=None, tho=False, cho=20):
    """Gọi server. Trả dict (hoặc bytes nếu tho). Mọi trục trặc thành LoiServer có câu tiếng Việt hiện thẳng lên màn hình."""
    ip, cong, khoa = doc_ma(ma)
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE      # chứng chỉ tự tạo: kiểm bằng chung_minh() ngay bên dưới, trước khi gửi bất cứ thứ gì
    c = http.client.HTTPSConnection(ip, cong, timeout=cho, context=ctx)
    try:
        c.connect()
        c.auto_open = 0      # đứt giữa chừng thì báo lỗi, không tự nối lại sang máy chưa được kiểm
        van_tay = hashlib.sha256(c.sock.getpeercert(True)).hexdigest()
        n = secrets.token_hex(16)
        c.request("GET", "/chao?n=" + n)
        r = c.getresponse()
        d = r.read(4096)
        try:
            k = json.loads(d).get("k", "") if r.status == 200 else ""
        except (ValueError, AttributeError):
            k = ""
        if not hmac.compare_digest(str(k).encode(), chung_minh(khoa, n, van_tay).encode()):
            raise LoiServer("Máy ở địa chỉ này không phải server canh cam của bạn. Kiểm lại địa chỉ hoặc mã nối.")
        b = json.dumps(than, ensure_ascii=False).encode() if than is not None else None
        c.request(cach, duong, body=b, headers={"X-Khoa": khoa, "Content-Type": "application/json"})
        r = c.getresponse()
        d = r.read()
    except LoiServer:
        raise
    except (OSError, http.client.HTTPException) as e:
        raise LoiServer(f"Không tới được server canh cam ({ip}). Server tắt hoặc mất mạng. [{type(e).__name__}]")
    finally:
        c.close()
    if r.status != 200:
        try:
            loi = json.loads(d).get("loi")
        except (ValueError, AttributeError):
            loi = None
        raise LoiServer(loi or f"Server trả lỗi {r.status}")
    return d if tho else json.loads(d)
