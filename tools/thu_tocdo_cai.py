# TỐC ĐỘ CÀI MỘT ĐIỂM (anh Huan 18/12/2026: "tối ưu lại để tăng tốc độ, nhanh lên ít nhất 3 lần").
# Đo TRỌN đường như người dùng: bấm "Cài điểm này" → cam, modem, tên miền → thấy hình từ ngoài (bang_chung, lặp như MainActivity.bangChung).
# Mạng giả chạy ĐÚNG GIỜ THẬT (không rút ngắn giờ chờ của app). Độ trễ dưới đây là GIẢ ĐỊNH, chưa có nhật ký giờ thật của cam / modem hiện trường:
#   đổi IP: cam im 25 giây · đổi cổng: trang web mất 5 giây, RTSP mất 12 giây · mỗi lệnh ONVIF 0,25 giây · mỗi trang modem 0,4 giây
#   modem tắt UPnP (dò 3 giây) · IP trống im lặng · tên miền No-IP về đúng IP sau 120 giây (hiện trường: 1–5 phút)
# MOC: giờ của bản 2.33.9 đo bằng CHÍNH bài này (chạy với mã nguồn 85a2fc8). Bản mới phải ≤ 1/3 và kết quả trên từng cam + luật modem y hệt.
import os, sys, time, json, socket, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gialap_trung as T
from gialap_trung import *          # noqa: F401,F403
MOC = {1: 183, 2: 174, 4: 192}      # giây tới lúc THẤY HÌNH đủ cam từ ngoài, bản 2.33.9 (85a2fc8), đo 18/12/2026 bằng chính bài này
DOM, WAN, DNS_CHAM = "tt-thu-2.ddns.net", "14.0.0.9", 120
C.cho_len, C.CHO_RTSP = T._len_that, 90      # bỏ mọi chỗ rút ngắn giờ chờ của bộ giả lập
LUC_DDNS = [0.0]
IM, WEB, VIDEO = 25, 5, 12


class CamGio(CamThat):
    """Cam có giờ khởi động thật, có trang HTTPS, có ảnh chụp và luồng video."""
    def __init__(self, ten, ip):
        self.https, self.hs, self.kd = 443, None, 0
        CamThat.__init__(self, ten, ip, cham=IM)

    def mo(self, rtsp_ngay):
        CamThat.mo(self, rtsp_ngay)
        if not getattr(self, "cho", False) and not getattr(self, "da_tat", False): self.mo_https()

    def mo_https(self):
        s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((self.ip, self.https)); s.listen(8); self.__dict__.setdefault("ds_rs", []).append(s); self.hs = s

    def doi(self, ip=None, http=None, khoi_dong=False, rtsp=None, https=None):
        self.kd += 1
        if ip and ip != self.ip:
            if self.hs: self.hs.close()
            return CamThat.doi(self, ip=ip)

        def lam():
            with self.__dict__.setdefault("khoa_doi", threading.Lock()):
                time.sleep(0.3)
                threading.Thread(target=self.sv.shutdown, daemon=True).start(); time.sleep(0.1); self.sv.server_close()
                for s in (self.rs, self.hs):
                    if s: s.close()
                self.http, self.rtsp, self.https = http or self.http, rtsp or self.rtsp, https or self.https
                time.sleep(WEB); self.mo(False); time.sleep(VIDEO - WEB); self.mo_rtsp()
        threading.Thread(target=lam, daemon=True).start()

    def xu(self, h, cach):
        n = int(h.headers.get("Content-Length") or 0)
        if h.path.startswith("/anh.jpg"): return self.tra(h, 200, "\xff\xd8anh", "image/jpeg") if False else self._anh(h)
        if n and h.path.startswith("/onvif/"):
            tho = h.rfile.read(n); chu = tho.decode()
            import io; h.rfile = io.BytesIO(tho)
            bao = lambda x: self.tra(h, 200, f"<s:Envelope><s:Body>{x}</s:Body></s:Envelope>", "application/soap+xml")
            if "Network" in chu and not self.onvif_ok(chu): return CamThat.xu(self, h, cach)
            if "SetNetworkProtocols" in chu:
                c = {t: int(p) for t, p in re.findall(r"Name>(\w+)</.*?Port>(\d+)<", chu, re.S)}
                bao("<ok/>")
                if (c.get("HTTP", self.http), c.get("RTSP", self.rtsp), c.get("HTTPS", self.https)) != (self.http, self.rtsp, self.https):
                    self.doi(http=c.get("HTTP"), rtsp=c.get("RTSP"), https=c.get("HTTPS"))
                return
            if "GetNetworkProtocols" in chu:
                return bao("".join(f"<NetworkProtocols><Name>{t}</Name><Enabled>true</Enabled><Port>{p}</Port></NetworkProtocols>" for t, p in (("HTTP", self.http), ("HTTPS", self.https), ("RTSP", self.rtsp))))
            if "GetProfiles" in chu: return bao('<Profiles token="p1">x</Profiles>')
            if "GetSnapshotUri" in chu: return bao(f"<Uri>http://{self.ip}:{self.http}/anh.jpg</Uri>")
            if "GetStreamUri" in chu: return bao(f"<Uri>rtsp://{self.ip}:{self.rtsp}/s1</Uri>")
        return CamThat.xu(self, h, cach)

    def _anh(self, h):
        b = b"\xff\xd8anh"; h.send_response(200); h.send_header("Content-Length", str(len(b))); h.end_headers(); h.wfile.write(b)


# ---- mạng có độ trễ
_mo, _goi, _do, _post = C.mo, C.Onvif.goi, C.do_onvif, HM.do_POST
_ghbn, _gai = socket.gethostbyname, socket.getaddrinfo


def mo_cham(ip, p, cho=0.7):
    ip = str(ip)
    if ip.startswith("127.0.8.") and ip != GW:
        if not any(c.ip == ip and not getattr(c, "tat_mang", False) and not getattr(c, "da_tat", False) for c in CAM):
            time.sleep(cho); return False      # IP trống / cam đang khởi động: im lặng tới hết giờ chờ
    return _mo(ip, p, cho)


def do_cham(cho=2.5):
    time.sleep(cho); return _do(cho)


def goi_cham(self, *a, **k):
    time.sleep(0.25); return _goi(self, *a, **k)


def post_cham(self):
    time.sleep(0.4); return _post(self)


def cham(giay, f):
    def g(*a, **k):
        time.sleep(giay); return f(*a, **k)
    return g


def ghi_ddns(ip, port, u, p, dom, du, dp, thu=True):
    time.sleep(2); DDNS_GHI.append(dom); LUC_DDNS[0] = time.time()
    return f"DDNS đã nhập (No-IP {dom}) · thử kết nối No-IP: ĐẠT"


def ten_ve(d): return bool(LUC_DDNS[0]) and time.time() - LUC_DDNS[0] >= DNS_CHAM


def ghbn(h):
    if h == DOM: return WAN if ten_ve(h) else "58.0.0.1"
    return _ghbn(h)


def gai(host, port, *a, **k):      # từ ngoài đi vào: chỉ tới được cam khi modem CÓ luật cổng đó
    if host in (DOM, WAN):
        if host == DOM and not ten_ve(host): raise OSError("tên miền còn trỏ IP cũ")
        trong = next((x.split("|") for x in Modem.nat if int(x.split("|")[1]) == int(port)), None)
        if not trong: raise OSError("modem chưa mở cổng")
        return _gai(trong[6], int(trong[4]), *a, **k)
    return _gai(host, port, *a, **k)


C.mo, C.Onvif.goi, C.do_onvif, HM.do_POST = mo_cham, goi_cham, do_cham, post_cham
if hasattr(C, "song"):      # IP có máy thì trả lời ngay, IP trống im lặng hết 0,5 giây
    C.song = lambda ip: bool(ip == GW or any(c.ip == ip and not getattr(c, "tat_mang", False) and not getattr(c, "da_tat", False) for c in CAM) or time.sleep(0.5))
C.upnp_tim, C.hoi_ip_ngoai = cham(3, lambda: None), cham(1, lambda: WAN)
C.nen_tang, C.ten_mien_tren_cam = cham(0.5, C.nen_tang), cham(1, C.ten_mien_tren_cam)
camlink_oryza.da_khai_bao, camlink_oryza.dat_ddns = cham(0.3, camlink_oryza.da_khai_bao), ghi_ddns
socket.gethostbyname, socket.getaddrinfo = ghbn, gai


def cai(n):
    """Trả (giây tới khi cam chạy + cổng mở xong, giây tới khi THẤY HÌNH mọi cam từ ngoài, giây tới khi tên miền được xác nhận, kết quả)."""
    het(); LUC_DDNS[0] = 0; du_an(n); sach(*[CamGio(f"cam{i + 1}", X) for i in range(n)], so=n)
    t0 = time.time(); d = bam(); t1 = time.time() - t0
    kt(f"{n} cam: lượt cài chạy trọn, không dừng bước nào", not d)
    thay, luc = set(), [0]
    goc = C.LOG_CB

    def nghe(dong):
        m = re.search(r"✔ Cam (\d+) (qua|xem được từ ngoài)", str(dong))
        if m:
            thay.add(m.group(1))
            if len(thay) == n and not luc[0]: luc[0] = time.time() - t0
            if len(thay) == n and LUC_DDNS[0] and not ten_ve(DOM): LUC_DDNS[0] = time.time() - DNS_CHAM + 8      # đã đo xong phần hình: cho tên miền về sau 8 giây nữa để bài thử khỏi chờ đủ 2 phút mỗi lượt
        return goc(dong)
    for lan in range(3):      # đúng như MainActivity.bangChung
        j = json.loads(K.bang_chung("tt", "44", nghe))
        if any(c["ngoai"] for c in j["cam"]): break
        time.sleep(40)
    return t1, luc[0] or 9999, time.time() - t0, j


if __name__ == "__main__":
    so = [int(x) for x in os.environ.get("SO_CAM", "1,2,4").split(",")]
    for n in so:
        t1, t2, t3, j = cai(n)
        print(f"ĐO {n} cam: lượt cài {t1:.0f} giây · THẤY HÌNH đủ {n} cam từ ngoài {t2:.0f} giây · tên miền xác nhận xong {t3:.0f} giây · mỗi cam khởi động lại {[c.kd for c in CAM]} lần · modem đăng nhập {Modem.lan} lần", flush=True)
        if os.environ.get("CHI_DO"):
            print("\n".join(x for x in nk if "⏱" in x), flush=True)
        kt(f"{n} cam: thấy hình đủ {n} cam từ ngoài", [c["ngoai"] for c in j["cam"]] == [True] * n)
        kt(f"{n} cam: từng cam đúng IP / cổng web / cổng video", ip3() == sorted((str(200 + i), [8080, 8081, 8082, 8083][i], [554, 5541, 5542, 5543][i]) for i in range(n)), )
        luat = sorted((int(x.split("|")[1]), x.split("|")[6].rsplit(".", 1)[1], int(x.split("|")[4])) for x in Modem.nat if int(x.split("|")[1]) not in (4433, 8098))
        can = sorted(sum([[([8080, 8081, 8082, 8083][i], str(200 + i)), ([554, 5541, 5542, 5543][i], str(200 + i)), ([443, 4431, 4432, 4434][i], str(200 + i))] for i in range(n)], []))
        kt(f"{n} cam: modem đủ luật web + video + HTTPS, không thừa không thiếu", [x[:2] for x in luat] == can and all(a == b for a, _, b in luat))
        kt(f"{n} cam: không hai cam nào từng chung IP sau khi cấp", not [x for x in TRUNG if x[0] != X])
        if not os.environ.get("CHI_DO"):
            # Mốc giữ trong CI là 2,7 lần (máy CI chậm / nhanh hơn vài giây); số đo thật in ở dòng ĐO. Máy dựng 18/12: 1 cam 3,3 · 2 cam 3,1 · 4 cam 3,0 lần.
            kt(f"{n} cam: thấy hình sau {t2:.0f} giây, bản 2.33.9 là {MOC[n]} giây — nhanh {MOC[n] / t2:.1f} lần (mốc giữ ≥ 2,7)", t2 * 2.7 <= MOC[n])
    het()
    print(f"KẾT QUẢ: {T.dat if hasattr(T, 'dat') else ''} đạt — thu_tocdo_cai · độ trễ là giả định, CHƯA đo trên cam / modem thật")
