"""Điều khiển modem qua trang quản trị web — có 2 trình: Bcm (iGate VNPT nền Broadcom) và Owrt (VNPT AX3000 GPON ONT nền OpenWrt/LuCI, qua ubus).
Trình Bcm cho modem iGate VNPT (GW020-H / GW040-H / GW240-H…),
giao diện "Advanced Setup → NAT → Virtual Servers" = nền firmware Broadcom CPE:
  - đăng nhập HTTP Basic; mỗi trang cấu hình nhúng `sessionKey` phải gửi kèm lệnh
  - mở port:      scvrtsrv.cmd?action=add&srvName=&dstWanIf=&srvAddr=&proto=1,&eStart=&eEnd=&iStart=&iEnd=&sessionKey=
  - đổi mật khẩu: password.cgi?inUserName=&inPassword=&inOrgPassword=&sessionKey=
  - khởi động lại: rebootinfo.cgi?sessionKey=
NGUYÊN TẮC AN TOÀN: chỉ ra lệnh khi trang của modem ĐÚNG dấu hiệu nền này; việc nào cũng kiểm lại kết quả; không đúng kiểu thì đứng yên
(app vẫn mở port bằng UPnP như cũ). Chưa có modem thật để kiểm — lần chạy đầu ở hiện trường app tự thu mẫu nếu modem khác kiểu."""
import json
import re
import time
import requests

MAT_KHAU_XUAT_XUONG = [("admin", "admin")]      # thử tối đa vài cặp để không làm modem khoá đăng nhập


def _goc(host, port, https=False):
    """Địa chỉ gốc trang modem. https=True: cửa từ xa trỏ thẳng vào cổng https của modem (chứng chỉ tự ký)."""
    gt, mac_dinh = ("https", 443) if https else ("http", 80)
    return f"{gt}://{host}" if int(port) == mac_dinh else f"{gt}://{host}:{port}"


def _cong_cua(goc):
    """Cổng mà trang quản trị modem đang thật sự phục vụ (sau khi modem tự chuyển http → https nếu có)."""
    m = re.match(r"(https?)://[^/:]+(?::(\d+))?", goc)
    return int(m.group(2)) if m and m.group(2) else (443 if m and m.group(1) == "https" else 80)


class Bcm:
    kieu = "bcm"

    def __init__(self, host, user, pw, port=80, cho=8, https=False):
        self.goc = _goc(host, port, https)
        self.user, self.pw, self.cho = user or "admin", pw or "", cho

    def cong_web(self):
        return _cong_cua(self.goc)

    def _lay(self, duong, pw=None):
        return requests.get(f"{self.goc}/{duong}", auth=(self.user, self.pw if pw is None else pw), timeout=self.cho)

    def vao_duoc(self, pw=None):
        """Đăng nhập được và ĐÚNG kiểu modem này (trang mở port có sessionKey / lệnh scvrtsrv)."""
        try:
            r = self._lay("scvrtsrv.html", pw)
            return r.status_code == 200 and ("sessionKey" in r.text or "scvrtsrv" in r.text)
        except requests.RequestException:
            return False

    def _khoa(self, trang):
        t = self._lay(trang).text
        m = re.search(r"sessionKey\s*=\s*'?\"?(\d+)", t)
        if not m:
            raise RuntimeError(f"trang {trang} của modem không có sessionKey — modem khác kiểu")
        return m.group(1), t

    def cong_wan(self, t):
        ds = re.findall(r"<option[^>]*value=['\"]([^'\"]+)['\"]", t)
        ds = [x for x in ds if re.match(r"(ppp|ipoe|veip|eth|atm|ptm|epon|gpon|wan)", x, re.I)]
        return ds[0] if ds else ""

    def luat(self):
        """[(cổng ngoài, IP trong)] các luật mở port đang có."""
        t = self._lay("scvrtsrv.html").text
        out = []
        for hang in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S | re.I):
            o = [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", hang, re.S | re.I)]
            ip = next((x for x in o if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", x)), "")
            so = [int(x) for x in o if x.isdigit()]
            if ip and so:
                out.append((so[0], ip))
        return out

    def them_nat(self, ten, port, ip, port_trong=None):
        """port_trong: cổng của máy trong mạng (mặc định = cổng ngoài). Khác cổng ngoài khi mở cửa vào chính trang modem."""
        trong = int(port_trong or port)
        if (int(port), ip) in self.luat():
            return True, f"modem đã có luật {port} → {ip}"
        k, t = self._khoa("scvrtsrv.html")
        r = self._lay("scvrtsrv.cmd?action=add&srvName=" + requests.utils.quote(ten) + f"&dstWanIf={self.cong_wan(t)}&srvAddr={ip}"
                      f"&proto=1,&eStart={port},&eEnd={port},&iStart={trong},&iEnd={trong},&sessionKey={k}")
        ok = (int(port), ip) in self.luat()
        return ok, (f"đã thêm luật mở port {port} → {ip}" if ok else f"modem không nhận luật {port} → {ip} (mã {r.status_code})")

    def doi_mat_khau(self, moi):
        """Đổi mật khẩu quản trị rồi KIỂM: mật khẩu mới vào được mới báo xong."""
        k, _ = self._khoa("password.html")
        self._lay("password.cgi?inUserName=" + requests.utils.quote(self.user) + "&inPassword=" + requests.utils.quote(moi)
                  + "&inOrgPassword=" + requests.utils.quote(self.pw) + f"&sessionKey={k}")
        if self.vao_duoc(moi):
            self.pw = moi
            return True, "đã đổi mật khẩu modem sang mật khẩu của hệ thống (đã đăng nhập thử bằng mật khẩu mới)"
        if self.vao_duoc():
            return False, "modem không nhận lệnh đổi mật khẩu — mật khẩu cũ vẫn dùng được, chưa đổi gì"
        return False, "ĐÃ GỬI lệnh đổi mật khẩu nhưng cả mật khẩu cũ lẫn mới đều chưa vào được — thử lại sau 1 phút; vẫn không được thì reset modem"

    def khoi_dong(self):
        k, _ = self._khoa("resetrouter.html")
        self._lay(f"rebootinfo.cgi?sessionKey={k}")
        return True, "đã gửi lệnh khởi động lại modem — chờ khoảng 2 phút"


class Owrt:
    """Modem nền OpenWrt / LuCI — vd VNPT "AX3000 Wireless Dual-Band GPON ONT" (mẫu điểm 4 Tà Lài mở rộng, 25/11/2026:
    trang chủ là trang Login riêng của VNPT, phía sau có /cgi-bin/luci và /ubus/).
    Điều khiển qua ubus JSON-RPC chuẩn OpenWrt: session.login → uci (firewall, kiểu 'redirect' = mở port).
    AN TOÀN: chỉ thêm luật khi tường lửa của modem ĐÚNG kiểu OpenWrt (có vùng wan + lan); thêm xong đọc lại để kiểm;
    không đổi mật khẩu, không đụng cấu hình khác. CHƯA kiểm trên modem thật — bước nào không qua thì báo rõ bước đó."""

    kieu = "owrt"

    def __init__(self, host, user, pw, port=80, cho=8, https=False):
        self.goc = _goc(host, port, https)
        self.user, self.pw, self.cho = user or "admin", pw or "", cho
        self.sid, self.buoc = "", ""      # buoc: câu mô tả chỗ đang kẹt (ghi nhật ký)
        # Mẫu thật 25/11: modem tự chuyển http → https (cổng 443) với chứng chỉ TỰ KÝ → phải bỏ kiểm chứng chỉ (thiết bị trong mạng LAN)
        self.s = requests.Session()
        self.s.verify = False
        try:
            requests.packages.urllib3.disable_warnings()
        except Exception:
            pass

    def nhan_ra(self):
        try:
            r = self.s.get(f"{self.goc}/cgi-bin/luci", timeout=self.cho)      # theo chuyển hướng sang https
            self.trang = r.text[:6000]
            # 18/12 mẫu iGate GW040-HS: /cgi-bin/luci trả 404 "The requested URL /cgi-bin/luci was not found" → có chữ luci nhưng KHÔNG phải LuCI
            la = "x-luci-login-required" in {k.lower() for k in r.headers} or (r.status_code != 404 and "luci" in r.text[:3000].lower())
            if la:
                m = re.match(r"(https?://[^/]+)", r.url)
                if m:
                    self.goc = m.group(1)      # từ đây gọi thẳng địa chỉ modem thật sự trả lời (https)
            return la
        except requests.RequestException:
            return False

    def _ubus(self, doi_tuong, lenh, ts=None, sid=None):
        """Trả (mã ubus: 0 = đạt, dữ liệu). Mã -1 = modem không trả lời kiểu ubus."""
        than = {"jsonrpc": "2.0", "id": 1, "method": "call", "params": [sid or self.sid or "0" * 32, doi_tuong, lenh, ts or {}]}
        for duong in ("/ubus/", "/ubus", "/cgi-bin/luci/admin/ubus"):
            try:
                r = self.s.post(self.goc + duong, json=than, timeout=self.cho)
                j = r.json()
            except (requests.RequestException, ValueError):
                continue
            if isinstance(j, dict) and "error" in j:
                return int((j["error"] or {}).get("code", -2)), j["error"]
            kq = j.get("result") if isinstance(j, dict) else None
            if isinstance(kq, list) and kq:
                return int(kq[0]), (kq[1] if len(kq) > 1 else {})
        return -1, None

    def dang_nhap(self, pw=None):
        pw = self.pw if pw is None else pw
        ung = []
        for u in (self.user, "admin", "root"):
            if u and u not in ung:
                ung.append(u)
        for u in ung:      # 1) đăng nhập thẳng ubus
            ma, d = self._ubus("session", "login", {"username": u, "password": pw, "timeout": 600}, sid="0" * 32)
            if ma == 0 and isinstance(d, dict) and d.get("ubus_rpc_session"):
                self.sid, self.user = d["ubus_rpc_session"], u
                return True
            if ma == -1:
                break
        for u in ung:      # 2) đăng nhập form LuCI → cookie sysauth chính là mã phiên ubus
            try:
                r = self.s.post(f"{self.goc}/cgi-bin/luci", data={"luci_username": u, "luci_password": pw}, timeout=self.cho, allow_redirects=False)
            except requests.RequestException:
                break
            ck = next((v for k, v in r.cookies.items() if k.startswith("sysauth")), "")
            if ck:
                self.sid, self.user = ck, u
                return True
        self.buoc = "modem kiểu OpenWrt/LuCI nhưng không nhận user/pass modem đã lưu (hoặc cách đăng nhập khác chuẩn)"
        return False

    def vao_duoc(self, pw=None):
        return self.nhan_ra() and self.dang_nhap(pw)

    def cong_web(self):
        return _cong_cua(self.goc)

    def tuong_lua(self):
        ma, d = self._ubus("uci", "get", {"config": "firewall"})
        if ma != 0 or not isinstance(d, dict):
            raise RuntimeError(f"tài khoản modem không được đọc cấu hình tường lửa (mã {ma})")
        return d.get("values") or {}

    def luat(self):
        out = []
        for v in self.tuong_lua().values():
            if v.get(".type") == "redirect" and str(v.get("enabled", "1")) != "0":
                try:
                    out.append((int(str(v.get("src_dport", "0")).split("-")[0].split(":")[0]), str(v.get("dest_ip", ""))))
                except ValueError:
                    pass
        return out

    def them_nat(self, ten, port, ip, port_trong=None):
        fw = self.tuong_lua()
        vung = {str(v.get("name")) for v in fw.values() if v.get(".type") == "zone"}
        if not {"wan", "lan"} <= vung:
            return False, f"tường lửa modem không theo kiểu OpenWrt chuẩn (vùng có: {', '.join(sorted(vung)) or 'không có'}) → chưa mở port tự động được"
        co = self.luat()
        if (int(port), ip) in co:
            return True, f"modem đã có luật {port} → {ip}"
        if any(p == int(port) for p, _ in co):
            return False, f"port {port} trên modem đang trỏ về IP khác — kiểm tra lại bằng tay, app không ghi đè"
        ma, d = self._ubus("uci", "add", {"config": "firewall", "type": "redirect", "values": {
            "name": "camlink_" + re.sub(r"[^A-Za-z0-9_]", "_", ten), "target": "DNAT", "src": "wan", "dest": "lan", "proto": "tcp",
            "src_dport": str(port), "dest_ip": ip, "dest_port": str(port_trong or port)}})
        if ma != 0:
            return False, f"modem không cho thêm luật mở port (mã {ma}) — tài khoản không đủ quyền"
        ma, _ = self._ubus("uci", "commit", {"config": "firewall"})
        if ma != 0:
            return False, f"modem không lưu được luật mở port (mã {ma})"
        ok = (int(port), ip) in self.luat()
        return ok, (f"đã thêm luật mở port {port} → {ip}" if ok else f"đã gửi luật {port} → {ip} nhưng đọc lại không thấy")


class VnptLuci:
    """Modem VNPT "AX3000 Wireless Dual-Band GPON ONT" — giao diện riêng của VNPT chạy trên /cgi-bin/luci/ (HTTPS, chứng chỉ tự ký).
    ĐỌC TỪ MẪU THẬT 25/11/2026 (login.js + jquery.min.js của chính modem ở Tà Lài mở rộng):
      - mọi lệnh: POST /cgi-bin/luci/<tên>, thân dạng chữ thô "khoá=giá trị&…" (không mã hoá %), trả JSON
      - đăng nhập: login.cmd, thân "user=<user>&pass=<pass>" (dấu & đầu tiên trong pass đổi thành ký tự 0x7F)
                   → {"status": "OK", "sessionKey": …, "firstlog": "0"|"1", "numberLogin", "timeoutLogin"}
      - các lệnh sau kèm "sessionKey=<khoá>"; đăng xuất: logout.cmd "status=user want to logout&user=…&sessionKey=…"
      - modem KHOÁ đăng nhập 3 phút sau 3 lần sai; một tài khoản chỉ đăng nhập được ở MỘT nơi ("user exist")
    → mỗi lượt chỉ thử đăng nhập MỘT lần, xong việc luôn đăng xuất.
    Trang mở port là nat.html ("NAT Forwarding" → Virtual Server): lệnh natvirtualserver.json, xem chú thích ở hàm them_nat."""

    kieu = "vnpt_ax3000"

    def __init__(self, host, user, pw, port=80, cho=10, https=False):
        self.goc = _goc(host, port, https)
        self.user, self.pw, self.cho = user or "admin", pw or "", cho
        self.key, self.buoc, self.lan_dau = "", "", False
        self.s = requests.Session()
        self.s.verify = False
        try:
            requests.packages.urllib3.disable_warnings()
        except Exception:
            pass

    def nhan_ra(self):
        try:
            r = self.s.get(self.goc + "/", timeout=self.cho)
        except requests.RequestException:
            return False
        t = r.text[:6000]
        self.trang = t
        la = "login.js" in t and ("GPON ONT" in t or "vnpt" in t.lower())
        if la:
            m = re.match(r"(https?://[^/]+)", r.url)
            if m:
                self.goc = m.group(1)
        return la

    def _post(self, ten, than=""):
        r = self.s.post(f"{self.goc}/cgi-bin/luci/{ten}", data=than.encode("latin-1", "replace"), timeout=self.cho,
                        headers={"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "Referer": self.goc + "/"})
        t = re.sub(r"[\x00-\x19]+", "", r.text).replace(",}", "}")
        try:
            j = json.loads(t)
            if isinstance(j, str):      # mẫu thật: modem có lệnh trả JSON bọc trong một chuỗi
                try:
                    j = json.loads(j)
                except ValueError:
                    pass
            return j, r.text
        except ValueError:
            return None, r.text

    def dang_nhap(self):
        """MỘT lần thử. True nếu vào được. Hỏng thì self.loai: 'mang' | 'la' | 'noi_khac' | 'quyen' | 'sai'; self.khoa_giay: modem đang khoá bao lâu."""
        self.loai, self.khoa_giay = "", 0
        try:
            j, tho = self._post("login.cmd", f"user={self.user}&pass={self.pw.replace('&', chr(0x7F), 1)}")
        except requests.RequestException as e:
            self.loai, self.buoc = "mang", f"modem không trả lời lệnh đăng nhập ({str(e)[:60]})"
            return False
        if not isinstance(j, dict):
            self.loai, self.buoc = "la", f"modem trả lời lạ khi đăng nhập: {tho[:80]}"
            return False
        st = str(j.get("status", ""))
        if st == "OK" and j.get("sessionKey"):
            self.key, self.lan_dau = str(j["sessionKey"]), str(j.get("firstlog")) == "1"
            return True
        if st == "user exist":
            self.loai = "noi_khac"
            self.buoc = "tài khoản modem này đang đăng nhập ở nơi khác (trình duyệt trên điện thoại / máy tính) → đăng xuất trang modem ở đó rồi cài lại"
        elif "permission" in st:
            self.loai = "quyen"
            self.buoc = f"modem không cho tài khoản «{self.user}» đăng nhập ({st})"
        else:
            self.loai = "sai"
            sai, khoa = str(j.get("numberLogin", "")), str(j.get("timeoutLogin", ""))
            try:
                self.khoa_giay = max(0, int(float(khoa or 0)))
            except ValueError:
                self.khoa_giay = 0
            self.buoc = (f"modem không nhận user «{self.user}» / mật khẩu modem đã lưu (trả lời: {st or '?'}"
                         + (f"; đã sai {sai}/3 lần" if sai and sai != "0" else "") + (f"; đang khoá {khoa} giây" if khoa and khoa not in ("0", "") else "")
                         + ") → nhập đúng user/pass modem; sai 3 lần modem khoá 3 phút")
        return False

    def vao_duoc(self, pw=None):
        return self.nhan_ra() and self.dang_nhap()

    def cong_web(self):
        return _cong_cua(self.goc)

    def dang_xuat(self):
        if not self.key:
            return
        try:
            self._post("logout.cmd", f"status=user want to logout&user={self.user}&sessionKey={self.key}")
        except Exception:
            pass
        self.key = ""

    def hoi(self, ten, them=""):
        return self._post(ten, "sessionKey=" + self.key + (("&" + them) if them else ""))

    def lay(self, trang):
        return self.s.get(f"{self.goc}/{trang}", timeout=self.cho, headers={"Referer": self.goc + "/home.html"})

    # ---- NAT Forwarding → Virtual Server (đọc từ nat.js của chính modem, mẫu thật 25/11/2026 11:09):
    #   xem:  natvirtualserver.json  "sessionKey=K&action=get" → {"enblNat", "scVrtSrv": ["tên|cổng ngoài đầu|cổng ngoài cuối|giao thức|cổng trong đầu|cổng trong cuối|IP máy trong|WAN", …],
    #                                                             "wanInterfaceInfoRoute": "tên/giao_diện|…", "glbEntryCt"}
    #   thêm: natvirtualserver.json  "sessionKey=K&action=add&serviceName=<tên>&dstWanIf=<giao_diện>&srvAddr=<IP>&proto=1,&eStart=<p>,&eEnd=<p>,&iStart=<p>,&iEnd=<p>,"   (proto 1 = TCP)
    def _bang_nat(self):
        j, tho = self.hoi("natvirtualserver.json", "action=get")
        if isinstance(j, str):      # modem có lúc trả JSON bọc trong chuỗi
            try:
                j = json.loads(j)
            except ValueError:
                j = None
        if not isinstance(j, dict):
            raise RuntimeError(f"modem không trả bảng mở port ({tho[:60]})")
        return j

    @staticmethod
    def _tach(j):
        """[(cổng ngoài đầu, cổng ngoài cuối, IP máy trong)] từ bảng của modem."""
        out = []
        for d in j.get("scVrtSrv") or []:
            o = str(d).split("|")
            try:
                out.append((int(o[1]), int(o[2]), o[6]))
            except (IndexError, ValueError):
                pass
        return out

    def luat(self):
        return [(a, ip) for a, b, ip in self._tach(self._bang_nat())]

    def them_nat(self, ten, port, ip, port_trong=None):
        """port_trong: cổng của máy trong mạng (mặc định = cổng ngoài). Khác cổng ngoài khi mở cửa vào chính trang modem."""
        port = int(port)
        trong = int(port_trong or port)
        j = self._bang_nat()
        if str(j.get("enblNat", "1")) != "1":
            return False, "modem đang tắt NAT (đường WAN không phải kiểu định tuyến) → không mở port được trên modem này"
        co = self._tach(j)
        if any(a <= port <= b and x == ip for a, b, x in co):
            return True, f"modem đã có luật {port} → {ip}"
        if any(f"|{port}|" in str(d) and ip in str(d) for d in (j.get("scVrtSrv") or [])):
            return True, f"modem đã có luật {port} → {ip}"
        if any(a <= port <= b for a, b, x in co):
            khac = next(x for a, b, x in co if a <= port <= b)
            return False, f"port {port} trên modem đang trỏ về {khac} (không phải {ip}) → app không ghi đè; xoá luật cũ trên modem nếu nó sai"
        try:
            if int(j.get("glbEntryCt") or 0) >= 32:
                return False, "modem đã đủ 32 luật mở port, không thêm được"
        except ValueError:
            pass
        wan = [x.split("/") for x in str(j.get("wanInterfaceInfoRoute") or "").split("|") if "/" in x]
        if not wan:
            return False, "modem chưa có đường WAN định tuyến để gắn luật mở port (modem chưa lên Internet?)"
        chon = next((w for w in wan if any(k in w[0].lower() for k in ("internet", "pppoe", "ipoe", "hsi"))), wan[-1])      # trang modem mặc định chọn dòng cuối
        ten_sach = re.sub(r"[^A-Za-z0-9_]", "_", ten)[:32] or "camlink"
        j2, tho = self.hoi("natvirtualserver.json", f"action=add&serviceName={ten_sach}&dstWanIf={chon[1]}&srvAddr={ip}"
                                                    f"&proto=1,&eStart={port},&eEnd={port},&iStart={trong},&iEnd={trong},")
        if isinstance(j2, str):
            try:
                j2 = json.loads(j2)
            except ValueError:
                j2 = None
        st = str((j2 or {}).get("status", "")) if isinstance(j2, dict) else ""
        try:
            j3, tho3 = self.hoi("natvirtualserver.json", "action=get")
            ok = isinstance(j3, dict) and any(a <= port <= b and x == ip for a, b, x in self._tach(j3))
            if not ok and st == "OK" and f"|{port}|" in tho3.replace("\\", "") and ip in tho3:
                ok = True      # modem báo OK và bảng có đúng cổng + IP (thứ tự cột khác dự kiến) → tính là đã thêm, không thêm trùng lần sau
        except Exception:
            ok = False
        if ok:
            return True, f"đã thêm luật mở port {port} → {ip} trên modem (WAN {chon[1]})"
        return False, f"modem không nhận luật {port} → {ip} (trả lời: {st or tho[:60] or 'trống'})"


def vao_tu_xa(host, port, user, pw, kieu="", cho=10):
    """SỬA TỪ XA: vào trang quản trị modem qua CỬA đã mở lúc cài (tên miền:port → trang modem). Trả (modem đã đăng nhập, "") hoặc (None, lý do).
    Chỉ thử đăng nhập ĐÚNG MỘT LẦN bằng user/pass modem đã lưu (modem VNPT sai 3 lần khoá 3 phút); xong việc nơi gọi phải đăng xuất.
    Cửa có thể trỏ vào cổng https hoặc http của modem → thử cả hai cách nói chuyện, chưa đăng nhập gì ở bước nhận ra."""
    thu_tu = [k for k in (kieu, "vnpt_ax3000", "owrt", "bcm") if k]
    da = set()
    for k in thu_tu:
        if k in da:
            continue
        da.add(k)
        for https in (True, False):
            try:
                if k == "vnpt_ax3000":
                    m = VnptLuci(host, user, pw, port, cho, https)
                    if not m.nhan_ra():
                        continue
                    return (m, "") if m.dang_nhap() else (None, m.buoc or "modem không cho đăng nhập")
                if k == "owrt":
                    m = Owrt(host, user, pw, port, cho, https)
                    if not m.nhan_ra():
                        continue
                    return (m, "") if m.dang_nhap() else (None, m.buoc or "modem không cho đăng nhập")
                if k == "bcm" and not https:
                    m = Bcm(host, user, pw, port, cho)
                    if m.vao_duoc():
                        return m, ""
                    try:
                        if requests.get(m.goc + "/scvrtsrv.html", timeout=cho).status_code == 401:
                            return None, "modem không nhận user/pass modem đã lưu trong app"
                    except requests.RequestException:
                        pass
            except requests.RequestException:
                continue
    return None, f"port {port} không dẫn tới trang quản trị modem (cửa đã mất, modem mất cấu hình, hoặc nhà mạng chặn)"


# ---------- 2.24.0: ĐỌC danh sách máy đang nối modem (để cài từ xa qua cửa modem biết cam nằm ở IP nào). CHỈ ĐỌC.
# Bcm: trang chuẩn Broadcom dhcpinfo.html / arpview.cmd · Owrt: ubus chuẩn OpenWrt (luci-rpc getDHCPLeases, file /tmp/dhcp.leases).
# VnptLuci: CHƯA có mẫu thật của lệnh này — thử đọc vài tên lệnh cùng họ với natvirtualserver.json rồi tìm cặp IP + MAC trong câu trả lời;
# không đọc được thì trả [] và nơi gọi chuyển sang cho người dùng chọn / nhập IP cam. Cả ba: theo tài liệu, CHƯA thử trên modem thật.
_RE_IP = r"(?<![\d.])((?:10|127|172|192)\.\d{1,3}\.\d{1,3}\.\d{1,3})(?![\d.])"      # 127.x: mạng giả của bộ thử
_RE_MAC = r"(?<![0-9A-Fa-f:])((?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2})(?![0-9A-Fa-f:])"
_KHONG_PHAI_TEN = ("hostname", "ipaddr", "macaddr", "expires", "duid", "name", "active", "yes", "complete", "br0", "eth0", "lan", "hours", "minutes", "seconds")


def tach_may(van_ban):
    """Tìm các máy (IP nội bộ + MAC, kèm tên nếu có) trong một trang / câu trả lời bất kỳ của modem. Trả [{"ip", "mac", "ten"}]."""
    out, da = [], set()
    t = str(van_ban or "")
    khoi = re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S | re.I) or re.split(r"[\n|;]|\}\s*,\s*\{", t)
    for k in khoi:
        ip, mac = re.search(_RE_IP, k), re.search(_RE_MAC, k)
        if not (ip and mac) or ip.group(1) in da:
            continue
        o = [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r"<td[^>]*>(.*?)</td>", k, re.S | re.I)]
        if not o:      # không phải bảng: bỏ IP / MAC ra rồi tách chữ còn lại
            o = re.split(r"[\s,/\"':{}\[\]=|]+", re.sub(_RE_IP, " ", re.sub(_RE_MAC, " ", k)))
        ten = next((x for x in o if x and 3 <= len(x) <= 40 and re.search(r"[A-Za-z]", x) and not re.search(_RE_MAC, x) and not re.search(_RE_IP, x)
                    and "lease" not in x.lower() and x.lower() not in _KHONG_PHAI_TEN), "")
        da.add(ip.group(1))
        out.append({"ip": ip.group(1), "mac": mac.group(1).upper().replace("-", ":"), "ten": ten})
    return out


def lan_cua(m):
    """(IP LAN của modem, mặt nạ) nếu modem cho biết — ('', '') nếu không."""
    try:
        if isinstance(m, VnptLuci):
            j = m._bang_nat()
            return str(j.get("ethIpAddress") or ""), str(j.get("ethSubnetMask") or "")
    except Exception:
        pass
    return "", ""


def ds_may(m):
    """Danh sách máy đang nối modem (chỉ đọc). Không đọc được → []. Không ném lỗi."""
    van = []
    try:
        if isinstance(m, Owrt):
            ma, d = m._ubus("luci-rpc", "getDHCPLeases")
            if ma == 0 and isinstance(d, dict) and d.get("dhcp_leases"):
                return [{"ip": str(x.get("ipaddr", "")), "mac": str(x.get("macaddr", "")).upper(), "ten": str(x.get("hostname") or "")}
                        for x in d["dhcp_leases"] if x.get("ipaddr")]
            ma, d = m._ubus("file", "read", {"path": "/tmp/dhcp.leases"})
            if ma == 0 and isinstance(d, dict):
                van.append(str(d.get("data") or ""))
        elif isinstance(m, Bcm):
            for trang in ("dhcpinfo.html", "arpview.cmd"):
                try:
                    van.append(m._lay(trang).text)
                except requests.RequestException:
                    pass
        elif isinstance(m, VnptLuci):
            for ten in ("dhcpinfo.json", "landevice.json", "arpview.json", "lanhost.json"):
                try:
                    _, tho = m.hoi(ten, "action=get")
                    van.append(str(tho or "").replace("\\", ""))
                except Exception:
                    pass
    except Exception:
        pass
    out, da = [], set()
    lan = lan_cua(m)[0]
    for v in van:
        for x in tach_may(v):
            if x["ip"] not in da and x["ip"] != lan:
                da.add(x["ip"])
                out.append(x)
    return out


def dong(m):
    """Đăng xuất nếu modem có khái niệm đăng xuất (modem VNPT chỉ cho một nơi đăng nhập một lúc)."""
    try:
        if m is not None and hasattr(m, "dang_xuat"):
            m.dang_xuat()
    except Exception:
        pass


KET = {}           # kết quả lượt chuan_bi gần nhất: {"kieu": "vnpt_ax3000"|"owrt"|"bcm"|"", "loai": ""|"sai"|"noi_khac"|"quyen"|"mang"|"la"|"chua_biet"|"khoa"}
DA_THU = []        # nhãn các khoá đã thử ở lượt gần nhất (không chứa mật khẩu) — để báo "đã thử những gì"
CHO_KHOA_TOI_DA = 2      # số lần chịu chờ modem hết khoá trong một lượt cài (mỗi lần ~3 phút)


# 2.16.0 — mật khẩu in trên tem / tên đời modem lấy từ KHO HỒ SƠ THIẾT BỊ (camlink_thietbi): thêm đời mới = thêm dữ liệu, không sửa code.
# CHỈ ghi mật khẩu khi có tem / tài liệu của hãng — KHÔNG đoán (Huan chốt 25/11).
import camlink_thietbi as TB


def _tem(trinh, trang):
    hs = TB.nhan_dien(trinh, trang)
    return hs, [tuple(x) for x in (hs or {}).get("mat_khau_tem", [])]


def _chum(user, pw, them, xuat_xuong=None):
    """[(user, pass, nhãn)] theo thứ tự thử, bỏ trùng, bỏ rỗng."""
    ds, thay = [], set()
    for u, p, nhan in [(user, pw, "mật khẩu modem đã lưu")] + list(them or []) + [(u0, p0, "mật khẩu trên tem modem (xuất xưởng)") for u0, p0 in (xuat_xuong or [])]:
        u = u or user or "admin"
        if p in (None, "") or (u, p) in thay:
            continue
        thay.add((u, p))
        ds.append((u, p, nhan))
    return ds


def _cho_mac_dinh(giay, cau, log):
    con = int(giay)
    while con > 0:
        log(f"   ⏳ {cau} — còn {con} giây")
        time.sleep(min(15, con))
        con -= 15


def _qua_do_trang(gw, ds, log):
    """2.17.0 GĐ2 — không trình có sẵn nào nhận ra: hồ sơ thao tác trong kho → dò trang như người dùng → AI (nếu đã bật)."""
    import camlink_dotrang as DOTRANG
    try:
        t, loai = DOTRANG.vao(gw, ds, log)
    except Exception as e:
        t, loai = None, "chua_biet"
        log(f"   · dò trang modem lỗi: {str(e)[:80]}")
    if t is not None:
        KET.update(kieu="thao_tac", loai="", ten=t.hs.get("ten", ""), ho_so=t.hs.get("ma", ""))
        return t
    KET.update(kieu="thao_tac" if loai in ("sai", "khoa") else "", loai=loai)
    return None


def chuan_bi(gw, user, pw, log=print, yeu=None, them=None, cho=None):
    """Lúc cài điểm: vào trang quản trị modem bằng CHÙM KHOÁ (mật khẩu đã lưu → các mật khẩu dự phòng `them` = [(user, pass, nhãn)]);
    modem còn mật khẩu xuất xưởng thì đổi sang mật khẩu của hệ thống. Trả đối tượng modem đã đăng nhập, hoặc None.
    Thử hết chùm mới được nói "không vào được"; modem khoá đăng nhập thì CHỜ hết khoá rồi thử tiếp (cho(giây, câu) do nơi gọi đưa).
    yeu(user, pw) → True nếu mật khẩu hệ thống còn yếu (khi đó không đổi)."""
    del DA_THU[:]
    KET.clear()
    KET.update(kieu="", loai="chua_biet")
    ds = _chum(user, pw, them)
    cho = cho or (lambda giay, cau: _cho_mac_dinh(giay, cau, log))
    import camlink_dotrang as DOTRANG
    if DOTRANG.la_trang_chuyen(gw):      # 2.35.0 (iGate GW040-HS): trang gốc chỉ chuyển sang trang đăng nhập riêng, modem đếm số lần thử → không thử kiểu Basic / LuCI lên nó
        return _qua_do_trang(gw, ds, log)
    m = Bcm(gw, user, pw)
    if m.vao_duoc():
        log("   ✔ Đăng nhập trang quản trị modem bằng mật khẩu đã lưu")
        KET.update(kieu="bcm", loai="")
        return m
    v = VnptLuci(gw, user, pw)
    if v.nhan_ra():
        hs, tem = _tem("vnpt_luci", v.trang)
        ten = TB.ten_hien(hs) or "VNPT AX3000 / iGate"
        ds_vnpt = _chum(user, pw, them, tem)
        KET.update(kieu="vnpt_ax3000", loai="sai", ten=ten, ho_so=(hs or {}).get("ma", ""))      # modem VNPT AX3000 GPON ONT: sai 3 lần modem khoá 3 phút → thử lần lượt, bị khoá thì chờ rồi thử tiếp
        lan_cho, i, da_sai, thu_lai = 0, 0, 0, False
        while i < len(ds_vnpt):
            u, p, nhan = ds_vnpt[i]
            v.user, v.pw = u, p
            if v.dang_nhap():
                KET["loai"] = ""
                DA_THU.append(nhan + " ✔")
                log(f"   ✔ Đăng nhập modem {ten} bằng user «{u}» và {nhan}" + (" (modem báo đây là lần đăng nhập đầu)" if v.lan_dau else ""))
                if "xuất xưởng" in nhan:
                    log("   ⚠ Modem còn mật khẩu XUẤT XƯỞNG. App chưa có mẫu trang đổi mật khẩu của modem này nên CHƯA tự đổi sang mật khẩu hệ thống "
                        "— vẫn mở port bình thường; đổi mật khẩu modem bằng tay, hoặc bấm 'Thu mẫu thiết bị' gửi Claude.")
                return v
            if v.loai in ("noi_khac", "quyen", "mang", "la"):      # không phải chuyện sai mật khẩu → thử khoá khác cũng vô ích
                KET.update(loai=v.loai, cau=v.buoc)
                DA_THU.append(nhan + " (chưa thử được)")
                log(f"   ✖ Modem {ten}: {v.buoc}.")
                return None
            if v.khoa_giay > 0 and da_sai == 0 and not thu_lai:
                # ngay lần thử ĐẦU modem đã báo đang khoá (ai đó nhập sai trước) → lần thử này chưa chắc được xét: chờ hết khoá rồi thử LẠI đúng khoá này
                lan_cho += 1
                cho(v.khoa_giay + 5, f"modem đang khoá đăng nhập {v.khoa_giay} giây — chờ hết khoá rồi thử {nhan}")
                thu_lai = True
                continue
            thu_lai = False
            da_sai += 1
            DA_THU.append(nhan + " ✖")
            if i + 1 < len(ds_vnpt):
                log(f"   · modem không nhận {nhan} — thử tiếp {ds_vnpt[i + 1][2]}")
                if v.khoa_giay > 0:      # lần sai vừa rồi làm modem khoá → chờ hết khoá mới thử khoá kế
                    if lan_cho >= CHO_KHOA_TOI_DA:
                        con = [n2 for _, _, n2 in ds_vnpt[i + 1:]]
                        log(f"   ✖ Modem {ten} khoá đăng nhập liên tục. Chưa thử được: {', '.join(con)}.")
                        KET["loai"] = "khoa"
                        DA_THU.extend(n2 + " (chưa thử được)" for n2 in con)
                        return None
                    lan_cho += 1
                    cho(v.khoa_giay + 5, f"modem khoá đăng nhập {v.khoa_giay} giây — chờ hết khoá rồi thử {ds_vnpt[i + 1][2]}")
            i += 1
        log(f"   ✖ Modem {ten}: đã thử HẾT {len(ds_vnpt)} khoá ({', '.join(DA_THU)}) đều không vào được "
            "→ Pass modem trong app chưa đúng với modem này: sửa lại cho đúng rồi cài lại.")
        return None
    o = Owrt(gw, user, pw)
    if o.nhan_ra():      # modem nền OpenWrt/LuCI: thử lần lượt tối đa 3 khoá, không đổi mật khẩu
        hs, tem = _tem("owrt", getattr(o, "trang", ""))
        ds_owrt = _chum(user, pw, them, tem)
        KET.update(kieu="owrt", loai="sai", ten=TB.ten_hien(hs) or "OpenWrt / LuCI", ho_so=(hs or {}).get("ma", ""))
        for u, p, nhan in ds_owrt[:3]:
            o.user, o.pw = u, p
            if o.dang_nhap():
                KET["loai"] = ""
                DA_THU.append(nhan + " ✔")
                log(f"   ✔ Đăng nhập modem (kiểu OpenWrt/LuCI) bằng user «{u}» và {nhan}")
                return o
            DA_THU.append(nhan + " ✖")
        log(f"   ✖ Modem kiểu OpenWrt/LuCI: {o.buoc}; đã thử: {', '.join(DA_THU)} → sửa Pass modem trong app cho đúng rồi cài lại.")
        return None
    DA_THU.append("mật khẩu modem đã lưu ✖")
    try:
        la_bcm = requests.get(m.goc + "/scvrtsrv.html", timeout=m.cho).status_code == 401
    except requests.RequestException:
        la_bcm = False
    if la_bcm:           # modem nền Broadcom (hỏi mật khẩu kiểu Basic): thử thêm tối đa 3 khoá dự phòng
        KET.update(kieu="bcm", loai="sai")
        for u, p, nhan in [x for x in ds[1:] if "xuất xưởng" not in x[2]][:2]:
            m1 = Bcm(gw, u, p)
            if m1.vao_duoc():
                KET["loai"] = ""
                DA_THU.append(nhan + " ✔")
                log(f"   ✔ Đăng nhập trang quản trị modem bằng user «{u}» và {nhan}")
                return m1
            DA_THU.append(nhan + " ✖")
    for u0, p0 in [tuple(x) for x in (TB.nhan_dien("bcm", "") or {}).get("mat_khau_tem", [])] or MAT_KHAU_XUAT_XUONG:
        if (u0, p0) == (user, pw):
            continue
        m0 = Bcm(gw, u0, p0)
        if not m0.vao_duoc():
            continue
        KET.update(kieu="bcm", loai="")
        if yeu and yeu(user, pw):
            log("   ⚠ Modem còn mật khẩu xuất xưởng; mật khẩu modem đang lưu trong app còn yếu nên CHƯA đổi — nhập mật khẩu mạnh rồi chạy lại.")
            return m0
        if u0 != user:
            log(f"   ⚠ Modem dùng user «{u0}», app đang lưu «{user}» → giữ user «{u0}», chỉ đổi mật khẩu; sửa User modem trong app cho khớp.")
        try:
            ok, tb = m0.doi_mat_khau(pw)
        except Exception as e:
            ok, tb = False, f"đổi mật khẩu modem lỗi: {str(e)[:80]}"
        log(f"   {'✔' if ok else '✖'} Modem còn mật khẩu xuất xưởng → {tb}")
        DA_THU.append("mật khẩu xuất xưởng ✔")
        return m0
    DA_THU.append("mật khẩu xuất xưởng ✖")
    return _qua_do_trang(gw, ds, log)
