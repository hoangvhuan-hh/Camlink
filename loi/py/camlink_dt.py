# -*- coding: utf-8 -*-
"""CamLink điện thoại — chạy trên Android (Termux) hoặc laptop. Chỉ cần Python + requests.

  python camlink_dt.py          → hỏi: số điểm, user/pass cam, user/pass modem → tự làm hết
  python camlink_dt.py thu      → thu mẫu thiết bị (không đổi gì), lưu zip vào thư mục Download

Tự làm: tìm cam trong mạng → DDNS (cam 1) → port HTTP/RTSP → gateway, DNS → IP tĩnh
→ mở port trên modem (UPnP) → kiểm tra IP WAN, CGNAT, tên miền.
Quy ước VINA LITE: cam1 .200 8080/554 · cam2 .201 8081/5541 · cam3 .202 8082/5542.
"""
import base64, datetime, hashlib, ipaddress, json, os, re, socket, subprocess, sys, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor

try:
    import requests
    from requests.auth import HTTPDigestAuth
except ImportError:
    sys.exit("Thiếu thư viện: chạy  pip install requests  rồi chạy lại.")
requests.packages.urllib3.disable_warnings()
import camlink_oryza

HTTP = [8080, 8081, 8082, 8083, 8084, 8085]
RTSP = [554, 5541, 5542, 5543, 5544, 5545]
IP_TU = 200
PORT_QUET = [80, 8080, 8081, 8082, 8083, 8084, 8085]
PORT_GW = 4433             # 2.32.1 (anh Huan 16/12): luật "GW" trên modem — port ngoài 4433 → 443 (trang HTTPS) của chính modem
HTTPS = [443, 4431, 4432, 4434, 4435, 4436]      # 2.32.1: cổng HTTPS từng cam theo cách anh Huan mở tay (ngoài = trong); bỏ 4433 vì là cửa GW
PORT_WEB_MODEM = 8098      # cửa dự phòng khi modem không có trang HTTPS hoặc 4433 đã dùng cho máy khác: port ngoài dẫn vào trang quản trị modem (để sửa modem từ xa)
PASS_MODEM_YEU = ("", "admin", "password", "user", "root", "1234", "12345", "123456", "1234567", "12345678", "123456789", "admin123", "vnpt", "megavnn")


def link_modem(host, port):
    """Link trang quản trị modem: cửa dẫn vào trang HTTPS thì phải mở bằng https."""
    return f"{'https' if int(port) in (443, 8443, PORT_GW) else 'http'}://{host}:{int(port)}"


def pass_modem_yeu(user, pw):
    """Mật khẩu modem còn mặc định / dễ đoán → KHÔNG được mở trang quản trị ra Internet."""
    pw = str(pw or "")
    return len(pw) < 8 or pw.lower() in PASS_MODEM_YEU or pw.lower() == str(user or "").lower()

# Dữ liệu file ks_Camera_Xa_Phu_Ly.xlsx (số điểm: tên, tên miền, user/pass DDNS, số cam)
PHU_LY = {}  # app Android nạp từ file khảo sát người dùng chọn (không nhúng mật khẩu vào APK)


def thu_muc_ra():
    for p in ("/sdcard/Download", os.path.expanduser("~/storage/downloads"), os.path.expanduser("~/Downloads")):
        if os.path.isdir(p):
            return p
    return os.getcwd()


NHAT_KY = []
CAN_MAU = []
MODEM_TU_CHOI = False   # 2.19.0 — lượt cài này modem đã từ chối đăng nhập → lúc tự thu mẫu KHÔNG thử đăng nhập modem thêm (tránh khoá tài khoản)
_TK_CAM = ("", "")       # user/pass cam của lượt cài đang chạy — để tự thu mẫu ở mọi chỗ dừng
KQ_CUOI = {}   # thiết bị app chưa biết cách điều khiển → tự thu mẫu cuối lượt
TM_LECH = {}          # cam đang dùng tên miền KHÁC tên miền app lưu cho điểm: {"stt", "cam", "app"} → app hỏi người dùng, không tự ghi đè
GHI_DE_DDNS = False   # người dùng đã chọn "ghi tên miền của điểm lên cam" → lượt chạy kế ghi đè (dùng một lần)
DUNG_VI_MAT_MODEM = False   # màn hình báo: mất kết nối modem quá 2 phút → dừng các vòng chờ
CHUM = {"cam": [], "modem": []}   # CHÙM KHOÁ dự phòng do core nạp trước mỗi lượt cài: [(user, pass, nhãn)] — thử lần lượt sau mật khẩu đã lưu
KHOA_DUNG = {}    # lượt cài vừa rồi vào được bằng khoá DỰ PHÒNG nào: {"cam": (user, pass), "modem": (user, pass)} → core ghi nhớ riêng cho điểm
VIEC_CON = []     # lượt cài vừa rồi: những việc app CHƯA làm được, người dùng phải làm tay (mỗi việc một câu)
DUNG = {}         # 2.15.0 — lượt cài DỪNG ở bước nào: {"buoc": "modem"|"cam"|"cau_hinh"|"mo_port", "loai", "cau", ...}; rỗng = chạy trọn
CHO_RTSP = 90     # giây chờ RTSP mở sau khi đổi IP (RTSP lên chậm hơn trang web) trước khi khởi động lại cam
CHO_DDNS = 300    # giây chờ tên miền về đúng IP của điểm sau khi cam cập nhật No-IP
NHIP_DDNS = 15
LY_DO_0CAM = {}   # lượt cài ra 0 cam: {"stt", "ly_do": [câu lý do + việc cần làm]} — màn sơ đồ hiện ra


def ten_file(s):
    return re.sub(r"[^\w.-]", "_", s) or "goc"


LOG_CB = None   # app Android gắn hàm nhận nhật ký vào đây
GW = None       # app Android truyền gateway thật (từ WiFi)


def log(s=""):
    s = str(s)
    if T0_CHAY and (s.startswith("-- Bước") or s.startswith("✔ Bước")):      # 2.17.5: giờ từng bước để đo chỗ chậm
        g = int(time.time() - T0_CHAY)
        s += f"  ⏱ {g // 60:02d}:{g % 60:02d}"
    if LOG_CB:
        LOG_CB(str(s))
    else:
        print(s, flush=True)
    NHAT_KY.append(s)


# ------------------------------------------------------------------ mạng
def ip_may():
    if os.environ.get("CAMLINK_MAY"):
        return os.environ["CAMLINK_MAY"]
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "192.168.1.100"
    finally:
        s.close()


DO_ONVIF_DICH = ("239.255.255.250", 3702)     # WS-Discovery: mọi cam ONVIF trong mạng tự trả lời địa chỉ + cổng thật
CAI_THIEU = False      # 2.17.4 — người dùng chọn "Cài N cam trước" khi thấy ít cam hơn file (dùng một lần)


DEM_DO = {}      # 2.17.4 — lần dò ONVIF gần nhất: {ip: số cam KHÁC NHAU trả lời từ IP đó} (cam mới cùng IP xuất xưởng → >1)
MA_DO = {}       # 2.33.0 — {ip: {mã ONVIF riêng từng cam}} của lần dò gần nhất
# 2.33.0 (anh Huan 16/12) — SỔ CẤP IP của điểm: {MAC: {"so": 0.., "luc": giờ cấp, "xong": đã thấy cam chạy đúng IP đó}}. Ghi TRƯỚC khi gửi lệnh đổi IP,
# nên cam còn đang khởi động (hoặc app tắt ngang) thì IP đó vẫn là của nó, không cấp cho cam khác. Core nạp vào và lưu xuống file dự án qua CAP_GHI.
CAP = {}
CAP_GHI = None
SO_DICH = 0             # số cam điểm cần có (LiteMark / file) ở lượt đang chạy
CAP_TU = 0              # giờ bắt đầu LẦN BẤM cài đang chạy (core đặt): chỗ giữ IP cấp từ giờ này trở đi là của cam đang khởi động, không được bỏ
SO_NHAP = 0             # 18/12 (anh Huan): cài THỦ CÔNG — số cam người cài vừa nhập cho điểm. > 0 thì đổi IP đúng bấy nhiêu cam, không quét lại IP gốc để đếm
MO_SOM = set()          # (cổng, IP) đã mở trên modem ở lần cài này — các lượt tự làm tiếp khỏi đăng nhập modem lại
CAP_HAN = 15 * 60       # cam đã cấp mà quá 15 phút không thấy lên → coi như hỏng / đã tháo, nhả số cho cam thay thế
CHO_LEN_IP = 180        # giây chờ chung cho mọi cam vừa đổi IP lên lại (các cam khởi động cùng lúc)
CHO_CAM_LO = 75         # giây chờ ở IP cũ khi gói dò chung xác nhận vẫn còn cam ở đó (điện thoại còn nhớ địa chỉ của cam vừa đi)
CHO_CAM_TRUNG = 12      # giây chờ ở IP cũ khi CHƯA biết còn cam (đích LiteMark chưa đủ, dò ONVIF không đếm được)
CHO_CAM_CHAC = 30       # giây chờ khi dò ONVIF ĐÃ đếm còn cam ở IP đó (chắc chắn có, chỉ chờ mạng nhận ra)
MAX_CAM = 0             # từ 17/12 KHÔNG còn chặn lúc cài (anh Huan: quét tới khi hết cam ở IP gốc mới dừng); giữ biến cho dữ liệu cũ
T0_CHAY = 0.0           # giờ bắt đầu lượt cài → nhật ký ghi giờ từng bước
# 2.17.6 — cổng riêng các hãng hay giữ sẵn trong cam (SDK, HTTPS phụ, điều khiển…): không chọn làm cổng web / video khi phải tìm cổng thay thế
CONG_RIENG_HANG = {443, 8000, 8443, 8554, 37777, 37778, 34567, 34599, 1935, 6000, 7070, 9000}


def do_onvif(cho=2.5):
    """2.17.4 — gửi MỘT gói dò ONVIF chung cho cả mạng; trả {ip: cổng web} của mọi cam trả lời
    (kể cả cam đặt cổng lạ hoặc còn IP dải khác — cam dải khác điện thoại không vào được, chỗ gọi tự xử lý)."""
    import uuid
    goi = ('<?xml version="1.0" encoding="UTF-8"?><e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope" '
           'xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing" xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery" '
           'xmlns:dn="http://www.onvif.org/ver10/network/wsdl"><e:Header>'
           f'<w:MessageID>uuid:{uuid.uuid4()}</w:MessageID><w:To e:mustUnderstand="true">urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>'
           '<w:Action e:mustUnderstand="true">http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action></e:Header>'
           '<e:Body><d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe></e:Body></e:Envelope>').encode()
    kq, ma_rieng = {}, {}
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        s.settimeout(0.5)
        for _ in range(2):      # gửi 2 lần: UDP có thể rơi gói
            s.sendto(goi, DO_ONVIF_DICH)
        het = time.time() + cho
        while time.time() < het:
            try:
                b, _ = s.recvfrom(65535)
            except socket.timeout:
                continue
            ep = re.search(rb"EndpointReference>\s*<[^>]*Address>([^<]+)<", b)
            for u in re.findall(rb"XAddrs>([^<]+)<", b):
                for x in u.decode("utf-8", "replace").split():
                    m = re.match(r"https?://\[?([\d.]+)\]?(?::(\d+))?/", x)
                    if m:
                        kq.setdefault(m.group(1), int(m.group(2) or 80))
                        ma_rieng.setdefault(m.group(1), set()).add(ep.group(1).decode("utf-8", "replace").strip() if ep else x)
    except OSError:
        pass
    finally:
        s.close()
    DEM_DO.clear()
    DEM_DO.update({ip: len(v) for ip, v in ma_rieng.items()})
    MA_DO.clear()
    MA_DO.update(ma_rieng)
    return kq


def mo(host, port, cho=0.7):
    try:
        with socket.create_connection((host, port), timeout=cho):
            return True
    except OSError:
        return False


def song(ip):
    """Máy ở IP này có trả lời không (nhận hoặc TỪ CHỐI kết nối cổng 80 đều là có máy). Im lặng 0,5 giây = không có máy."""
    import errno
    sk = socket.socket()
    sk.settimeout(0.5)
    try:
        return sk.connect_ex((ip, 80)) in (0, errno.ECONNREFUSED)
    except OSError:
        return False
    finally:
        sk.close()


def quet(mang, bo_qua, day_du=False):
    hosts = [str(h) for h in ipaddress.ip_network(mang, strict=False).hosts() if str(h) not in bo_qua]
    if not day_du:      # 18/12: IP trống thì im lặng — gõ 7 cổng × 0,5 giây vào từng IP trống là phần lớn thời gian quét. Gõ một cổng xem có máy không trước;
        # dải app cấp (.200–.209) luôn quét đủ; không thấy cam nào thì nơi gọi quét lại đầy đủ như cũ.
        with ThreadPoolExecutor(128) as ex:
            co = list(ex.map(song, hosts))
        hosts = [h for h, c in zip(hosts, co) if c or IP_TU <= int(h.rsplit(".", 1)[1]) < IP_TU + 10]
    viec = [(h, p) for h in hosts for p in PORT_QUET]
    # 2.17.6: cam ở dải IP app cấp (.200–.209) có thể đang chạy cổng thợ đặt tay (vd PTZ điểm 38: 8088) → quét thêm dải cổng rộng, chỉ ở các IP này
    viec += [(h, p) for h in hosts if IP_TU <= int(h.rsplit(".", 1)[1]) < IP_TU + 10 for p in range(8086, 8110)]
    with ThreadPoolExecutor(128) as ex:
        kq = list(ex.map(lambda hp: hp if mo(*hp, 0.5) else None, viec))
    tim = {}
    for hp in kq:
        if hp:
            tim.setdefault(hp[0], hp[1])
    return tim


def tien_do(pct):
    """Báo % của lượt cài cho màn hình (một dòng 'Hệ thống đang tự cài cam · NN%'). Không ghi vào nhật ký."""
    try:
        if LOG_CB:
            LOG_CB(f"TIEN_DO {int(pct)}|")
    except Exception:
        pass


def cho_khoa(giay, cau):
    """Thiết bị đang khoá đăng nhập → chờ có đếm ngược trên nhật ký/thanh trạng thái rồi mới thử tiếp. Mất modem quá 2 phút thì thôi chờ."""
    con = int(giay)
    while con > 0 and not DUNG_VI_MAT_MODEM:
        log(f"   ⏳ {cau} — còn {con} giây")
        time.sleep(min(15, con))
        con -= 15


NHIP_LEN = 0.5
CHO_DDNS_NGAN = 30     # 18/12: giờ chờ tên miền dài hơn mức này (thật: 300 giây) thì bước 6 chỉ đo một lần rồi lấy bằng chứng qua IP trước, chờ tiếp ở bước bằng chứng
_KHOA_CAP = threading.Lock()


def cho_len(ip, port, giay=120):
    het = time.time() + giay
    while time.time() < het:
        if mo(ip, port, 1):
            return True
        if DUNG_VI_MAT_MODEM:
            return False
        time.sleep(NHIP_LEN)      # 18/12: trước nghỉ 3 giây mỗi nhịp → mỗi lần chờ cam trễ thêm tới 3 giây
    return False


def ten_mien_tren_cam(nt, ip, port, user, pw):
    """Chỉ ĐỌC: tên miền DDNS đang bật trên cam ('' nếu không có / hãng chưa đọc được)."""
    try:
        if nt == "unv":
            import camlink_unv
            return camlink_unv.doc_ddns(ip, port, user, pw)
        if nt == "oryza":
            d = camlink_oryza.doc_ddns_cam(ip, port, user, pw)
            return str(d.get("ten_mien") or "").strip().lower() if d.get("bat") else ""
    except Exception:
        pass
    return ""


# ------------------------------------------------------------------ ONVIF (chuẩn chung camera IP)
NS = ('xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:tds="http://www.onvif.org/ver10/device/wsdl" '
      'xmlns:tt="http://www.onvif.org/ver10/schema" xmlns:trt="http://www.onvif.org/ver10/media/wsdl"')


def _x(v):
    return (str(v).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            .replace('"', '&quot;').replace("'", '&apos;'))


_MANG = threading.BoundedSemaphore(int(os.environ.get("CAMLINK_MANG") or 24))   # tối đa 16 lượt hỏi cam cùng lúc trên toàn app (quét song song nhưng không dồn 4G)


class Onvif:
    def __init__(self, ip, port, user, pw):
        self.ip, self.port, self.user, self.pw = ip, port, user, pw
        self.lech = datetime.timedelta(0)

    @property
    def url(self):
        return f"http://{self.ip}:{self.port}/onvif/device_service"

    def _bao_mat(self):
        nonce = os.urandom(16)
        created = (datetime.datetime.utcnow() + self.lech).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        dg = base64.b64encode(hashlib.sha1(nonce + created.encode() + self.pw.encode()).digest()).decode()
        return ('<s:Header><Security s:mustUnderstand="1" xmlns="http://docs.oasis-open.org/wss/2004/01/'
                'oasis-200401-wss-wssecurity-secext-1.0.xsd"><UsernameToken><Username>' + self.user +
                '</Username><Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-'
                'token-profile-1.0#PasswordDigest">' + dg + '</Password><Nonce EncodingType="http://docs.oasis-'
                'open.org/wss/2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">' +
                base64.b64encode(nonce).decode() + '</Nonce><Created xmlns="http://docs.oasis-open.org/wss/2004/'
                '01/oasis-200401-wss-wssecurity-utility-1.0.xsd">' + created + '</Created></UsernameToken>'
                '</Security></s:Header>')

    def goi(self, than, xac_thuc=True, cho=8, url=None):
        env = f'<?xml version="1.0" encoding="UTF-8"?><s:Envelope {NS}>' + \
              (self._bao_mat() if xac_thuc else "") + f"<s:Body>{than}</s:Body></s:Envelope>"
        with _MANG:
            r = requests.post(url or self.url, data=env.encode(), timeout=cho,
                              headers={"Content-Type": "application/soap+xml; charset=utf-8"})
        if r.status_code != 200 or "Fault" in r.text[:3000]:
            ly_do = re.search(r"<[^>]*Text[^>]*>(.*?)</", r.text)
            raise RuntimeError(f"ONVIF {r.status_code}: {ly_do.group(1) if ly_do else r.text[:120]}")
        return r.text

    def co(self):
        try:
            t = self.goi("<tds:GetSystemDateAndTime/>", xac_thuc=False, cho=8)   # cam Oryza đo thật có lúc trả lời 3 giây
        except Exception:
            return False
        if "DateTime" not in t:   # trả 200 nhưng không phải cam ONVIF (vd web modem)
            return False
        try:
            g = lambda k: int(re.search(rf"<[^>]*{k}>(\d+)<", t.split("UTCDateTime")[1]).group(1))
            cam = datetime.datetime(g("Year"), g("Month"), g("Day"), g("Hour"), g("Minute"), g("Second"))
            self.lech = cam - datetime.datetime.utcnow()
        except Exception:
            pass
        return True


    # ---- Quản lý tài khoản theo ONVIF CHUẨN (đa hãng) ----
    def ds_user(self):
        """GetUsers → [{ten, muc}] (muc: Administrator/Operator/User)."""
        t = self.goi("<tds:GetUsers/>")
        ra = []
        for kh in re.findall(r"<[^>]*User>(.*?)</[^>]*User>", t, re.S):
            ten = (re.search(r"<[^>]*Username>(.*?)<", kh) or [None, ""])[1]
            muc = (re.search(r"<[^>]*UserLevel>(.*?)<", kh) or [None, ""])[1]
            if ten:
                ra.append({"ten": ten, "muc": muc})
        return ra

    def _than_user(self, lenh, ten, pw=None, muc=None):
        u = f"<tt:Username>{_x(ten)}</tt:Username>"
        if pw is not None:
            u += f"<tt:Password>{_x(pw)}</tt:Password>"
        if muc is not None:
            u += f"<tt:UserLevel>{muc}</tt:UserLevel>"
        return f"<tds:{lenh}><tds:User>{u}</tds:User></tds:{lenh}>"

    def tao_user(self, ten, pw, muc="User"):
        """CreateUsers — tài khoản Xem cho khách = muc 'User' (chỉ xem)."""
        self.goi(self._than_user("CreateUsers", ten, pw, muc))
        return True

    def doi_mat_khau(self, ten, pw, muc="Administrator"):
        """SetUser — đổi mật khẩu tài khoản đã có (xoay mật khẩu admin)."""
        self.goi(self._than_user("SetUser", ten, pw, muc))
        return True

    def xoa_user(self, ten):
        self.goi(f"<tds:DeleteUsers><tds:Username>{_x(ten)}</tds:Username></tds:DeleteUsers>")
        return True

    def thong_tin(self):
        t = self.goi("<tds:GetDeviceInformation/>")
        g = lambda k: (re.search(rf"<[^>]*{k}>(.*?)<", t) or [None, ""])[1]
        return {"hang": g("Manufacturer"), "model": g("Model"), "serial": g("SerialNumber"), "firmware": g("FirmwareVersion")}

    def token_mang(self):
        t = self.goi("<tds:GetNetworkInterfaces/>")
        m = re.search(r'NetworkInterfaces[^>]*token="([^"]+)"', t)
        mac = re.search(r"<[^>]*HwAddress>(.*?)<", t)
        return (m.group(1) if m else "eth0"), (mac.group(1) if mac else "")

    # ---- Media: ảnh chụp + luồng video (dùng để CHỨNG MINH cam xem được qua tên miền) ----
    def _doi_host(self, u, port):
        """Cam trả địa chỉ LAN (192.168.x.x) → thay bằng host/port mình đang gọi (tên miền)."""
        return re.sub(r"^(\w+://)(?:[^@/]*@)?[^/:]+(?::\d+)?", lambda m: f"{m.group(1)}{self.ip}:{port}", u, count=1)

    def url_media(self):
        try:
            t = self.goi('<tds:GetCapabilities><tds:Category>Media</tds:Category></tds:GetCapabilities>')
            m = re.search(r"<[^>]*Media[^>]*>.*?<[^>]*XAddr>(.*?)<", t, re.S)
            if m:
                return self._doi_host(m.group(1).strip(), self.port)
        except Exception:
            pass
        return f"http://{self.ip}:{self.port}/onvif/media_service"

    def profile_dau(self, url_media):
        return self.ds_profile(url_media)[0]

    def nhat_ky(self):
        """Nhật ký hệ thống của cam (ONVIF GetSystemLog) — để biết cam có khởi động lại không. Cam không hỗ trợ → lỗi."""
        t = self.goi('<tds:GetSystemLog><tds:LogType>System</tds:LogType></tds:GetSystemLog>', cho=10)
        m = re.search(r"<(?:\w+:)?String>(.*?)</(?:\w+:)?String>", t, re.S)
        if m:
            import html
            return html.unescape(m.group(1))
        m = re.search(r"<(?:\w+:)?Include[^>]*>|<(?:\w+:)?Binary>(.*?)</", t, re.S)
        raise RuntimeError("cam không trả nhật ký dạng chữ")

    def ds_profile(self, url_media):
        """Mọi profile video (profile 1 = luồng chính, profile 2 thường = luồng phụ). Lưu lại để lấy luồng phụ không phải hỏi cam lần nữa."""
        t = self.goi("<trt:GetProfiles/>", url=url_media)
        ds = re.findall(r'Profiles[^>]*token="([^"]+)"', t)
        if not ds:
            raise RuntimeError("cam không có profile video")
        self.profiles = ds
        return ds

    def anh_chup(self, url_media, token):
        t = self.goi(f"<trt:GetSnapshotUri><trt:ProfileToken>{token}</trt:ProfileToken></trt:GetSnapshotUri>", url=url_media)
        m = re.search(r"<(?:\w+:)?Uri>\s*(.*?)\s*<", t)
        if not m:
            raise RuntimeError("cam không cho lấy ảnh chụp")
        u = self._doi_host(m.group(1).replace("&amp;", "&"), self.port)
        for au in (HTTPDigestAuth(self.user, self.pw), (self.user, self.pw)):
            with _MANG:
                r = requests.get(u, auth=au, timeout=12)
            if r.status_code == 200 and r.content[:2] == b"\xff\xd8":
                self.anh_url = u      # đường ảnh của cam (qua tên miền) — hồ sơ dùng làm QR mở thẳng ảnh cam
                return r.content
        raise RuntimeError(f"lấy ảnh lỗi {r.status_code}")

    def luong_video(self, url_media, token, rtsp_port):
        t = self.goi(f"<trt:GetStreamUri><trt:StreamSetup><tt:Stream>RTP-Unicast</tt:Stream><tt:Transport>"
                     f"<tt:Protocol>RTSP</tt:Protocol></tt:Transport></trt:StreamSetup><trt:ProfileToken>{token}"
                     f"</trt:ProfileToken></trt:GetStreamUri>", url=url_media)
        m = re.search(r"<(?:\w+:)?Uri>\s*(.*?)\s*<", t)
        if not m:
            raise RuntimeError("cam không trả luồng RTSP")
        u = self._doi_host(m.group(1).replace("&amp;", "&"), rtsp_port)
        return u.replace("rtsp://", f"rtsp://{requests.utils.quote(self.user)}:{requests.utils.quote(self.pw)}@", 1)

    def dat_port(self, http, rtsp):
        self.goi("<tds:SetNetworkProtocols>"
                 f"<tds:NetworkProtocols><tt:Name>HTTP</tt:Name><tt:Enabled>true</tt:Enabled><tt:Port>{http}</tt:Port></tds:NetworkProtocols>"
                 f"<tds:NetworkProtocols><tt:Name>RTSP</tt:Name><tt:Enabled>true</tt:Enabled><tt:Port>{rtsp}</tt:Port></tds:NetworkProtocols>"
                 "</tds:SetNetworkProtocols>")

    def dat_port_https(self, http, rtsp, https):
        """18/12: cam 2 trở đi — đặt cả 3 cổng trong MỘT lệnh để cam chỉ khởi động lại dịch vụ một lần (trước: đổi HTTPS riêng, thêm một lượt chờ)."""
        self.goi("<tds:SetNetworkProtocols>"
                 f"<tds:NetworkProtocols><tt:Name>HTTP</tt:Name><tt:Enabled>true</tt:Enabled><tt:Port>{http}</tt:Port></tds:NetworkProtocols>"
                 f"<tds:NetworkProtocols><tt:Name>HTTPS</tt:Name><tt:Enabled>true</tt:Enabled><tt:Port>{https}</tt:Port></tds:NetworkProtocols>"
                 f"<tds:NetworkProtocols><tt:Name>RTSP</tt:Name><tt:Enabled>true</tt:Enabled><tt:Port>{rtsp}</tt:Port></tds:NetworkProtocols>"
                 "</tds:SetNetworkProtocols>")

    def dat_https(self, port):
        """Chỉ đổi cổng HTTPS, không gửi kèm HTTP/RTSP."""
        self.goi(f"<tds:SetNetworkProtocols><tds:NetworkProtocols><tt:Name>HTTPS</tt:Name><tt:Enabled>true</tt:Enabled><tt:Port>{port}</tt:Port>"
                 "</tds:NetworkProtocols></tds:SetNetworkProtocols>")

    def doc_port(self):
        t = self.goi("<tds:GetNetworkProtocols/>")
        kq = {}
        for ten, port in re.findall(r"<(?:\w+:)?Name>\s*(\w+)\s*</(?:\w+:)?Name>.*?<(?:\w+:)?Port>\s*(\d+)", t, re.S):
            kq.setdefault(ten.upper(), int(port))
        return kq

    def doc_gw_dns(self):
        """Đọc gateway + DNS đang đặt trong cam (chỉ đọc)."""
        gw = dns = ""
        try:
            t = self.goi("<tds:GetNetworkDefaultGateway/>")
            m = re.search(r"<(?:\w+:)?IPv4Address>\s*([\d.]+)", t)
            gw = m.group(1) if m else ""
        except Exception:
            pass
        try:
            t = self.goi("<tds:GetDNS/>")
            dns = ", ".join(re.findall(r"<(?:\w+:)?IPv4Address>\s*([\d.]+)", t))
        except Exception:
            pass
        return gw, dns

    def khoi_dong(self):
        try:
            self.goi("<tds:SystemReboot/>", cho=6)
        except requests.RequestException:
            pass   # cam khởi động lại ngay, có thể cắt kết nối trước khi trả lời

    def dat_gw_dns(self, gw, dns="8.8.8.8"):
        self.goi(f"<tds:SetNetworkDefaultGateway><tds:IPv4Address>{gw}</tds:IPv4Address></tds:SetNetworkDefaultGateway>")
        self.goi("<tds:SetDNS><tds:FromDHCP>false</tds:FromDHCP><tds:DNSManual><tt:Type>IPv4</tt:Type>"
                 f"<tt:IPv4Address>{dns}</tt:IPv4Address></tds:DNSManual></tds:SetDNS>")

    def dat_ip(self, token, ip):
        t = self.goi(f"<tds:SetNetworkInterfaces><tds:InterfaceToken>{token}</tds:InterfaceToken><tds:NetworkInterface>"
                     "<tt:Enabled>true</tt:Enabled><tt:IPv4><tt:Enabled>true</tt:Enabled><tt:Manual>"
                     f"<tt:Address>{ip}</tt:Address><tt:PrefixLength>24</tt:PrefixLength></tt:Manual>"
                     "<tt:DHCP>false</tt:DHCP></tt:IPv4></tds:NetworkInterface></tds:SetNetworkInterfaces>")
        if re.search(r"RebootNeeded>\s*true", t):
            try:
                self.goi("<tds:SystemReboot/>", cho=4)
            except Exception:
                pass


# ------------------------------------------------------------------ DDNS theo nền tảng cam
def ddns_isapi(ip, port, user, pw, dom, du, dp):
    a, url = HTTPDigestAuth(user, pw), f"http://{ip}:{port}/ISAPI/System/Network/DDNS/1"
    r = requests.get(url, auth=a, timeout=8)
    if r.status_code != 200:
        raise RuntimeError(f"ISAPI DDNS đọc lỗi {r.status_code}")
    x = r.text

    def dat(x, the, gia_tri):
        if re.search(rf"<{the}>.*?</{the}>", x, re.S):
            return re.sub(rf"<{the}>.*?</{the}>", f"<{the}>{gia_tri}</{the}>", x, count=1, flags=re.S)
        return x.replace("</DDNS>", f"<{the}>{gia_tri}</{the}></DDNS>")
    for the, g in (("enabled", "true"), ("provider", "NO-IP"), ("deviceDomainName", dom),
                   ("userName", du), ("password", dp)):
        x = dat(x, the, g)
    r = requests.put(url, data=x.encode(), auth=a, timeout=8, headers={"Content-Type": "application/xml"})
    if r.status_code != 200:
        raise RuntimeError(f"ISAPI DDNS ghi lỗi {r.status_code}: {r.text[:120]}")


def ddns_dahua(ip, port, user, pw, dom, du, dp):
    q = {"action": "setConfig", "DDNS[0].Enable": "true", "DDNS[0].Protocol": "NO-IP DDNS",
         "DDNS[0].HostName": dom, "DDNS[0].UserName": du, "DDNS[0].Password": dp}
    r = requests.get(f"http://{ip}:{port}/cgi-bin/configManager.cgi", params=q,
                     auth=HTTPDigestAuth(user, pw), timeout=8)
    if r.status_code != 200 or "OK" not in r.text:
        raise RuntimeError(f"Dahua DDNS lỗi {r.status_code}: {r.text[:120]}")


def nen_tang(ip, port):
    """Nhận nền tảng thật của cam (nhiều hãng VN dán nhãn lại Hikvision/Dahua)."""
    if camlink_oryza.la_oryza(ip, port):
        return "oryza"
    def lay(p):
        try:
            r = requests.get(f"http://{ip}:{port}{p}", timeout=4)
            return r.status_code, r.headers.get("WWW-Authenticate", ""), r.text[:500]
        except requests.RequestException:
            return None, "", ""
    ma, au, t = lay("/ISAPI/System/deviceInfo")
    if (ma == 401 and "digest" in au.lower()) or "<DeviceInfo" in t:
        return "isapi"
    ma, au, t = lay("/cgi-bin/magicBox.cgi?action=getDeviceType")
    if (ma == 401 and au) or t.startswith("type="):
        return "dahua"
    import camlink_unv
    if camlink_unv.la_unv(ip, port):
        return "unv"      # Uniview (LAPI) — xem camlink_unv.py
    return "khac"


# ------------------------------------------------------------------ UPnP modem
def upnp_tim():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(3)
    loc = os.environ.get("CAMLINK_UPNP")
    try:
        if not loc:
            s.sendto(b'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\n'
                 b'ST: urn:schemas-upnp-org:device:InternetGatewayDevice:1\r\n\r\n', ("239.255.255.250", 1900))
        while not loc:
            d, _ = s.recvfrom(4096)
            m = re.search(rb"LOCATION:\s*(\S+)", d, re.I)
            loc = m and m.group(1).decode()
    except OSError:
        return None
    finally:
        s.close()
    try:
        xml = requests.get(loc, timeout=5).text
    except requests.RequestException:
        return None
    for st in ("urn:schemas-upnp-org:service:WANIPConnection:1", "urn:schemas-upnp-org:service:WANPPPConnection:1"):
        m = re.search(r"<serviceType>" + re.escape(st) + r"</serviceType>.*?<controlURL>(.*?)</controlURL>", xml, re.S)
        if m:
            return requests.compat.urljoin(loc, m.group(1).strip()), st
    return None


def upnp_goi(igd, hd, ts):
    url, st = igd
    b = "".join(f"<{k}>{v}</{k}>" for k, v in ts.items())
    env = (f'<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" s:encodingStyle='
           f'"http://schemas.xmlsoap.org/soap/encoding/"><s:Body><u:{hd} xmlns:u="{st}">{b}</u:{hd}></s:Body></s:Envelope>')
    r = requests.post(url, data=env, timeout=6, headers={"Content-Type": 'text/xml; charset="utf-8"',
                                                         "SOAPAction": f'"{st}#{hd}"'})
    return r.status_code, r.text


# ------------------------------------------------------------------ quy trình một điểm
TEN_BUOC = {"modem": "bước 2/6 · đăng nhập modem", "cam": "bước 3/6 · đăng nhập cam", "cau_hinh": "bước 4/6 · cấu hình cam",
            "mo_port": "bước 5/6 · mở port modem"}
NGAN_BUOC = {"modem": "Đăng nhập modem", "cam": "Đăng nhập cam", "cau_hinh": "Cấu hình cam", "mo_port": "Mở port modem"}


def kieu_ip_wan(ip):
    """2.21.0 — IP WAN của modem thuộc loại nào: "nat_kep" (địa chỉ nội bộ RFC 1918 → modem này nằm SAU một router / modem khác),
    "cgnat" (100.64.0.0/10 → nhà mạng dùng IP chung), "" (IP thật hoặc không rõ)."""
    import ipaddress
    try:
        a = ipaddress.ip_address(str(ip).strip())
    except ValueError:
        return ""
    if a in ipaddress.ip_network("100.64.0.0/10"):
        return "cgnat"
    return "nat_kep" if any(a in ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")) else ""


def cau_ip_wan(ip):
    """Câu nói thêm cho người dùng theo loại IP WAN ('' nếu IP thật)."""
    k = kieu_ip_wan(ip)
    if k == "nat_kep":
        return (f"IP WAN của modem này ({ip}) là địa chỉ nội bộ → modem đang nằm SAU một router / modem khác (2 lớp). "
                "Cần mở cổng ở thiết bị phía trước trỏ về modem này, hoặc chuyển thiết bị phía trước sang chế độ cầu (bridge).")
    if k == "cgnat":
        return f"IP WAN của modem này ({ip}) thuộc dải IP dùng chung của nhà mạng → cần nhà mạng cấp IP riêng (IP tĩnh / IP công cộng) thì mở cổng mới có tác dụng."
    return ""


def _ip_chung(ip):
    """IP không dùng được để mở port từ ngoài: dải nội bộ (RFC 1918) hoặc dải dùng chung của nhà mạng 100.64.0.0/10 (RFC 6598)."""
    import ipaddress
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return a.is_private or a in ipaddress.ip_network("100.64.0.0/10")


def _ghi_nhat_ky(stt):
    try:
        f = os.path.join(thu_muc_ra(), f"camlink_diem{stt}_{time.strftime('%H%M')}.txt")
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("\n".join(NHAT_KY))
        log(f"Đã lưu nhật ký: {f}")
    except OSError:
        pass


def _dung(stt, d, gw, buoc, loai, cau, xong=(), cam=(), luat=(), **them):
    """Quy trình 6 bước (Huan chốt 04/12): lỗi bước nào DỪNG ở bước đó, báo đúng 1 việc. Trả None (nơi gọi return luôn)."""
    global KQ_CUOI
    DUNG.clear()
    DUNG.update(buoc=buoc, loai=loai, cau=cau, **them)
    log(f"✖ DỪNG ở {TEN_BUOC[buoc]}: {cau}")
    bao_cao = [{"ngan": n, "viec": n, "xong": True, "ly_do": ""} for n in xong]
    bao_cao.append({"ngan": NGAN_BUOC[buoc], "viec": NGAN_BUOC[buoc], "xong": False, "ly_do": cau})
    KQ_CUOI = {"stt": stt, "ten": d["ten"], "domain": d["domain"], "gw": gw, "wan": "", "wan_modem": "", "ip_ngoai": "", "web_modem": 0,
               "modem_kieu": "", "sua_tu_xa": {}, "upnp": False, "luat": [{"ten": t, "port": p, "ip": ip} for t, p, ip in luat], "viec_con": [cau], "bao_cao": bao_cao, "dung": dict(DUNG),
               "cam": [{"so": k["so"], "ip": k["ip"], "http": k["http"], "rtsp": k["rtsp"], "model": k.get("model", ""),
                        "hang": k.get("hang", ""), "serial": k.get("serial", ""), "mac": k.get("mac", ""), "ok": bool(k.get("ok")), "ghi": "; ".join(k["ghi"])} for k in cam]}
    try:
        tu_thu_mau(*_TK_CAM)      # 2.19.0: dừng ở đâu cũng tự thu mẫu nếu lượt này gặp thiết bị kẹt
    except Exception as e:
        log(f"   · tự thu mẫu: {str(e)[:80]}")
    _ghi_nhat_ky(stt)
    return None


def _mac(ov):
    """Mã nhận ra đúng một con cam: MAC; cam không cho đọc MAC thì lấy số serial; không có gì thì ''."""
    try:
        m = str(ov.token_mang()[1] or "").strip().lower()
    except Exception:
        m = ""
    if not m:
        try:
            sr = str(ov.thong_tin().get("serial") or "").strip()
            m = "sn:" + sr if sr else ""
        except Exception:
            pass
    return m


def _cap_dat(mac, so, xong=False):
    """Ghi sổ cấp IP (lưu ngay xuống máy). Không đọc được MAC thì chỉ giữ trong lượt này qua da_lay."""
    if not mac:
        return
    with _KHOA_CAP:      # 18/12: các cam được cấu hình song song
        for m in [m for m, r in CAP.items() if m != mac and r.get("so") == so]:
            CAP.pop(m)
        CAP[mac] = {"so": so, "luc": time.time(), "xong": bool(xong)}
        if CAP_GHI:
            try:
                CAP_GHI(dict(CAP))
            except Exception as e:
                log(f"   · chưa lưu được sổ cấp IP: {str(e)[:60]}")


def _cap_dang_cho():
    """Số IP đã cấp cho cam có thể còn đang khởi động (chưa quá hạn): {số: MAC}. Cam đã xong mà vừa khởi động lại (đổi cổng, RTSP) cũng im như vậy
    → vẫn giữ; trước 17/12 bỏ sót trường hợp này nên cam sau đè đúng IP của nó. Cam nào đang trả lời thì nơi gọi đã biết (da_lay)."""
    return {r["so"]: m for m, r in CAP.items() if 0 <= time.time() - float(r.get("luc") or 0) < CAP_HAN}


def _co_may(ip):
    """Có máy nào đang giữ IP này dù chưa mở cổng nào không (cam khởi động dở, điện thoại / tivi được modem cấp)? Từ chối kết nối hoặc trả lời ping = có."""
    if ip.startswith("127."):
        return False      # mạng giả của bộ thử: 127.x luôn trả lời
    try:
        socket.create_connection((ip, 9), timeout=0.6).close()
        return True
    except ConnectionRefusedError:
        return True
    except OSError:
        pass
    try:
        return subprocess.run(["ping", "-c", "1", "-W", "1", ip], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3).returncode == 0
    except Exception:
        return False


def _so_trong(mac, ip, dau, da_lay, dang_dung, tach=False):
    """Số cấp cho một cam: số đã cấp cho chính nó → số của IP nó đang đứng → số trống kế tiếp. None = hết số."""
    cho = _cap_dang_cho()
    r = CAP.get(mac) if mac and not tach else None
    if r and 0 <= r["so"] < len(HTTP) and r["so"] not in da_lay and (f"{dau}.{IP_TU + r['so']}" not in dang_dung or ip == f"{dau}.{IP_TU + r['so']}"):
        return r["so"]
    o = int(ip.rsplit(".", 1)[1]) - IP_TU
    if not tach and ip.rsplit(".", 1)[0] == dau and 0 <= o < len(HTTP) and o not in da_lay and cho.get(o, mac) == mac:
        return o
    trong = [k for k in range(len(HTTP)) if k not in da_lay and (k not in cho or cho[k] == mac) and f"{dau}.{IP_TU + k}" not in dang_dung]
    co_chu = {x["so"] for m, x in CAP.items() if m != mac}      # số từng cấp cho cam khác: cam đó mất điện / rớt mạng rồi sẽ lên lại đúng IP này
    moi = next((k for k in trong if k not in co_chu and not _co_may(f"{dau}.{IP_TU + k}")), None)
    if SO_DICH and (moi is None or moi >= SO_DICH):      # điểm đã đủ số cam ghi → con lạ là cam THAY cho con vắng mặt, nhận lại số cũ
        cu = next((k for k in trong if k in co_chu and not _co_may(f"{dau}.{IP_TU + k}")), None)
        return cu if cu is not None else moi
    return moi


def _cong_mo(ip, ds, cho=0.7):
    """Cổng đầu tiên (theo thứ tự ưu tiên) đang mở ở IP này — gõ các cổng CÙNG LÚC (trước gõ lần lượt, IP im lặng thì mất 0,7 giây mỗi cổng)."""
    ds = list(dict.fromkeys(ds))
    with ThreadPoolExecutor(len(ds)) as ex:
        kq = list(ex.map(lambda x: mo(ip, x, cho), ds))
    return next((x for x, k in zip(ds, kq) if k), None)


def _cam_ke_tiep(ip, port, con, cam_goc, da_doi, t0=None):
    """Cam vừa đổi IP đi → chờ cam kế tiếp CÙNG IP CŨ lộ ra rồi vào nó. Cam vừa đổi mà chưa rời đi (cùng MAC) thì không tính.
    Trả (ip, port, ov, tt, khoá, mac) hoặc None (không còn cam nào ở IP đó / không vào được)."""
    t0 = t0 or time.time()      # giờ cam trước được lệnh đổi IP
    het, thay_do, da_kd, tu_choi = max(t0 + (CHO_CAM_CHAC if con > 0 else CHO_CAM_TRUNG), time.time() + 3), False, False, 0
    log(f"   Quét lại {ip} tìm cam kế tiếp" + (f" (dò ONVIF còn {con} cam cùng IP)" if con > 0 else "") + " …")
    while time.time() < het and not DUNG_VI_MAT_MODEM:
        p = _cong_mo(ip, [port, 80] + PORT_QUET)
        if not p:
            do_onvif(1.0)
            if DEM_DO.get(ip) and not thay_do:      # gói dò chung không phụ thuộc địa chỉ điện thoại đang nhớ → chắc chắn còn cam ở IP này
                thay_do, het = True, max(het, t0 + CHO_CAM_LO)
            time.sleep(0.3)
            continue
        try:
            if camlink_oryza.da_khai_bao(ip, p) is False:
                ok_kb, u_kb, tb_kb = camlink_oryza.khai_bao_lan_dau(ip, p, cam_goc[0], cam_goc[1])
                log(f"   {'✔' if ok_kb else '✖'} {ip}: {tb_kb}")
        except Exception:
            pass
        vao = None
        for u, pw in [cam_goc] + [(x[0], x[1]) for x in CHUM["cam"] if x[1] and (x[0], x[1]) != tuple(cam_goc)][:2]:
            try:
                ov = Onvif(ip, p, u, pw)
                vao = (ip, p, ov, ov.thong_tin(), (u, pw), _mac(ov))
                break
            except requests.RequestException:      # cam vừa đi / vừa lên, chưa nói chuyện được → vòng sau thử lại, không tính là sai mật khẩu
                vao = "mang"
                break
            except Exception:
                continue
        if vao == "mang":
            time.sleep(1)
            continue
        if vao is None:
            tu_choi += 1
            if tu_choi < 2:
                time.sleep(3)
                continue
            VIEC_CON.append(f"Cam {ip}:{p} lộ ra sau khi đổi IP cam trước nhưng TỪ CHỐI mật khẩu cam đã lưu → sửa Pass cam rồi cài lại điểm")
            log(f"   ✖ Cam {ip}:{p} từ chối mật khẩu cam đã lưu")
            return None
        if vao[5] and vao[5] in da_doi:      # vẫn là cam vừa đổi: nó chưa chịu sang IP mới
            if time.time() - t0 > 8:      # quá 8 giây chưa đi mới là lạ; con đi nhanh thì không chờ thêm
                het = max(het, t0 + CHO_CAM_LO)
            if not da_kd and time.time() - t0 > 25:
                da_kd = True
                log(f"   Cam vừa đổi vẫn ở {ip} → ra lệnh khởi động lại để nhận IP mới")
                vao[2].khoi_dong()
            time.sleep(1.5)
            continue
        return vao
    log(f"   {ip}: không còn cam nào trả lời")
    return None


def _doi_cong_trong(ov, http, rtsp, dang_dung_cong, loi):
    """2.17.6 — cam từ chối cổng (vd PTZ Oryza điểm 38: 'Port in use' vì một dịch vụ khác trong cam giữ cổng đó):
    đọc cổng cam đang dùng, thử cổng web trống khác (giữ cổng video), rồi mới đổi cả cổng video. Trả (http, rtsp, mô tả) đã đặt được."""
    try:
        trong_cam = ov.doc_port()
    except Exception:
        trong_cam = {}
    giu = {v for k, v in trong_cam.items() if k not in ("HTTP", "RTSP")}
    log(f"   ⚠ Cam từ chối cổng {http}/{rtsp} ({str(loi)[:60]}) — cổng cam đang dùng: "
        + (", ".join(f"{k} {v}" for k, v in sorted(trong_cam.items())) or "không đọc được"))
    bo = set(dang_dung_cong) | giu | CONG_RIENG_HANG
    ung_h = [x for x in list(HTTP) + list(range(HTTP[-1] + 1, HTTP[-1] + 25)) if x != http and x not in bo]
    ung_r = [x for x in list(RTSP) + list(range(RTSP[-1] + 1, RTSP[-1] + 15)) if x != rtsp and x not in bo]
    thu = [(h, rtsp) for h in ung_h[:6]] + [(http, r) for r in ung_r[:3]] + [(h, r) for h, r in zip(ung_h[:4], ung_r[:4])]
    for h, r in thu:
        try:
            ov.dat_port(h, r)
        except Exception as e:
            log(f"     thử {h}/{r}: {str(e)[:50]}")
            continue
        bi = ", ".join(str(x) for x, y in ((http, h), (rtsp, r)) if x != y)
        mo_ta = f"cổng {bi} bị dịch vụ khác trong cam giữ" + (f" ({', '.join(f'{k} {v}' for k, v in trong_cam.items() if v in (http, rtsp) and k not in ('HTTP', 'RTSP'))})" if any(v in (http, rtsp) for k, v in trong_cam.items() if k not in ("HTTP", "RTSP")) else "")
        log(f"   ✔ Dùng cổng {h}/{r} thay cho {http}/{rtsp} — {mo_ta}; modem sẽ mở đúng cổng mới")
        return h, r, mo_ta
    raise RuntimeError(f"cam từ chối cổng {http}/{rtsp} và cả các cổng thay thế đã thử ({str(loi)[:60]})")


def _nham_diem(stt, d, cam, gw, xong, ket_qua, tm_cam=None):
    """2.18.2 — cam tại chỗ đang mang tên miền của điểm KHÁC trong dự án → đang cài nhầm điểm: dừng trước khi ghi bất cứ gì lên cam. True = đã dừng."""
    global GHI_DE_DDNS
    ip, port, khoa = cam[0], cam[1], cam[5]
    if tm_cam is None:
        tm_cam = ten_mien_tren_cam(nen_tang(ip, port), ip, port, *khoa)
    tm_app = str(d.get("domain") or "").strip().lower()
    khac = next((o for o, d2 in PHU_LY.items() if str(o) != str(stt) and tm_cam and str(d2.get("domain") or "").strip().lower() == tm_cam), None) if tm_cam != tm_app else None
    if khac is None:
        return False
    d2 = PHU_LY[khac]
    GHI_DE_DDNS = False
    _dung(stt, d, gw, "cau_hinh", "sai_diem",
          f"Cam ở đây đang mang tên miền {tm_cam} của điểm {d2.get('so_lm') or khac}: {d2.get('ten', '')}, "
          f"còn bạn đang cài điểm {d.get('so_lm') or stt}: {d['ten']} ({tm_app or 'chưa có tên miền'}). "
          f"App CHƯA đổi gì trên cam. Chuyển sang cài điểm {d2.get('so_lm') or khac}: {d2.get('ten', '')}.",
          xong, cam=ket_qua, dung_diem=str(khac), dung_ten=str(d2.get("ten", "")))
    return True


def _cau_khac_dai(ip, port, gw):
    p = gw.rsplit(".", 1)[0]
    return (f"Cam {ip}:{port} đang để IP dải khác modem ({p}.x) — điện thoại không vào được cam này. "
            f"Vào web cam bằng máy tính cắm thẳng vào cam (hoặc phần mềm của hãng), đổi cam sang nhận IP tự động (DHCP) "
            f"hoặc đặt IP {p}.2xx, rồi quét lại.")


def chay(stt, cam_user, cam_pw, modem_user, modem_pw, ds_ip=None):
    d = PHU_LY[str(stt)]
    so_hien = str(d.get("so_lm") or stt)      # 19/12: nhật ký gọi điểm bằng số ghim LiteMark như màn app
    log(f"=== Điểm {so_hien}: {d['ten']} — {d['domain']} — {d['so']} cam ===")
    may = ip_may()
    gw = GW or ".".join(may.split(".")[:3]) + ".1"
    log(f"Máy này {may}, modem {gw}")
    tien_do(5)
    global LY_DO_0CAM, TM_LECH, GHI_DE_DDNS, DUNG_VI_MAT_MODEM, CAI_THIEU, T0_CHAY, MODEM_TU_CHOI, _TK_CAM, SO_DICH
    SO_DICH = max(int(d.get("so") or 0), int(d.get("so_thuc") or 0))
    so_nhap = min(int(SO_NHAP or 0), len(HTTP))
    if so_nhap:
        SO_DICH = so_nhap
        log(f"Số cam của điểm do người cài nhập: {so_nhap} → không quét lại IP gốc để đếm")
    MODEM_TU_CHOI, _TK_CAM = False, (cam_user, cam_pw)
    T0_CHAY = time.time()
    DUNG.clear()
    KHOA_DUNG.clear()
    del VIEC_CON[:]
    LY_DO_0CAM = {}
    TM_LECH = {}
    DUNG_VI_MAT_MODEM = False
    xong = ["WiFi"]
    log(f"✔ Bước 1/6 · WiFi: điện thoại đang ở mạng của modem {gw}")
    # BƯỚC 2 — ĐĂNG NHẬP MODEM trước khi đụng tới cam: sai user/mật khẩu thì dừng, bắt nhập lại cho điểm này
    log("-- Bước 2/6 · Đăng nhập modem")
    import camlink_modem
    mdm0, igd0 = None, None
    try:
        mdm0 = camlink_modem.chuan_bi(gw, modem_user, modem_pw, log, pass_modem_yeu, CHUM["modem"], cho_khoa)
    except Exception as e:
        log(f"   · Trang quản trị modem: {str(e)[:80]}")
    ket = dict(camlink_modem.KET)
    modem_loi = None      # (loại, câu) — modem chưa vào được: BÁO NGAY nhưng vẫn cài cam (Huan 04/12 22:08), cuối lượt hỏi nhập lại
    if mdm0 is None:
        kieu = ket.get("ten") or {"vnpt_ax3000": "VNPT AX3000 / iGate", "owrt": "OpenWrt", "bcm": "VNPT iGate"}.get(ket.get("kieu"), "")
        if ket.get("loai") == "sai":
            modem_loi = ("sai_pass", f"Sai user hoặc mật khẩu modem (modem {kieu} từ chối: {', '.join(camlink_modem.DA_THU)})")
        elif ket.get("loai") == "khoa":
            modem_loi = ("khoa", f"Modem {kieu} khoá đăng nhập liên tục (nhập sai nhiều lần)")
        elif ket.get("loai") in ("noi_khac", "quyen", "mang", "la"):
            modem_loi = (ket["loai"], f"Modem {kieu}: " + (ket.get("cau") or "không đăng nhập được"))
        else:
            igd0 = upnp_tim()      # chưa nhận ra kiểu modem: còn UPnP thì vẫn mở port được
            if igd0:
                log("   · Chưa nhận ra kiểu modem nhưng modem bật UPnP → bước 5 mở port bằng UPnP")
            else:
                CAN_MAU.append("modem")
                modem_loi = ("chua_biet", "App chưa nhận ra loại modem này và modem tắt UPnP nên chưa mở port được — đã lưu mẫu modem để bổ sung")
        if modem_loi and modem_loi[0] != "mang":
            # 2.19.0 — KẸT ở modem là tự thu mẫu (kể cả khi đã nhận ra kiểu modem mà mọi khoá bị từ chối, như TT06 10/12):
            # khách dùng app không có ai bấm "Thu mẫu" hộ. Modem đã từ chối thì mẫu chỉ đọc trang công khai, không đăng nhập thêm.
            if "modem" not in CAN_MAU:
                CAN_MAU.append("modem")
            MODEM_TU_CHOI = modem_loi[0] in ("sai_pass", "khoa")
        if modem_loi:
            log(f"⚠ Bước 2/6 · Đăng nhập modem: {modem_loi[1]} → app vẫn cài cam, cuối lượt sẽ hỏi nhập lại user / mật khẩu modem")
    else:
        u_v, p_v = getattr(mdm0, "user", "") or modem_user, getattr(mdm0, "pw", "") or modem_pw
        if (u_v, p_v) != (modem_user, modem_pw) and (u_v, p_v) in [(u, p) for u, p, _ in CHUM["modem"]]:
            KHOA_DUNG["modem"] = (u_v, p_v)
        modem_user, modem_pw = u_v, p_v      # bước 5 vào lại modem bằng đúng khoá vừa vào được
        camlink_modem.dong(mdm0)             # modem chỉ cho một nơi đăng nhập: kiểm xong thoát, tới bước 5 vào lại
        log("✔ Bước 2/6 · Đăng nhập modem: đúng user / mật khẩu")
    if not modem_loi:
        xong.append("Đăng nhập modem")
    # 2.16.0 — IP CHUNG (CGNAT): IP WAN modem (qua UPnP) thuộc dải nội bộ / 100.64.0.0/10, hoặc khác IP nhìn từ ngoài → mở port vô ích
    la_cgnat, wan0, ngoai0 = False, "", ""
    f_quet = f_do = None
    if not ds_ip:      # 18/12: quét cam + dò ONVIF chạy ngay trong lúc dò UPnP (dò hụt mất 3 giây), không chờ nối tiếp
        ex_q = ThreadPoolExecutor(2)
        f_quet = ex_q.submit(quet, gw.rsplit(".", 1)[0] + ".0/24", {gw, may})
        f_do = ex_q.submit(do_onvif)
        ex_q.shutdown(wait=False)
    igd_kt = None
    kq_cg = {}

    def _xet_cgnat():      # 18/12: dò UPnP hụt mất 3 giây → chạy nền, không bắt bước quét cam chờ; nơi cần kết quả gọi _dong_bo_cgnat()
        w0 = n0 = ""
        cg = False
        try:
            igd_c = igd0 or upnp_tim()
            if igd_c:
                try:
                    _, t0 = upnp_goi(igd_c, "GetExternalIPAddress", {})
                    m0 = re.search(r"<NewExternalIPAddress>\s*([\d.]+)\s*<", t0 or "")
                    w0 = m0.group(1) if m0 else ""
                except Exception:
                    w0 = ""
            if w0:
                n0 = hoi_ip_ngoai()
                cg = _ip_chung(w0) or bool(n0 and w0 != n0)
            if cg:
                log(f"⚠ Bước 2/6 · Nhà mạng đang dùng IP chung (CGNAT): IP WAN modem {w0} ≠ IP nhìn từ ngoài {n0 or '(chưa hỏi được)'} "
                    "→ mở port không có tác dụng; app vẫn cài cam, bỏ bước mở port")
                if cau_ip_wan(w0):
                    log("   " + cau_ip_wan(w0))
        finally:
            kq_cg.update(cg=cg, w0=w0, n0=n0, igd=locals().get("igd_c"))
    th_cg = threading.Thread(target=_xet_cgnat, daemon=True)
    th_cg.start()

    def _dong_bo_cgnat():
        nonlocal la_cgnat, wan0, ngoai0, igd_kt
        th_cg.join(15)
        la_cgnat, wan0, ngoai0, igd_kt = bool(kq_cg.get("cg")), kq_cg.get("w0", ""), kq_cg.get("n0", ""), kq_cg.get("igd")
    tien_do(10)
    log("-- Bước 3/6 · Đăng nhập cam")
    if ds_ip:
        tim = {}
        for ip in ds_ip:
            p = next((p for p in PORT_QUET if mo(ip, p)), None)
            if p:
                tim[ip] = p
            else:
                log(f"  {ip}: không vào được")
    else:
        log("Quét mạng tìm cam ...")
        tim, kq_do = f_quet.result(), f_do.result()
    khac_dai = []      # 2.17.4: cam trả lời dò ONVIF nhưng đang ở dải IP khác modem → điện thoại không vào được
    if not ds_ip:
        mang = ipaddress.ip_network(gw.rsplit(".", 1)[0] + ".0/24", strict=False)
        for ip_d, port_d in kq_do.items():
            if ip_d in (gw, may):
                continue
            if DEM_DO.get(ip_d, 0) > 1:
                log(f"  Dò ONVIF: {DEM_DO[ip_d]} cam cùng trả lời ở {ip_d} (cam mới cùng IP xuất xưởng) → đặt IP từng con một")
            try:
                trong = ipaddress.ip_address(ip_d) in mang
            except ValueError:
                continue
            if not trong:
                khac_dai.append((ip_d, port_d))
                log(f"  ⚠ Dò ONVIF thấy cam {ip_d}:{port_d} nhưng cam đang ở dải IP khác modem ({mang}) — điện thoại không vào được")
            elif ip_d not in tim or tim[ip_d] != port_d and not mo(ip_d, tim[ip_d]):
                if ip_d not in tim:
                    log(f"  Dò ONVIF thấy thêm cam {ip_d}:{port_d} (cổng web ngoài dải quét)")
                tim[ip_d] = port_d
    trung_san = set()      # 2.33.0: IP app cấp mà có ≥ 2 cam cùng giữ (bản cũ cấp trùng). Dò 2 lần, mã từng cam phải lặp lại y nguyên mới tin
    for ip_d in [x for x in tim if DEM_DO.get(x, 0) > 1 and x.rsplit(".", 1)[0] == gw.rsplit(".", 1)[0] and 0 <= int(x.rsplit(".", 1)[1]) - IP_TU < len(HTTP)]:
        truoc = set(MA_DO.get(ip_d) or ())
        dem0 = dict(DEM_DO)
        do_onvif()
        if len(truoc & set(MA_DO.get(ip_d) or ())) > 1:
            trung_san.add(ip_d)
            log(f"  ⚠ {len(truoc)} cam đang TRÙNG IP {ip_d} → app tách lại từng con")
        DEM_DO.clear()
        DEM_DO.update(dem0)
    dem_goc = dict(DEM_DO)
    if not tim and not ds_ip:      # quét nhanh không thấy cam nào → quét đầy đủ mọi IP, mọi cổng như trước
        tim = quet(gw.rsplit(".", 1)[0] + ".0/24", {gw, may}, day_du=True)
    if not tim and _cap_dang_cho():      # không thấy cam nào nhưng có cam vừa được cấp IP lúc nãy → nó đang khởi động, chờ nó
        log(f"  Cam đã cấp IP lần trước đang khởi động lại → chờ tối đa {CHO_LEN_IP} giây …")
        for o_c in sorted(_cap_dang_cho()):
            ip_c = f"{gw.rsplit('.', 1)[0]}.{IP_TU + o_c}"
            p_c = next((p for p in dict.fromkeys([80, HTTP[o_c]]) if cho_len(ip_c, p, CHO_LEN_IP / 2)), None)
            if p_c:
                tim[ip_c] = p_c
    cams = []
    tien_do(15)
    khoa_cam = {}                       # ip → (user, pass) cam này vào được bằng khoá dự phòng
    ghi_de_ddns, GHI_DE_DDNS = GHI_DE_DDNS, False
    cai_truoc, CAI_THIEU = CAI_THIEU, False
    sai_pass, khong_onvif = [], []      # để khi ra 0 cam thì nói được VÌ SAO
    unv_tt = {}                         # ip → (trạng thái, câu báo) của bước khai báo cam Uniview
    for ip in sorted(tim, key=lambda x: int(x.split(".")[-1])):
        if camlink_oryza.da_khai_bao(ip, tim[ip]) is False:      # cam MỚI chưa có mật khẩu → tự khai báo lần đầu bằng user/pass của hệ thống
            log(f"  Cam {ip}:{tim[ip]} còn MỚI (chưa khai báo lần đầu) → tự tạo mật khẩu quản trị theo user/pass cam đã lưu …")
            ok_kb, u_kb, tb_kb = camlink_oryza.khai_bao_lan_dau(ip, tim[ip], cam_user, cam_pw)
            log(f"  {'✔' if ok_kb else '✖'} {ip}: {tb_kb}")
            if ok_kb:
                if u_kb != cam_user:
                    log(f"  ⚠ Cam bắt buộc tên user quản trị là «{u_kb}» (khác «{cam_user}» đang lưu) → lần chạy này dùng «{u_kb}»; sửa User cam trong app cho khớp.")
                    cam_user = u_kb
                time.sleep(3)
        try:      # cam Uniview: còn mật khẩu xuất xưởng thì tự đổi sang mật khẩu cam của hệ thống (như khai báo lần đầu)
            import camlink_unv
            if ip != gw and camlink_unv.la_unv(ip, tim[ip]):
                tt_u, u_u, tb_u = camlink_unv.khai_bao_lan_dau(ip, tim[ip], cam_user, cam_pw, log, CHUM["cam"], cho_khoa)
                unv_tt[ip] = (tt_u, tb_u)
                log(f"  {'✔' if tt_u in ('san', 'moi') else '✖'} Cam UNV {ip}:{tim[ip]}: {tb_u}")
                if tt_u == "san" and camlink_unv.KHOA_VAO:
                    khoa_cam[ip] = (camlink_unv.KHOA_VAO["user"], camlink_unv.KHOA_VAO["pw"])
                elif tt_u in ("san", "moi") and u_u != cam_user:
                    log(f"  ⚠ Cam UNV dùng user quản trị «{u_u}» (khác «{cam_user}» đang lưu) → lần chạy này dùng «{u_u}»; sửa User cam trong app cho khớp.")
                    cam_user = u_u
                if tt_u == "moi":
                    time.sleep(3)
                if tt_u not in ("san", "moi"):      # chưa có user/pass đúng → KHÔNG thử tiếp qua ONVIF (mỗi lần sai làm cam khoá lâu hơn)
                    sai_pass.append((ip, tim[ip]))
                    continue
        except Exception as e:
            log(f"  · UNV {ip}: {str(e)[:100]}")
        ov = Onvif(ip, tim[ip], *khoa_cam.get(ip, (cam_user, cam_pw)))
        if ov.co():
            try:
                tt = ov.thong_tin()
            except Exception as e:
                tt = None
                da_thu = ["mật khẩu cam đã lưu ✖"]
                if ip not in unv_tt:      # CHÙM KHOÁ: cam từ chối mật khẩu đã lưu → thử lần lượt tối đa 2 mật khẩu dự phòng rồi mới kết luận
                    for u2, p2, nhan in [x for x in CHUM["cam"] if x[1] and (x[0], x[1]) != (cam_user, cam_pw)][:2]:
                        ov2 = Onvif(ip, tim[ip], u2, p2)
                        try:
                            tt = ov2.thong_tin()
                        except Exception:
                            da_thu.append(nhan + " ✖")
                            continue
                        ov, khoa_cam[ip] = ov2, (u2, p2)
                        log(f"  ✔ Cam {ip}:{tim[ip]} vào được bằng {nhan} (khác mật khẩu cam đã lưu) — giữ nguyên mật khẩu này trên cam, ghi nhớ riêng cho điểm")
                        break
                if tt is None:
                    log(f"  {ip}:{tim[ip]} có ONVIF nhưng không đăng nhập được ({e}); đã thử: {', '.join(da_thu)} → kiểm tra user/pass cam")
                    sai_pass.append((ip, tim[ip]))
                    continue
            cams.append((ip, tim[ip], ov, tt))
            log(f"  Cam {ip}:{tim[ip]} — {tt['hang']} {tt['model']}")
        else:
            khong_onvif.append((ip, tim[ip]))
    if not cams:
        CAN_MAU.append("cam")
        ly_do = []
        if not tim:
            ly_do.append(f"Không thấy thiết bị nào trong mạng {gw.rsplit('.', 1)[0]}.x ngoài modem → cam chưa lên mạng. "
                         "Kiểm nguồn cam, dây mạng cam–modem; điện thoại phải ở đúng WiFi modem của điểm.")
        for ip, port in list(sai_pass) + list(khong_onvif):      # cam Uniview: nói đúng theo kết quả bước khai báo
            if ip in unv_tt:
                tt_u, tb_u = unv_tt[ip]
                if tt_u in ("sai", "loi", "khoa"):
                    ly_do.append(f"Cam UNV {ip}:{port} — {tb_u}.")
                elif (ip, port) in khong_onvif:
                    ly_do.append(f"Cam UNV {ip}:{port} đăng nhập được nhưng ONVIF không trả lời → mở web cam http://{ip}{'' if port == 80 else ':' + str(port)}, "
                                 "vào Setup → Network → Port (hoặc mục ONVIF) bật ONVIF, rồi cài lại. Bấm 'Thu mẫu thiết bị' gửi Claude để app tự làm bước này.")
                else:
                    ly_do.append(f"Cam UNV {ip}:{port} đăng nhập trang web được nhưng ONVIF từ chối user «{cam_user}» → trên web cam vào mục ONVIF/User kiểm tra tài khoản ONVIF, rồi cài lại.")
        sai_pass = [x for x in sai_pass if x[0] not in unv_tt]
        khong_onvif = [x for x in khong_onvif if x[0] not in unv_tt]
        for ip, port in sai_pass:
            ly_do.append(f"Cam {ip}:{port} có trả lời nhưng TỪ CHỐI user «{cam_user}» / mật khẩu cam đã lưu → "
                         "sửa user/pass cam trong Cài đặt chung (hoặc nhập riêng cho điểm này) rồi cài lại.")
        for ip, port in khong_onvif:
            try:
                nt = nen_tang(ip, port)
            except Exception:
                nt = "khac"
            if nt == "unv":
                ly_do.append(f"{ip}:{port} là cam UNV nhưng chưa cho app vào (ONVIF không trả lời) → cam mới chưa đặt mật khẩu lần đầu, hoặc ONVIF đang tắt. "
                             f"App chưa tự kích hoạt được UNV: mở http://{ip}{'' if port == 80 else ':' + str(port)} bằng Chrome, đặt mật khẩu TRÙNG mật khẩu cam đã lưu trong app, rồi cài lại.")
            else:
                ly_do.append(f"{ip}:{port} có trong mạng nhưng app không nhận ra là cam (ONVIF không trả lời) → nếu đây là cam: bật ONVIF / kích hoạt cam trên web cam, hoặc bấm 'Thu mẫu thiết bị' gửi Claude.")
        for ip_k, port_k in khac_dai:
            ly_do.insert(0, _cau_khac_dai(ip_k, port_k, gw))
        for l in ly_do:
            log("✖ " + l)
        LY_DO_0CAM = {"stt": stt, "ly_do": ly_do}
        tu_thu_mau(cam_user, cam_pw)
        return _dung(stt, d, gw, "cam", "khong_thay", " ".join(ly_do) or "Không tìm thấy cam nào trong mạng modem", xong)
    if sai_pass:      # có cam từ chối mật khẩu → DỪNG trước khi cấu hình bất kỳ cam nào, hỏi đúng cam đó
        ip_s, port_s = sai_pass[0]
        cau = (f"Cam UNV {ip_s}: {unv_tt[ip_s][1]}" if ip_s in unv_tt and unv_tt[ip_s][1] else
               f"Cam {ip_s} từ chối user «{cam_user}» / mật khẩu cam đã lưu")
        return _dung(stt, d, gw, "cam", "sai_pass", cau + " — nhập lại user và mật khẩu cam của điểm này", xong, ip=ip_s)
    so_file = so_nhap or int(d.get("so") or 0)
    thieu = max(0, so_file - len(cams))
    xong.append("Đăng nhập cam")
    log(f"✔ Bước 3/6 · Đăng nhập cam: vào được {len(cams)} cam")
    log("-- Bước 4/6 · Cấu hình cam (IP, port, DDNS)")
    if len(cams) != d["so"]:
        log(f"⚠ Tìm thấy {len(cams)} cam, file ghi {d['so']} cam")
    cam_goc = (cam_user, cam_pw)
    for ip, port in sai_pass:      # cam này app không vào được nhưng các cam khác vẫn cài tiếp
        VIEC_CON.append(f"Cam {ip}:{port} TỪ CHỐI mọi mật khẩu app có (mật khẩu hệ thống + mật khẩu xuất xưởng của hãng) → cam đã bị đặt mật khẩu khác: sửa Pass cam cho đúng hoặc reset cam rồi cài lại điểm (các cam khác đã cài xong).")
    dung = {khoa_cam.get(c[0], cam_goc) for c in cams}
    if len(dung) == 1 and dung != {cam_goc}:
        KHOA_DUNG["cam"] = next(iter(dung))
    elif len(dung) > 1:
        VIEC_CON.append("Các cam trong điểm đang dùng mật khẩu KHÁC NHAU → kiểm tra từ xa sau này chỉ vào được một phần; nên đặt lại cho cùng một mật khẩu.")

    # 2.17.4 — GIỮ SỐ CAM ĐÃ CÓ: cam đang ở .200–.205 giữ đúng số (IP + port) của nó; cam mới lấy số TRỐNG kế tiếp,
    # không lấy IP đang có thiết bị khác dùng → thêm cam vào điểm đã cài không làm trùng IP / lệch port cam cũ.
    dau = gw.rsplit(".", 1)[0]
    so_cua, da_lay, mac_cua = {}, set(), {}
    cho_cap = _cap_dang_cho()
    o_goc = {c[0]: c[1] for c in cams if not 0 <= int(c[0].rsplit(".", 1)[1]) - IP_TU < len(HTTP)}      # cam còn ở IP gốc của nhà sản xuất
    # 17/12 (anh Huan): còn cam ở IP gốc là phải đổi IP rồi QUÉT LẠI IP đó tới khi không còn con nào — kể cả điểm ghi 1 cam
    tung_buoc = bool(o_goc) or len(cams) > 1 or so_file > 1 or bool(cho_cap) or any(dem_goc.get(c[0], 0) > 1 for c in cams)
    for c in cams:
        mac_cua[c[0]] = _mac(c[2]) if tung_buoc or CAP else ""
        o = int(c[0].rsplit(".", 1)[1]) - IP_TU
        if 0 <= o < len(HTTP) and o not in da_lay and c[0] not in trung_san:
            so_cua[c[0]], _ = o, da_lay.add(o)
    xep_lai = set()
    if so_nhap:
        # TT36 18/12: người cài nói điểm N cam. Cam đang trả lời + cam vừa được cấp IP trong chính lần bấm này (đang khởi động) đủ N
        # → đó là cam của điểm, đứng ở N số đầu. Chỗ giữ từ các lần bấm TRƯỚC của cam không còn trả lời thì bỏ, không ngồi chờ nó;
        # cam đang đứng ở số > N thì xếp lại vào số trống; cam lạ ngoài N cam để yên.
        song_tat = {mac_cua[c[0]] for c in cams if mac_cua[c[0]]}
        moi_giu = {m for m, r in CAP.items() if m not in song_tat and float(r.get("luc") or 0) >= CAP_TU
                                                              and 0 <= time.time() - float(r.get("luc") or 0) < CAP_HAN}
        if len(cams) + len(moi_giu) >= so_nhap:
            cams = sorted(cams, key=lambda c: (so_cua.get(c[0], 99), 0 if mac_cua[c[0]] in CAP else 1, c[0]))[:max(0, so_nhap - len(moi_giu))]
            song = {mac_cua[c[0]] for c in cams if mac_cua[c[0]]}
            for m in [m for m in CAP if m not in song and m not in moi_giu]:
                if m not in song_tat:
                    log(f"   Điểm nhập {so_nhap} cam, đã đủ {so_nhap} cam → bỏ chỗ giữ {dau}.{IP_TU + int(CAP[m].get('so') or 0)} của cam không còn trả lời")
                CAP.pop(m)
            ban = {int(CAP[m].get("so") or 0) for m in moi_giu}
            for c in cams:
                o, m = so_cua.get(c[0]), mac_cua[c[0]]
                if o is not None and o < so_nhap and o not in ban:
                    continue
                if o is not None:
                    so_cua.pop(c[0]); da_lay.discard(o)
                if m in CAP and (o is not None or not 0 <= int(CAP[m].get("so") or 0) < so_nhap or int(CAP[m].get("so") or 0) in da_lay):
                    CAP.pop(m)
                if o is not None or m not in CAP:
                    xep_lai.add(c[0])
            for k in [k for k in list(so_cua) if k not in {c[0] for c in cams}]:
                da_lay.discard(so_cua.pop(k))
            if CAP_GHI:
                try:
                    CAP_GHI(dict(CAP))
                except Exception:
                    pass
            cho_cap = _cap_dang_cho()
    dang_dung = set(tim) | {gw, may}
    for c in cams:
        if c[0] in so_cua:
            continue
        o = _so_trong(mac_cua[c[0]], c[0], dau, da_lay, dang_dung, tach=c[0] in trung_san or c[0] in xep_lai)
        if o is None:
            return _dung(stt, d, gw, "cau_hinh", "loi", f"Điểm có {len(cams)} cam — vượt {len(HTTP)} cam app cấp được IP/port tự động", xong)
        so_cua[c[0]], _ = o, da_lay.add(o)
    cams = sorted([(c[0], c[1], c[2], c[3], so_cua[c[0]], khoa_cam.get(c[0], cam_goc)) for c in cams], key=lambda c: c[4])
    moi_doi = {}         # số cam → MAC: cam vừa đổi IP trong lượt này, còn phải đổi cổng
    loi_cam = []         # [(loại, câu)] cam hỏng: ghi lại, làm tiếp cam khác, cuối bước mới dừng
    ket_qua, luat = [], []
    if tung_buoc:
        # 2.33.0 (ý anh Huan 16/12 12:30) — CẤP IP TỪNG BƯỚC, KHÔNG CHỜ: con nào vào được là giữ số + đổi IP ngay rồi sang con kế tiếp ở IP cũ;
        # mọi cam khởi động CÙNG LÚC, xong mới chờ chung một lần. Đổi IP trước, đổi cổng sau: cam đã đứng riêng một IP thì không nhầm cam nữa.
        ngoai = _nham_diem(stt, d, cams[0], gw, xong, ket_qua) if cams else None
        if ngoai:
            return None
        gioi = so_nhap or len(HTTP)      # 17/12: không dừng theo số LiteMark / số tối đa của dự án, chỉ dừng khi hết cam ở IP gốc (hoặc hết suất IP/cổng)
        hang, ds_moi, da_doi, da_dat_tai, xem_lai = list(cams), [], set(), {}, []

        def _them(ip, port, con, t_doi):
            ke = _cam_ke_tiep(ip, port, con, cam_goc, da_doi - {""}, t_doi)
            o = _so_trong(ke[5], ip, dau, da_lay, dang_dung) if ke else None
            if ke and o is None:
                log(f"   ⚠ Thấy thêm cam {ip}:{ke[1]} nhưng đã hết số IP/port app cấp tự động ({len(HTTP)} cam)")
            elif ke:
                da_lay.add(o)
                mac_cua[ip] = ke[5]
                log(f"  Cam kế tiếp {ip}:{ke[1]} — {ke[3].get('hang', '')} {ke[3].get('model', '')} → cấp số {o + 1}")
                hang.insert(0, (ip, ke[1], ke[2], ke[3], o, ke[4]))
        dem_co = lambda: len(ds_moi) + len(hang) + len(loi_cam) + len([o for o in _cap_dang_cho() if o not in da_lay])
        while hang or xem_lai:
            if not hang:      # đã đổi hết cam thấy được → quét lại từng IP gốc, còn con nào thì làm tiếp con đó
                x_l = xem_lai.pop(0)
                if len(da_lay) < gioi:
                    _them(*x_l)
                continue
            if DUNG_VI_MAT_MODEM:
                return _dung(stt, d, gw, "cau_hinh", "mat_modem", "Mất kết nối modem quá 2 phút (modem khởi động lại / rớt WiFi) — vào lại WiFi modem rồi cài lại điểm này", xong)
            ip, port, ov, tt, i, khoa_c = hang.pop(0)
            ip_moi = f"{dau}.{IP_TU + i}"
            mac = mac_cua.get(ip) or _mac(ov)
            if ip == ip_moi:
                if mac in CAP and not CAP[mac].get("xong"):
                    moi_doi[i] = mac      # lần trước đã đổi IP, chưa kịp đổi cổng
                ds_moi.append((ip, port, ov, tt, i, khoa_c))
                continue
            log(f"-- Cam {i + 1}: {ip} → {ip_moi}" + (f" (MAC {mac})" if mac else ""))
            _cap_dat(mac, i)
            try:
                token = ov.token_mang()[0]
                ov.dat_gw_dns(gw)
                try:
                    ov.dat_ip(token, ip_moi)
                except requests.RequestException:
                    pass      # cam đổi IP ngay nên cắt kết nối trước khi trả lời — có nhận hay không thì lát nữa kiểm ở IP mới
            except Exception as e:
                CAP.pop(mac, None)
                log(f"   ✖ Cam {i + 1}: {e}")
                ket_qua.append({"so": i + 1, "ip": ip_moi, "http": HTTP[i], "rtsp": RTSP[i], "model": tt["model"], "hang": tt.get("hang", ""), "serial": tt.get("serial", ""), "mac": mac, "ok": False, "ghi": [f"LỖI: {e}"]})
                loi_cam.append(("loi", f"Cam {i + 1} ({ip}): {e}"))
                continue
            moi_doi[i] = mac
            da_doi.add(mac)
            ds_moi.append((ip_moi, port, Onvif(ip_moi, port, *khoa_c), tt, i, khoa_c))
            da_dat_tai[ip] = da_dat_tai.get(ip, 0) + 1
            con = dem_goc.get(ip, 0) - da_dat_tai[ip]
            if dem_co() >= gioi:
                if con > 0 and not so_nhap:      # người cài đã nhập số cam: làm đủ số đó là xong, không báo cam dư
                    VIEC_CON.append(f"Điểm có hơn {gioi} cam (dò ONVIF còn {con} cam ở {ip}) — vượt số cam tối đa mỗi điểm của dự án, "
                                    f"cam dư chưa cài: kiểm lại, cần thì tăng 'Số cam tối đa mỗi điểm'")
                    log(f"   ⚠ Đã đủ {gioi} cam (tối đa mỗi điểm) mà dò ONVIF còn {con} cam ở {ip} → không cài thêm")
            elif con > 0:      # gói dò đếm chắc còn cam ở IP này → lấy tiếp ngay
                _them(ip, port, con, time.time())
            else:
                xem_lai.append((ip, port, 0, time.time()))
        het_cho = time.time() + CHO_LEN_IP
        for o, m in sorted(_cap_dang_cho().items()):      # cam cấp IP từ lượt trước, lúc quét chưa lên
            if o in da_lay or (CAP.get(m, {}).get("xong") and len(da_lay) >= SO_DICH):      # đã đủ cam: con đã xong mà đang im thì giữ IP, không bắt thợ chờ
                continue
            ip_c = f"{dau}.{IP_TU + o}"
            log(f"   Cam {o + 1} đã nhận {ip_c} từ lần trước, đang khởi động → chờ …")
            p_c = None
            while not p_c and not DUNG_VI_MAT_MODEM and time.time() < het_cho:
                p_c = next((p for p in dict.fromkeys([80, HTTP[o]] + PORT_QUET) if mo(ip_c, p, 0.7)), None)
                if not p_c:
                    time.sleep(1.5)
            tt_c = None
            for k_c in [cam_goc] + [(x[0], x[1]) for x in CHUM["cam"] if x[1] and (x[0], x[1]) != tuple(cam_goc)][:2] if p_c else []:
                try:
                    ov_c = Onvif(ip_c, p_c, *k_c)
                    tt_c = ov_c.thong_tin()
                    break
                except Exception:
                    continue
            da_lay.add(o)
            if tt_c:
                moi_doi[o] = m
                ds_moi.append((ip_c, p_c, ov_c, tt_c, o, k_c))
            else:
                ket_qua.append({"so": o + 1, "ip": ip_c, "http": HTTP[o], "rtsp": RTSP[o], "model": "", "mac": m, "ok": False, "ghi": [f"đã nhận IP {ip_c} nhưng chưa lên lại"]})
                loi_cam.append(("loi", f"Cam {o + 1}: đã nhận IP {ip_c} nhưng chưa lên lại — kiểm nguồn cam (IP này vẫn giữ riêng cho cam đó)"))
        cams = sorted(ds_moi, key=lambda c: c[4])
        if moi_doi:
            log(f"   Đã cấp IP {len(moi_doi)} cam, các cam đang khởi động cùng lúc → chờ lên (tối đa {CHO_LEN_IP} giây) …")
    het_len = time.time() + CHO_LEN_IP
    khoa_so = {}      # số cam → khoá vào được cam đó
    CHENH = []
    # 18/12: MỞ CỔNG MODEM NGAY KHI TỪNG CAM ĐẶT XONG CỔNG, trong lúc cam còn chờ RTSP lên (trước: cam xong hết mới vào modem, thêm từng luật nối tiếp).
    # Một phiên modem duy nhất, xong là đăng xuất trước bước 5. Hỏng chỗ nào thì bước 5 làm lại chỗ đó như cũ.
    import queue
    hang_modem, mo_luot, phien = queue.Queue(), set(), [None]      # phien[0]: phiên modem còn mở để bước 5 dùng tiếp (không đăng nhập thêm lần nào)

    def _tho_modem():
        m_s = None
        try:
            while True:
                viec_m = hang_modem.get()
                if viec_m is None:
                    return
                if m_s is None:
                    _dong_bo_cgnat()
                    if la_cgnat or mdm0 is None or igd0 or igd_kt:      # có UPnP thì bước 5 mở qua UPnP (nhanh sẵn), IP chung thì không mở
                        return
                    m_s = camlink_modem.chuan_bi(gw, modem_user, modem_pw, log_goc, pass_modem_yeu, [], cho_khoa)
                ten_m, p_m, ip_m = viec_m
                ok_m, _ = m_s.them_nat(ten_m, p_m, ip_m)
                if ok_m:
                    mo_luot.add((p_m, ip_m))
                    MO_SOM.add((p_m, ip_m))
                    log_goc(f"   ✔ modem: đã mở cổng {p_m} → {ip_m} (trong lúc chờ cam)")
        except Exception as e_m:
            log_goc(f"   · mở cổng modem sớm chưa được ({str(e_m)[:80]}) → bước 5 mở")
        finally:
            while not hang_modem.empty():
                hang_modem.get_nowait()
            phien[0] = m_s
    th_modem = threading.Thread(target=_tho_modem, daemon=True)
    th_modem.start()
    ex_ng = ThreadPoolExecutor(1)      # IP của điểm nhìn từ ngoài: hỏi sẵn trong lúc chờ cam, bước 6 dùng
    f_ngoai = ex_ng.submit(hoi_ip_ngoai)
    ex_ng.shutdown(wait=False)
    _TIEP = object()
    log_goc = log
    buoc_td, khoa_td = [0], threading.Lock()

    def _td(x):      # nhiều cam chạy cùng lúc: % tăng theo số mốc đã qua của mọi cam (4 mốc mỗi cam), không lùi
        if len(cams) < 2:
            return tien_do(x)
        with khoa_td:
            buoc_td[0] += 1
            tien_do(min(75, 20 + 55 * buoc_td[0] / (4 * len(cams))))

    def _mot_cam(vt):      # 18/12: mỗi cam một luồng — trước làm nối tiếp, cam sau phải chờ cam trước đổi cổng + lên RTSP xong
        global TM_LECH
        ip, port, ov, tt, i, khoa_c = cams[vt]
        log = log_goc if len(cams) < 2 else (lambda t_, _n=i + 1: log_goc(f"   [cam {_n}] " + t_[3:] if t_.startswith("   ") else t_))

        if DUNG_VI_MAT_MODEM:
            return _dung(stt, d, gw, "cau_hinh", "mat_modem", "Mất kết nối modem quá 2 phút (modem khởi động lại / rớt WiFi) — vào lại WiFi modem rồi cài lại điểm này",
                         xong, cam=ket_qua)
        ip_moi, http, rtsp = f"{gw.rsplit('.', 1)[0]}.{IP_TU + i}", HTTP[i], RTSP[i]
        cam_user, cam_pw = khoa_c      # cam nào vào bằng khoá dự phòng thì các bước sau dùng đúng khoá đó
        td0, td1 = 20 + 55 * vt / max(1, len(cams)), 55 / max(1, len(cams))      # mỗi cam chiếm đều khoảng 20–75%
        khoa_so[i + 1] = khoa_c
        _td(td0)
        log(f"-- Cam {i + 1}: {ip}:{port} → {ip_moi}  HTTP {http}  RTSP {rtsp}")
        kq = {"so": i + 1, "ip": ip_moi, "http": http, "rtsp": rtsp, "model": tt["model"], "hang": tt.get("hang", ""), "serial": tt.get("serial", ""), "ghi": []}
        try:
            if i in moi_doi:
                kq["mac"] = moi_doi[i]
                if not cho_len(ip, port, max(5, het_len - time.time())):
                    raise RuntimeError(f"đã nhận IP {ip_moi} nhưng chưa lên lại (IP này vẫn giữ riêng cho cam đó)")
            token, mac = ov.token_mang()
            kq["mac"] = mac
            ma_cam = mac.strip().lower() or _mac(ov)
            if i in moi_doi and ma_cam and moi_doi[i] and ma_cam != moi_doi[i]:
                log(f"   ⚠ Ở {ip} là cam {ma_cam}, không phải {moi_doi[i]} → ghi lại đúng cam")
            _cap_dat(ma_cam, i, ip == ip_moi and i not in moi_doi)
            nt = nen_tang(ip, port)
            if vt == 0:      # DDNS chỉ nhập ở cam số nhỏ nhất của điểm (một modem một tên miền)
                tm_cam = ten_mien_tren_cam(nt, ip, port, cam_user, cam_pw)
                tm_app = str(d.get("domain") or "").strip().lower()
                # 2.18.2 — KIỂM ĐÚNG ĐIỂM: cam tại chỗ đang mang tên miền của một điểm KHÁC trong dự án → đang cài nhầm điểm.
                # Dừng trước khi ghi bất cứ gì lên cam, không mời ghi đè (kể cả khi đã bấm "ghi tên miền app lên cam").
                if _nham_diem(stt, d, cams[vt], gw, xong, ket_qua, tm_cam):
                    sai_diem[0] = True
                    return None
                ev_kiem.set()      # đúng điểm rồi → các cam khác được phép ghi
                try:
                    if tm_cam and tm_cam != tm_app and not ghi_de_ddns:
                        # cam (cài tay / cài trước) đang dùng tên miền khác → KHÔNG tự ghi đè, để người dùng chọn sau lượt chạy
                        TM_LECH = {"stt": stt, "cam": tm_cam, "app": tm_app}
                        kq["ghi"].append(f"Cam đang dùng tên miền {tm_cam}, khác {tm_app or '(chưa có)'} của điểm — CHƯA ghi đè, chờ bạn chọn")
                        log(f"   ⚠ {kq['ghi'][-1]}")
                    elif not tm_app:
                        kq["ghi"].append("DDNS bỏ trống (điểm chưa có tên miền)")
                    elif tm_cam and tm_cam == tm_app and not ghi_de_ddns:      # việc đã xong từ lần trước → giữ nguyên, không ghi lại
                        kq["ghi"].append("DDNS đã đúng sẵn — giữ nguyên")
                    elif nt == "oryza":
                        kq["ghi"].append(camlink_oryza.dat_ddns(ip, port, cam_user, cam_pw, d["domain"], d["u"], d["p"]))
                        log(f"   ✔ {kq['ghi'][-1]}")
                    elif ip == ip_moi and port == http and nt in ("isapi", "dahua"):
                        pass  # Hik/Dahua đã đúng sẵn: giữ nguyên DDNS (hai hãng này app chưa đọc được tên miền trên cam)
                    elif nt == "isapi":
                        ddns_isapi(ip, port, cam_user, cam_pw, d["domain"], d["u"], d["p"])
                        kq["ghi"].append("DDNS đã nhập")
                    elif nt == "dahua":
                        ddns_dahua(ip, port, cam_user, cam_pw, d["domain"], d["u"], d["p"])
                        kq["ghi"].append("DDNS đã nhập")
                    elif nt == "unv":
                        import camlink_unv
                        kq["ghi"].append(camlink_unv.dat_ddns(ip, port, cam_user, cam_pw, d["domain"], d["u"], d["p"]))
                        log(f"   ✔ {kq['ghi'][-1]}")
                    else:
                        raise RuntimeError("hãng này chưa có lệnh DDNS — bấm 'Thu mẫu thiết bị' gửi Claude")
                except Exception as e:
                    kq["ghi"].append(f"DDNS CHƯA nhập: {e}")
                    CAN_MAU.append("cam")
                    log(f"   ⚠ DDNS: {e}")
                    ket_qua.append(kq)
                    tu_thu_mau(cam_user, cam_pw)
                    return _dung(stt, d, gw, "cau_hinh", "ddns", f"Cam {i + 1} ({ip}): chưa nhập được DDNS — {e}", xong, cam=ket_qua)
            if ip == ip_moi and port != http and i not in moi_doi:      # 2.17.6: cam đã ở đúng IP nhưng thợ đặt tay cổng khác (vd PTZ điểm 38: 8088) → cổng chạy tốt thì GIỮ
                try:
                    r0 = ov.doc_port().get("RTSP") or rtsp
                except Exception:
                    r0 = rtsp
                cong_khac = {k_["http"] for k_ in ket_qua} | {k_["rtsp"] for k_ in ket_qua} | {HTTP[k] for k in da_lay if k != i} | {RTSP[k] for k in da_lay if k != i}
                if port not in cong_khac and r0 not in cong_khac and mo(ip, r0, 1):
                    log(f"   Cam {i + 1} đang chạy cổng {port}/{r0} do thợ đặt (quy ước {http}/{rtsp}) → giữ nguyên, modem mở theo cổng này")
                    http, rtsp = port, r0
                    kq["http"], kq["rtsp"] = http, rtsp
            if ip == ip_moi and port == http and mo(ip, rtsp, 1):
                kq["ok"] = True
                kq["ghi"].append("Đã đúng sẵn — giữ nguyên, không đổi gì")
                _cap_dat(ma_cam, i, True)
                luat.extend([(f"cam{i + 1}", http, ip_moi), (f"cam{i + 1}_rtsp", rtsp, ip_moi)])
                log(f"   ✔ Cam {i + 1} đã đúng sẵn (IP {ip_moi}, HTTP {http}, RTSP {rtsp}) — giữ nguyên")
                ket_qua.append(kq)
                return _TIEP
            _td(td0 + td1 * 0.25)
            if vt > 0:      # 2.18.2: cam số nhỏ nhất kiểm ĐÚNG ĐIỂM xong thì cam khác mới được ghi (trong lúc đó vẫn chờ lên, đọc thông tin song song)
                ev_kiem.wait(max(5, het_len - time.time()) + 30)
                if sai_diem[0]:
                    return _TIEP
            if i not in moi_doi:
                ov.dat_gw_dns(gw)
            loi_port = None
            https_gop = False
            try:
                if nt != "unv" and 0 < i < len(HTTPS):
                    try:
                        ov.dat_port_https(http, rtsp, HTTPS[i])
                        https_gop = True
                    except Exception:      # cam không nhận lệnh gộp → làm như cũ, cổng HTTPS đổi riêng ở bước sau
                        ov.dat_port(http, rtsp)
                else:
                    ov.dat_port(http, rtsp)
            except Exception as e_port:
                if re.search(r"in use|already|conflict|occupied|trùng", str(e_port), re.I):      # 2.17.6: cổng bị dịch vụ khác trong cam giữ → tự lấy cổng trống
                    dd_cong = {k_["http"] for k_ in ket_qua} | {k_["rtsp"] for k_ in ket_qua} | {HTTP[k] for k in da_lay if k != i} | {RTSP[k] for k in da_lay if k != i}
                    http, rtsp, mo_ta = _doi_cong_trong(ov, http, rtsp, dd_cong, e_port)
                    kq["http"], kq["rtsp"] = http, rtsp
                    kq["ghi"].append(f"Dùng cổng {http}/{rtsp}: {mo_ta}")
                elif nt != "unv":
                    raise
                else:
                    loi_port = e_port
            if loi_port is not None:
                import camlink_unv      # cam Uniview: ONVIF không đổi được port → đổi qua LAPI
                log(f"   · ONVIF không đổi được port ({str(loi_port)[:60]}) → đổi qua LAPI của UNV")
                camlink_unv.dat_port(ip, port, cam_user, cam_pw, http, rtsp)
            log(f"   port xong, chờ cam mở {ip}:{http} ...")
            if not cho_len(ip, http, 150 if nt == "unv" else 60):
                raise RuntimeError("cam không mở port HTTP mới")
            ov.port = http
            _td(td0 + td1 * 0.5)
            if i not in moi_doi:
                ov.dat_ip(token, ip_moi)
                log(f"   đặt IP xong, chờ cam lên {ip_moi}:{http} ...")
            if not cho_len(ip_moi, http, 120):
                raise RuntimeError(f"cam không lên lại ở {ip_moi}:{http}")
            _td(td0 + td1 * 0.75)
            cho_r = min(10, CHO_RTSP) if nt == "unv" else CHO_RTSP      # UNV (mẫu thật 25/11): RTSP mới chỉ có hiệu lực sau khởi động lại → khỏi chờ lâu
            hang_modem.put((f"cam{i + 1}", http, ip_moi))      # cổng + IP của cam này đã chốt → modem mở luôn trong lúc chờ RTSP
            hang_modem.put((f"cam{i + 1}_rtsp", rtsp, ip_moi))
            if 0 <= i < len(HTTPS) and mo(ip_moi, HTTPS[i], 1):      # cổng HTTPS quy ước đã mở thật trên cam → luật ngoài = trong
                hang_modem.put((f"Cam{i + 1}", HTTPS[i], ip_moi))
            log(f"   chờ RTSP {rtsp} mở (tối đa {cho_r} giây — RTSP lên chậm hơn trang web) …")
            kq["ok"] = cho_len(ip_moi, rtsp, cho_r)
            if not kq["ok"] and nt == "unv":
                # Cam UNV chỉ đổi port RTSP sau khi KHỞI ĐỘNG LẠI (mẫu thật 25/11: cam 2 đổi HTTP 8081 xong nhưng RTSP 5541 chưa mở)
                try:
                    import camlink_unv
                    log(f"   RTSP {rtsp} chưa mở → đặt lại port qua LAPI và khởi động lại cam UNV (chờ tối đa 150 giây) …")
                    camlink_unv.dat_port(ip_moi, http, cam_user, cam_pw, http, rtsp)
                    time.sleep(5)
                    if mo(ip_moi, http, 2) and not mo(ip_moi, rtsp, 2):      # cam không tự khởi động lại → ra lệnh khởi động lại
                        Onvif(ip_moi, http, cam_user, cam_pw).khoi_dong()
                        time.sleep(8)
                    cho_len(ip_moi, http, 150)
                    cho_len(ip_moi, rtsp, 30)
                    kq["ok"] = mo(ip_moi, rtsp, 3)
                    log(f"   {'✔' if kq['ok'] else '✖'} sau khi khởi động lại: RTSP {rtsp} {'đã mở' if kq['ok'] else 'vẫn chưa mở'}")
                except Exception as e_r:
                    log(f"   ⚠ Đặt lại port RTSP cho cam UNV lỗi: {str(e_r)[:80]}")
            if not kq["ok"] and nt != "unv":
                # Điểm 44 Tân Triều (03/12): cam Oryza đổi IP xong RTSP 554 chưa mở → đọc lại port trên cam, khởi động lại cam rồi kiểm
                log(f"   RTSP {rtsp} chưa mở → đọc lại port trên cam rồi khởi động lại cam (chờ tối đa 150 giây) …")
                try:
                    ov2 = Onvif(ip_moi, http, cam_user, cam_pw)
                    try:
                        pt = ov2.doc_port()
                        if pt.get("RTSP") and pt["RTSP"] != rtsp:
                            log(f"   cam đang để RTSP {pt['RTSP']} (cần {rtsp}) → đặt lại")
                            ov2.dat_port(http, rtsp)
                    except Exception:
                        pass
                    ov2.khoi_dong()
                    time.sleep(8)
                    cho_len(ip_moi, http, 150)
                    kq["ok"] = cho_len(ip_moi, rtsp, 60)
                    log(f"   {'✔' if kq['ok'] else '✖'} sau khi khởi động lại: RTSP {rtsp} {'đã mở' if kq['ok'] else 'vẫn chưa mở'}")
                except Exception as e_r:
                    log(f"   ⚠ Khởi động lại cam lỗi: {str(e_r)[:80]}")
            kq["ghi"].append("RTSP mở" if kq["ok"] else f"RTSP {rtsp} chưa mở")
            if not kq["ok"]:
                ket_qua.append(kq)
                loi_cam.append(("rtsp", f"Cam {i + 1} ({ip_moi}): RTSP {rtsp} chưa mở sau khi đổi IP, đã khởi động lại cam vẫn chưa mở "
                                "— kiểm tra cam (nguồn, cấu hình RTSP trên web cam) rồi cài lại"))
                return _TIEP
            _cap_dat(ma_cam, i, True)
            luat.extend([(f"cam{i + 1}", http, ip_moi), (f"cam{i + 1}_rtsp", rtsp, ip_moi)])
            log(f"   ✔ Cam {i + 1} xong")
        except Exception as e:
            kq["ok"] = False
            kq["ghi"].append(f"LỖI: {e}")
            log(f"   ✖ Cam {i + 1}: {e}")
            ket_qua.append(kq)
            loi_cam.append(("loi", f"Cam {i + 1} ({ip}): {e}"))
            return _TIEP
        ket_qua.append(kq)
        return _TIEP

    ev_kiem, sai_diem, dem_x = threading.Event(), [False], [0]

    def _chay_cam(v):
        try:
            return _mot_cam(v)
        finally:
            if v == 0:
                ev_kiem.set()      # cam 1 không lên / lỗi trước khi kiểm → không giữ chân các cam khác (như trước: cam lỗi không chặn cam còn lại)
            dem_x[0] += 1
    if len(cams) > 1:
        log(f"   Cấu hình {len(cams)} cam cùng lúc …")
        with ThreadPoolExecutor(len(cams)) as ex_cam:
            kq_luong = list(ex_cam.map(_chay_cam, range(len(cams))))
    else:
        kq_luong = [_chay_cam(v) for v in range(len(cams))]
    hang_modem.put(None)
    th_modem.join(120)      # thợ modem xong việc (phiên còn mở nằm ở phien[0]) rồi mới đi tiếp
    for r_ in kq_luong:
        if r_ is not _TIEP:
            camlink_modem.dong(phien[0])
            return r_
    cam_user, cam_pw = cam_goc
    ket_qua.sort(key=lambda k: k["so"])

    def _mo_cong_truoc():
        """17/12 (anh Huan, điểm 42): trước đây một cam lỗi / thiếu là dừng TRƯỚC bước mở cổng → cam đã chạy tốt cũng không xem được từ ngoài.
        Nay mở cổng cho mọi cam đã giữ IP ngay tại đây; cam lên muộn thì lên là xem được, không phải cài lại. Trả danh sách luật đã mở."""
        _dong_bo_cgnat()
        camlink_modem.dong(phien[0])      # hàm này tự đăng nhập riêng → trả phiên mở sớm trước (modem chỉ cho một nơi vào)
        phien[0] = None
        da_giu = {r["so"] + 1 for r in CAP.values()}
        can = [(f"cam{k['so']}" + duoi, int(p), k["ip"]) for k in ket_qua if k.get("ok") or k["so"] in da_giu for duoi, p in (("", k["http"]), ("_rtsp", k["rtsp"]))]
        con = [x for x in can if (x[1], x[2]) not in MO_SOM]
        if not con or la_cgnat or (mdm0 is None and not igd0):
            return [x for x in can if (x[1], x[2]) in MO_SOM]
        log("-- Mở cổng modem ngay cho các cam đã giữ IP (không chờ cam còn lại)")
        m = None
        try:
            if mdm0 is not None:
                m = camlink_modem.chuan_bi(gw, modem_user, modem_pw, log, pass_modem_yeu, [], cho_khoa)
            for ten, p, ip_l in con:
                ok_l, tb_l = False, ""
                if igd0:
                    ma_l, t_l = upnp_goi(igd0, "AddPortMapping", {"NewRemoteHost": "", "NewExternalPort": p, "NewProtocol": "TCP", "NewInternalPort": p,
                                         "NewInternalClient": ip_l, "NewEnabled": 1, "NewPortMappingDescription": ten, "NewLeaseDuration": 0})
                    ok_l, tb_l = ma_l == 200, str(t_l)[:80]
                if not ok_l and m is not None:
                    ok_l, tb_l = m.them_nat(ten, p, ip_l)
                if ok_l:
                    MO_SOM.add((p, ip_l))
                log(f"   {'✔' if ok_l else '✖'} cổng {p} → {ip_l}" + ("" if ok_l else f": {tb_l}"))
            mo_cua_modem(m, igd0, gw, modem_user, modem_pw)      # có cửa này thì cam còn lại sửa tiếp được từ xa
        except Exception as e:
            log(f"   ⚠ Mở cổng trước: {str(e)[:100]}")
        finally:
            camlink_modem.dong(m)
        return [x for x in can if (x[1], x[2]) in MO_SOM]

    # Quét IP gốc LẦN CUỐI khi mọi cam đã lên: cam lên nguồn muộn / điện thoại vừa nhận ra → chưa hết, app tự làm tiếp lượt nữa (core lặp)
    if o_goc and len(da_lay) < len(HTTP) and not DUNG_VI_MAT_MODEM and not so_nhap:
        do_onvif(1.5)
        nghi, sot, het_s = dict(o_goc), [], time.time() + 10      # gói dò báo còn mà chưa vào được: chờ thêm tối đa 10 giây (điện thoại còn nhớ địa chỉ cam cũ)
        while nghi:
            vao = [ip for ip, p in nghi.items() if any(mo(ip, x, 0.7) for x in dict.fromkeys([p, 80]))]
            sot += vao
            nghi = {ip: p for ip, p in nghi.items() if ip not in vao and DEM_DO.get(ip)}
            if not nghi or time.time() >= het_s:
                break
            time.sleep(1)
        for ip in nghi:      # chỉ tin cam VÀO ĐƯỢC; gói dò có thể còn nêu địa chỉ cũ của cam vừa đổi IP → không lặp vô ích
            log(f"   · Gói dò còn nêu {ip} nhưng không vào được cổng nào → coi là địa chỉ cũ của cam vừa đổi")
        if sot:
            log(f"   Quét lại IP gốc: còn cam ở {', '.join(sot)} → làm tiếp")
            return _dung(stt, d, gw, "cau_hinh", "loi", f"Còn cam ở IP gốc {', '.join(sot)} chưa đổi IP", xong, cam=ket_qua, luat=_mo_cong_truoc(), con_goc=len(da_lay))
        log(f"   Quét lại IP gốc: không còn cam nào → điểm có {len(ket_qua)} cam")
    if loi_cam:
        luat = _mo_cong_truoc()
        return _dung(stt, d, gw, "cau_hinh", loi_cam[0][0], " · ".join(c for _, c in loi_cam), xong, cam=ket_qua, luat=luat)
    for k in ket_qua:
        if not k.get("ok"):
            VIEC_CON.append(f"Cam {k['so']} ({k['ip']}) chưa đạt: {'; '.join(k['ghi'])[:160]}")

    xong.append("Cấu hình cam")
    log(f"✔ Bước 4/6 · Cấu hình cam: {len(ket_qua)} cam đã đặt IP, port, DDNS")
    thieu = max(0, so_file - len(cams))
    if so_file and len(cams) > so_file:      # 2.17.5: thực tế nhiều hơn số ghi trên ghim / file → cài đủ thực tế, báo chênh lệch
        nguon = "LiteMark" if d.get("lm_stt") else "File"
        log(f"⚠ {nguon} ghi {so_file} cam, thực tế {len(cams)} cam — đã cài đủ {len(cams)}")
        CHENH.append({"ngan": "Số cam", "viec": f"{nguon} ghi {so_file} cam, thực tế {len(cams)} cam (đã cài đủ)", "xong": True, "ly_do": "", "ghi_chu": True})
    if thieu and not cai_truoc:      # đã đặt xong mọi cam vào được → hỏi phần thiếu (cam đã đặt giữ nguyên)
        them = [_cau_khac_dai(ip_k, port_k, gw) for ip_k, port_k in khac_dai]
        cau = (f"Điểm này {so_file} cam, mới thấy {len(cams)} cam (đã đặt IP xong {len(cams)} cam)"
               + (". " + " ".join(them) if them else ". Kiểm nguồn / dây mạng cam còn thiếu (cam phải cùng WiFi modem của điểm)")
               + f". Bấm 'Quét lại' sau khi cam lên, hoặc 'Cài {len(cams)} cam trước' (điểm ghi tồn thiếu {thieu} cam).")
        return _dung(stt, d, gw, "cam", "thieu_cam", cau, xong, cam=ket_qua, luat=_mo_cong_truoc(), thay=len(cams), can=so_file)
    _dong_bo_cgnat()
    luat_https = https_cam(ket_qua, cam_user, cam_pw, khoa=khoa_so)
    tien_do(75)
    log("-- Bước 5/6 · Mở port modem")
    da_mo = 0
    wan = None
    web_modem = 0
    mdm = None
    if phien[0] is not None:      # 18/12: phiên modem mở lúc chờ cam còn đó → dùng tiếp, không đăng nhập lại
        mdm, phien[0] = phien[0], None
    elif mdm0 is not None:      # vào lại modem bằng đúng khoá đã kiểm ở bước 2
        try:
            log("   đăng nhập lại trang quản trị modem …")
            mdm = camlink_modem.chuan_bi(gw, modem_user, modem_pw, log, pass_modem_yeu, [], cho_khoa)
        except Exception as e:
            log(f"   · Trang quản trị modem: {str(e)[:80]}")
    if la_cgnat:
        return _dung(stt, d, gw, "modem", "cgnat", f"Nhà mạng đang dùng IP chung (IP WAN modem {wan0}, IP nhìn từ ngoài {ngoai0 or '?'}) — mở port không có tác dụng. "
                     "Cam đã cài xong; xem từ xa qua P2P (app của hãng cam) bằng mã thiết bị: "
                     + ("; ".join(f"Cam {k['so']} {k.get('hang', '')} serial {k.get('serial') or '?'}" for k in ket_qua) or "chưa đọc được")
                     + " — hoặc xin nhà mạng cấp IP riêng rồi cài lại",
                     xong, cam=ket_qua, luat=luat)
    tien_do(80)
    log("   dò UPnP trên modem …")
    igd = igd0 or igd_kt or (upnp_tim() if modem_loi else None)      # 18/12: bước 2 đã dò, không dò lại (mỗi lần dò hụt mất 3 giây) trừ khi không vào được modem
    if modem_loi and not igd:
        if CAN_MAU:
            tu_thu_mau(cam_user, cam_pw)
        nhac = {"sai_pass": "nhập lại user và mật khẩu modem của điểm này", "khoa": "chờ 3 phút, nhập lại đúng user và mật khẩu modem",
                "noi_khac": "đăng xuất trang modem ở máy khác"}.get(modem_loi[0], "kiểm tra modem")
        return _dung(stt, d, gw, "modem", modem_loi[0], f"{modem_loi[1]} — cam đã cài xong; {nhac} rồi bấm cài lại: app chỉ mở port còn thiếu",
                     xong, cam=ket_qua, luat=luat)
    if igd:
        dem = co_san = 0
        for ten, p, ip in luat:
            ma, t = upnp_goi(igd, "AddPortMapping", {"NewRemoteHost": "", "NewExternalPort": p, "NewProtocol": "TCP",
                             "NewInternalPort": p, "NewInternalClient": ip, "NewEnabled": 1,
                             "NewPortMappingDescription": ten, "NewLeaseDuration": 0})
            if ma == 200:
                dem += 1
            elif "718" in t or "Conflict" in t:
                co_san += 1   # modem đã có luật cho port này (vd tạo tay) → giữ nguyên
        tong = dem + co_san
        da_mo = tong
        log(f"   {'✔' if tong == len(luat) else '⚠'} Mở {tong}/{len(luat)} luật"
            + (f" ({co_san} luật modem đã có sẵn, giữ nguyên)" if co_san else "") + " qua UPnP")
        if tong < len(luat) and mdm is not None:      # UPnP mở thiếu → không bỏ cuộc: mở phần còn lại qua trang quản trị modem
            log("   UPnP mở chưa đủ → mở tiếp qua trang quản trị modem …")
            da_mo = 0
            for ten, p, ip in luat:
                try:
                    ok_n, tb_n = mdm.them_nat(ten, p, ip)
                except Exception as e:
                    ok_n, tb_n = False, str(e)[:80]
                da_mo += 1 if ok_n else 0
                if not ok_n:
                    log(f"   ✖ {tb_n}")
            log(f"   {'✔' if da_mo == len(luat) else '⚠'} Sau khi mở tiếp qua trang quản trị modem: {da_mo}/{len(luat)} luật")
        ma, t = upnp_goi(igd, "GetExternalIPAddress", {})
        m = re.search(r"<NewExternalIPAddress>(.*?)<", t)
        wan = m and m.group(1)
    else:
        if mdm is not None:
            dem = 0
            for ten, p, ip in luat:
                if (p, ip) in mo_luot:      # vừa mở (và modem đã xác nhận) trong lúc chờ cam ở lượt này
                    dem += 1
                    continue
                log(f"   thêm luật mở port {p} → {ip} trên modem …")
                try:
                    ok_n, tb_n = mdm.them_nat(ten, p, ip)
                except Exception as e:
                    ok_n, tb_n = False, str(e)[:80]
                dem += 1 if ok_n else 0
                if not ok_n:
                    log(f"   ✖ {tb_n}")
            da_mo = dem
            log(f"   {'✔' if dem == len(luat) else '⚠'} Modem tắt UPnP → mở {dem}/{len(luat)} luật qua trang quản trị modem")
            if dem < len(luat):
                CAN_MAU.append("modem")
        else:
            log("   ⚠ Modem tắt UPnP → tạm mở port tay theo bảng dưới (Virtual Servers)")
            CAN_MAU.append("modem")
    # 2.13.0 — CỬA VÀO MODEM TỪ XA (để sau này sửa modem không phải ra điểm): UPnP trước, không được thì qua trang quản trị modem
    web_modem, ly_do_cua = mo_cua_modem(mdm, igd, gw, modem_user, modem_pw)
    kq_https = mo_luat_https(luat_https, mdm, igd, da_mo=mo_luot) if luat_https else None
    try:      # modem chỉ cho một nơi đăng nhập một lúc → app xong việc phải đăng xuất, kẻo người dùng không vào được trang modem
        if mdm is not None and hasattr(mdm, "dang_xuat"):
            mdm.dang_xuat()
    except Exception:
        pass
    if luat and da_mo < len(luat):      # cam đã cài xong, chỉ còn đúng việc này
        try:
            thu = ", ".join(camlink_modem.DA_THU) or "chưa thử được"
        except Exception:
            thu = ""
        VIEC_CON.append(f"MỞ PORT TRÊN MODEM (mới mở {da_mo}/{len(luat)}): " + ("app đã vào được modem nhưng modem không nhận lệnh" if mdm is not None
                        else f"app chưa vào được trang quản trị modem (đã thử: {thu})") + " → vào trang modem "
                        f"http://{gw} mục NAT / Virtual Server, thêm: " + "; ".join(f"{p} → {ip}" for _, p, ip in luat) + " (TCP, ngoài = trong).")
    if luat and da_mo < len(luat):
        return _dung(stt, d, gw, "mo_port", "loi", f"Mới mở {da_mo}/{len(luat)} port trên modem — " +
                     ("app đã vào modem nhưng modem không nhận lệnh thêm luật" if mdm is not None else "chưa vào lại được trang quản trị modem") +
                     f". Mở tay ở http://{gw} mục NAT / Virtual Server: " + "; ".join(f"{p} → {ip}" for _, p, ip in luat) + " (TCP, ngoài = trong)",
                     xong, cam=ket_qua)
    xong.append("Mở port modem")
    log(f"✔ Bước 5/6 · Mở port modem: {da_mo}/{len(luat)} luật")

    tien_do(88)
    log("-- Bước 6/6 · Kiểm tra")
    wan_modem = wan or ""      # IP WAN modem tự báo (qua UPnP); có thể là IP nội bộ của nhà mạng
    log("   hỏi IP của điểm nhìn từ ngoài …")
    try:
        ip_ngoai = f_ngoai.result(20) or hoi_ip_ngoai()
    except Exception:
        ip_ngoai = hoi_ip_ngoai()
    if wan_modem or ip_ngoai:
        log(f"   IP WAN trên modem: {wan_modem or '(modem không cho đọc)'} · IP nhìn từ ngoài: {ip_ngoai or '(chưa hỏi được)'}"
            + (" — hai IP khác nhau: app chỉ ghi lại, lát nữa thử vào từ ngoài rồi mới kết luận" if wan_modem and ip_ngoai and wan_modem != ip_ngoai else ""))
    else:
        log("   ⚠ Chưa biết IP của điểm (modem chưa có Internet?) → chưa đối chiếu được tên miền")
    wan = ip_ngoai or wan_modem      # tên miền (DDNS) bám theo IP nhìn từ ngoài
    dom_dung = None
    cho_tm = 0      # 18/12: hạn chót (giờ máy) chờ tên miền về IP của điểm, khi bước 6 chưa thấy về
    tm_dung = d.get("domain")
    lech = TM_LECH if str(TM_LECH.get("stt")) == str(stt) and TM_LECH.get("cam") else None
    if lech and wan:
        # 18/12 (anh Huan, TT08): cam đang chạy tên miền khác tên app lưu. Tên miền trên cam mà trỏ ĐÚNG IP của điểm thì nó là tên miền của điểm này
        # (đo được, không đoán) → app tự nhận, không hỏi, không ngồi chờ tên miền sai.
        try:
            ip_c = socket.gethostbyname(lech["cam"])
        except OSError:
            ip_c = None
        if ip_c == wan:
            lech["chac"], tm_dung, dom_dung = True, lech["cam"], True
            cau_tm = f"DDNS đang chạy trên cam: {tm_dung} (trỏ đúng IP của điểm {wan}) — giữ nguyên"
            if ket_qua:
                ket_qua[0]["ghi"] = [cau_tm if "CHƯA ghi đè" in g else g for g in ket_qua[0]["ghi"]]
            log(f"   ✔ Cam đang chạy tên miền {tm_dung} và tên miền này trỏ đúng IP của điểm {wan} → đây là tên miền của điểm. "
                f"Tên app đang lưu ({lech.get('app') or 'chưa có'}) không phải của điểm này → trả về danh sách chờ. Không đổi gì trên cam.")
        else:
            log(f"   ⚠ Cam đang dùng {lech['cam']} (đang trỏ {ip_c or 'chưa có IP'}), app lưu {lech.get('app') or '(chưa có)'}; IP của điểm là {wan} "
                "→ chưa đủ căn cứ tự chọn, chờ bạn chọn tên miền cho điểm")
    if wan and d.get("domain") and not lech:
        # Điểm 44 (03/12): tên miền mới cấp còn trỏ IP lúc tạo, cam cập nhật No-IP vài phút sau mới về đúng IP → CHỜ rồi mới kết luận
        het_dai = time.time() + CHO_DDNS
        cho_sau = CHO_DDNS > CHO_DDNS_NGAN      # giờ chờ dài (thật: 5 phút) thì bước này chỉ đo một lần, phần chờ dời sang bước bằng chứng
        het, lan = time.time() + (0 if cho_sau else CHO_DDNS), 0
        while True:
            try:
                ip_dom = socket.gethostbyname(d["domain"])
            except OSError:
                ip_dom = None
            if ip_dom == wan or time.time() >= het:
                break
            if lan == 0:
                log(f"   chờ tên miền {d['domain']} về IP của điểm {wan} (cam vừa cập nhật No-IP) …")
            elif lan % 4 == 0:
                log(f"   ⏳ còn {int(het - time.time())} giây")
            lan += 1
            time.sleep(NHIP_DDNS)
        dom_dung = ip_dom == wan
        if not dom_dung and cho_sau:
            # 18/12: cam + modem đã xong; No-IP cần 1–5 phút. Không giữ người cài đứng chờ ở đây: bước bằng chứng xem qua IP của điểm trước,
            # rồi chờ tiếp tên miền tới hạn. Chưa đo được thì KHÔNG ghi ✔ và cũng chưa ghi ✖.
            dom_dung, cho_tm = None, het_dai
            log(f"   ⏳ Tên miền {d['domain']} đang trỏ {ip_dom or '(chưa có IP)'}, chưa về IP của điểm {wan} — No-IP cần 1–5 phút. "
                "Cam và modem đã xong: app xem thử từ ngoài qua IP của điểm ngay, rồi kiểm tiếp tên miền.")
        else:
            log(f"   ✔ {d['domain']} → {ip_dom}" if dom_dung else
                f"   ✖ Sau {max(1, CHO_DDNS // 60)} phút tên miền {d['domain']} vẫn trỏ {ip_dom or '(không phân giải được)'}, chưa về IP của điểm {wan} "
                "→ kiểm tra tài khoản No-IP của tên miền này với bên cấp")
    # BÁO CÁO TỪNG VIỆC (Huan chốt 25/11): việc nào hoàn tất báo ĐÃ HOÀN TẤT, việc nào chưa báo CHƯA kèm lý do
    bao_cao = []
    for k in ket_qua:
        ghi = "; ".join(k["ghi"])
        bao_cao.append({"ngan": f"Cam {k['so']}", "viec": f"Cam {k['so']}: đăng nhập, IP {k['ip']}, HTTP {k['http']}, RTSP {k['rtsp']}", "xong": bool(k.get("ok")), "ly_do": "" if k.get("ok") else ghi[:200]})
    if ket_qua:
        g0 = ket_qua[0]["ghi"]
        hong = next((x for x in g0 if "DDNS CHƯA" in x or "CHƯA ghi đè" in x or "DDNS bỏ trống" in x or x.startswith("LỖI")), "")
        if not hong and dom_dung is False:
            hong = f"tên miền chưa về IP của điểm {wan} sau {max(1, CHO_DDNS // 60)} phút"
        if not hong and cho_tm:
            bao_cao.append({"ngan": "Tên miền DDNS", "viec": f"Tên miền DDNS {tm_dung or '(chưa có)'} trên cam 1", "xong": False, "cho": True, "ghi_chu": True,
                            "ly_do": f"đã nhập lên cam; đang chờ No-IP đưa tên miền về IP của điểm {wan} — app kiểm tiếp ngay sau lượt cài"})
        else:
            bao_cao.append({"ngan": "Tên miền DDNS", "viec": f"Tên miền DDNS {tm_dung or '(chưa có)'} trên cam 1", "xong": not hong, "ly_do": hong[:200]})
    for ip, port in sai_pass:
        bao_cao.append({"ngan": f"Cam {ip}", "viec": f"Cam {ip}:{port}", "xong": False,
                        "ly_do": (unv_tt.get(ip) or ("", "cam từ chối user/pass cam đã lưu trong app"))[1][:220]})
    bao_cao += CHENH
    if thieu:      # 2.17.4: anh chọn "cài trước" → điểm còn tồn đúng phần cam thiếu
        bao_cao.append({"ngan": "Đủ số cam", "viec": f"Đủ {so_file} cam theo file", "xong": False,
                        "ly_do": f"mới cài {len(cams)}/{so_file} cam, còn thiếu {thieu} cam — lắp / cắm cam còn thiếu rồi bấm cài lại (cam đã cài giữ nguyên)"})
        VIEC_CON.append(f"Còn thiếu {thieu} cam so với file ({len(cams)}/{so_file}) — lắp cam còn thiếu rồi cài lại điểm")
    try:
        thu_m = ", ".join(camlink_modem.DA_THU)
    except Exception:
        thu_m = ""
    bao_cao.append({"ngan": "Đăng nhập modem", "viec": "Đăng nhập trang quản trị modem", "xong": mdm is not None,
                    "ly_do": "" if mdm is not None else ("modem không nhận: " + thu_m if thu_m else "app chưa nhận ra kiểu modem này")})
    if luat:
        bao_cao.append({"ngan": "Mở port modem", "viec": f"Mở {len(luat)} port trên modem (" + ", ".join(str(p) for _, p, _ in luat) + ")", "xong": da_mo >= len(luat),
                        "ly_do": "" if da_mo >= len(luat) else f"mới mở {da_mo}/{len(luat)} — " + ("chưa đăng nhập được modem" if mdm is None else "modem không nhận lệnh thêm luật")})
    if kq_https:
        bao_cao.append({"ngan": "HTTPS cam", "viec": "Mở cổng HTTPS của cam (" + ", ".join(str(x[1]) for x in luat_https) + ")", "xong": not kq_https["ly_do"],
                        "ly_do": kq_https["ly_do"], "ghi_chu": True})
    bao_cao.append({"ngan": "Sửa modem từ xa", "viec": f"Mở cửa vào modem từ xa (port {web_modem or PORT_GW}) để sau này sửa modem không phải ra điểm",
                    "xong": bool(web_modem), "ly_do": "" if web_modem else ly_do_cua, "ghi_chu": True})      # ghi chú, không tính là việc chưa xong
    global KQ_CUOI
    KQ_CUOI = {"stt": stt, "ten": d["ten"], "domain": tm_dung or d["domain"], "gw": gw, "wan": wan or "", "wan_modem": wan_modem, "ip_ngoai": ip_ngoai,
               "web_modem": web_modem, "cho_ddns": cho_tm, "https": kq_https["mo"] if kq_https else [], "modem_kieu": getattr(mdm, "kieu", "") if mdm is not None else "",
               "sua_tu_xa": {"duoc": None, "ly_do": "" if web_modem else ly_do_cua},
               "upnp": bool(igd), "luat": [{"ten": t, "port": p, "ip": ip} for t, p, ip in luat], "viec_con": list(VIEC_CON), "bao_cao": bao_cao,
               "thieu_cam": thieu,
               "cam": [{"so": k["so"], "ip": k["ip"], "http": k["http"], "rtsp": k["rtsp"], "model": k.get("model", ""),
                        "mac": k.get("mac", ""), "ok": bool(k.get("ok")), "ghi": "; ".join(k["ghi"])} for k in ket_qua]}
    log("")
    log(f"BẢNG KẾT QUẢ ĐIỂM {stt} — {tm_dung or d['domain']}")
    for k in ket_qua:
        log(f" Cam {k['so']}: {k['ip']}  HTTP {k['http']}  RTSP {k['rtsp']}  {'ĐẠT' if k.get('ok') else 'CHƯA'}  ({'; '.join(k['ghi'])})")
    log(" Bảng mở port modem (ngoài = trong, TCP):")
    for ten, p, ip in luat:
        log(f"   {ten:<10} {p:<6} → {ip}")
    log(f" Kiểm tra port: {tm_dung or d['domain']}  " + ", ".join(str(p) for _, p, _ in luat))
    log("BÁO CÁO TỪNG VIỆC:")
    for b_c in bao_cao:
        log(f" {'✔ ĐÃ HOÀN TẤT' if b_c['xong'] else '⏳ ĐANG CHỜ' if b_c.get('cho') else '✖ CHƯA'} — {b_c['viec']}"
            + ("" if b_c["xong"] else f" — {b_c['ly_do']}" if b_c.get("cho") else f" — lý do: {b_c['ly_do']}"))
    if VIEC_CON:
        log(f"VIỆC CÒN PHẢI LÀM TAY ({len(VIEC_CON)}):")
        for i_v, v_c in enumerate(VIEC_CON, 1):
            log(f" {i_v}. {v_c}")
    elif [b_c for b_c in bao_cao if not b_c["xong"] and not b_c.get("ghi_chu")]:      # 18/12: có dòng ✖ ở trên thì không được ghi "đã làm trọn"
        con_bc = [b_c["ngan"] for b_c in bao_cao if not b_c["xong"] and not b_c.get("ghi_chu")]
        log(f"⚠ CÒN {len(con_bc)} VIỆC CHƯA XONG: {', '.join(con_bc)} — xem lý do ở dòng ✖ phía trên.")
    elif cho_tm:
        log("✔ Cam và modem đã xong, không còn việc phải làm tay. ⏳ Còn chờ No-IP đưa tên miền về IP của điểm — app kiểm tiếp ngay bây giờ.")
    else:
        log("✔ App đã làm trọn các bước của điểm này, không còn việc phải làm tay.")
    _ghi_nhat_ky(stt)
    tien_do(92)
    tu_thu_mau(cam_user, cam_pw)


def hoi_ip_ngoai():
    """IP công cộng của mạng đang dùng, do Internet nhìn thấy. '' nếu không hỏi được."""
    for u in ("https://api.ipify.org", "https://checkip.amazonaws.com", "https://ifconfig.me/ip"):
        try:
            t = requests.get(u, timeout=6).text.strip()
            if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", t):
                return t
        except requests.RequestException:
            pass
    return ""


def https_cam(ket_qua, user, pw, log=None, khoa=None):
    """2.32.1 — cổng HTTPS từng cam: cam 1 443, cam 2 4431, cam 3 4432, cam 4 4434 (ngoài = trong). Trả [(tên, cổng ngoài, IP, cổng trong)].
    Việc phụ, làm sau khi cam đã đạt: cam không cho đổi cổng thì trong trỏ vào cổng HTTPS cam đang dùng; cam chưa có HTTPS vẫn thêm luật ngoài = trong (bao nhiêu cam bấy nhiêu luật). CHƯA thử trên cam thật."""
    log = log or globals()["log"]
    def _mot(k):      # 18/12: các cam đổi cổng HTTPS cùng lúc (trước nối tiếp, mỗi cam chờ khởi động lại riêng)
        i = int(k["so"]) - 1
        if not k.get("ok") or not 0 <= i < len(HTTPS):
            return None
        ip, can = k["ip"], HTTPS[i]
        u, p = (khoa or {}).get(k["so"]) or (user, pw)
        try:
            ov = Onvif(ip, k["http"], u, p)
            try:
                dang = int(ov.doc_port().get("HTTPS") or 443)
            except Exception:
                dang = 443
            if mo(ip, can, 2):
                dang = can
            elif not mo(ip, dang, 2):
                dang = can      # anh Huan 16/12: bao nhiêu cam thì bấy nhiêu luật — cam chưa bật HTTPS vẫn mở sẵn đúng quy ước như thêm tay
                log(f"   · Cam {i + 1} chưa trả lời HTTPS → vẫn thêm luật {can}, cam bật HTTPS cổng {can} là dùng được")
            elif not any("Đã đúng sẵn" in str(g) for g in k.get("ghi", [])):      # cam đang chạy từ trước thì không đụng vào cam
                try:
                    if nen_tang(ip, k["http"]) == "unv":
                        import camlink_unv
                        camlink_unv.dat_port(ip, k["http"], u, p, k["http"], k["rtsp"], can)
                    else:
                        ov.dat_https(can)
                    if cho_len(ip, can, 25):
                        dang = can
                    elif not mo(ip, dang, 2):
                        cho_len(ip, k["http"], 90)
                        dang = can if cho_len(ip, can, 10) else dang
                except Exception as e:
                    log(f"   · Cam {i + 1} không đổi được cổng HTTPS ({str(e)[:60]}) → giữ {dang}")
                if not (cho_len(ip, k["http"], 90) and cho_len(ip, k["rtsp"], 60)):
                    VIEC_CON.append(f"Cam {i + 1} ({ip}): sau khi đổi cổng HTTPS chưa thấy lên lại {k['http']}/{k['rtsp']} → bấm Kiểm lại")
            if mo(ip, dang, 2):      # chỉ ghi ✔ khi trang HTTPS trả lời thật
                log(f"   ✔ Cam {i + 1} HTTPS: {can} → {ip}:{dang}")
            k["https"] = can
            return (f"Cam{i + 1}", can, ip, dang)
        except Exception as e:
            log(f"   · Cam {i + 1}: chưa kiểm được cổng HTTPS ({str(e)[:80]}) → vẫn thêm luật {can}")
            return (f"Cam{i + 1}", can, ip, can)

    if not ket_qua:
        return []
    with ThreadPoolExecutor(len(ket_qua)) as ex:
        return [x for x in ex.map(_mot, ket_qua) if x]


def mo_luat_https(luat, mdm, igd, log=None, da_mo=()):
    """Mở cổng HTTPS của cam trên modem (trang quản trị trước, UPnP sau). Việc phụ: hỏng thì ghi lý do, không làm điểm thành 'chưa xong'."""
    log = log or globals()["log"]
    mo_duoc, hong = [], []
    for ten, ngoai, ip, trong in luat:
        ok, tb = False, "chưa vào được trang modem và modem tắt UPnP"
        if ngoai == trong and (ngoai, ip) in da_mo:      # vừa mở trong lúc chờ cam (modem đã xác nhận)
            ok = True
        elif mdm is not None:
            try:
                ok, tb = mdm.them_nat(ten, ngoai, ip, trong)
            except Exception as e:
                tb = str(e)[:80]
        if not ok and igd:
            try:
                ma, _ = upnp_goi(igd, "AddPortMapping", {"NewRemoteHost": "", "NewExternalPort": ngoai, "NewProtocol": "TCP", "NewInternalPort": trong,
                                 "NewInternalClient": ip, "NewEnabled": 1, "NewPortMappingDescription": ten, "NewLeaseDuration": 0})
                ok = ma == 200
            except Exception as e:
                tb = str(e)[:80]
        (mo_duoc if ok else hong).append(ngoai if ok else f"{ngoai} → {ip}: {tb}")
    log(f"   {'✔' if not hong else '⚠'} Cổng HTTPS của cam: mở {len(mo_duoc)}/{len(luat)}" + (" — " + "; ".join(hong) if hong else ""))
    return {"mo": mo_duoc, "ly_do": "; ".join(hong)}


def mo_cua_modem(mdm, igd, gw, modem_user, modem_pw, log=None):
    """Mở CỬA VÀO MODEM TỪ XA: luật GW 4433 → 443 của chính modem; không được thì PORT_WEB_MODEM → trang quản trị đang dùng. Trả (port đã mở | 0, lý do nếu chưa mở).
    Thứ tự: UPnP → trang quản trị modem (đã đăng nhập bằng tài khoản modem người dùng nhập). Mật khẩu modem còn yếu thì KHÔNG mở."""
    log = log or globals()["log"]
    if pass_modem_yeu(modem_user, modem_pw):
        log("   ⚠ CHƯA mở cửa vào modem từ xa: mật khẩu modem còn mặc định/yếu — mở ra Internet là bị chiếm modem. "
            "Đổi mật khẩu modem (từ 8 ký tự), nhập mật khẩu mới vào app rồi chạy lại điểm này.")
        return 0, "mật khẩu modem còn mặc định/yếu nên app không mở modem ra Internet — đổi mật khẩu modem (từ 8 ký tự) rồi cài lại"
    cong_trong = 80
    try:
        if mdm is not None and hasattr(mdm, "cong_web"):
            cong_trong = int(mdm.cong_web())
    except Exception:
        pass
    ly_do = ""
    for ten, ngoai, trong in ([("GW", PORT_GW, 443)] if mo(gw, 443, 3) else []) + [("camlink_modem", PORT_WEB_MODEM, cong_trong)]:
        if igd:
            try:
                ma, t = upnp_goi(igd, "AddPortMapping", {"NewRemoteHost": "", "NewExternalPort": ngoai, "NewProtocol": "TCP",
                                 "NewInternalPort": trong, "NewInternalClient": gw, "NewEnabled": 1,
                                 "NewPortMappingDescription": ten, "NewLeaseDuration": 0})
                if ma == 200 or (ngoai == PORT_WEB_MODEM and ("718" in t or "Conflict" in t)):
                    log(f"   ✔ Mở cửa vào modem từ xa (UPnP): port {ngoai} → trang modem {gw}:{trong}")
                    return ngoai, ""
                ly_do = "modem không cho mở port vào chính nó qua UPnP"
            except Exception as e:
                ly_do = f"UPnP lỗi: {str(e)[:60]}"
        if mdm is not None:
            try:
                ok, tb = mdm.them_nat(ten, ngoai, gw, trong)
            except Exception as e:
                ok, tb = False, str(e)[:100]
            if ok:
                log(f"   ✔ Mở cửa vào modem từ xa (qua trang modem): port {ngoai} → trang modem {gw}:{trong}")
                return ngoai, ""
            ly_do = f"modem không nhận luật mở cửa vào chính nó ({tb})"
        elif not ly_do:
            ly_do = "app chưa đăng nhập được trang quản trị modem và modem tắt UPnP"
    if mdm is not None:
        CAN_MAU.append("modem")
    log(f"   ⚠ Chưa mở được cửa vào modem từ xa: {ly_do}")
    return 0, ly_do


def tu_thu_mau(cam_user, cam_pw):
    if CAN_MAU:
        log("")
        log(f"Thiết bị app chưa xử lý được ({', '.join(sorted(set(CAN_MAU)))}) → lưu mẫu cấu hình để CamLink bổ sung ...")
        try:
            thu(cam_user, cam_pw, tu_dong=True)
        finally:
            del CAN_MAU[:]      # mỗi lượt cài thu một lần


_tu_thu_mau_that = tu_thu_mau      # bài thử thay tu_thu_mau bằng hàm rỗng; tên này giữ bản thật


def _thu_modem(z, thu_muc, goc, tk, khong_dn=False):
    """Chỉ ĐỌC: mã trang đăng nhập modem, đăng nhập bằng user/pass modem đã lưu (MỘT lần), đọc trang mở port + mã của trang đó, rồi đăng xuất."""
    import camlink_modem

    def ghi(ten, noi_dung):
        t = noi_dung if isinstance(noi_dung, str) else json.dumps(noi_dung, ensure_ascii=False, indent=1)
        if tk[1] and len(tk[1]) >= 4:
            t = t.replace(tk[1], "***")
        z.writestr(f"{thu_muc}/modem/{ten}", t[:600000])

    may = goc.split("//")[1].split(":")[0]
    cong = int(goc.rsplit(":", 1)[1]) if goc.count(":") > 1 else 80
    v = camlink_modem.VnptLuci(may, tk[0], tk[1], cong)
    if v.nhan_ra():      # ---- modem VNPT AX3000 GPON ONT
        bc = {"kieu": "VNPT AX3000 / iGate (luci riêng)", "goc": v.goc}
        if khong_dn:      # modem đã từ chối trong lượt cài → không thử thêm lần nào (3 lần sai là modem khoá)
            bc["dang_nhap"] = "bỏ qua — modem đã từ chối mọi khoá trong lượt cài"
            ghi("vnpt_bao_cao.json", bc)
            return
        bc["dang_nhap"] = v.dang_nhap()
        bc["buoc_ket"], bc["lan_dau"] = v.buoc, v.lan_dau
        ghi("vnpt_bao_cao.json", bc)
        if not bc["dang_nhap"]:
            return
        try:
            da_lay, lenh = set(), set()
            # KHÔNG lấy trang WAN / WiFi (có mật khẩu PPPoE, WiFi) — chỉ trang mở port, bảo mật, tổng quan
            for trang in ("nat.html", "security.html", "access_control.html", "summary.html"):
                try:
                    r = v.lay(trang)
                    ghi(f"trang_{ten_file(trang)}.txt", f"{r.status_code}\n\n{r.text}")
                    for src in re.findall(r'(?:src|href)=["\']([^"\']+\.js)', r.text, re.I):
                        if src in da_lay or "jquery" in src or "bootstrap" in src:
                            continue
                        da_lay.add(src)
                        try:
                            r2 = v.lay(src.lstrip("/"))
                            ghi(f"js_{ten_file(src)}.txt", r2.text)
                            if trang == "nat.html":
                                lenh.update(re.findall(r'send_http_request\(\s*["\']([A-Za-z0-9_./-]+)["\']', r2.text))
                        except Exception as e:
                            ghi(f"js_{ten_file(src)}.LOI.txt", str(e)[:300])
                    if trang == "nat.html":
                        lenh.update(re.findall(r'send_http_request\(\s*["\']([A-Za-z0-9_./-]+)["\']', r.text))
                except Exception as e:
                    ghi(f"trang_{ten_file(trang)}.LOI.txt", str(e)[:300])
            # 2.13.0 — mã (JS) của các trang còn lại để bổ sung lệnh: khởi động lại, danh sách thiết bị, quản trị từ xa.
            # Chỉ lấy tệp mã tĩnh (không gọi lệnh nào); bỏ hẳn trang có mật khẩu (WAN/PPPoE, WiFi, tài khoản, TR-069, VoIP).
            ne = ("wan", "wifi", "wlan", "wireless", "pppoe", "pass", "account", "user", "tr069", "voip", "ssid", "login")
            try:
                r = v.lay("home.html")
                trang_khac = [t for t in dict.fromkeys(re.findall(r'(?:src|href)=["\']([^"\'#?]+\.html)', r.text, re.I))
                              if not any(k in t.lower() for k in ne)][:40]
                for trang in trang_khac:
                    try:
                        r1 = v.lay(trang.lstrip("/"))
                        for src in re.findall(r'(?:src|href)=["\']([^"\']+\.js)', r1.text, re.I):
                            if src in da_lay or "jquery" in src or "bootstrap" in src or any(k in src.lower() for k in ne):
                                continue
                            da_lay.add(src)
                            ghi(f"js_{ten_file(src)}.txt", v.lay(src.lstrip("/")).text)
                    except Exception as e:
                        ghi(f"trang_{ten_file(trang)}.LOI.txt", str(e)[:300])
            except Exception as e:
                ghi("trang_home.LOI.txt", str(e)[:300])
            ghi("nat_cac_lenh.json", sorted(lenh))
            cam_goi = ("cmd", "send", "add", "del", "remove", "set", "save", "apply", "reset", "reboot", "restore", "update", "upgrade", "enable", "disable", "edit", "change", "logout", "login")
            for ten in sorted(lenh | {"support.json"}):      # chỉ gọi lệnh ĐỌC (.json, tên không mang nghĩa ghi/xoá/đổi)
                if not ten.endswith(".json") or any(c in ten.lower() for c in cam_goi):
                    continue
                try:
                    j, tho = v.hoi(ten, "action=get")
                    ghi(f"doc_{ten_file(ten)}.txt", tho)
                except Exception as e:
                    ghi(f"doc_{ten_file(ten)}.LOI.txt", str(e)[:300])
        finally:
            v.dang_xuat()
        return

    # ---- 2.35.0 (iGate GW040-HS): modem có trang đăng nhập riêng, đếm số lần thử → đăng nhập MỘT lần bằng khoá đã lưu, chỉ ĐỌC trang mở port
    try:
        import camlink_dotrang as DT_
        if DT_.la_trang_chuyen(goc):
            if khong_dn:
                ghi("do_trang_bao_cao.json", {"dang_nhap": "bỏ qua — modem đã từ chối trong lượt cài"})
            else:
                ghi("do_trang_bao_cao.json", {"so_trang_da_luu": DT_.thu_trang(goc, [(tk[0], tk[1], "mật khẩu modem đã lưu")], ghi)})
    except Exception as e:
        ghi("do_trang.LOI.txt", str(e)[:300])
    # ---- modem khác: lấy các tệp phổ biến + dò ubus/LuCI chuẩn OpenWrt
    hd = {"User-Agent": "Mozilla/5.0", "Referer": goc + "/"}
    for f in ("login.js", "main.js", "index.js", "common.js", "menu.js", "home.html", "index.html", "main.html", "luci-static/resources/luci.js",
              "cgi-bin/luci/admin/menu", "ubus"):
        try:
            r = requests.get(f"{goc}/{f}", timeout=8, headers=hd, verify=False)
            ghi(ten_file(f) + ".txt", f"{r.status_code}\n{dict(r.headers)}\n\n{r.text}")
        except Exception as e:
            ghi(ten_file(f) + ".LOI.txt", str(e)[:300])
    o = camlink_modem.Owrt(may, tk[0], tk[1], cong)
    bc = {"nhan_ra_luci": o.nhan_ra()}
    if bc["nhan_ra_luci"] and khong_dn:
        bc["dang_nhap"], bc["ghi_chu"] = False, "bỏ qua — modem đã từ chối mọi khoá trong lượt cài"
    elif bc["nhan_ra_luci"]:
        bc["dang_nhap"] = o.dang_nhap()
        bc["user_dung"] = o.user if bc["dang_nhap"] else ""
        bc["buoc_ket"] = o.buoc
    ghi("ubus_bao_cao.json", bc)
    if bc.get("dang_nhap"):
        for ten, dt, lenh, ts in (("acl", "session", "access", {}), ("uci_cac_goi", "uci", "configs", {}), ("uci_firewall", "uci", "get", {"config": "firewall"}),
                                  ("uci_upnpd", "uci", "get", {"config": "upnpd"}), ("board", "system", "board", {})):
            ma, d = o._ubus(dt, lenh, ts)
            ghi(f"ubus_{ten}.json", {"ma": ma, "du_lieu": d})


# ------------------------------------------------------------------ thu mẫu
# Trang riêng của cam Uniview (UNV) — giao thức LAPI, chỉ ĐỌC (GET). Hãng khác trả 404, không ảnh hưởng.
TRANG_UNV = ["/LAPI/V1.0/System/DeviceBasicInfo", "/LAPI/V1.0/System/DeviceInfo", "/LAPI/V1.0/System/Security/Activation",
             "/LAPI/V1.0/Network/Interfaces", "/LAPI/V1.0/NetWork/Interfaces", "/LAPI/V1.0/Network/Ports", "/LAPI/V1.0/NetWork/Ports",
             "/LAPI/V1.0/NetWork/Port", "/LAPI/V1.0/Network/Interfaces/1", "/LAPI/V1.0/System/Security/RSA", "/LAPI/V1.0/NetWork/HttpAuth",
             "/LAPI/V1.0/Network/DDNS", "/LAPI/V1.0/NetWork/DDNS", "/LAPI/V1.0/Network/DDNS/Capabilities", "/LAPI/V1.0/NetWork/DDNS/Capabilities",
             "/LAPI/V1.0/Network/UPnP", "/LAPI/V1.0/NetWork/UPnP", "/LAPI/V1.0/System/Capabilities",
             "/LAPI/V1.0/Channels/0/Media/Video/Streams/0/LiveStreamURL", "/index.htm", "/cgi-bin/main-cgi"]

# Trang riêng của ĐẦU GHI (GĐ1 đầu ghi, 09/12/2026) — chỉ ĐỌC (GET), để dựng đầu ghi giả theo mẫu thật (quy tắc 13).
# Hik / hãng dán nhãn Hik (ISAPI): kênh, trạng thái kênh, kích hoạt, mạng, cổng. Dahua / KBVision (CGI): thiết bị từ xa (kênh), mạng, cổng.
TRANG_DAUGHI = ["/SDK/activateStatus", "/ISAPI/System/capabilities", "/ISAPI/ContentMgmt/InputProxy/channels", "/ISAPI/ContentMgmt/InputProxy/channels/status",
                "/ISAPI/ContentMgmt/InputProxy/channels/capabilities", "/ISAPI/System/Network/interfaces", "/ISAPI/Security/adminAccesses",
                "/ISAPI/System/Network/DDNS", "/ISAPI/System/Video/inputs/channels", "/ISAPI/ContentMgmt/ZeroVideo/channels",
                "/cgi-bin/magicBox.cgi?action=getSystemInfo", "/cgi-bin/magicBox.cgi?action=getProductDefinition",
                "/cgi-bin/configManager.cgi?action=getConfig&name=RemoteDevice", "/cgi-bin/configManager.cgi?action=getConfig&name=Network",
                "/cgi-bin/configManager.cgi?action=getConfig&name=DVRIP", "/cgi-bin/configManager.cgi?action=getConfig&name=Web",
                "/cgi-bin/configManager.cgi?action=getConfig&name=RTSP", "/cgi-bin/configManager.cgi?action=getConfig&name=DDNS",
                "/cgi-bin/devVideoInput.cgi?action=getCollect", "/cgi-bin/LogicDeviceManager.cgi?action=getCameraState&uniqueChannels[0]=-1"]


def thu(cam_user="", cam_pw="", tu_dong=False):
    """tu_dong=True: gọi từ lượt cài bị kẹt — kèm nhật ký lượt cài; modem đã từ chối thì không đăng nhập modem thêm."""
    khong_dn = bool(tu_dong and MODEM_TU_CHOI)
    if khong_dn:
        log("   · modem đã từ chối đăng nhập → mẫu chỉ đọc trang công khai, không đăng nhập modem thêm")
    may = ip_may()
    gw = GW or ".".join(may.split(".")[:3]) + ".1"
    log(f"Quét mạng {gw} ...")
    tim = quet(gw.rsplit(".", 1)[0] + ".0/24", {may})
    if not tim:
        log(f"✖ Không thấy thiết bị nào trong mạng {gw.rsplit('.', 1)[0]}.x (đã thử port {', '.join(str(x) for x in PORT_QUET)}).")
        log("  Kiểm tra: cam đã cấp nguồn và cắm dây vào modem chưa; điện thoại có đang ở đúng WiFi của modem đó không.")
        return ""
    log(f"Tìm thấy {len(tim)} thiết bị. Đang đọc từng thiết bị ...")
    zp = os.path.join(thu_muc_ra(), f"camlink_mau_{time.strftime('%Y%m%d_%H%M%S')}.zip")
    _cd = doc_cai_dat()
    tk_modem = (_cd.get("modem_user", "admin"), _cd.get("modem_pw", "admin"))
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED) as z:
        for ip, port in tim.items():
            goc = f"http://{ip}:{port}"
            log(f"  {goc}")
            trang_modem = (["/info.html", "/main.html", "/menu.html", "/scvrtsrv.html", "/password.html", "/resetrouter.html", "/scacccntr.html",
                            "/upnpcfg.html", "/wancfg.html", "/login.html", "/login.asp", "/cgi-bin/login.asp", "/status.htm", "/index.asp",
                            "/cgi-bin/luci", "/html/index.html", "/js/main.js", "/getpage.gch?pid=1002"] if ip == gw else [])
            kem_pass_cam = bool(cam_user) and ip != gw
            if kem_pass_cam:
                try:
                    import camlink_unv
                    if camlink_unv.la_unv(ip, port) and camlink_unv.Lapi(ip, port, cam_user, cam_pw).vao_duoc() is not True:
                        kem_pass_cam = False      # cam UNV chưa nhận mật khẩu đã lưu → đọc không kèm mật khẩu, không gây khoá tài khoản
                        z.writestr(f"{ip}_{port}/ghi_chu.txt", "Cam UNV không nhận user/pass cam đã lưu (hoặc đang khoá) → mẫu này đọc KHÔNG kèm mật khẩu.")
                except Exception:
                    pass
            for p in ["/", "/ISAPI/System/deviceInfo", "/cgi-bin/magicBox.cgi?action=getDeviceType",
                      "/onvif/device_service", "/doc/page/login.asp", "/rootDesc.xml", "/igd.xml"] + (TRANG_UNV + TRANG_DAUGHI if ip != gw else []) + trang_modem:
                try:
                    r = requests.get(goc + p, timeout=5, verify=False,
                                     auth=HTTPDigestAuth(cam_user, cam_pw) if kem_pass_cam else (tk_modem if ip == gw and p in trang_modem and not khong_dn else None))
                    than = r.text[:200000]
                    for bi_mat in (cam_pw, tk_modem[1]):      # file mẫu được gửi đi → che mật khẩu nếu trang có nhúng
                        if bi_mat and len(bi_mat) >= 4:
                            than = than.replace(bi_mat, "***")
                    z.writestr(f"{ip}_{port}/{ten_file(p)}.txt", f"{r.status_code}\n{dict(r.headers)}\n\n{than}")
                    if p == "/":
                        for src in re.findall(r'(?:src|href)=["\']([^"\']+\.(?:js|asp|html?|htm))', r.text, re.I)[:40]:
                            try:
                                r2 = requests.get(requests.compat.urljoin(r.url, src), timeout=8, verify=False, headers={"User-Agent": "Mozilla/5.0", "Referer": r.url})
                                z.writestr(f"{ip}_{port}/tai/{ten_file(src)}", r2.text[:500000])
                            except Exception as e_tai:      # ghi lại lỗi để biết vì sao thiếu tệp
                                z.writestr(f"{ip}_{port}/tai/{ten_file(src)}.LOI.txt", str(e_tai)[:300])
                except requests.RequestException:
                    pass
            if ip == gw:      # modem: thu thêm phần đăng nhập + mở port (chỉ ĐỌC) để Claude viết lệnh cho đúng kiểu modem
                try:
                    _thu_modem(z, f"{ip}_{port}", goc, tk_modem, khong_dn)
                except Exception as e_md:
                    z.writestr(f"{ip}_{port}/modem_LOI.txt", str(e_md)[:300])
            ov = Onvif(ip, port, cam_user, cam_pw)
            if ov.co():
                z.writestr(f"{ip}_{port}/onvif.txt", "ONVIF: có")
                if cam_user and (kem_pass_cam or ip == gw):
                    try:
                        z.writestr(f"{ip}_{port}/onvif_info.txt", json.dumps(ov.thong_tin(), ensure_ascii=False))
                    except Exception as e:
                        z.writestr(f"{ip}_{port}/onvif_info.txt", str(e))
                    try:      # đầu ghi: số nguồn video / profile = số kênh (chỉ đọc)
                        um = ov.url_media()
                        z.writestr(f"{ip}_{port}/onvif_profiles.txt", json.dumps(ov.ds_profile(um), ensure_ascii=False, default=str)[:200000])
                    except Exception as e:
                        z.writestr(f"{ip}_{port}/onvif_profiles.txt", str(e)[:300])
        if tu_dong:      # một file kể đủ chuyện: kèm nhật ký lượt cài (che mọi mật khẩu app đang biết)
            nk_ = "\n".join(NHAT_KY)
            for bi_mat in {cam_pw, tk_modem[1]} | {k[1] for k in CHUM.get("cam", []) + CHUM.get("modem", []) if len(k) > 1}:
                if bi_mat and len(bi_mat) >= 4:
                    nk_ = nk_.replace(bi_mat, "***")
            z.writestr("nhat_ky.txt", nk_)
    if tu_dong:
        log("✔ Đã lưu mẫu cấu hình thiết bị trên máy (chỉ đọc, không thay đổi gì trên thiết bị).")
        return zp
    log("Xong. Đã lưu file mẫu (chỉ đọc, không thay đổi gì). App sẽ mở bảng chia sẻ → chọn Zalo/Gmail gửi cho Claude.")
    log("Mục đích: Claude đọc file này để dạy app điều khiển cam/modem loại mới.")
    return zp


# ------------------------------------------------------------------ cài đặt một lần + tự nhận điểm
KHOA_RIENG = ("wifi_ten", "wifi_mk", "cam_user", "cam_pw", "modem_user", "modem_pw")


def cd_diem(d, cd):
    """User/pass dùng cho MỘT điểm: thứ người dùng nhập riêng cho điểm (d['rieng']) được ưu tiên, còn lại lấy mặc định. Không sửa mặc định."""
    out = dict(cd or {})
    out.update({k: v for k, v in ((d or {}).get("rieng") or {}).items() if k in KHOA_RIENG and v not in ("", None)})
    return out


def file_cai_dat():
    return os.path.join(thu_muc_ra(), "camlink_caidat.json")


def doc_cai_dat():
    try:
        with open(file_cai_dat(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ghi_cai_dat(cd):
    with open(file_cai_dat(), "w", encoding="utf-8") as f:
        json.dump(cd, f, ensure_ascii=False, indent=1)


def toa_do_tu_link(url):
    """Mở link Google Maps rút gọn, lấy toạ độ trong địa chỉ đích."""
    try:
        r = requests.get(url, timeout=10, allow_redirects=True, headers={"User-Agent": "Mozilla/5.0"})
        dich = r.url + " " + r.text[:3000]
    except requests.RequestException:
        return None
    for mau in (r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", r"@(-?\d+\.\d+),(-?\d+\.\d+)",
                r"[?&](?:q|ll|query)=(-?\d+\.\d+)(?:,|%2C)\+?(-?\d+\.\d+)"):
        m = re.search(mau, dich)
        if m:
            return [float(m.group(1)), float(m.group(2))]
    return None


def vi_tri_hien_tai(cho=25):
    """GPS điện thoại qua Termux:API. Không có thì trả None."""
    import shutil, subprocess
    lenh = os.environ.get("CAMLINK_GPS_CMD") or (shutil.which("termux-location") and "termux-location -p gps -r once")
    if not lenh:
        return None
    for nguon in (lenh, lenh.replace("-p gps", "-p network")):
        try:
            out = subprocess.run(nguon, shell=True, capture_output=True, text=True, timeout=cho).stdout
            j = json.loads(out)
            return j["latitude"], j["longitude"]
        except Exception:
            continue
    return None


def khoang_cach(a, b):
    import math
    R = 6371000
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def tao_nut_widget():
    """Tạo nút 'CamLink' cho widget Termux trên màn hình chính."""
    tm = os.path.expanduser("~/.shortcuts")
    try:
        os.makedirs(tm, exist_ok=True)
        f = os.path.join(tm, "CamLink")
        with open(f, "w") as fh:
            fh.write(f"#!/data/data/com.termux/files/usr/bin/bash\ncd \"{os.path.dirname(os.path.abspath(__file__))}\"\n"
                     f"python \"{os.path.abspath(__file__)}\"\necho\nread -p 'Xong. Enter để đóng...'\n")
        os.chmod(f, 0o755)
    except OSError:
        pass


def cai_lan_dau(cd):
    print("CÀI ĐẶT LẦN ĐẦU (chỉ hỏi một lần, lưu lại cho các điểm sau)")
    cd["cam_user"] = input("User cam [admin]: ").strip() or "admin"
    cd["cam_pw"] = input("Pass cam: ").strip()
    cd["modem_user"] = input("User modem [admin]: ").strip() or "admin"
    cd["modem_pw"] = input("Pass modem [admin]: ").strip() or "admin"
    print("Đang lấy toạ độ các điểm từ link bản đồ trong file khảo sát ...")
    cd["toa_do"] = {}
    for k, v in PHU_LY.items():
        td = toa_do_tu_link(v.get("map", ""))
        if td:
            cd["toa_do"][k] = td
        print(f"  {k:>2}. {v['ten']}: {td or 'không lấy được'}")
    ghi_cai_dat(cd)
    tao_nut_widget()
    print(f"Đã lưu: {file_cai_dat()}\n")


def chon_diem(cd):
    td = cd.get("toa_do", {})
    if td:
        print("Đang lấy vị trí GPS ...")
        vt = vi_tri_hien_tai()
        if vt:
            gan = sorted((khoang_cach(vt, v), k) for k, v in td.items())
            m, k = gan[0]
            if m <= 400:
                print(f"→ Đang ở điểm {k}: {PHU_LY[k]['ten']} (cách {m:.0f} m)")
                return k
            print(f"Điểm gần nhất là {k} nhưng cách {m:.0f} m — chọn tay.")
        else:
            print("Không lấy được GPS — chọn tay.")
    xong = cd.get("da_xong", {})
    for k, v in PHU_LY.items():
        print(f"  {k:>2}. {v['ten']} ({v['so']} cam){'  ✔ đã làm ' + xong[k] if k in xong else ''}")
    k = input("Số điểm: ").strip()
    if k not in PHU_LY:
        sys.exit("Số điểm không có trong danh sách.")
    return k


def main():
    cd = doc_cai_dat()
    if len(sys.argv) > 1 and sys.argv[1] == "thu":
        return thu(cd.get("cam_user", ""), cd.get("cam_pw", ""))
    if len(sys.argv) > 1 and sys.argv[1] == "caidat" or "cam_pw" not in cd:
        cai_lan_dau(cd)
    k = chon_diem(cd)
    chay(k, cd["cam_user"], cd["cam_pw"], cd["modem_user"], cd["modem_pw"])
    if any("ĐẠT" in l for l in NHAT_KY):
        cd.setdefault("da_xong", {})[k] = time.strftime("%d/%m %H:%M")
        ghi_cai_dat(cd)


if __name__ == "__main__":
    main()
