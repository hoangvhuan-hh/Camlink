# Dàn cam giả "nhiều cam cùng IP xuất xưởng" dùng chung cho thu_trung_ip và thu_quet_het (tách 17/12 vì một bài chạy quá 7 phút)
import os, sys, time, threading, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_diem import *          # noqa: F401,F403
import camlink_core as K
import gialap_diem as G

_len_that = C.cho_len
C.cho_len = lambda ip, port, giay=120: _len_that(ip, port, max(4, giay / 30))      # 120 giây thật = 4 giây trong bài thử
TRUNG = []                         # [(IP, cam)] mỗi lần có hai cam cùng giữ một IP
O_IP = {}                          # IP → [cam đang mang IP đó], con đầu là con trả lời
KHOA_O = threading.RLock()


class CamThat(Cam):
    """Nhiều cam cùng một IP: chỉ một con trả lời, con đó đổi đi thì con kế mới lộ ra. Đổi IP = mất mạng `cham` giây rồi mới lên IP mới."""
    def __init__(self, ten, ip, cham=0.5, **k):
        self.cham, self.len = cham, False
        self._ip0 = ip
        with KHOA_O:
            hang = O_IP.setdefault(ip, []); hang.append(self)
            self.cho = len(hang) > 1
        Cam.__init__(self, ten, ip, HE_THONG, **k)

    def mo(self, rtsp_ngay):
        if getattr(self, "cho", False):
            return
        Cam.mo(self, rtsp_ngay)

    def doi(self, ip=None, http=None, khoi_dong=False, rtsp=None):
        if not ip or ip == self.ip:
            return Cam.doi(self, ip=ip, http=http, khoi_dong=khoi_dong, rtsp=rtsp)

        def lam():
            cu = self.ip
            time.sleep(0.3)
            threading.Thread(target=self.sv.shutdown, daemon=True).start(); time.sleep(0.1); self.sv.server_close()
            if self.rs: self.rs.close()
            with KHOA_O:
                O_IP[cu].remove(self); ke = O_IP[cu][0] if O_IP[cu] else None
                self.ip, self.doi_ip = ip, True
                hang = O_IP.setdefault(ip, []); hang.append(self); self.cho = len(hang) > 1
                if self.cho: TRUNG.append((ip, self.ten))
            if ke is not None and ke.cho:
                time.sleep(0.8); ke.cho = False; ke.mo(True)
            self.tat_mang = True      # đang khởi động: không trả lời gì, kể cả gói dò
            time.sleep(self.cham); self.tat_mang = False
            if not self.cho: self.mo(not self.rtsp_hong)
        threading.Thread(target=lam, daemon=True).start()


def dung_do():
    """Dò ONVIF: mọi cam trả lời gói chung, kể cả cam đang bị che vì trùng IP."""
    def do(cho=2.5):
        C.DEM_DO.clear(); kq = {}
        ma = {}
        for c in list(CAM):
            if getattr(c, "da_tat", False) or getattr(c, "tat_mang", False): continue
            kq.setdefault(c.ip, c.http); ma.setdefault(c.ip, set()).add("uuid-" + c.ten)
        C.DEM_DO.update({i: len(v) for i, v in ma.items()})
        if hasattr(C, "MA_DO"): C.MA_DO.clear(); C.MA_DO.update(ma)
        return kq
    C.do_onvif = do


def sach(*cams, so):
    del TRUNG[:]
    lam_moi(*cams, so=so)


def het():
    for c in CAM: c.tat()
    del CAM[:]; O_IP.clear()


DO = tempfile.mkdtemp(prefix="camlink_trung_"); K.khoi_tao(DO); C.thu_muc_ra = lambda: RA
K.luu_cai_dat("admin", HE_THONG, "admin", HE_THONG)
GOC_DIEM = {"ten": "TT15 cổng chợ", "domain": "tt-thu-2.ddns.net", "u": "ddnsuser", "p": "ddnspass", "bs": 0, "map": ""}


def du_an(so, **them):
    f = os.path.join(K._thu_muc_du_an(), "tt.json")
    if os.path.exists(f): os.remove(f)
    K._ghi_du_an("tt", {"ten": "TT", "diem": {"44": dict(GOC_DIEM, so=so)}, "toa_do": {"44": [10.95, 106.82]}, **them})


def bam(nguon="bấm tay"):
    K.chay("tt", "44", "127.0.8.9", GW, C.LOG_CB, nguon)
    return dung()


def ip3(): return sorted((c.ip.rsplit(".", 1)[1], c.http, c.rtsp) for c in CAM)
DU3 = [("200", 8080, 554), ("201", 8081, 5541), ("202", 8082, 5542)]
dung_do()

X = "127.0.8.64"
