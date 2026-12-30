"""SERVER CANH CAM 24/7 của CamLink (2.30.0) — anh Huan duyệt 15/12/2026.

cam (RTSP) → ffmpeg 4 khung/giây → model nhận người, xe → camlink_viec (đúng bộ luật của app) → Telegram kèm ảnh.
- Quá sức thì TỪ CHỐI cam mới; đang chạy mà không theo kịp thì BÁO. Không âm thầm quét thưa đi.
- Không lưu video. Ảnh cảnh báo giữ 7 ngày. Tài khoản cam và mã bot mã hoá trên đĩa bằng khoá chung.
Chạy: CAMLINK_KHOA=<khoá> python3 maychu.py    (xem README.md)
"""
import datetime
import hashlib
import hmac
import http.server
import json
import logging
import os
import queue
import re
import secrets
import ssl
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, urlsplit

import numpy as np

GOC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(GOC, "../app/src/main/python"))
import camlink_bienso as B      # noqa: E402
import camlink_server as S      # noqa: E402
import camlink_viec as V      # noqa: E402

PHIEN_BAN = "1.1"
TELE = "https://api.telegram.org"
NHIP = 4              # số lần quét mỗi giây mỗi cam
XE = ("car", "motorcycle", "bus", "truck")
BIEN_TREN_XE = 0.3    # biển rộng cỡ 3/10 bề ngang ô xe (ô tô lẫn xe máy nhìn thẳng)
XE_NHO_NHAT = 150     # điểm ảnh bề ngang ô xe: nhỏ hơn thì biển dưới 45 điểm ảnh, chắc chắn không đọc nổi → không đem đi tìm biển
XE_MOI_KHUNG = 2      # mỗi khung hình đọc 2 xe, xoay vòng qua các xe đủ to
MAT_HINH = 60         # giây không có hình → báo mất hình
GIU_ANH = 7 * 86400
log = logging.getLogger("canhcam")


def _che(s):
    """Che tài khoản trong địa chỉ cam trước khi ghi nhật ký."""
    return re.sub(r"//[^@/\s]*@", "//***@", str(s))


# ---------------- Nguồn hình ----------------
class Nguon:
    """Một luồng cam qua ffmpeg. Luôn đưa về đúng tỉ lệ cảnh, rộng 1280."""

    rong = 1280      # có theo dõi biển số thì server xin 1920 để biển đủ to

    def __init__(self, url):
        self.url, self.p = url, None

    def mo(self):
        r = subprocess.run(["ffprobe", "-v", "error", "-rtsp_transport", "tcp", "-timeout", "10000000", "-select_streams", "v:0",
                            "-show_entries", "stream=width,height", "-of", "csv=p=0", self.url], capture_output=True, text=True, timeout=30)
        m = re.search(r"(\d+),(\d+)", r.stdout)
        if not m:
            raise OSError(_che(r.stderr.strip()[-200:]) or "cam không trả luồng hình")
        self.w = 1280 if self.rong <= 1280 else max(1280, min(self.rong, int(m[1]) // 2 * 2))      # không phóng to quá cỡ gốc của cam
        self.h = int(round(self.w / V.ti_that(int(m[1]), int(m[2])) / 2)) * 2
        self.p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-rtsp_transport", "tcp", "-timeout", "10000000", "-threads", "1", "-i", self.url, "-an",
                                   "-vf", f"fps={NHIP},scale={self.w}:{self.h}:flags=fast_bilinear", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0)
        return self.w, self.h

    def doc(self):
        n, b = self.w * self.h * 3, bytearray()
        while len(b) < n:
            m = self.p.stdout.read(n - len(b))
            if not m:
                return None
            b += m
        return np.frombuffer(bytes(b), np.uint8).reshape(self.h, self.w, 3)

    def dong(self):
        p, self.p = self.p, None
        if p:
            p.kill()
            p.wait()


# ---------------- Mắt ----------------
class Mat:
    """Model EfficientDet-lite2, cắt mảnh như app. Mỗi luồng làm việc một bản."""

    def __init__(self):
        from ai_edge_litert.interpreter import Interpreter
        f = os.environ.get("CAMLINK_MODEL", os.path.join(GOC, "model.tflite"))
        self.i = Interpreter(f, num_threads=1)
        self.i.allocate_tensors()
        self.vao = self.i.get_input_details()[0]
        with open(os.path.join(GOC, "nhan.txt"), encoding="utf-8") as fh:
            self.ten = [x.strip() for x in fh]

    def _mot(self, anh):
        from PIL import Image
        h, w = self.vao["shape"][1:3]
        self.i.set_tensor(self.vao["index"], np.asarray(Image.fromarray(anh).resize((w, h), Image.BILINEAR))[None].astype(self.vao["dtype"]))
        self.i.invoke()
        ra = [self.i.get_tensor(x["index"]) for x in self.i.get_output_details()]
        hop = next(x for x in ra if x.ndim == 3)[0]
        hai = [x[0] for x in ra if x.ndim == 2]
        # hai mảng còn lại là lớp và độ tin: độ tin luôn ≤ 1 và giảm dần, lớp là số nguyên
        tin = next(x for x in hai if x.max() <= 1.0 and np.all(np.diff(x) <= 1e-6) and not (len(hai) == 2 and np.allclose(x, np.round(x)) and x.max() >= 1))
        lop = next(x for x in hai if x is not tin)
        return hop, lop, tin

    def quet(self, anh):
        H, W = anh.shape[:2]
        ra = []
        for x, y, w, h in V.manh(W, H):
            x0, y0, x1, y1 = int(x * W), int(y * H), int((x + w) * W), int((y + h) * H)
            for b, l, t in zip(*self._mot(anh[y0:y1, x0:x1])):
                ten = self.ten[int(l)] if 0 <= int(l) < len(self.ten) else ""
                if t >= 0.4 and ten:
                    ra.append({"lop": ten, "do_tin": float(t), "x1": x0 + b[1] * (x1 - x0), "y1": y0 + b[0] * (y1 - y0), "x2": x0 + b[3] * (x1 - x0), "y2": y0 + b[2] * (y1 - y0)})
        return ra


class DocBien:
    """Tìm biển trong ô xe rồi đọc chữ. Hai model ONNX giấy phép MIT: open-image-models (YOLOv9-t 384) và fast-plate-ocr (CCT-S v2 global, có học biển Việt Nam).
    Chỉ đưa ra chữ + độ chắc + bề rộng; bỏ hay báo là việc của camlink_bienso."""

    def __init__(self):
        import onnxruntime as ort
        from fast_plate_ocr import LicensePlateRecognizer
        from open_image_models.detection.core.yolo_v9.inference import YoloV9Detector
        t = os.environ.get("CAMLINK_BIEN", os.path.join(GOC, "bien"))
        o = ort.SessionOptions()
        o.intra_op_num_threads = o.inter_op_num_threads = 1
        self.tim = YoloV9Detector(os.path.join(t, "tim.onnx"), ["License Plate"], conf_thresh=0.4, providers=["CPUExecutionProvider"], sess_options=o)
        self.chu = LicensePlateRecognizer(onnx_model_path=os.path.join(t, "chu.onnx"), plate_config_path=os.path.join(t, "chu.yaml"), providers=["CPUExecutionProvider"], sess_options=o)

    def doc(self, anh, hop):
        """anh: RGB cả khung; hop: ô xe [x1, y1, x2, y2] điểm ảnh → [{chu, tin, rong, hop}] (hop của biển, theo khung gốc)."""
        H, W = anh.shape[:2]
        dx, dy = 0.1 * (hop[2] - hop[0]), 0.1 * (hop[3] - hop[1])
        x0, y0, x1, y1 = max(0, int(hop[0] - dx)), max(0, int(hop[1] - dy)), min(W, int(hop[2] + dx)), min(H, int(hop[3] + dy))
        if x1 - x0 < 16 or y1 - y0 < 16:
            return []
        xe = np.ascontiguousarray(anh[y0:y1, x0:x1])
        ra = []
        for d in self.tim.predict(np.ascontiguousarray(xe[:, :, ::-1])):      # model tìm biển nhận ảnh BGR
            b = d.bounding_box
            a, c, e, f = max(0, int(b.x1)), max(0, int(b.y1)), min(xe.shape[1], int(b.x2)), min(xe.shape[0], int(b.y2))
            if e - a < 8 or f - c < 6:
                continue
            k = self.chu.run_one(np.ascontiguousarray(xe[c:f, a:e]), return_confidence=True)
            chu = B.chuan(k.plate)
            xs = [float(x) for x in (k.char_probs.tolist() if k.char_probs is not None else [])][:len(chu)]
            ra.append({"chu": chu, "tin": min(xs) if xs else 0.0, "rong": e - a, "hop": [x0 + a, y0 + c, x0 + e, y0 + f]})
        return ra


def tu_kiem_bien(doc=None):
    """Vẽ một biển số rồi cho máy đọc thật đọc: bộ cài gọi để chắc model tải đúng và chạy được trên chip của server này."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (640, 360), (70, 90, 70))
    d = ImageDraw.Draw(im)
    d.rectangle([150, 60, 490, 330], fill=(40, 60, 130))
    d.rectangle([220, 230, 420, 282], fill=(245, 245, 245), outline=(20, 20, 20), width=3)
    d.text((320, 256), "59F-234.78", fill=(15, 15, 15), font=ImageFont.load_default(size=34), anchor="mm")
    ra = (doc or DocBien()).doc(np.asarray(im), [150, 60, 490, 330])
    return [r["chu"] for r in ra if r["rong"] >= B.RONG_IT_NHAT and r["tin"] >= B.TIN_IT_NHAT]


# ---------------- Telegram ----------------
class LoiTele(Exception):
    def __init__(self, t, cho=0):
        super().__init__(t)
        self.cho = cho


def tele(token, ham, o=None, anh=None):
    import requests
    if not re.fullmatch(r"[\w:\-]{3,100}", token or ""):
        raise LoiTele("Mã bot Telegram không đúng")
    f = {k: (None, str(v)) for k, v in (o or {"_": ""}).items()}
    if anh:
        f["photo"] = ("canhbao.jpg", anh, "image/jpeg")
    try:
        r = requests.post(f"{TELE}/bot{token}/{ham}", files=f, timeout=20)
        d = r.json()
    except (requests.RequestException, ValueError) as e:      # không đưa nguyên lỗi ra ngoài: trong đó có mã bot
        raise LoiTele("Server chưa tới được Telegram (" + type(e).__name__ + ")")
    if not d.get("ok"):
        raise LoiTele("Telegram từ chối (kiểm lại mã bot): " + str(d.get("description", r.status_code)), (d.get("parameters") or {}).get("retry_after", 0))
    return d["result"]


# ---------------- Một cam ----------------
class Cam:
    def __init__(self, mc, o):
        self.mc, self.o, self.ma = mc, o, o["ma"]
        self.khoa = threading.Lock()
        self.dong_co = V.CanhViec(o["luat"])
        self.theo = B.TheoDoi(mc.ds_bien())
        self.luot = 0
        self.mo_lai = False         # đổi cỡ hình (bật / tắt đọc biển) → nối lại ngay, không tính là cam hỏng
        self.moi = None             # (lúc, ảnh) chưa quét
        self.dang_quet = False
        self.quet_xong = []         # mốc các lần quét xong
        self.bo = []                # mốc các khung bị bỏ vì chưa kịp quét
        self.hinh_cuoi = None
        self.bat_dau = time.time()
        self.da_bao_mat = None
        self.loi = ""
        self.vua_bao = {}
        self.gui_luc, self.don = {}, {}      # mỗi việc: lần cuối gửi Telegram, số lần dồn từ đó
        self.song = True
        self.nguon = None
        threading.Thread(target=self._doc, daemon=True).start()

    def _doc(self):
        while self.song:
            self.nguon = n = self.mc.lop_nguon(self.o["rtsp"])
            n.rong = 1920 if self.mc.doc_bien() else 1280
            self.mo_lai = doi = False
            try:
                n.mo()
                mo_luc = time.time()
                while self.song:
                    if self.mo_lai:
                        doi = True
                        break
                    a = n.doc()
                    if a is None:
                        raise OSError("cam ngắt luồng hình")
                    nay = time.time()
                    self.hinh_cuoi, self.loi = nay, ""
                    with self.mc.viec:
                        if self.moi is not None and nay - mo_luc > self.mc.khoi_dong:      # vừa nối xong ffmpeg đổ dồn hình cũ, chưa phải server đuối
                            self.bo.append(nay)
                        self.moi = (nay, a)
                        self.mc.viec.notify()
            except Exception as e:      # noqa: BLE001 — cam nào hỏng thì chỉ cam đó thử lại
                self.loi = _che(e)[:200]
                log.info("%s: %s", self.ma, self.loi)
            finally:
                try:
                    n.dong()
                except Exception:      # noqa: BLE001
                    pass
            for _ in range(0 if doi else 50):
                if not self.song:
                    return
                time.sleep(min(0.1, MAT_HINH / 50))

    def tat(self):
        self.song = False
        try:
            self.nguon and self.nguon.dong()
        except Exception:      # noqa: BLE001
            pass

    def toc(self, cua_so):
        nay = time.time()
        self.quet_xong = [t for t in self.quet_xong if nay - t <= cua_so]
        self.bo = [t for t in self.bo if nay - t <= cua_so]
        return len(self.quet_xong), len(self.bo)


# ---------------- Server ----------------
class MayChu:
    def __init__(self, thu_muc, khoa, lop_mat=Mat, lop_nguon=Nguon, so_luong=None, chua=None, lop_bien=None):
        if len(khoa or "") < 20:
            raise SystemExit("Thiếu khoá chung (CAMLINK_KHOA, từ 20 ký tự)")
        import psutil
        from cryptography.fernet import Fernet
        import base64
        self.psutil = psutil
        self.d, self.khoa, self.lop_mat, self.lop_nguon = thu_muc, khoa, lop_mat, lop_nguon
        self.nhan = so_luong or len(os.sched_getaffinity(0))
        self.chua_co_dinh, self.chua = chua, chua
        os.makedirs(os.path.join(self.d, "anh"), mode=0o700, exist_ok=True)
        self.fer = Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"camlink-kho|" + khoa.encode()).digest()))
        self.viec, self.k_kho, self.k_bat = threading.Condition(), threading.RLock(), threading.Lock()
        self.kho = {"cam": {}, "tele": {}, "bien": []}
        self.lop_bien = lop_bien or DocBien
        try:
            self.lop_bien()
            self.co_doc = True
        except Exception as e:      # noqa: BLE001 — server cài từ bản cũ chưa có phần đọc biển: vẫn canh cam như trước
            self.co_doc = False
            log.info("Chưa có phần đọc biển số: %s", str(e)[:150])
        try:
            with open(self._f("kho.bin"), "rb") as f:
                self.kho.update(json.loads(self.fer.decrypt(f.read())))
        except FileNotFoundError:
            pass
        except Exception:      # noqa: BLE001 — đổi khoá thì không mở được kho cũ: cất đi, bắt đầu kho mới
            os.replace(self._f("kho.bin"), self._f("kho.bin.hong"))
            log.warning("Không mở được kho cũ bằng khoá này, bắt đầu kho mới")
        try:
            with open(self._f("nhatky.json"), encoding="utf-8") as f:
                self.nhat_ky = json.load(f)
        except (OSError, ValueError):
            self.nhat_ky = []
        self.cam, self.song = {}, True
        self.hang = queue.Queue(500)
        self.sai, self.nhan_khoa = {}, 0
        self.khoi_dong = 10      # giây đầu sau khi nối cam, chưa chấm tốc độ
        self.nmc = None          # nhân CPU cho một cam, đo lúc KHÔNG đọc biển
        self.t_bien = 0.1        # giây cho một lần tìm + đọc biển trên một xe (đo lúc khởi động)
        self.do_moi = 30      # cửa sổ đo tốc độ, giây
        self.duoi = None      # lúc bắt đầu không theo kịp
        self.tot_tu = 0.0

    def _f(self, t):
        return os.path.join(self.d, t)

    def _ghi(self, ten, b):
        with open(self._f(ten + ".tam"), "wb", opener=lambda p, c: os.open(p, c, 0o600)) as f:
            f.write(b)
            f.flush()
            os.fsync(f.fileno())
        os.replace(self._f(ten + ".tam"), self._f(ten))

    def luu(self):
        with self.k_kho:
            self._ghi("kho.bin", self.fer.encrypt(json.dumps(self.kho, ensure_ascii=False).encode()))

    # ---- sức chứa ----
    def _do_suc(self, giay=4.0):
        """Cho mọi nhân cùng quét thử vài giây → một lần quét tốn bao nhiêu → server canh được mấy cam."""
        anh, dem, het = np.random.randint(0, 255, (720, 1280, 3), np.uint8), [0] * self.nhan, time.time() + giay + 2

        def chay(i):
            m = self.lop_mat()
            m.quet(anh)
            t0 = time.time()
            while time.time() < het:
                m.quet(anh)
                dem[i] += 1
            dem[i] = dem[i] / (time.time() - t0)
        ls = [threading.Thread(target=chay, args=(i,)) for i in range(self.nhan)]
        [x.start() for x in ls]
        [x.join() for x in ls]
        moi_lan = self.nhan / max(sum(dem), 1e-6)      # nhân-giây cho một lần quét
        if self.co_doc:
            try:
                d, t0 = self.lop_bien(), time.time()
                for _ in range(4):
                    d.doc(anh, [300, 150, 900, 650])
                self.t_bien = (time.time() - t0) / 4
            except Exception:      # noqa: BLE001
                log.exception("đo sức đọc biển")
        self._chot_chua(NHIP * moi_lan + 0.15)          # 0,15 nhân để giải mã luồng HD; chạy thật rồi thì thay bằng số đo thật
        log.info("Đo sức: %.0f ms một lần quét → canh được %d cam", moi_lan * 1000, self.chua)

    def _chot_chua(self, nhan_moi_cam, do_that=False):
        """nhan_moi_cam: số đo lúc khởi động (chưa gồm đọc biển) hoặc số đo thật đang chạy (do_that: đã gồm mọi thứ đang bật)."""
        if not (do_that and self.doc_bien()):
            self.nmc = nhan_moi_cam
        self.chua = self._chua_neu(self.doc_bien() and not do_that, nhan_moi_cam)

    def _chua_neu(self, them_bien, nmc=None):
        """Số cam kham được; them_bien: cộng thêm phần đọc biển (mỗi khung chừng một xe) vào số đo chưa gồm nó."""
        ram = self.psutil.virtual_memory().available / 180e6 + len(self.cam)
        return max(0, int(min(0.85 * self.nhan / ((nmc or self.nmc or 0.5) + (NHIP * self.t_bien if them_bien else 0)), ram)))

    # ---- vòng đời ----
    def chay(self, cong):
        if self.chua is None:
            self._do_suc()
        for o in self.kho["cam"].values():
            self.cam[o["ma"]] = Cam(self, o)
        for _ in range(self.nhan):
            threading.Thread(target=self._tho, daemon=True).start()
        threading.Thread(target=self._gui, daemon=True).start()
        threading.Thread(target=self._canh, daemon=True).start()
        self._mo_cong(cong)

    def tat(self):
        self.song = False
        for c in list(self.cam.values()):
            c.tat()
        with self.viec:
            self.viec.notify_all()
        self.http.shutdown()
        self.http.server_close()

    def _tho(self):
        """Một luồng quét: luôn lấy cam chờ lâu nhất."""
        mat = self.lop_mat()
        doc, loi_doc = None, 0.0
        while self.song:
            with self.viec:
                ds = [c for c in self.cam.values() if c.moi is not None and not c.dang_quet]
                if not ds:
                    self.viec.wait(1)
                    continue
                c = min(ds, key=lambda c: c.moi[0])
                (luc, anh), c.moi, c.dang_quet = c.moi, None, True
            try:
                h, w = anh.shape[:2]
                vat = mat.quet(anh)
                kq = c.dong_co.khung(vat, w, h, luc)
                c.quet_xong.append(time.time())
                for cb in kq["canh_bao"]:
                    if luc - c.vua_bao.get(cb["loai"], -1e12) >= 10:
                        c.vua_bao[cb["loai"]] = luc
                        self._bao(c, cb, anh, kq)
                if self.doc_bien():
                    try:
                        doc = doc or self.lop_bien()
                        het = [b for b in vat if b["lop"] in XE]
                        du = sorted((b for b in het if b["x2"] - b["x1"] >= XE_NHO_NHAT), key=lambda b: (b["y1"], b["x1"]))
                        xe = [du[(c.luot + k) % len(du)] for k in range(min(XE_MOI_KHUNG, len(du)))]      # đông xe thì xoay vòng: xe nào cũng tới lượt, không chỉ xe to nhất
                        c.luot += len(xe)
                        if het and not xe:
                            c.theo.xe_nho(luc, BIEN_TREN_XE * max(b["x2"] - b["x1"] for b in het))
                        ds = [r for b in xe for r in doc.doc(anh, [b["x1"], b["y1"], b["x2"], b["y2"]])]
                        for sk in c.theo.nhan(ds, luc):
                            self._bao_bien(c, sk, anh)
                    except Exception:      # noqa: BLE001 — đọc biển hỏng không được kéo theo 10 việc đang canh
                        if time.time() - loi_doc > 60:
                            loi_doc = time.time()
                            log.exception("đọc biển %s", c.ma)
            except Exception:      # noqa: BLE001
                log.exception("quét %s", c.ma)
            finally:
                c.dang_quet = False

    def _bao(self, c, cb, anh, kq):
        ten = f"{int(cb['luc'] * 1000)}_{secrets.token_hex(4)}.jpg"
        b = ve_anh(anh, cb, kq)
        with open(self._f("anh/" + ten), "wb", opener=lambda p, k: os.open(p, k, 0o600)) as f:
            f.write(b)
        with self.k_kho:
            self.nhat_ky.insert(0, {"ma": c.ma, "cam": c.o["ten"], "diem": c.o["diem"], "loai": cb["loai"], "ten": cb["ten"], "noi_dung": cb["noi_dung"], "luc": cb["luc"], "anh": ten})
            del self.nhat_ky[2000:]
            self._ghi("nhatky.json", json.dumps(self.nhat_ky, ensure_ascii=False).encode())
        if cb["luc"] - c.gui_luc.get(cb["loai"], -1e12) < 60:      # đường nhiều vi phạm: ghi nhật ký đủ, Telegram mỗi phút một tin
            c.don[cb["loai"]] = c.don.get(cb["loai"], 0) + 1
            return
        n = c.don.pop(cb["loai"], 0)
        c.gui_luc[cb["loai"]] = cb["luc"]
        self.nhan_tin(V.soan_tin(cb, c.o["ten"], c.o["diem"], c.o.get("ban_do", "")) + (f"\n➕ thêm {n} lần nữa kể từ tin trước, xem trong app" if n else ""), b)

    # ---- biển số ----
    def ds_bien(self):
        return [x["bien"] for x in self.kho.get("bien") or []]

    def doc_bien(self):
        return bool(self.co_doc and self.kho.get("bien"))

    def _bao_bien(self, c, sk, anh):
        import io
        from PIL import Image, ImageDraw
        im = Image.fromarray(anh)
        if sk.get("hop"):
            x1, y1, x2, y2 = sk["hop"]
            ImageDraw.Draw(im).rectangle([x1 - 6, y1 - 6, x2 + 6, y2 + 6], outline=(226, 40, 40), width=max(3, im.size[0] // 320))
        b = io.BytesIO()
        im.save(b, "JPEG", quality=88)
        ten = f"{int(sk['luc'] * 1000)}_{secrets.token_hex(4)}.jpg"
        with open(self._f("anh/" + ten), "wb", opener=lambda p, k: os.open(p, k, 0o600)) as f:
            f.write(b.getvalue())
        gc = next((x.get("ghi_chu", "") for x in self.kho["bien"] if x["bien"] == sk["bien"]), "")
        trung = sk["loai"] == "trung"
        nd = B.hien(sk["bien"]) + (f" · {gc}" if gc else "") if trung else f"Cam đọc {B.hien(sk['doc'])} — gần giống {B.hien(sk['bien'])}, cần người xem ảnh"
        with self.k_kho:
            self.nhat_ky.insert(0, {"ma": c.ma, "cam": c.o["ten"], "diem": c.o["diem"], "loai": "bien_" + sk["loai"], "ten": "Xe đang theo dõi" if trung else "Gần giống biển đang theo dõi",
                                    "noi_dung": nd, "luc": sk["luc"], "anh": ten, "bien": sk["bien"], "doc": sk["doc"]})
            del self.nhat_ky[2000:]
            self._ghi("nhatky.json", json.dumps(self.nhat_ky, ensure_ascii=False).encode())
        self.nhan_tin(B.soan_tin(sk, c.o["ten"], c.o["diem"], c.o.get("ban_do", ""), gc), b.getvalue())

    def xem_bien(self):
        with self.k_kho:
            cuoi = {}
            for x in self.nhat_ky:
                if x.get("loai") == "bien_trung":
                    cuoi.setdefault(x["bien"], {k: x[k] for k in ("diem", "cam", "luc", "anh")})
        return {"ds": [{"bien": x["bien"], "hien": B.hien(x["bien"]), "ghi_chu": x.get("ghi_chu", ""), "lan_cuoi": cuoi.get(x["bien"])} for x in self.kho["bien"]], "co_may_doc": self.co_doc}

    def dat_bien(self, o):
        ds = o.get("ds") or []
        if ds and not self.co_doc:
            raise ValueError("Server này chưa cài phần đọc biển số: chạy lại lệnh cài server (trong app, mục Server canh cam) rồi thử lại.")
        if len(ds) > 200:
            raise ValueError("Theo dõi tối đa 200 biển số một lúc.")
        moi = {}
        for x in ds:
            loi = B.loi_bien(x.get("bien"))
            if loi:
                raise ValueError(loi)
            b = B.chuan(x["bien"])
            moi[b] = {"bien": b, "ghi_chu": str(x.get("ghi_chu") or moi.get(b, {}).get("ghi_chu") or "")[:100]}
        with self.k_bat:
            truoc = self.doc_bien()
            if moi and not truoc and self.chua_co_dinh is None and len(self.cam) > self._chua_neu(True):
                raise ValueError(f"Server đang canh {len(self.cam)} cam; bật thêm đọc biển số thì chỉ kham được {self._chua_neu(True)} cam: bỏ bớt cam hoặc nâng server rồi thêm biển lại.")
            self.kho["bien"] = [moi[b] for b in sorted(moi)]
            self.luu()
            if truoc != self.doc_bien() and self.chua_co_dinh is None:
                self.chua = self._chua_neu(self.doc_bien())
            for c in list(self.cam.values()):
                cu, c.theo = c.theo, B.TheoDoi(self.ds_bien())
                c.theo.bao = {k: v for k, v in cu.bao.items() if k in moi}
                c.theo.so = cu.so
                if truoc != self.doc_bien():
                    c.mo_lai = True
        return self.xem_bien()

    def lo_trinh(self, bien):
        with self.k_kho:
            return {"ds": [{k: x.get(k) for k in ("diem", "cam", "luc", "anh", "loai", "doc", "ma")} for x in B.lo_trinh([x for x in self.nhat_ky if x.get("bien")], bien)]}

    def nhan_tin(self, chu, anh=None):
        if not (self.kho["tele"].get("token") and self.kho["tele"].get("chat")):
            return
        try:
            self.hang.put_nowait((chu, anh))
        except queue.Full:
            log.error("Hàng chờ Telegram đầy, bỏ một tin")

    def _gui(self):
        while self.song:
            try:
                chu, anh = self.hang.get(timeout=1)
            except queue.Empty:
                continue
            for lan in range(6):
                t = dict(self.kho["tele"])
                if not self.song or not t.get("chat"):
                    break
                try:
                    if anh:
                        tele(t["token"], "sendPhoto", {"chat_id": t["chat"], "caption": chu[:1000]}, anh)
                    else:
                        tele(t["token"], "sendMessage", {"chat_id": t["chat"], "text": chu})
                    break
                except LoiTele as e:
                    log.warning("Telegram lần %d: %s", lan + 1, e)
                    time.sleep(min(60, e.cho or 2 ** lan))

    def _canh(self):
        """Canh chính server: cam mất hình, không theo kịp, dọn ảnh cũ, chỉnh số cam canh được theo số đo thật."""
        don = do = time.time()
        self.psutil.cpu_percent()
        while self.song:
            time.sleep(min(1.0, MAT_HINH / 4))
            nay = time.time()
            for c in list(self.cam.values()):
                im = nay - (c.hinh_cuoi or c.bat_dau)
                if im > 20 and c.hinh_cuoi and MAT_HINH > 20:      # ffmpeg treo mà không báo lỗi → cắt để vòng đọc nối lại
                    try:
                        c.nguon.dong()
                    except Exception:      # noqa: BLE001
                        pass
                noi = f"📍 {c.o['diem']} · {c.o['ten']}"
                if im > MAT_HINH and not c.da_bao_mat:
                    c.da_bao_mat = nay - im
                    self.nhan_tin(f"✖ CAM MẤT HÌNH\n{noi}\n🕒 từ {gio(c.da_bao_mat)}\nServer đang tự thử nối lại.")
                elif c.da_bao_mat and im < MAT_HINH / 2 and c.hinh_cuoi:
                    self.nhan_tin(f"✔ CAM CÓ HÌNH LẠI\n{noi}\n🕒 {gio(nay)}, mất {int((nay - c.da_bao_mat) / 60)} phút")
                    c.da_bao_mat = None
            q, b = map(sum, zip(*[c.toc(self.do_moi) for c in self.cam.values()])) if self.cam else (0, 0)
            kem = q + b >= 8 and b > 0.1 * (q + b)
            if kem:
                self.tot_tu = nay
                if not self.duoi:
                    self.duoi = nay
                    self.nhan_tin(f"⚠ SERVER KHÔNG THEO KỊP\n{len(self.cam)} cam đang canh, chỉ quét kịp {100 * q // (q + b)}% số hình. Có thể sót cảnh báo: bỏ bớt cam hoặc nâng server.")
            elif self.duoi and nay - self.tot_tu > self.do_moi:
                self.duoi = None
                self.nhan_tin("✔ SERVER THEO KỊP LẠI\nĐang canh đủ nhịp.")
            if nay - do > 60:
                do, dung = nay, self.psutil.cpu_percent() / 100 * self.psutil.cpu_count()
                co = [c for c in self.cam.values() if c.hinh_cuoi and nay - c.hinh_cuoi < 5 and nay - c.bat_dau > 90]
                if self.chua_co_dinh is None and co and len(co) == len(self.cam) and not self.duoi:
                    self._chot_chua(max(0.05, dung / len(co)), do_that=True)
            if nay - don > 3600:
                don = nay
                self.don_dep()

    def don_dep(self):
        han = time.time() - GIU_ANH
        for f in os.listdir(self._f("anh")):
            p = self._f("anh/" + f)
            if os.path.getmtime(p) < han:
                os.remove(p)
        with self.k_kho:
            self.nhat_ky = [x for x in self.nhat_ky if x["luc"] >= han]
            self._ghi("nhatky.json", json.dumps(self.nhat_ky, ensure_ascii=False).encode())

    # ---- lệnh từ app ----
    def suc(self):
        n = [c.toc(self.do_moi)[0] / min(self.do_moi, max(1, time.time() - c.bat_dau)) for c in self.cam.values()]
        return {"dang": len(self.cam), "chua": self.chua, "quet": round(sum(n) / len(n), 1) if n else 0, "nhip": NHIP, "duoi": bool(self.duoi),
                "nhan": self.nhan, "tele": self.kho["tele"].get("noi") if self.kho["tele"].get("chat") else None, "co_bot": bool(self.kho["tele"].get("token")), "phien_ban": PHIEN_BAN}

    def ds_cam(self):
        ra = []
        for c in list(self.cam.values()):
            im = time.time() - (c.hinh_cuoi or c.bat_dau)
            tt = "canh" if c.hinh_cuoi and im < 5 else ("mat_hinh" if im > MAT_HINH else "dang_noi")
            ra.append({"ma": c.ma, "ten": c.o["ten"], "diem": c.o["diem"], "tt": tt, "im": int(im), "loi": c.loi, "viec": [v["ten"] for v in c.dong_co.viec]})
            if self.doc_bien():
                ra[-1]["bien"] = c.theo.tinh_trang(time.time())
        return {"ds": ra}

    def bat(self, o):
        if not o.get("cho_phep"):
            raise ValueError("Chưa xác nhận đã được chủ cam cho phép đưa cam lên server.")
        moi = []
        for x in o.get("cam") or []:
            m = {k: str(x.get(k) or "")[:500] for k in ("ma", "ten", "diem", "rtsp", "ban_do")}
            if not m["ma"]:
                raise ValueError("Thiếu mã cam")
            if not re.match(r"rtsps?://[^\s]+$", m["rtsp"]):
                raise ValueError(f"{m['diem']} · {m['ten']}: địa chỉ cam phải là luồng rtsp://")
            loi = V.loi_cau_hinh(x.get("luat") or {})
            if loi:
                raise ValueError(f"{m['diem']} · {m['ten']}: {loi[0]}")
            moi.append(dict(m, luat=x["luat"]))
        with self.k_bat:
            thieu = len(set(self.cam) | {m["ma"] for m in moi}) - self.chua
            if thieu > 0 and any(m["ma"] not in self.cam for m in moi):
                raise ValueError(f"Thiếu chỗ cho {thieu} cam (server này canh được {self.chua}, đang canh {len(self.cam)}): bỏ bớt cam hoặc nâng server.")
            for m in moi:
                cu = self.cam.get(m["ma"])
                if cu and cu.o == m:
                    continue
                cu and cu.tat()
                self.kho["cam"][m["ma"]] = m
                with self.viec:
                    self.cam[m["ma"]] = Cam(self, m)
            self.luu()
        return self.suc()

    def tat_cam(self, ds):
        with self.k_bat:
            for ma in ds:
                with self.viec:
                    c = self.cam.pop(ma, None)
                c and c.tat()
                self.kho["cam"].pop(ma, None)
            self.luu()
        return self.suc()

    def dat_tele(self, o):
        if o.get("token"):
            tele(o["token"], "getMe")
            self.kho["tele"] = {"token": o["token"]}
        elif o.get("token") == "":
            self.kho["tele"] = {}
        self.luu()
        return self.suc()

    def thu_tele(self):
        t = self.kho["tele"]
        if not t.get("token"):
            raise ValueError("Chưa dán mã bot Telegram.")
        if not t.get("chat"):
            nhom = [(u.get("message") or u.get("channel_post") or u.get("my_chat_member") or {}).get("chat") for u in tele(t["token"], "getUpdates")]
            nhom = [x for x in nhom if x]
            if not nhom:
                raise ValueError("Bot chưa thấy ai nhắn. Mở bot trong Telegram, bấm Bắt đầu (hoặc thêm bot vào nhóm rồi nhắn một câu), xong bấm Gửi thử lại.")
            t["chat"], t["noi"] = nhom[-1]["id"], nhom[-1].get("title") or nhom[-1].get("first_name") or "Telegram"
            self.luu()
        tele(t["token"], "sendMessage", {"chat_id": t["chat"], "text": f"✔ GỬI THỬ từ CamLink\nCảnh báo cam AI sẽ tới đây.\n🕒 {gio(time.time())}"})
        return self.suc() | {"noi": t["noi"]}

    # ---- cổng HTTPS ----
    def _mo_cong(self, cong):
        if not os.path.exists(self._f("cert.pem")):
            tao_chung_chi(self)
        with open(self._f("cert.pem"), encoding="ascii") as f:
            van_tay = hashlib.sha256(ssl.PEM_cert_to_DER_cert(f.read())).hexdigest()
        mc = self

        class H(http.server.BaseHTTPRequestHandler):
            protocol_version, timeout, server_version, sys_version = "HTTP/1.1", 30, "CamLink", ""

            def log_message(self, *a):
                pass

            def tra(self, o, ma=200, kieu="application/json"):
                b = o if isinstance(o, bytes) else json.dumps(o, ensure_ascii=False).encode()
                self.send_response(ma)
                self.send_header("Content-Type", kieu)
                self.send_header("Content-Length", str(len(b)))
                if ma != 200:
                    self.send_header("Connection", "close")
                    self.close_connection = True
                self.end_headers()
                self.wfile.write(b)

            def lam(self):
                u = urlsplit(self.path)
                q = parse_qs(u.query)
                if self.command == "GET" and u.path == "/chao":
                    return self.tra({"k": S.chung_minh(mc.khoa, q.get("n", [""])[0][:64], van_tay)})
                ai, nay = self.client_address[0], time.time()
                sai = mc.sai[ai] = [t for t in mc.sai.get(ai, []) if nay - t < 60]
                k = self.headers.get("X-Khoa", "")
                mc.nhan_khoa += bool(k)
                if len(sai) >= 10:
                    return self.tra({"loi": "Sai khoá quá nhiều lần, chờ một phút."}, 429)
                if not hmac.compare_digest(k.encode("utf-8", "replace"), mc.khoa.encode()):
                    sai.append(nay)
                    return self.tra({"loi": "Sai khoá."}, 401)
                n = int(self.headers.get("Content-Length") or 0)
                if n > 3_000_000:
                    return self.tra({"loi": "Gửi quá nhiều dữ liệu."}, 413)
                o = json.loads(self.rfile.read(n)) if n else {}
                viec = (self.command, u.path)
                if viec == ("GET", "/suc"):
                    return self.tra(mc.suc())
                if viec == ("GET", "/cam"):
                    return self.tra(mc.ds_cam())
                if viec == ("POST", "/cam"):
                    return self.tra(mc.bat(o))
                if viec == ("POST", "/cam/tat"):
                    return self.tra(mc.tat_cam(o.get("ma") or []))
                if viec == ("POST", "/tele"):
                    return self.tra(mc.dat_tele(o))
                if viec == ("POST", "/tele/thu"):
                    return self.tra(mc.thu_tele())
                if viec == ("GET", "/bien"):
                    return self.tra(mc.xem_bien())
                if viec == ("POST", "/bien"):
                    return self.tra(mc.dat_bien(o))
                if viec == ("GET", "/bien/lotrinh"):
                    return self.tra(mc.lo_trinh(q.get("b", [""])[0][:40]))
                if viec == ("GET", "/canhbao"):
                    tu = float(q.get("tu", ["0"])[0])
                    return self.tra({"ds": [x for x in mc.nhat_ky if x["luc"] > tu][:200]})
                m = re.fullmatch(r"/anh/(\d+_[0-9a-f]{8}\.jpg)", u.path)
                if self.command == "GET" and m and os.path.exists(mc._f("anh/" + m[1])):
                    with open(mc._f("anh/" + m[1]), "rb") as f:
                        return self.tra(f.read(), kieu="image/jpeg")
                return self.tra({"loi": "404: không có mục này."}, 404)

            def do_GET(self):
                try:
                    self.lam()
                except (ValueError, LoiTele) as e:
                    self.tra({"loi": str(e)}, 400)
                except (OSError, ssl.SSLError):
                    self.close_connection = True
                except Exception:      # noqa: BLE001
                    log.exception("lệnh %s", urlsplit(self.path).path)
                    self.tra({"loi": "Server gặp lỗi khi làm việc này."}, 500)
            do_POST = do_GET

        class May(http.server.ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, *a):      # máy lạ gõ cổng rồi bỏ: không đáng ghi
                pass
        self.http = May(("0.0.0.0", cong), H)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(self._f("cert.pem"), self._f("key.pem"))
        self.http.socket = ctx.wrap_socket(self.http.socket, server_side=True, do_handshake_on_connect=False)      # bắt tay trong luồng riêng: máy lạ treo cổng không chặn được app
        self.cong = self.http.server_address[1]
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


def gio(t):
    return time.strftime("%H:%M ngày %d/%m", time.localtime(t))


def ve_anh(anh, cb, kq):
    import io
    from PIL import Image, ImageDraw
    im = Image.fromarray(anh)
    w, h = im.size
    d = ImageDraw.Draw(im)
    for l in kq.get("lan") or []:
        d.polygon([(x * w, y * h) for x, y in l["vung"]], outline=(54, 211, 153), width=2)
        if l.get("huong"):
            mui_ten(d, l["huong"], w, h)
    for p in cb.get("hop") or []:
        d.rectangle([p[0] * w - 3, p[1] * h - 3, p[2] * w + 3, p[3] * h + 3], outline=(226, 40, 40), width=max(3, w // 320))
    b = io.BytesIO()
    im.save(b, "JPEG", quality=85)
    return b.getvalue()


def mui_ten(d, hg, w, h):
    import math
    (x0, y0), (x1, y1) = [(x * w, y * h) for x, y in hg]
    g, r = math.atan2(y1 - y0, x1 - x0), w / 50
    d.line([(x0, y0), (x1, y1)], fill=(54, 211, 153), width=3)
    d.polygon([(x1, y1)] + [(x1 - r * math.cos(g + s), y1 - r * math.sin(g + s)) for s in (-.5, .5)], fill=(54, 211, 153))


def tao_chung_chi(mc):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    k = ec.generate_private_key(ec.SECP256R1())
    ten = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "camlink")])
    nay = datetime.datetime.now(datetime.timezone.utc)
    c = (x509.CertificateBuilder().subject_name(ten).issuer_name(ten).public_key(k.public_key()).serial_number(x509.random_serial_number())
         .not_valid_before(nay - datetime.timedelta(days=1)).not_valid_after(nay + datetime.timedelta(days=3650)).sign(k, hashes.SHA256()))
    mc._ghi("key.pem", k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    mc._ghi("cert.pem", c.public_bytes(serialization.Encoding.PEM))


if __name__ == "__main__":
    os.environ["TZ"] = os.environ.get("TZ") or "Asia/Ho_Chi_Minh"
    time.tzset()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("urllib3").setLevel(logging.ERROR)      # đường dẫn Telegram có mã bot
    m = MayChu(os.environ.get("CAMLINK_DU_LIEU", os.path.join(GOC, "du_lieu")), os.environ.get("CAMLINK_KHOA", ""))
    m.chay(int(os.environ.get("CAMLINK_CONG", S.CONG)))
    log.info("Server canh cam đang chạy ở cổng %d, canh được %d cam", m.cong, m.chua)
    while True:
        time.sleep(3600)
