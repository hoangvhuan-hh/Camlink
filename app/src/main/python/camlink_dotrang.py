"""GĐ2 (2.17.0) — MODEM ĐỜI LẠ: đọc trang modem như người dùng, rồi lưu CÁCH LÀM thành HỒ SƠ THAO TÁC (dữ liệu) để lần sau đi thẳng.

Thang bậc khi các trình có sẵn (vnpt_luci / owrt / bcm) không nhận ra modem:
  1. Hồ sơ thao tác đã có trong kho (do lần dò trước, AI, hoặc tải về) khớp trang → chạy theo hồ sơ.
  2. DÒ trang kiểu form HTML: tìm ô mật khẩu → đăng nhập (≤ 2 khoá); đi theo liên kết (không bao giờ bấm đăng xuất / khởi động lại /
     khôi phục) tìm form có ô cổng + ô IP (NAT, Virtual Server, Port Forwarding, Chuyển tiếp cổng…) → điền → ĐỌC LẠI bảng xác nhận.
  3. AI (khi đã cấu hình AI_URL — máy chủ của VINA LITE giữ khoá AI): app gửi trang (đã che mật khẩu), AI trả TỪNG BƯỚC trong bộ bước
     cho phép (get / post / xong / bo); bước lạ → bỏ ngay, không chạy.
  Làm được → hồ sơ thao tác lưu vào kho SAU khi đã thêm luật và đọc lại thấy đúng (không lưu cách làm chưa kiểm).
Hồ sơ thao tác chỉ có: đường dẫn, các ô cần điền (chỗ giữ {user} {pw} {port} {ip} {ten}), chỗ đọc lại. Không có code
(luật Google Play / Apple 2.5.2 cho phép tải dữ liệu, cấm tải code).
"""
import base64
import json
import re
import time
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

import requests

import camlink_thietbi as TB

AI_URL = ""            # máy chủ AI của VINA LITE (trống = chưa bật AI)
AI_BUOC_TOI_DA = 15
TRANG_TOI_DA = 40
CHO = 6
CHO_GIU = ("{user}", "{pw}", "{port}", "{ip}", "{ten}", "{trong}", "{so}")
NGUY_HIEM = re.compile(r"logout|log_out|signout|dangxuat|dang_xuat|đăng xuất|reboot|restart|khoi_dong|khởi động|reset|restore|factory|"
                       r"upgrade|firmware|nang_cap|nâng cấp|delete|xoa|xoá|xóa", re.I)
KHOA_NAT = re.compile(r"nat|virtual|forward|port ?map|chuyển tiếp|chuyen_?tiep|chuyentiep|máy chủ ảo|ung_dung|application|advanced|nâng cao|nang_?cao", re.I)
O_MK = re.compile(r"type\s*=\s*[\"']?password", re.I)
HANH_DONG = re.compile(r"(^|[/_\-])(add|them|save|luu|apply|submit|commit|set|del|remove)([_\-.]|$)", re.I)      # đường dẫn là LỆNH → không mở khi đi dò


def _chu(r):
    """Chữ của trang: modem hay không khai bảng mã — thử UTF-8 trước (tiếng Việt), không được mới theo requests."""
    if "charset" not in r.headers.get("Content-Type", "").lower():
        try:
            return r.content.decode("utf-8")
        except UnicodeDecodeError:
            pass
    return r.text


class _Form(HTMLParser):
    """Gom các form: action, method, các ô (name, type, value, nhãn chữ đứng trước), select (option đầu / TCP)."""
    def __init__(self):
        super().__init__()
        self.forms, self.links, self.title, self._f, self._chu, self._sel, self._tit = [], [], "", None, "", None, False

    def handle_starttag(self, tag, a):
        a = dict(a)
        for k in ("href", "src"):      # KHÔNG đi theo 'action' của form: mở địa chỉ đó là đã gửi lệnh (thêm / lưu) lên modem
            if a.get(k):
                self.links.append((a[k], self._chu.strip()[-60:]))
        if tag == "title":
            self._tit = True
        if tag == "form":
            self._f = {"action": a.get("action") or "", "method": (a.get("method") or "get").lower(), "o": []}
            self.forms.append(self._f)
        elif tag in ("input", "select", "textarea") and self._f is not None:
            o = {"name": a.get("name") or "", "type": (a.get("type") or ("select" if tag == "select" else "text")).lower(),
                 "value": a.get("value") or "", "nhan": self._chu.strip()[-40:], "opts": [], "chu": []}
            self._f["o"].append(o)
            if tag == "select":
                self._sel = o
            self._chu = ""
        elif tag == "option" and self._sel is not None:
            self._sel["opts"].append(a.get("value"))
            self._sel["chu"].append("")
        elif tag == "a" and a.get("href"):
            self._lk = a["href"]

    def handle_endtag(self, tag):
        if tag == "form":
            self._f = None
        if tag == "select":
            self._sel = None
        if tag == "title":
            self._tit = False

    def handle_data(self, d):
        if self._tit:
            self.title += d
        if self._sel is not None and self._sel["opts"] and self._sel["opts"][-1] is None:
            self._sel["opts"][-1] = d.strip()
        if self._sel is not None and self._sel["chu"]:
            self._sel["chu"][-1] += d
        self._chu += " " + d


def _doc(html):
    p = _Form()
    try:
        p.feed(html or "")
    except Exception:
        pass
    # liên kết trong chuỗi JavaScript ('/abc.htm', "/api/x")
    for m in re.finditer(r"[\"'](/[\w\-./]+\.(?:htm|html|asp|cgi|php|jsp))[\"']", html or ""):
        p.links.append((m.group(1), ""))
    return p


CHUYEN = re.compile(r"location(?:\.href)?\s*(?:=|\.replace\s*\()\s*[\"']([^\"']+)[\"']|http-equiv\s*=\s*[\"']?refresh[^>]*url\s*=\s*([^\"'>\s]+)", re.I)
CON_LAN = re.compile(r"var\s+again\s*=\s*(\d+)")      # iGate GW040-HS (mẫu 18/12): số lần đăng nhập còn lại ghi ngay trong trang; 0 = đang khoá


def _chuyen(t):
    """Trang chỉ có lệnh chuyển sang trang khác (JavaScript / meta refresh) và không có form → đường dẫn đích; không thì ''."""
    if "<form" in (t or "").lower():
        return ""
    m = CHUYEN.search(t or "")
    return (m.group(1) or m.group(2) or "") if m else ""


def _trang_dau(s, goc):
    """Mở trang gốc, đi theo tối đa 2 lần chuyển trang để tới trang đăng nhập thật. Trả (response, chữ)."""
    r = s.get(goc + "/", timeout=CHO)
    for _ in range(2):
        d = _chuyen(_chu(r))
        if not d:
            break
        r = s.get(urljoin(r.url, d), timeout=CHO)
    return r, _chu(r)


def la_trang_chuyen(gw):
    """Trang gốc trả 401 KHÔNG kèm hỏi mật khẩu kiểu Basic mà chỉ chuyển sang trang đăng nhập riêng (iGate GW040-HS, mẫu thật 18/12/2026)."""
    goc = gw if gw.startswith("http") else f"http://{gw}"
    try:
        r = requests.get(goc + "/", timeout=CHO)
    except requests.RequestException:
        return False
    return r.status_code == 401 and "www-authenticate" not in {k.lower() for k in r.headers} and bool(_chuyen(_chu(r)))


def _da_vao(s, goc, duong):
    try:
        r = s.get(urljoin(goc, duong or "/"), timeout=CHO)
    except requests.RequestException:
        return False
    return r.status_code < 400 and not O_MK.search(r.text) and "login" not in _chuyen(r.text).lower()


def _thay(v, gt):
    for k, x in gt.items():
        v = v.replace("{" + k + "}", str(x))
    return v


def _buoc_hop_le(b):
    if not isinstance(b, dict) or b.get("lam") not in ("get", "post") or not isinstance(b.get("duong"), str) or not b["duong"].startswith("/"):
        return False
    if NGUY_HIEM.search(b["duong"]):
        return False
    d = b.get("du_lieu", {})
    if not isinstance(d, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in d.items()):
        return False
    ck = b.get("cookie_b64", {})
    if not isinstance(ck, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in ck.items()):
        return False
    return set(b) <= {"lam", "duong", "du_lieu", "an_tu", "muc", "cookie_b64"}


class ThaoTac:
    """Modem chạy theo hồ sơ thao tác (dữ liệu). Cùng giao diện với các trình có sẵn: dang_nhap / them_nat / dong."""
    def __init__(self, gw, hs, user, pw, luu_khi_dat=False):
        self.goc = gw if gw.startswith("http") else f"http://{gw}"
        self.hs, self.user, self.pw, self.luu_khi_dat = hs, user, pw, luu_khi_dat
        self.s = requests.Session()
        self.s.headers["User-Agent"] = "Mozilla/5.0 (CamLink)"

    def _chay(self, b, gt):
        du = {k: _thay(v, gt) for k, v in b.get("du_lieu", {}).items()}
        if b.get("an_tu"):      # lấy các ô ẩn (mã chống giả mạo…) của form trên trang đó
            try:
                f = _doc(self.s.get(urljoin(self.goc, b["an_tu"]), timeout=CHO).text)
                for fm in f.forms:
                    for o in fm["o"]:
                        if o["type"] == "hidden" and o["name"] and o["name"] not in du:
                            du[o["name"]] = o["value"]
            except requests.RequestException:
                pass
        for ten_ck, mau in (b.get("cookie_b64") or {}).items():      # trang đăng nhập đặt cookie = base64(chuỗi) bằng JavaScript trước khi gửi form (iGate GW040-HS)
            self.s.cookies.set(ten_ck, base64.b64encode(_thay(mau, gt).encode("utf-8")).decode(), path="/")
        u = urljoin(self.goc, _thay(b["duong"], gt))
        return self.s.post(u, data=du, timeout=CHO) if b["lam"] == "post" else self.s.get(u, params=du or None, timeout=CHO)

    def dang_nhap(self):
        gt = {"user": self.user, "pw": self.pw}
        self.sau_dn, kiem = "/", ""
        try:
            for b in self.hs.get("dang_nhap", []):
                r = self._chay(b, gt)
                self.sau_dn = urlparse(r.url).path or "/"      # trang modem đưa tới sau đăng nhập (nơi bắt đầu đi tìm menu)
                d = _chuyen(_chu(r))
                if d and "login" not in d.lower():      # đăng nhập xong modem trả một trang chỉ có lệnh chuyển tiếp → đó mới là trang sau đăng nhập
                    self.sau_dn = urlparse(urljoin(r.url, d)).path or "/"
                    kiem = self.sau_dn
        except requests.RequestException:
            return False
        return _da_vao(self.s, self.goc, self.hs.get("doc_nat", {}).get("duong") or kiem or self.hs.get("kiem_dang_nhap") or "/")

    def them_nat(self, ten, port, ip, port_trong=None):
        gt = {"user": self.user, "pw": self.pw, "port": port, "ip": ip, "ten": ten, "trong": port_trong or port}
        try:
            # 2.32.1: đọc bảng TRƯỚC — luật đã có thì thôi, cổng đang trỏ máy khác thì không đụng, trang chọn Index thì lấy Index TRỐNG (iGate XSW050: lưu là ghi đè Index đang chọn)
            hang = _bang_luat(_chu(self.s.get(urljoin(self.goc, self.hs["doc_nat"]["duong"]), timeout=CHO)))
            for _, cong, may in hang:
                if cong and cong[0] <= int(port) <= cong[1]:
                    return (True, f"modem đã có luật {port} → {ip}") if may == ip else (False, f"port {port} trên modem đang trỏ về {may} → app không ghi đè")
            if any("{so}" in v for b in self.hs.get("them_nat", []) for v in b.get("du_lieu", {}).values()):
                if any(so is None for so, _, _ in hang):
                    return False, "không đọc được Index của bảng mở port trên modem → app không thêm để khỏi ghi đè luật cũ"
                trong = [i for i in range(SO_INDEX) if i not in {so for so, _, _ in hang}]
                if not trong:
                    return False, "bảng mở port trên modem đã đầy"
                gt["so"] = trong[0]
            for b in self.hs.get("them_nat", []):
                self._chay(b, gt)
            t = self.s.get(urljoin(self.goc, self.hs["doc_nat"]["duong"]), timeout=CHO).text
        except (requests.RequestException, KeyError) as e:
            return False, f"thêm luật {port} → {ip}: {str(e)[:60]}"
        dat = re.search(rf"(?<!\d){port}(?!\d)", t) is not None and ip in t
        if dat and self.luu_khi_dat:      # chỉ lưu cách làm SAU khi đọc lại thấy đúng
            TB.nap({"modem": [self.hs]})
            self.luu_khi_dat = False
        return dat, (f"đã thêm và đọc lại thấy luật {port} → {ip}" if dat else f"đã gửi luật {port} → {ip} nhưng đọc lại bảng không thấy")

    def dong(self):
        try:
            for b in self.hs.get("dang_xuat", []):
                self._chay(b, {})
        except requests.RequestException:
            pass


SO_INDEX = 16      # số dòng bảng mở port của iGate XSW050 (ảnh 16/12); modem đầy thì báo, không ghi đè


def _bang_luat(html):
    """Các dòng luật đang có: [(index | None, (cổng ngoài đầu, cuối) | None, IP)]."""
    ra = []
    for h in re.findall(r"<tr[^>]*>(.*?)(?=<tr[\s>]|</table|$)", html or "", re.S | re.I):
        o = [re.sub(r"<[^>]+>", " ", x).strip() for x in re.split(r"<t[dh][^>]*>", h, flags=re.I)[1:]]
        ip = next((i for i, x in enumerate(o) if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", x)), None)
        if ip is None:
            continue
        cong = next((m for m in (re.fullmatch(r"(\d{1,5})(?:\s*[-:~]\s*(\d{1,5}))?", x) for x in o[(1 if len(o) > ip > 1 else 0):ip]) if m), None)
        ra.append((int(o[0]) if o[0].isdigit() and ip > 1 else None, (int(cong.group(1)), int(cong.group(2) or cong.group(1))) if cong else None, o[ip]))
    return ra


def _ten_khop(html):
    p = _doc(html)
    t = re.sub(r"\s+", " ", p.title).strip()
    return t[:60]


def _o(fm, mau):
    """Ô chữ khớp mẫu: xét TÊN ô trước, rồi mới tới nhãn chữ sát trước ô (25 ký tự cuối) — tránh dính chữ tiêu đề trang."""
    oo = [o for o in fm["o"] if o["type"] in ("text", "number", "")]
    for o in oo:
        if re.search(mau, o["name"], re.I):
            return o
    for o in oo:
        if re.search(mau, o["nhan"][-25:], re.I):
            return o
    return None


def do_tim(gw, ds_khoa, log):
    """Dò trang kiểu form HTML. Trả (ThaoTac đã đăng nhập | None, loại '' / 'sai' / 'chua_biet', lý do)."""
    goc = gw if gw.startswith("http") else f"http://{gw}"
    s = requests.Session()
    try:
        r0, trang0 = _trang_dau(s, goc)
    except requests.RequestException as e:
        return None, "chua_biet", f"không mở được trang modem ({type(e).__name__})"
    p0 = _doc(trang0)
    fm_dn = next((f for f in p0.forms if any(o["type"] == "password" for o in f["o"])), None)
    if not fm_dn:
        return None, "chua_biet", "trang modem không có ô mật khẩu kiểu form (có thể chỉ chạy JavaScript)"
    o_mk = next(o for o in fm_dn["o"] if o["type"] == "password")
    o_u = next((o for o in fm_dn["o"] if o["type"] in ("text", "email", "") and o["name"]), None)
    duong_dn = urlparse(urljoin(r0.url, fm_dn["action"] or r0.url)).path or "/"
    trang_dn = urlparse(r0.url).path or "/"
    buoc_dn = {"lam": "post" if fm_dn["method"] == "post" else "get", "duong": duong_dn, "an_tu": trang_dn,
               "du_lieu": {**({o_u["name"]: "{user}"} if o_u else {}), o_mk["name"]: "{pw}"}}
    m_ck = re.search(r"[\"'](\w+)\s*=\s*[\"']\s*\+\s*Base64Encoding", trang0)
    m_ch = re.search(r"[\"'](uid\s*=)[\"']\s*\+[^;\n]*?\+\s*[\"'](;\s*psw=)[\"']", trang0)
    if m_ck and m_ch:      # mẫu thật GW040-HS: var auth = "uid =" + user + "; psw=" + pass; cookie = "base64 = " + Base64Encoding(auth)
        buoc_dn["cookie_b64"] = {m_ck.group(1): m_ch.group(1) + "{user}" + m_ch.group(2) + "{pw}"}
    ten = _ten_khop(trang0) or urlparse(goc).hostname
    hs = {"ma": "tt_" + re.sub(r"\W+", "_", ten.lower()).strip("_")[:40], "ten": ten, "trinh": "thao_tac", "khop": [ten], "mat_khau_tem": [],
          "nguon": f"app tự học từ trang modem ({time.strftime('%d/%m/%Y')})", "dang_nhap": [buoc_dn]}
    log(f"   · dò trang modem «{ten}»: thấy ô đăng nhập ({duong_dn})")
    tt, da_sai = None, 0
    for u, pw, nhan in ds_khoa[:2]:
        con = CON_LAN.search(trang0)
        if con and int(con.group(1)) == 0:
            log(f"   ✖ Modem «{ten}» đang khoá đăng nhập (đã nhập sai nhiều lần) → app không thử; chờ modem hết khoá rồi cài lại")
            return None, "khoa", "modem đang khoá đăng nhập"
        if con and int(con.group(1)) == 1:
            log(f"   ✖ Modem «{ten}» chỉ còn 1 lần thử đăng nhập trước khi khoá → app không thử để khỏi khoá modem; nhập đúng user / mật khẩu modem của điểm rồi cài lại")
            return None, "khoa" if tt is None and not da_sai else "sai", "modem chỉ còn 1 lần thử"
        t = ThaoTac(gw, dict(hs, kiem_dang_nhap="/"), u, pw, luu_khi_dat=True)
        if t.dang_nhap():
            tt = t
            log(f"   ✔ Đăng nhập modem «{ten}» bằng user «{u}» và {nhan}")
            break
        log(f"   · modem «{ten}» không nhận {nhan}")
        da_sai += 1
        try:
            trang0 = _chu(s.get(urljoin(goc, trang_dn), timeout=CHO))      # đọc lại số lần thử còn lại trước khi thử khoá kế
        except requests.RequestException:
            break
    if not tt:
        return None, "sai", "sai user hoặc mật khẩu"
    # đi theo liên kết tìm form NAT
    da, hang, ung = {trang_dn} - {"/"}, [tt.sau_dn, "/"], []      # không mở lại trang đăng nhập khi đã vào
    while hang and len(da) < TRANG_TOI_DA + 1:
        d = hang.pop(0)
        if d in da or NGUY_HIEM.search(d) or _rieng(d):      # trang WAN / WiFi (mật khẩu PPPoE, WiFi của khách): không có việc gì ở đó
            continue
        da.add(d)
        try:
            r = tt.s.get(urljoin(goc, d), timeout=CHO)
        except requests.RequestException:
            continue
        tr = _chu(r)
        p = _doc(tr)
        for fm in p.forms:
            o_ip = _o(fm, r"(?<![a-z])ip(?![a-z])|addr|host|dia_?chi|địa chỉ")
            o_ng = _o(fm, r"ext|ngoai|ngoài|wan|public|start|from") or _o(fm, r"port|cong|cổng")
            if o_ip and o_ng and _o(fm, r"port|cong|cổng"):
                diem = len(KHOA_NAT.findall(tr)) + 5
                ung.append((diem, urlparse(r.url).path, fm, o_ip, o_ng))
        for lk, chu in p.links:
            u2 = urlparse(urljoin(r.url, lk))
            if u2.netloc != urlparse(goc).netloc or NGUY_HIEM.search(lk + " " + chu) or HANH_DONG.search(u2.path) or _rieng(u2.path + " " + chu):
                continue
            uu = 0 if KHOA_NAT.search(lk + " " + chu) else 1      # đi liên kết có chữ NAT / chuyển tiếp trước
            (hang.insert(0, u2.path) if uu == 0 else hang.append(u2.path))
    if not ung:
        tt.dong()
        return None, "chua_biet", f"đã đăng nhập nhưng đi {len(da)} trang không thấy form mở port (NAT / Virtual Server / Chuyển tiếp cổng)"
    _, trang_nat, fm, o_ip, o_ng = max(ung, key=lambda x: x[0])
    du = {o_ng["name"]: "{port}", o_ip["name"]: "{ip}"}
    con_lai = dict(fm, o=[o for o in fm["o"] if o is not o_ng and o is not o_ip])
    o_tr = _o(con_lai, r"int|trong|lan|private|local") or _o(con_lai, r"port|cong|cổng")
    if o_tr and o_tr["name"] not in du:
        du[o_tr["name"]] = "{trong}"
    for o in fm["o"]:      # modem bắt điền dải cổng (đầu – cuối): các ô cổng còn lại cũng phải điền
        if o["type"] in ("text", "number", "") and o["name"] and o["name"] not in du and re.search(r"port|cong|cổng", o["name"] + " " + o["nhan"][-32:], re.I):
            du[o["name"]] = "{trong}" if re.search(r"local|int|trong|lan|private", o["name"] + " " + o["nhan"][-32:], re.I) else "{port}"
    o_ten = _o(dict(fm, o=[o for o in fm["o"] if o["name"] not in du]), r"name|ten|tên|service|desc|application")
    if o_ten:
        du[o_ten["name"]] = "{ten}"
    for o in fm["o"]:
        if o["type"] == "select" and o["name"]:
            if len(o["opts"]) >= 4 and all(str(v).strip().isdigit() for v in o["opts"]) and re.search(r"index|idx|rule|stt|entry", o["name"] + " " + o["nhan"][-25:], re.I):
                du[o["name"]] = "{so}"
                continue
            net = next((v for v, c in zip(o["opts"], o["chu"]) if "INTERNET" in c.upper()), None)      # nhiều đường WAN: luật phải gắn vào đường Internet, không phải TR069
            du[o["name"]] = next((v for v in o["opts"] if v and v.upper() == "TCP"), net if net is not None else (o["opts"] or [""])[0] or "")
        if o["type"] == "checkbox" and o["name"] and re.search(r"enable|bat|bật|status|state|active", o["name"] + o["nhan"], re.I):
            du[o["name"]] = o["value"] or "1"
    tt.hs["them_nat"] = [{"lam": "post" if fm["method"] == "post" else "get", "duong": urlparse(urljoin(goc + trang_nat, fm["action"] or trang_nat)).path,
                          "du_lieu": du, "an_tu": trang_nat}]
    tt.hs["doc_nat"] = {"duong": trang_nat}
    tt.hs.pop("kiem_dang_nhap", None)
    log(f"   ✔ Thấy trang mở port «{trang_nat}» (ô {', '.join(du)}) — thêm luật xong sẽ đọc lại bảng rồi mới lưu cách làm")
    return tt, "", ""


# Trang có mật khẩu của khách (PPPoE, WiFi, tài khoản quản trị, TR-069, VoIP): KHÔNG mở, KHÔNG lưu khi thu mẫu
RIENG_TU = re.compile(r"wan|wlan|wifi|wi-fi|wireless|pppoe|passw|tr069|tr-069|cwmp|voip|voice|(?<![a-z])sip(?![a-z])|backup", re.I)
_rieng = lambda x: bool(RIENG_TU.search(x)) and not KHOA_NAT.search(x)


def _che_o(t):
    """Xoá giá trị của mọi ô mật khẩu / khoá trong trang trước khi lưu mẫu."""
    t = re.sub(r"(<input[^>]*type\s*=\s*[\"']?password[^>]*value\s*=\s*[\"'])[^\"']*", r"\1***", t, flags=re.I)
    t = re.sub(r"(<input[^>]*value\s*=\s*[\"'])[^\"']*([\"'][^>]*type\s*=\s*[\"']?password)", r"\1***\2", t, flags=re.I)
    return re.sub(r"((?:passw\w*|psk|wpakey|secret)\s*[=:]\s*[\"'])[^\"']{1,80}", r"\1***", t, flags=re.I)


def thu_trang(gw, ds_khoa, ghi):
    """Thu mẫu modem kiểu trang HTML: đăng nhập MỘT lần bằng khoá đã lưu rồi chỉ ĐỌC các trang đi tới được (không mở đăng xuất / khởi động lại / lệnh),
    ghi(tên, nội dung đã che mật khẩu). Để có mẫu thật trang mở port khi app chưa tự thêm luật được. Trả số trang đã lưu."""
    goc = gw if gw.startswith("http") else f"http://{gw}"
    nk = []
    t, _ = vao(gw, ds_khoa[:1], nk.append)
    if t is None:
        ghi("do_trang_nhat_ky.txt", "\n".join(_che(x, ds_khoa[0][1]) if ds_khoa else x for x in nk))
        return 0
    u, pw = t.user, t.pw
    che = lambda x: _che(x, pw).replace(base64.b64encode(f"uid ={u}; psw={pw}".encode()).decode(), "***")
    dn = {str(b.get("duong")) for b in t.hs.get("dang_nhap", [])} | {str(b.get("an_tu")) for b in t.hs.get("dang_nhap", [])}
    da, hang, n = set(), [t.sau_dn, t.hs.get("doc_nat", {}).get("duong") or "/", "/"], 0
    try:
        while hang and len(da) < TRANG_TOI_DA:
            d = hang.pop(0)
            if d in da or d in dn or NGUY_HIEM.search(d) or HANH_DONG.search(d) or _rieng(d):
                continue
            da.add(d)
            try:
                r = t.s.get(urljoin(goc, d), timeout=CHO)
            except requests.RequestException:
                continue
            tr = _chu(r)
            if d == t.sau_dn or KHOA_NAT.search(d) or len(da) <= 4:      # chỉ LƯU trang khung / thực đơn đầu và trang mở port; trang khác chỉ đi qua để tìm đường
                ghi("dn_" + re.sub(r"\W+", "_", d).strip("_")[:60] + ".txt", f"{r.status_code}\n\n{che(_che_o(tr))}")
                n += 1
            for lk, chu in _doc(tr).links:
                u2 = urlparse(urljoin(r.url, lk))
                if u2.netloc == urlparse(goc).netloc and not NGUY_HIEM.search(lk + " " + chu) and not _rieng(lk + " " + chu) and not HANH_DONG.search(u2.path) and re.search(r"\.(asp|htm|html|cgi|php|js)$|/$", u2.path):
                    (hang.insert(0, u2.path) if KHOA_NAT.search(lk + " " + chu) else hang.append(u2.path))
    finally:
        ghi("do_trang_nhat_ky.txt", "\n".join(che(x) for x in nk))
    return n


def _che(t, pw):
    t = (t or "")[:6000]
    return t.replace(pw, "{pw}") if pw else t


def ai_tim(gw, ds_khoa, log):
    """AI điều khiển từng bước (máy chủ AI_URL giữ khoá). Trả (ThaoTac | None, loại, lý do)."""
    if not AI_URL or not ds_khoa:
        return None, "chua_biet", "chưa bật AI"
    goc = gw if gw.startswith("http") else f"http://{gw}"
    u, pw, nhan = ds_khoa[0]
    s = requests.Session()
    try:
        r = s.get(goc + "/", timeout=CHO)
        trang, duong = _chu(r), "/"
    except requests.RequestException as e:
        return None, "chua_biet", f"không mở được trang modem ({type(e).__name__})"
    ten = _ten_khop(trang) or urlparse(goc).hostname
    lich_su, dn, nat, doc = [], [], [], None
    log(f"   · nhờ AI đọc trang modem «{ten}» (mật khẩu được che trước khi gửi)")
    for _ in range(AI_BUOC_TOI_DA):
        try:
            b = requests.post(AI_URL, json={"muc_tieu": "dang_nhap_roi_tim_cach_mo_port", "trang": _che(trang, pw), "duong": duong,
                                            "lich_su": lich_su, "cho_giu": list(CHO_GIU)}, timeout=60).json()
        except (requests.RequestException, ValueError) as e:
            return None, "chua_biet", f"máy chủ AI không trả lời ({type(e).__name__})"
        if not isinstance(b, dict):
            return None, "chua_biet", "AI trả lời sai dạng"
        if b.get("lam") == "xong":
            doc = b.get("doc_nat")
            break
        if b.get("lam") == "bo":
            return None, "chua_biet", "AI không tìm được cách mở port trên modem này"
        if not _buoc_hop_le(b):
            log(f"   ✖ AI trả bước không nằm trong bộ bước cho phép → bỏ, không chạy: {str(b)[:80]}")
            return None, "chua_biet", "AI trả bước không cho phép"
        if b.get("muc") == "them_nat":      # bước thêm luật: ghi lại, CHƯA chạy (chưa có cổng/IP thật) — chạy khi thêm luật thật
            nat.append({k: v for k, v in b.items() if k != "muc"})
            lich_su.append({"buoc": b, "ket_qua": "đã ghi nhận (chạy khi thêm luật thật)"})
            continue
        if b.get("muc") == "dang_nhap":
            dn.append({k: v for k, v in b.items() if k != "muc"})
        try:
            du = {k: _thay(v, {"user": u, "pw": pw}) for k, v in b.get("du_lieu", {}).items()}
            url = urljoin(goc, b["duong"])
            r = s.post(url, data=du, timeout=CHO) if b["lam"] == "post" else s.get(url, params=du or None, timeout=CHO)
            trang, duong = _chu(r), urlparse(r.url).path
            lich_su.append({"buoc": b, "ket_qua": f"HTTP {r.status_code}"})
        except requests.RequestException as e:
            lich_su.append({"buoc": b, "ket_qua": f"lỗi {type(e).__name__}"})
    if not (dn and nat and isinstance(doc, dict) and isinstance(doc.get("duong"), str) and doc["duong"].startswith("/")):
        return None, "chua_biet", "AI chưa đưa đủ cách đăng nhập + thêm luật + chỗ đọc lại"
    hs = {"ma": "tt_" + re.sub(r"\W+", "_", ten.lower()).strip("_")[:40], "ten": ten, "trinh": "thao_tac", "khop": [ten], "mat_khau_tem": [],
          "nguon": f"AI học từ trang modem ({time.strftime('%d/%m/%Y')})", "dang_nhap": dn, "them_nat": nat, "doc_nat": {"duong": doc["duong"]}}
    if not TB.hop_le(hs)[0]:
        return None, "chua_biet", "cách làm AI đưa ra không hợp lệ"
    for u2, p2, n2 in ds_khoa[:2]:
        t = ThaoTac(gw, hs, u2, p2, luu_khi_dat=True)
        if t.dang_nhap():
            log(f"   ✔ AI tìm ra cách đăng nhập modem «{ten}» — vào được bằng {n2}")
            return t, "", ""
    return None, "sai", "sai user hoặc mật khẩu"


def vao(gw, ds_khoa, log):
    """Bậc 1 → 3 cho modem các trình có sẵn không nhận ra. Trả (đối tượng modem | None, loại '' / 'sai' / 'chua_biet')."""
    goc = gw if gw.startswith("http") else f"http://{gw}"
    try:
        trang = _chu(requests.get(goc + "/", timeout=CHO))
    except requests.RequestException:
        return None, "chua_biet"
    try:
        trang = _trang_dau(requests.Session(), goc)[1]      # trang gốc chỉ chuyển tiếp thì nhận diện theo trang đăng nhập thật
    except requests.RequestException:
        pass
    hs = TB.nhan_dien("thao_tac", trang)
    if hs:
        ds = ds_khoa[:2] + [(a, b, "mật khẩu trên tem modem (xuất xưởng)") for a, b in hs.get("mat_khau_tem", [])][:1]
        for u, pw, nhan in ds:
            con = CON_LAN.search(trang)
            if con and int(con.group(1)) <= 1:      # modem đếm số lần thử: chừa lại lần cuối cho người, không để app làm khoá modem
                log(f"   ✖ Modem «{hs['ten']}» " + ("đang khoá đăng nhập" if con.group(1) == "0" else "chỉ còn 1 lần thử đăng nhập trước khi khoá") + " → app không thử; nhập đúng user / mật khẩu modem của điểm rồi cài lại")
                return None, "khoa" if u == ds[0][0] and pw == ds[0][1] else "sai"
            t = ThaoTac(gw, hs, u, pw)
            if t.dang_nhap():
                log(f"   ✔ Đăng nhập modem «{hs['ten']}» theo hồ sơ ({hs.get('nguon', '')}) bằng {nhan}")
                return t, ""
            try:
                trang = _trang_dau(requests.Session(), goc)[1]
            except requests.RequestException:
                break
        log(f"   ✖ Modem «{hs['ten']}» (theo hồ sơ): không nhận các khoá đã thử")
        return None, "sai"
    t, loai, ly_do = do_tim(gw, ds_khoa, log)
    if t or loai in ("sai", "khoa"):
        return t, loai
    log(f"   · dò trang: {ly_do}")
    t, loai2, ly_do2 = ai_tim(gw, ds_khoa, log)
    if not t and AI_URL:
        log(f"   · AI: {ly_do2}")
    return t, (loai2 if (t or loai2 == "sai") else "chua_biet")
