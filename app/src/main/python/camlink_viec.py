"""VIỆC CẦN CANH của Cam AI (2.30.0) — anh Huan duyệt 15/12/2026. Dùng CHUNG cho app và server (maychu_cam).

Người dùng tick việc nào → chỉ canh, chỉ khoanh, chỉ báo đúng việc đó.
Mọi ngưỡng bên dưới mới thử bằng đường mô phỏng + ảnh, CHƯA đo trên cam thật nhiều giờ.
"""
import math
import time

import camlink_ai as A

# khu: "lan" = tính trong các làn đã vẽ (chưa vẽ thì theo vùng / cả khung) · "vung" = theo vùng cần canh
VIEC = [
    {"loai": "nguoc_chieu", "ten": "Xe đi ngược chiều", "ngan": "ngược chiều", "nhom": "Giao thông", "doi_tuong": "xe", "khu": "lan", "giay": 2, "can_lan": True,
     "mo_ta": "Xe chạy ngược mũi tên của làn từ 2 giây trở lên."},
    {"loai": "dung_lau", "ten": "Xe dừng, đỗ lâu", "ngan": "dừng lâu", "nhom": "Giao thông", "doi_tuong": "xe", "khu": "lan", "giay": 120,
     "mo_ta": "Xe đứng yên trong làn quá số giây đã đặt."},
    {"loai": "di_bo", "ten": "Người đi bộ dưới lòng đường", "ngan": "đi bộ dưới đường", "nhom": "Giao thông", "doi_tuong": "nguoi", "khu": "lan", "giay": 3, "can_lan": True,
     "mo_ta": "Người đi bộ ở trong làn xe từ 3 giây (cả người băng qua đường). Người ngồi trên xe không tính."},
    {"loai": "un_tac", "ten": "Ùn tắc", "ngan": "ùn tắc", "nhom": "Giao thông", "doi_tuong": "xe", "khu": "lan", "giay": 60, "so_luong": 8,
     "mo_ta": "Từ 8 xe trở lên gần như đứng yên suốt 60 giây."},
    {"loai": "tai_nan", "ten": "Nghi tai nạn", "ngan": "nghi tai nạn", "nhom": "Giao thông", "doi_tuong": "xe", "khu": "lan", "giay": 10,
     "mo_ta": "Xe đang chạy khựng lại rồi nằm yên 10 giây, kèm xe va vào hoặc người xúm lại. Chỉ là NGHI, phải có người xem ảnh."},
    {"loai": "vao_vung", "ten": "Người vào khu vực cấm", "ngan": "vào khu vực cấm", "nhom": "An ninh", "doi_tuong": "nguoi", "khu": "vung", "giay": 3,
     "mo_ta": "Có người trong vùng từ 3 giây, bất kể giờ nào."},
    {"loai": "nguoi_ngoai_gio", "ten": "Người trong khu vực ngoài giờ", "ngan": "ngoài giờ", "nhom": "An ninh", "doi_tuong": "nguoi", "khu": "vung", "giay": 3,
     "gio": {"tu": "22:00", "den": "05:00"}, "mo_ta": "Có người trong vùng từ 22 giờ đến 5 giờ sáng."},
    {"loai": "lang_vang", "ten": "Người đứng lâu, lảng vảng", "ngan": "đứng lâu", "nhom": "An ninh", "doi_tuong": "nguoi", "khu": "vung", "giay": 30,
     "mo_ta": "Một người ở trong vùng quá số giây đã đặt."},
    {"loai": "tu_tap", "ten": "Tụ tập đông người", "ngan": "tụ tập", "nhom": "An ninh", "doi_tuong": "nguoi", "khu": "vung", "giay": 5, "so_luong": 3,
     "mo_ta": "Từ 3 người cùng ở trong vùng từ 5 giây."},
    {"loai": "vuot_vach", "ten": "Vượt vạch, trèo rào", "ngan": "vượt vạch", "nhom": "An ninh", "doi_tuong": "nguoi", "khu": "vung", "giay": 0, "can_vach": True,
     "mo_ta": "Người bước qua vạch đã vẽ."},
]
MAC_DINH = {"duong": ["nguoc_chieu", "dung_lau", "di_bo", "un_tac", "tai_nan"], "cong": ["nguoi_ngoai_gio", "lang_vang"],
            "san": ["nguoi_ngoai_gio", "tu_tap"], "cua": ["nguoi_ngoai_gio", "lang_vang"]}

_HAI_BANH = {"Xe máy", "Xe đạp"}
_DANG_DUNG = 2.0       # người cao/rộng từ mức này trở lên = dáng đi/đứng; thấp hơn = dáng ngồi xe
_LAP_LAI = 30 * 60     # cùng một đối tượng / cùng một vụ còn đó: 30 phút mới nhắc lại


def mau(loai):
    return next((v for v in VIEC if v["loai"] == loai), None)


def danh_muc():
    return [dict(v) for v in VIEC]


def tao(view, viec, lan=None, vung=None, vach=None, gio=""):
    """Cấu hình một cam. viec = [{"loai", "giay"?, "so_luong"?}]; lan = [{"vung": đa giác, "huong": [đầu, cuối] | None}]."""
    ds = []
    for v in viec or []:
        m = mau(v.get("loai"))
        if m:
            ds.append({"loai": m["loai"], "giay": max(0, float(v.get("giay") or m["giay"])), "so_luong": max(1, int(v.get("so_luong") or m.get("so_luong", 1)))})
    lan = [{"vung": l["vung"], "huong": l.get("huong")} for l in lan or [] if len(l.get("vung") or []) >= 3]
    return {"view": view, "luat": [], "viec": ds, "lan": lan, "chon": {"view": view, "vung": vung, "vach": vach, "gio": gio or ""}}


def loi_cau_hinh(ch):
    """Những thứ còn thiếu để các việc đã tick chạy được. Rỗng = đủ."""
    loai = [v["loai"] for v in ch.get("viec") or []]
    if not loai:
        return ["Chưa chọn việc nào để canh."]
    lan, loi = ch.get("lan") or [], []
    if "nguoc_chieu" in loai and (not lan or any(not _huong(l) for l in lan)):
        loi.append("“Xe đi ngược chiều” cần vẽ làn xe và mũi tên chiều chạy đúng cho từng làn.")
    if "di_bo" in loai and not lan:
        loi.append("“Người đi bộ dưới lòng đường” cần vẽ làn xe để biết đâu là lòng đường.")
    if "vuot_vach" in loai and not (ch.get("chon") or {}).get("vach"):
        loi.append("“Vượt vạch, trèo rào” cần vẽ vạch.")
    return loi


def o_quet(ch):
    """Ô đưa vào model: ôm sát các làn / vùng thực sự dùng. Việc nào phải canh cả khung thì quét cả khung."""
    vung, da_giac = (ch.get("chon") or {}).get("vung"), []
    for v in ch.get("viec") or []:
        if v["loai"] == "vuot_vach":
            return [0, 0, 1, 1]
        ds = [l["vung"] for l in ch.get("lan") or []] if mau(v["loai"])["khu"] == "lan" else []
        ds = ds or ([vung] if vung else [])
        if not ds:
            return [0, 0, 1, 1]
        da_giac += ds
    return A.o_quet({"luat": [], "chon": {"vung": [p for d in da_giac for p in d]}}) if da_giac else [0, 0, 1, 1]


def ti_that(rong, cao):
    """Rộng / cao thật của cảnh. Luồng phụ 704×576, 352×288 của cam an ninh là hình 16:9 bị bóp ngang."""
    a = rong / (cao or 1)
    return 16 / 9 if 1.2 <= a <= 1.25 else a


def manh(rong, cao, o=None):
    """Các mảnh [x, y, rộng, cao] (phần của ô quét) đưa vào model. Model thu mọi ảnh về ô vuông nhỏ: ô quét dài thì cắt đôi, chồng 20% để xe nằm giữa không bị xẻ."""
    o = o or [0, 0, 1, 1]
    r = ti_that(rong, cao) * (o[2] - o[0]) / ((o[3] - o[1]) or 1)
    n = 0.5556
    if r >= 1.25:
        return [[0, 0, n, 1], [1 - n, 0, n, 1]]
    if r <= 0.8:
        return [[0, 0, 1, n], [0, 1 - n, 1, n]]
    return [[0, 0, 1, 1]]


def _huong(lan):
    h = lan.get("huong")
    return h if h and len(h) == 2 and math.dist(h[0], h[1]) > 0.01 else None


# ---------------- Gộp kết quả model thành đối tượng thật ----------------
def _hop(d):
    return d["x"] - d["w"] / 2, d["y"] - d["h"], d["x"] + d["w"] / 2, d["y"]


def _chong(a, b):
    """(phần chồng / hộp nhỏ, phần chồng / hợp hai hộp)"""
    p, q = _hop(a), _hop(b)
    g = max(0.0, min(p[2], q[2]) - max(p[0], q[0])) * max(0.0, min(p[3], q[3]) - max(p[1], q[1]))
    s, t = a["w"] * a["h"], b["w"] * b["h"]
    return g / (min(s, t) or 1e-9), g / ((s + t - g) or 1e-9)


def _nhom(d):
    return "2banh" if d["ten"] in _HAI_BANH else d["doi_tuong"]


def _trung(a, b):
    if _nhom(a) != _nhom(b):
        return False
    nho, hop = _chong(a, b)
    if hop > 0.5:
        return True
    # xe bị mép mảnh ảnh cắt đôi: nằm gọn trong xe kia và cao (hoặc rộng) ngang nhau — ô tô đứng TRƯỚC xe tải thì nhỏ hơn cả hai chiều
    return nho > 0.8 and (min(a["h"], b["h"]) > 0.75 * max(a["h"], b["h"]) or min(a["w"], b["w"]) > 0.75 * max(a["w"], b["w"]))


def gop(ds, vet=(), luc=0.0):
    """Bỏ hộp trùng, gộp người ngồi trên xe máy / xe đạp thành MỘT xe. vet = các vết đang bám, để bù khung model hụt mất chiếc xe."""
    giu = []
    for d in sorted(ds, key=lambda d: -d["do_tin"]):
        if not any(_trung(d, g) for g in giu):
            giu.append(dict(d))
    xe2, nguoi = [d for d in giu if _nhom(d) == "2banh"], [d for d in giu if d["doi_tuong"] == "nguoi"]
    ra = [d for d in giu if d["doi_tuong"] != "nguoi" and _nhom(d) != "2banh"]
    goc = [_hop(x) for x in xe2]
    le = []
    for p in nguoi:
        pb, chon = _hop(p), None
        for i, b in enumerate(goc):
            lech, cao = abs(p["x"] - (b[0] + b[2]) / 2) / ((b[2] - b[0]) or 1e-9), b[3] - b[1]
            if lech < 0.45 and pb[3] > b[1] and pb[3] <= b[3] + 0.05 * cao and (chon is None or lech < chon[0]):
                chon = (lech, i)
        if chon is None:
            le.append(p)
            continue
        x, h = xe2[chon[1]], _hop(xe2[chon[1]])
        u = (min(h[0], pb[0]), min(h[1], pb[1]), max(h[2], pb[2]), max(h[3], pb[3]))
        x.update(x=(u[0] + u[2]) / 2, y=u[3], w=u[2] - u[0], h=u[3] - u[1], do_tin=max(x["do_tin"], p["do_tin"]))
    goc2 = [_hop(x) for x in xe2]
    for x, g, h in zip(xe2, goc, goc2):      # chỉ thấy chiếc xe, hụt người lái: vết đang ôm cả hai thì giữ nguyên chiều cao, đừng để hộp co giật
        if g != h:
            continue
        for v in vet:
            if v.get("ten") in _HAI_BANH:
                q = A.doan_hop(v, luc)
                if 2 * x["h"] > q[3] - q[1] > 1.2 * x["h"] and abs(x["x"] - (q[0] + q[2]) / 2) < A.noi(v) * x["w"] and abs(x["y"] - q[3]) < 0.35 * (q[3] - q[1]):
                    x["h"] = q[3] - q[1]
                    break
    for p in le:      # chỉ thấy người: nếu đúng chỗ một xe máy đang bám thì đó là người lái, không phải người đi bộ
        for v in vet:
            if v.get("ten") not in _HAI_BANH or p.get("dang", 0) >= _DANG_DUNG or any(_chong(x, p)[0] > 0.3 for x in xe2):
                continue
            q = A.doan_hop(v, luc)
            vw, vh = q[2] - q[0], min(q[3] - q[1], 1.6 * p["h"])      # chặn theo người đang THẤY: không thì lấy số đoán để đoán tiếp, hộp phình mãi
            if abs(p["x"] - (q[0] + q[2]) / 2) < A.noi(v) * vw and abs((p["y"] - p["h"]) - q[1]) < 0.4 * vh:
                # vết đang ôm cả người lẫn xe → đầu người = đỉnh hộp; vết mới thấy mỗi chiếc xe → giữ chân theo đà của vết
                p.update(doi_tuong="xe", ten=v["ten"], w=vw, y=p["y"] - p["h"] + vh if vh > 1.2 * p["h"] else q[3], h=vh)
                break
            if abs(p["x"] - (q[0] + q[2]) / 2) < A.noi(v) * vw and p["y"] - p["h"] < q[1] < p["y"] < q[3] + 0.1 * vh:      # vết mới chỉ là chiếc xe, nay thấy người ngồi gối lên nó
                p.update(doi_tuong="xe", ten=v["ten"], w=vw, h=q[3] - p["y"] + p["h"], y=q[3])
                break
    return ra + xe2 + le


def _di_deu(cho):
    """Đi thật thì quãng đường rải ra nhiều bước; một bước nhảy chiếm quá nửa là nhận lộn sang xe đứng cạnh."""
    tong = math.dist(cho[0][1:], cho[-1][1:])
    return max((math.dist(a[1:], b[1:]) for a, b in zip(cho, cho[1:])), default=tong) <= 0.55 * tong


class _Bam(A.BamVet):
    TIN_DEU = 0.35     # các việc ở đây đều đòi nhiều giây liên tục nên nhận cả đối tượng mờ nhưng thấy đều


class CanhViec:
    """Động cơ một cam. Mỗi khung gọi khung(); trả cảnh báo mới + dữ liệu vẽ lên video."""

    def __init__(self, ch):
        self.ch = ch or {}
        self.viec = [dict(mau(v["loai"]), **v) for v in self.ch.get("viec") or [] if mau(v.get("loai"))]
        self.lan = self.ch.get("lan") or []
        chon = self.ch.get("chon") or {}
        self.vung, self.vach = chon.get("vung"), chon.get("vach")
        g = chon.get("gio") or ""
        self.gio = g if isinstance(g, dict) else A._GIO_CHON.get(g)
        self.bam = _Bam()
        self.nho = {}       # mã đối tượng -> {"vao": {khu: lúc}, "nguoc": ..., "toc": [...], "khung": ..., "dang": ...}
        self.bao = {}       # (việc, mã) -> lúc báo
        self.chung = {}     # (việc, "tu" | "thay") của việc tính theo cả đám

    def dang_canh(self, gio):
        return A._trong_gio(self.gio, gio)

    # ---- khu vực ----
    def _lan(self, d):
        return next((i for i, l in enumerate(self.lan) if A._trong_vung(l["vung"], d["x"], d["y"])), None)

    def _trong(self, v, d):
        if v["khu"] == "lan" and self.lan:
            return d["lan"] is not None
        return A._trong_vung(self.vung, d["x"], d["y"])

    def _cho(self, d):
        return f", làn {d['lan'] + 1}" if d.get("lan") is not None else ""

    # ---- một khung ----
    def khung(self, bbox, rong, cao, luc, o=None, gio=None):
        o = o or [0, 0, 1, 1]
        ti = ti_that(rong / ((o[2] - o[0]) or 1), cao / ((o[3] - o[1]) or 1))
        tho = A.tu_model(bbox, rong, cao, o)
        for d in tho:
            d["dang"] = d["h"] / ((d["w"] * ti) or 1e-9)
        ds = [d for d in self.bam.nhan(gop(tho, self.bam.vet, luc), luc) if not d["ngo"]]
        self._cap_nhat(ds, luc, ti)
        g = A._gio_hien({"luc": luc, "gio": gio})
        cb = []
        if self.dang_canh(g):
            dung = [d for d in ds if d["chac"] and d["doi_tuong"] == "xe" and d["cham"] < 0.15 and self._trong({"khu": "lan"}, d)]
            for v in self.viec:
                if A._trong_gio(v.get("gio"), g):
                    cb += getattr(self, "_" + v["loai"])(v, [d for d in ds if d["chac"] and self._trong(v, d)], luc, dung)
        return dict(self._ve(ds, luc, self.dang_canh(g)), canh_bao=cb)

    def _cap_nhat(self, ds, luc, ti):
        con = {d["id"] for d in ds}
        self.nho = {k: n for k, n in self.nho.items() if k in con}
        self.bao = {k: t for k, t in self.bao.items() if k[1] in con or k[1] == "*"}
        for d in ds:
            n = self.nho.setdefault(d["id"], {"vao": {}, "toc": [], "cho": [], "dang": d.get("dang", 0), "khung": None, "nguoc": None})
            d["chac"], d["lan"], d["nho"] = d["do_tin"] >= 0.6, self._lan(d), n
            if d["hut"]:
                d["cham"] = 0.0 if d["v"] == (0.0, 0.0) else 9.0
                continue
            n["dang"] += 0.2 * (d.get("dang", n["dang"]) - n["dang"])
            vx, vy = d["v"]
            d["cham"] = math.hypot(vx / (d["w"] or 1e-9), vy / (d["h"] or 1e-9))      # số lần cỡ hộp mỗi giây
            n["toc"] = [t for t in n["toc"] if luc - t[0] <= 1.6] + [(luc, d["cham"])]
            n["cho"] = [c for c in n["cho"] if luc - c[0] <= 2.5] + [(luc, d["x"], d["y"])]
            if d["cham"] < 0.15:
                # hướng lao tới = quãng đường THẬT trong 2,5 giây trước đó, phải dài hơn cỡ hộp: hộp co giãn (lúc thấy cả người, lúc chỉ thấy xe) không được tính là "đang chạy"
                dx, dy = d["x"] - n["cho"][0][1], d["y"] - n["cho"][0][2]
                if n["khung"] is None and max(t[1] for t in n["toc"]) >= 0.8 and max(abs(dx) / d["w"], abs(dy) / d["h"]) >= 1 and _di_deu(n["cho"]):
                    n["khung"] = (luc, dx, dy)
            else:
                n["khung"] = None
            # đang đi ngược mũi tên của làn mình đang ở?
            h = _huong(self.lan[d["lan"]]) if d["lan"] is not None else None
            nguoc = False
            if h and d["v"] != (0.0, 0.0):
                hx, hy, ux = (h[1][0] - h[0][0]) * ti, h[1][1] - h[0][1], vx * ti
                nguoc = (hx * ux + hy * vy) < -0.5 * math.hypot(hx, hy) * math.hypot(ux, vy)
            if nguoc:
                if not n["nguoc"] or n["nguoc"]["lan"] != d["lan"]:
                    n["nguoc"] = {"lan": d["lan"], "tu": luc, "x": d["x"], "y": d["y"], "duong": []}
                n["nguoc"]["cuoi"] = luc
                n["nguoc"]["duong"].append((luc, d["x"], d["y"]))
            elif n["nguoc"] and luc - n["nguoc"]["cuoi"] > 0.6:
                n["nguoc"] = None

    def _moi(self, v, ma, luc):
        """True nếu được báo (chưa báo vụ này trong 30 phút) và ghi nhớ luôn."""
        if luc - self.bao.get((v["loai"], ma), -1e12) < _LAP_LAI:
            return False
        self.bao[(v["loai"], ma)] = luc
        return True

    def _tin(self, v, luc, ds, noi_dung):
        return {"loai": v["loai"], "ten": v["ten"], "doi_tuong": v["doi_tuong"], "luc": luc, "noi_dung": noi_dung,
                "id": ds[0]["id"] if ds else None, "ids": [d["id"] for d in ds], "hop": [[round(x, 4) for x in _hop(d)] for d in ds]}

    def _o_lai(self, v, ds, luc):
        """Đếm giây mỗi đối tượng ở liên tục trong khu của việc v."""
        o = {d["id"] for d in ds}
        for i, n in self.nho.items():
            if i not in o:
                n["vao"].pop(v["loai"], None)
        for d in ds:
            d["nho"]["vao"].setdefault(v["loai"], luc)
        return [(d, d["thay"] - d["nho"]["vao"][v["loai"]]) for d in ds]

    def _di_chan(self, d):
        return d["doi_tuong"] == "nguoi" and d["nho"]["dang"] >= _DANG_DUNG

    # ---- từng việc ----
    def _nguoc_chieu(self, v, ds, luc, dung):
        ra = []
        for d in ds:
            n = d["nho"]["nguoc"]
            if d["hut"] or not n or (d["doi_tuong"] == "nguoi" and self._di_chan(d)) or d["doi_tuong"] not in ("xe", "nguoi"):
                continue
            di = max(abs(d["x"] - n["x"]) / d["w"], abs(d["y"] - n["y"]) / d["h"])
            if luc - n["tu"] >= v["giay"] and di >= 1 and _di_deu(n["duong"]) and self._moi(v, d["id"], luc):
                ra.append(self._tin(v, luc, [d], ("Xe máy" if d["doi_tuong"] == "nguoi" else d["ten"]) + self._cho(d)))
        return ra

    def _dung_lau(self, v, ds, luc, dung):
        ra = []
        for d, _ in self._o_lai(v, [d for d in ds if d["doi_tuong"] == "xe"], luc):
            giay = d["thay"] - max(d["nho"]["vao"][v["loai"]], d["dung_tu"])
            if giay >= v["giay"] and len(dung) < 8 and self._moi(v, d["id"], luc):      # cả đoàn đang kẹt thì đó là ùn tắc, không phải từng xe đỗ
                ra.append(self._tin(v, luc, [d], f"{d['ten']}{self._cho(d)}, đứng yên {int(giay)} giây"))
        return ra

    def _di_bo(self, v, ds, luc, dung):
        ra = []
        for d, giay in self._o_lai(v, [d for d in ds if self._di_chan(d) and (d["hut"] or d["cham"] < 4)], luc):
            if giay >= v["giay"] and not d["hut"] and self._moi(v, d["id"], luc):
                ra.append(self._tin(v, luc, [d], f"Người đi bộ{self._cho(d)}, {int(giay)} giây"))
        return ra

    def _dam(self, v, ds, luc, du, noi_dung):
        """Việc tính theo cả đám: điều kiện giữ suốt v['giay'] (cho hụt 3 giây) → báo một lần cho tới khi đám tan."""
        c = self.chung.setdefault(v["loai"], {})
        if du:
            c.setdefault("tu", luc)
            c["cuoi"] = luc
            if luc - c["tu"] >= v["giay"] and self._moi(v, "*", luc):
                return [self._tin(v, luc, ds, noi_dung)]
        elif c and luc - c["cuoi"] > 3:
            c.clear()
            if luc - self.bao.get((v["loai"], "*"), luc) > 300:      # tan thật rồi (≥ 5 phút từ tin trước) thì lần sau là vụ mới
                self.bao.pop((v["loai"], "*"), None)
        return []

    def _un_tac(self, v, ds, luc, dung):
        xe = [d for d in ds if d["doi_tuong"] == "xe" and luc - d["thay"] <= 2]
        du = len(xe) >= v["so_luong"] and sorted(d["cham"] for d in xe)[len(xe) // 2] < 0.15
        return self._dam(v, xe, luc, du, f"{len(xe)} xe gần như đứng yên suốt {int(v['giay'])} giây")

    def _tu_tap(self, v, ds, luc, dung):
        ng = [d for d in ds if d["doi_tuong"] == "nguoi" and luc - d["thay"] <= 2]
        return self._dam(v, ng, luc, len(ng) >= v["so_luong"], f"{len(ng)} người")

    def _tai_nan(self, v, ds, luc, dung):
        ra = []
        if len(dung) >= 5:      # cả đoàn cùng dừng: đèn đỏ / kẹt xe
            return ra
        xe = [d for d in ds if d["doi_tuong"] == "xe"]
        for d in xe:
            k = d["nho"]["khung"]
            if not k or d["thay"] - k[0] < v["giay"]:
                continue
            gan = lambda q, muc: max(abs(d["x"] - q["x"]) / ((d["w"] + q["w"]) / 2), abs(d["y"] - q["y"]) / ((d["h"] + q["h"]) / 2)) <= muc
            va = None
            for q in xe:      # xe kia cũng khựng gần như cùng lúc và lao tới từ HƯỚNG KHÁC (cùng hướng = chỉ là nối đuôi dừng đèn đỏ)
                j = q["nho"]["khung"]
                if q is not d and j and abs(j[0] - k[0]) <= 3 and gan(q, 1.5) and k[1] * j[1] + k[2] * j[2] < 0.5 * math.hypot(k[1], k[2]) * math.hypot(j[1], j[2]):
                    va = q
            xum = [q for q in ds if self._di_chan(q) and gan(q, 2) and luc - q["thay"] <= 2]
            if not va and len(xum) < 2:
                continue
            vu = [d] + ([va] if va else [])
            if not any((v["loai"], q["id"]) in self.bao for q in vu):
                for q in vu:
                    self._moi(v, q["id"], luc)
                ra.append(self._tin(v, luc, vu, (f"{d['ten']} và {va['ten'].lower()} cùng khựng lại" if va else f"{d['ten']} khựng lại, {len(xum)} người xúm quanh")
                                    + f"{self._cho(d)}, nằm yên {int(v['giay'])} giây. Cần người xem ảnh"))
        return ra

    def _nguoi_o(self, v, ds, luc, dung):
        ra = []
        for d, giay in self._o_lai(v, [d for d in ds if d["doi_tuong"] == "nguoi"], luc):
            if giay >= v["giay"] and self._moi(v, d["id"], luc):
                ra.append(self._tin(v, luc, [d], f"Người, {int(giay)} giây"))
        return ra
    _vao_vung = _nguoi_ngoai_gio = _lang_vang = _nguoi_o

    def _vuot_vach(self, v, ds, luc, dung):
        a, b, ra = (self.vach or {}).get("a"), (self.vach or {}).get("b"), []
        huong = (self.vach or {}).get("huong", "hai")
        for d in ds if a and b else []:
            if d["doi_tuong"] != "nguoi" or d["hut"]:
                continue
            p = (d["x"], d["y"])
            dau, cu = 1 if A._canh(a, b, p) >= 0 else -1, d["nho"].get("phia")
            d["nho"]["phia"] = dau
            if cu and cu != dau and huong in ("hai", "ab" if cu > 0 else "ba") and self._moi(v, d["id"], luc):
                ra.append(self._tin(v, luc, [d], "Người"))
        return ra

    # ---- vẽ lên video ----
    def _ve(self, ds, luc, canh):
        nhom = {v["doi_tuong"] for v in self.viec}
        ve, dem, do, vang = [], {}, [], []
        for d in ds:
            lien = [v for v in self.viec if self._trong(v, d)]
            if d["doi_tuong"] not in nhom or not lien:
                continue
            ten = "Xe máy" if d["doi_tuong"] == "nguoi" and not self._di_chan(d) and "nguoc_chieu" in {v["loai"] for v in lien} else d["ten"]
            muc, nhan = "xam", ""
            da = [v for v in lien if luc - self.bao.get((v["loai"], d["id"]), -1e12) < _LAP_LAI]
            if da:
                muc, nhan = "do", f"{ten} · {da[0]['ngan']}"
                do.append(nhan)
            elif canh:
                for v in lien:
                    if v["loai"] not in ("dung_lau", "lang_vang", "di_bo") or v["loai"] not in d["nho"]["vao"]:
                        continue
                    giay = d["thay"] - max(d["nho"]["vao"][v["loai"]], d["dung_tu"] if v["loai"] == "dung_lau" else 0)
                    if giay >= min(5, v["giay"] / 3):
                        muc, nhan = "vang", f"{ten} · {v['ngan']} {int(giay)}/{int(v['giay'])} giây"
                        vang.append((giay / (v["giay"] or 1), nhan))
            ve.append({"id": d["id"], "ten": ten, "muc": muc, "nhan": nhan, "v": [round(x, 4) for x in d["vc"]], "cu": round(luc - d["thay"], 3),
                       "hien": muc != "xam" or A.con_hien(d, luc), "hop": [round(x, 4) for x in _hop(d)]})
            if A.con_hien(d, luc):      # số đếm = số khung đang thấy trên hình
                dem[ten.lower()] = dem.get(ten.lower(), 0) + 1
        if not canh:
            cau = "Ngoài giờ canh đã chọn"
        elif do:
            cau = "Đã báo: " + do[0]
        elif vang:
            cau = max(vang)[1]
        elif dem:
            cau = "Thấy " + ", ".join(f"{n} {t}" for t, n in dem.items()) + " · chưa có gì phải báo"
        else:
            cau = "Đường đang trống" if self.lan else "Chưa thấy gì trong vùng canh"
        return {"bat": True, "vung": self.vung, "vach": self.vach, "lan": self.lan, "viec": [v["ten"] for v in self.viec], "ds": ve,
                "muc": "do" if do else ("vang" if vang else "xanh"), "cau": cau}


def soan_tin(cb, ten_cam, ten_diem="", ban_do=""):
    """Nội dung tin gửi đi: việc gì · ở đâu · lúc nào · chi tiết · đường đi."""
    tin = [f"⚠ {cb.get('ten', 'Cảnh báo').upper()}", "📍 " + " · ".join(x for x in (ten_diem, ten_cam) if x),
           "🕒 " + time.strftime("%H:%M:%S ngày %d/%m/%Y", time.localtime(cb.get("luc", 0)))]
    if cb.get("noi_dung"):
        tin.append("👁 " + cb["noi_dung"])
    if ban_do:
        tin.append("🗺 " + ban_do)
    return "\n".join(tin)
