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


def _da_vao(s, goc, duong):
    try:
        r = s.get(urljoin(goc, duong or "/"), timeout=CHO)
    except requests.RequestException:
        return False
    return r.status_code < 400 and not O_MK.search(r.text)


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
    return set(b) <= {"lam", "duong", "du_lieu", "an_tu", "muc"}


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
        u = urljoin(self.goc, _thay(b["duong"], gt))
        return self.s.post(u, data=du, timeout=CHO) if b["lam"] == "post" else self.s.get(u, params=du or None, timeout=CHO)

    def dang_nhap(self):
        gt = {"user": self.user, "pw": self.pw}
        self.sau_dn = "/"
        try:
            for b in self.hs.get("dang_nhap", []):
                r = self._chay(b, gt)
                self.sau_dn = urlparse(r.url).path or "/"      # trang modem đưa tới sau đăng nhập (nơi bắt đầu đi tìm menu)
        except requests.RequestException:
            return False
        return _da_vao(self.s, self.goc, self.hs.get("kiem_dang_nhap") or self.hs.get("doc_nat", {}).get("duong", "/"))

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
        r0 = s.get(goc + "/", timeout=CHO)
    except requests.RequestException as e:
        return None, "chua_biet", f"không mở được trang modem ({type(e).__name__})"
    trang0 = _chu(r0)
    p0 = _doc(trang0)
    fm_dn = next((f for f in p0.forms if any(o["type"] == "password" for o in f["o"])), None)
    if not fm_dn:
        return None, "chua_biet", "trang modem không có ô mật khẩu kiểu form (có thể chỉ chạy JavaScript)"
    o_mk = next(o for o in fm_dn["o"] if o["type"] == "password")
    o_u = next((o for o in fm_dn["o"] if o["type"] in ("text", "email", "") and o["name"]), None)
    duong_dn = urlparse(urljoin(r0.url, fm_dn["action"] or r0.url)).path or "/"
    buoc_dn = {"lam": "post" if fm_dn["method"] == "post" else "get", "duong": duong_dn, "an_tu": "/",
               "du_lieu": {**({o_u["name"]: "{user}"} if o_u else {}), o_mk["name"]: "{pw}"}}
    ten = _ten_khop(trang0) or urlparse(goc).hostname
    hs = {"ma": "tt_" + re.sub(r"\W+", "_", ten.lower()).strip("_")[:40], "ten": ten, "trinh": "thao_tac", "khop": [ten], "mat_khau_tem": [],
          "nguon": f"app tự học từ trang modem ({time.strftime('%d/%m/%Y')})", "dang_nhap": [buoc_dn]}
    log(f"   · dò trang modem «{ten}»: thấy ô đăng nhập ({duong_dn})")
    tt = None
    for u, pw, nhan in ds_khoa[:2]:
        t = ThaoTac(gw, dict(hs, kiem_dang_nhap="/"), u, pw, luu_khi_dat=True)
        if t.dang_nhap():
            tt = t
            log(f"   ✔ Đăng nhập modem «{ten}» bằng user «{u}» và {nhan}")
            break
        log(f"   · modem «{ten}» không nhận {nhan}")
    if not tt:
        return None, "sai", "sai user hoặc mật khẩu"
    # đi theo liên kết tìm form NAT
    da, hang, ung = set(), [tt.sau_dn, "/"], []
    while hang and len(da) < TRANG_TOI_DA:
        d = hang.pop(0)
        if d in da or NGUY_HIEM.search(d):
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
            if u2.netloc != urlparse(goc).netloc or NGUY_HIEM.search(lk + " " + chu) or HANH_DONG.search(u2.path):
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
    hs = TB.nhan_dien("thao_tac", trang)
    if hs:
        ds = ds_khoa[:2] + [(a, b, "mật khẩu trên tem modem (xuất xưởng)") for a, b in hs.get("mat_khau_tem", [])][:1]
        for u, pw, nhan in ds:
            t = ThaoTac(gw, hs, u, pw)
            if t.dang_nhap():
                log(f"   ✔ Đăng nhập modem «{hs['ten']}» theo hồ sơ ({hs.get('nguon', '')}) bằng {nhan}")
                return t, ""
        log(f"   ✖ Modem «{hs['ten']}» (theo hồ sơ): không nhận các khoá đã thử")
        return None, "sai"
    t, loai, ly_do = do_tim(gw, ds_khoa, log)
    if t or loai == "sai":
        return t, loai
    log(f"   · dò trang: {ly_do}")
    t, loai2, ly_do2 = ai_tim(gw, ds_khoa, log)
    if not t and AI_URL:
        log(f"   · AI: {ly_do2}")
    return t, (loai2 if (t or loai2 == "sai") else "chua_biet")
