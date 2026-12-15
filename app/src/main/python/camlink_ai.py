"""Động cơ luật cảnh báo Cam AI (CamLink) — anh Huan chốt 14/12/2026. TÁCH khỏi model phát hiện.

Vào: từng khung {luc, gio?, ds: [{id, doi_tuong, x, y, w, h, do_tin}]} — x,y,w,h chuẩn hoá 0..1, (x,y) = tâm ĐÁY đối tượng.
Ra: danh sách cảnh báo. Mỗi luật có đủ 8 tham số: đối tượng · vùng · giờ · hướng · dai dẳng · chống lặp · độ tin · số lượng/min_area.
Model (on-device) cắm sau: chỉ cần sinh `ds` cho mỗi khung; động cơ không đổi. Follow bộ sự kiện Hikvision/Dahua/Reolink/Frigate.
"""

# ---- Danh sách view cam (để hỏi "cam này nhìn gì") ----
VIEW = [
    ("cong", "Cổng / lối vào"),
    ("san", "Sân / kho / bãi"),
    ("duong", "Mặt tiền đường"),
    ("cua", "Cửa nhà / cửa hàng"),
]

# ---- Thư viện tình huống (A). kieu: trong_vung | vuot_vach | tu_tap | xuat_hien ----
THU_VIEN = [
    {"loai": "vao_vung", "ten": "Người vào vùng cấm", "doi_tuong": "nguoi", "kieu": "trong_vung", "md": {"dai_dang_giay": 3, "do_tin": 0.6}},
    {"loai": "nguoi_ngoai_gio", "ten": "Người trong khu vực ngoài giờ", "doi_tuong": "nguoi", "kieu": "trong_vung", "md": {"dai_dang_giay": 3, "do_tin": 0.6, "gio": {"tu": "22:00", "den": "05:00"}}},
    {"loai": "vuot_vach", "ten": "Vượt vạch / trèo rào", "doi_tuong": "nguoi", "kieu": "vuot_vach", "md": {"do_tin": 0.6}},
    {"loai": "lang_vang", "ten": "Lảng vảng / dừng lâu", "doi_tuong": "nguoi", "kieu": "trong_vung", "md": {"dai_dang_giay": 30, "do_tin": 0.6}},
    {"loai": "do_xe_lau", "ten": "Xe đỗ / dừng lâu", "doi_tuong": "xe", "kieu": "trong_vung", "md": {"dai_dang_giay": 120, "do_tin": 0.6}},
    {"loai": "tu_tap", "ten": "Tụ tập đông người", "doi_tuong": "nguoi", "kieu": "tu_tap", "md": {"dai_dang_giay": 5, "so_luong": 3, "do_tin": 0.6}},
    {"loai": "bo_quen_do", "ten": "Bỏ quên / lấy mất đồ", "doi_tuong": "do_vat", "kieu": "trong_vung", "md": {"dai_dang_giay": 60, "do_tin": 0.6}},
    {"loai": "nguoi_toi_cua", "ten": "Người tới cửa", "doi_tuong": "nguoi", "kieu": "trong_vung", "md": {"dai_dang_giay": 2, "do_tin": 0.6}},
    {"loai": "goi_hang", "ten": "Gói hàng để trước cửa", "doi_tuong": "goi_hang", "kieu": "trong_vung", "md": {"dai_dang_giay": 10, "do_tin": 0.6}},
    {"loai": "lua_khoi", "ten": "Lửa / khói", "doi_tuong": "khoi", "kieu": "xuat_hien", "md": {"dai_dang_giay": 3, "do_tin": 0.6}},
    {"loai": "am_thanh", "ten": "Âm thanh bất thường", "doi_tuong": "am_thanh", "kieu": "xuat_hien", "md": {"dai_dang_giay": 1, "do_tin": 0.6}},
]

_MAC_DINH = {"dai_dang_giay": 3, "chong_lap_phut": 5, "do_tin": 0.6, "so_luong": 1, "min_area": 0.0, "vung": None, "gio": None, "vach": None}

# ---- Bộ cài mặc định theo view (C). Mặt tiền đường KHÔNG có "vào vùng" thường → người/xe đi ngang không báo ----
PRESET = {
    "cong": ["nguoi_ngoai_gio", "vuot_vach", "lang_vang", "do_xe_lau", "lua_khoi"],
    "san": ["nguoi_ngoai_gio", "tu_tap", "bo_quen_do", "lua_khoi"],
    "duong": ["lang_vang", "do_xe_lau", "tu_tap"],
    "cua": ["nguoi_toi_cua", "goi_hang", "lua_khoi"],
}


def _mau(loai):
    return next((t for t in THU_VIEN if t["loai"] == loai), None)


def luat_tu_loai(loai, **ghi_de):
    t = _mau(loai)
    if not t:
        raise ValueError("Không có tình huống " + str(loai))
    r = dict(_MAC_DINH)
    r.update({"loai": loai, "ten": t["ten"], "kieu": t["kieu"], "doi_tuong": t["doi_tuong"], "bat": True})
    r.update(t.get("md", {}))
    r.update(ghi_de)
    return r


def preset_theo_view(view):
    return {"view": view, "luat": [luat_tu_loai(l) for l in PRESET.get(view, [])]}


# ---- Mô tả "sẽ báo gì" cho mỗi view (cho khách thấy trước khi chọn) ----
# 2.29.0: CHỈ ghi thứ model đang nhận được (người / xe / động vật). Luật lửa/khói, gói hàng, mất đồ còn trong bộ cài nhưng chưa có model nuôi → không hứa.
MO_TA_VIEW = {
    "cong": "Báo người lạ vào ban đêm, vượt vạch (nếu có vẽ vạch), lảng vảng, xe đỗ lâu.",
    "san": "Báo người trong khu vực ngoài giờ, tụ tập đông.",
    "duong": "Chỉ báo lảng vảng/dừng lâu, xe đỗ lâu, tụ tập — người/xe đi ngang KHÔNG báo.",
    "cua": "Báo người tới cửa.",
}

# Khung giờ chọn sẵn + hệ số độ nhạy (đứng bao lâu mới báo)
_GIO_CHON = {"dem": {"tu": "18:00", "den": "06:00"}, "ngay": {"tu": "06:00", "den": "18:00"}}
_HE_SO_NHAY = {"cao": 0.5, "vua": 1.0, "thap": 2.0}
# Đối tượng người dùng gạt được (các loại khác như lửa/khói/gói hàng luôn giữ để an toàn)
_DOI_TUONG_GAT = {"nguoi", "xe", "dong_vat"}


def mo_ta_view(view):
    return MO_TA_VIEW.get(view, "")


def danh_sach_view():
    return [{"ma": k, "ten": v, "mo_ta": mo_ta_view(k)} for k, v in VIEW]


# Lớp model (COCO) → nhóm đối tượng của động cơ luật
_LOP_MODEL = {
    "person": "nguoi",
    "car": "xe", "truck": "xe", "bus": "xe", "motorcycle": "xe", "motorbike": "xe", "bicycle": "xe",
    "cat": "dong_vat", "dog": "dong_vat", "bird": "dong_vat", "horse": "dong_vat", "cow": "dong_vat",
}


TEN_LOP = {"person": "Người", "car": "Ô tô", "truck": "Xe tải", "bus": "Xe buýt", "motorcycle": "Xe máy", "motorbike": "Xe máy", "bicycle": "Xe đạp",
           "cat": "Mèo", "dog": "Chó", "bird": "Chim", "horse": "Ngựa", "cow": "Bò"}


def vung_canh(luat_cam):
    """Vùng khách đã vẽ (đa giác 0..1); None = không vẽ = canh cả khung hình."""
    return next((l.get("vung") for l in (luat_cam or {}).get("luat", []) if l.get("kieu") == "trong_vung" and l.get("vung")), None) or ((luat_cam or {}).get("chon") or {}).get("vung")


def o_quet(luat_cam):
    """Phần khung hình đưa vào model [trái, trên, phải, dưới] (2.29.1): có vẽ vùng thì chỉ quét ô ôm sát vùng.
    Model luôn thu ảnh về một cỡ nhỏ cố định → quét ô nhỏ thì người/xe trong vùng to và rõ hơn với nó.
    Chừa lề phía trên nhiều hơn: vùng tính theo CHÂN đối tượng, thân thì nhô lên trên vùng."""
    if "viec" in (luat_cam or {}):
        import camlink_viec
        return camlink_viec.o_quet(luat_cam)
    v = vung_canh(luat_cam)
    if not v or len(v) < 3:
        return [0, 0, 1, 1]
    xs, ys = [p[0] for p in v], [p[1] for p in v]
    o = [max(0, min(xs) - 0.08), max(0, min(ys) - 0.2), min(1, max(xs) + 0.08), min(1, max(ys) + 0.05)]
    return [0, 0, 1, 1] if (o[2] - o[0]) * (o[3] - o[1]) > 0.8 else [round(x, 4) for x in o]


def tu_model(bbox, rong, cao, o=None):
    """Kết quả model (list {lop, do_tin, x1,y1,x2,y2 pixel}) → ds cho động cơ luật.
    (x,y) = tâm ĐÁY đối tượng, chuẩn hoá 0..1 theo khung hình ĐẦY ĐỦ (o = ô đã cắt, xem o_quet). Bỏ lớp không phải người/xe/động vật."""
    rong = rong or 1
    cao = cao or 1
    ds = []
    for i, b in enumerate(bbox or []):
        dt = _LOP_MODEL.get(b.get("lop"))
        if not dt:
            continue
        x1, y1, x2, y2 = b.get("x1", 0), b.get("y1", 0), b.get("x2", 0), b.get("y2", 0)
        if o:
            ol, ot, kw, kh = o[0] * rong / (o[2] - o[0]), o[1] * cao / (o[3] - o[1]), o[2] - o[0], o[3] - o[1]
            x1, x2, y1, y2 = (x1 + ol) * kw, (x2 + ol) * kw, (y1 + ot) * kh, (y2 + ot) * kh
        ds.append({"id": i, "doi_tuong": dt,
                   "x": (x1 + x2) / 2.0 / rong, "y": y2 / float(cao),
                   "w": (x2 - x1) / float(rong), "h": (y2 - y1) / float(cao),
                   "do_tin": b.get("do_tin", 0.0), "ten": TEN_LOP.get(b.get("lop"), "")})
    return ds


HAI_BANH = {"Xe máy", "Xe đạp"}


def hop_cua(d):
    return d["x"] - d["w"] / 2, d["y"] - d["h"], d["x"] + d["w"] / 2, d["y"]


def doan_hop(v, luc):
    """Hộp của một vết đoán tới lúc này, tính cả phần nở ra / thu lại."""
    dt = min(luc - v["thay"], 1.0)
    return tuple(a + b * dt for a, b in zip(hop_cua(v), v["vc"]))


def _trung_hop(a, b):
    g = max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    return g / (((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - g) or 1e-9)


def noi(v):
    """Cho lệch mấy lần bề rộng: mới gặp thì chưa biết nó chạy hướng nào nên phải nới."""
    return 0.6 if v["n_thay"] >= 4 else 1.5


class BamVet:
    """Bám từng đối tượng qua các khung, mỗi cái một mã riêng (2.29.0). Một bộ cho mỗi cam.

    Trước đây mã = thứ tự trong khung → nhiều xe KHÁC NHAU chạy qua bị gộp thành một xe "đỗ lâu",
    còn xe đỗ thật mà model hụt một khung thì đếm lại từ đầu.
    - Hụt tới CHO_HUT giây vẫn coi là còn đó (giữ chỗ cũ).
    - Thấy dưới TY_LE số khung kể từ lúc bắt đầu tính → không phải một đối tượng ở lì, tính lại.
    - "dung_tu": lúc bắt đầu ĐỨNG YÊN (tâm đáy lệch dưới NEO lần cỡ hộp so với điểm neo) — luật đỗ xe đếm từ mốc này."""
    CHO_HUT = 6.0
    TY_LE = 0.5
    NEO = 0.35
    CUA_SO = 0.8
    TIN_YEN = 0.55    # "xe" chưa từng di chuyển thì phải thấy RÕ cỡ này: thau, dù, thùng hàng đứng yên cũng được thấy đều như xe đỗ (TT05 15/12)
    TIN_DEU = 0.45    # độ tin trung bình đủ để công nhận một đối tượng thấy đều (một khung lẻ vẫn cần 0,6 theo luật)

    def __init__(self):
        self.vet = []
        self._so = 0

    @staticmethod
    def _xa(v, d):
        """Khoảng cách tâm đáy tính theo cỡ hộp (người: theo chiều cao, vì hộp người hẹp)."""
        w, h = (v["w"] + d["w"]) / 2 or 1e-6, (v["h"] + d["h"]) / 2 or 1e-6
        if v["doi_tuong"] == "nguoi":
            w = max(w, h * 0.5)
        return max(abs(v["x"] - d["x"]) / w, abs(v["y"] - d["y"]) / h)

    @staticmethod
    def _khac_co(v, d):
        a, b = v["w"] * v["h"], d["w"] * d["h"]
        return min(a, b) < 0.4 * max(a, b)

    def nhan(self, ds, luc):
        # thứ ĐANG ĐI mà mất dấu quá 1,5 giây = đã đi khỏi; giữ lại chỉ tổ nhận nhầm cái đến sau. Đứng yên thì chờ đủ CHO_HUT.
        self.vet = [v for v in self.vet if 0 <= luc - v["thay"] <= (1.0 if v["n_thay"] < 3 else 1.5 if v["v"] != (0.0, 0.0) else self.CHO_HUT)]      # mới thấy thoáng qua một hai lần thì chưa đáng giữ lâu
        cap = []
        for i, v in enumerate(self.vet):
            for j, d in enumerate(ds):
                lai = d.get("ten") in HAI_BANH and v["doi_tuong"] == "nguoi" and v.get("dang", 9) < 2.0      # trước chỉ thấy người lái, nay thấy cả xe: vẫn là một
                if lai:
                    p = doan_hop(v, luc)
                    if not (abs(d["x"] - (p[0] + p[2]) / 2) < noi(v) * d["w"] and (abs(p[1] - (d["y"] - d["h"])) < .35 * d["h"] or p[1] < d["y"] - d["h"] < p[3] < d["y"] + .1 * d["h"])):      # đỉnh trùng = thấy cả người lẫn xe; người ngồi gối lên = chỉ thấy chiếc xe
                        continue
                    cap.append((0.2, i, j))
                    continue
                if v["doi_tuong"] != d["doi_tuong"] or self._khac_co(v, d):
                    continue
                # đoán chỗ kế tiếp theo đà đang đi (2.29.1: cả xe) → xe chạy nhanh giữ được mã, hai người đi ngược chiều không đổi mã cho nhau
                hut = luc - v["thay"]
                dt = min(hut, 2.0 if v["doi_tuong"] == "nguoi" else 1.0)
                xa = self._xa({**v, "x": v["x"] + v["vx"] * dt, "y": v["y"] + v["vy"] * dt}, d)
                if v["doi_tuong"] == "xe" and v["n_thay"] >= 2:      # xe lao về cam nhanh dần: đoán theo từng cạnh sát hơn đoán theo tâm, cái nào gần thì lấy
                    p = doan_hop(v, luc)
                    xa = min(xa, self._xa({**v, "x": (p[0] + p[2]) / 2, "y": p[3], "w": max(p[2] - p[0], 1e-3), "h": max(p[3] - p[1], 1e-3)}, d))
                cho = 0.8 if v["doi_tuong"] == "nguoi" else 0.5
                if v["doi_tuong"] == "xe" and v["v"] != (0.0, 0.0):      # đang chạy mà lâu chưa thấy lại thì chỗ đoán càng kém chắc
                    cho += min(0.5, 1.5 * max(0.0, hut - 0.15))
                if hut <= 0.45 and v["n_thay"] < 4:      # mới gặp, chưa biết đi hướng nào; quét nhanh thì nới ra
                    cho = 1.4 if hut <= 0.2 else 1.9      # quét thưa thì xe đi được xa hơn giữa hai lần
                if xa <= cho:
                    cap.append((xa, i, j))
        cap.sort()
        co_v, co_d = set(), set()
        for _, i, j in cap:
            if i in co_v or j in co_d:
                continue
            co_v.add(i)
            co_d.add(j)
            v, d = self.vet[i], ds[j]
            yen = self._xa({**v, "x": v["neo"][0], "y": v["neo"][1]}, d) <= self.NEO
            if d["doi_tuong"] != v["doi_tuong"]:
                v.update(doi_tuong=d["doi_tuong"], ten=d["ten"], duong=[], neo=(d["x"], d["y"]), dung_tu=luc, yen_cuoi=luc, n_neo=1, n_yen=1)
            self._canh_toc(v, d, luc)
            v.update({k: d[k] for k in ("x", "y", "w", "h")})
            if "dang" in d:
                v["dang"] = d["dang"]
            self._van_toc(v, luc)
            v["tb_tin"] = 0.8 * v["tb_tin"] + 0.2 * d["do_tin"]
            v["do_tin"] = max(v["do_tin"], d["do_tin"])
            if not v["da_di"] and v["n_thay"] >= 3:
                v["da_di"] = max(abs(d["x"] - v["goc"][0]) / d["w"], abs(d["y"] - v["goc"][1]) / d["h"]) >= 1
            if v["n_thay"] >= 4 and v["tb_tin"] >= self.TIN_DEU:      # thấy đều nhiều khung thì chắc hơn một khung lẻ
                v["do_tin"] = max(v["do_tin"], 0.6)
            v["thay"] = luc
            v["n_thay"] += 1
            if yen:
                v["yen_cuoi"] = luc
                v["n_yen"] += 1
        for i, v in enumerate(self.vet):
            v["n"] += 1
            v["n_neo"] += 1
            if v["n"] >= 6 and v["n_thay"] < self.TY_LE * v["n"]:
                self._moi_ma(v, luc)
            if luc - v["yen_cuoi"] > self.CHO_HUT or (v["n_neo"] >= 6 and v["n_yen"] < self.TY_LE * v["n_neo"]):
                v.update(neo=(v["x"], v["y"]), dung_tu=luc, yen_cuoi=luc, n_neo=1, n_yen=1)
        for j, d in enumerate(ds):
            if j not in co_d:
                v = dict(d)
                v.update(vx=0.0, vy=0.0, v=(0.0, 0.0), duong=[(luc, d["x"], d["y"])], vc=(0.0,) * 4, canh=[(luc,) + hop_cua(d)], goc=(d["x"], d["y"]), da_di=False, tb_tin=d["do_tin"])
                v.update(neo=(d["x"], d["y"]), dung_tu=luc, yen_cuoi=luc, n_neo=1, n_yen=1)
                self._moi_ma(v, luc)
                v["thay"] = luc
                self.vet.append(v)
        # hai vết cùng ôm một chỗ, một vết đang hụt và ít lần thấy hơn → là bóng của vết kia, bỏ (không thì thành khung ma, tính một xe thành hai)
        thay = [v for v in self.vet if v["thay"] == luc]
        self.vet = [v for v in self.vet if v["thay"] == luc or not any(u["doi_tuong"] == v["doi_tuong"] and u["n_thay"] >= v["n_thay"] and _trung_hop(hop_cua(u), doan_hop(v, luc)) > 0.5 for u in thay)]
        return [dict(v, hut=v["thay"] != luc, ngo=v["doi_tuong"] == "xe" and not v["da_di"] and v["tb_tin"] < self.TIN_YEN, vc=v["vc"] if v["v"] != (0.0, 0.0) else (0.0,) * 4) for v in self.vet]

    def _canh_toc(self, v, d, luc):
        """Vận tốc TỪNG CẠNH hộp (2.30.1), khung mới nặng ký hơn khung cũ: xe lao về phía cam thì cạnh dưới chạy nhanh hơn cạnh trên."""
        moi, doan = hop_cua(d), doan_hop(v, luc)
        ti = d["h"] / ((doan[3] - doan[1]) or 1e-6)
        if not 0.77 <= ti <= 1.3:      # đổi cách nhìn (chỉ xe ↔ cả người lẫn xe): dời lịch sử theo, đừng tưởng cạnh hộp vừa phóng đi
            # giữ nguyên đường đi của mốc không đổi (chân xe, hoặc đỉnh đầu nếu đỉnh trùng hơn), chỉ chỉnh cỡ hộp cũ cho bằng hộp mới
            dinh = abs(moi[1] - doan[1]) < abs(moi[3] - doan[3])
            v["canh"] = [(c[0], (c[1] + c[3] - d["w"]) / 2, c[2] if dinh else c[4] - d["h"], (c[1] + c[3] + d["w"]) / 2, c[2] + d["h"] if dinh else c[4]) for c in v["canh"]]
        v["canh"] = [c for c in v["canh"] if luc - c[0] <= 0.9] + [(luc,) + moi]
        c = v["canh"]
        if len(c) < 2:
            return
        n = [2.718 ** ((q[0] - luc) / 0.3) for q in c]
        tong = sum(n)
        tt = sum(a * (q[0] - luc) for a, q in zip(n, c)) / tong
        mau = sum(a * (q[0] - luc - tt) ** 2 for a, q in zip(n, c)) or 1e-9
        vc = [sum(a * (q[0] - luc - tt) * q[k] for a, q in zip(n, c)) / mau for k in (1, 2, 3, 4)]
        # xe chạy đều ngoài đời mà trên hình nhanh dần khi tới gần: hộp nở g lần mỗi giây thì tốc độ trên hình tăng 2g lần mỗi giây
        g = max(-1.5, min(1.5, (vc[3] - vc[1]) / d["h"])) if len(c) >= 4 else 0.0
        he = max(0.5, min(1.8, 1 + 2 * g * (0.08 - tt)))
        v["vc"] = tuple(x * he for x in vc)

    def _van_toc(self, v, luc):
        """Vận tốc = độ dốc đường đi trong cửa sổ CUA_SO giây gần nhất (bớt rung hộp). 'v' là bản để vẽ: xê dịch chưa đáng kể = đứng yên, đúng 0."""
        v["duong"] = ([p for p in v["duong"] if luc - p[0] <= self.CUA_SO] or v["duong"][-1:]) + [(luc, v["x"], v["y"])]
        p = v["duong"]
        n = len(p)
        tt = sum(q[0] - luc for q in p) / n
        tx, ty = sum(q[1] for q in p) / n, sum(q[2] for q in p) / n
        mau = sum((q[0] - luc - tt) ** 2 for q in p) or 1e-9
        v["vx"] = sum((q[0] - luc - tt) * (q[1] - tx) for q in p) / mau
        v["vy"] = sum((q[0] - luc - tt) * (q[2] - ty) for q in p) / mau
        dai = luc - p[0][0]
        di = max(abs(v["vx"]) * dai / v["w"], abs(v["vy"]) * dai / v["h"])
        v["v"] = (v["vx"], v["vy"]) if di >= 0.25 else (0.0, 0.0)

    def _moi_ma(self, v, luc):
        self._so += 1
        v.update(id=self._so, n=1, n_thay=1)


def loc_doi_tuong(luat_cam, chon):
    """Giữ luật khi đối tượng của nó không nằm trong nhóm gạt được, hoặc được khách chọn."""
    if chon is None:
        return luat_cam
    chon = set(chon)
    luat_cam["luat"] = [l for l in luat_cam.get("luat", [])
                        if l["doi_tuong"] not in _DOI_TUONG_GAT or l["doi_tuong"] in chon]
    return luat_cam


def ap_gio(luat_cam, che_do):
    """che_do: "" = giữ mặc định từng luật · "dem"/"ngay" = ép mọi luật vào khung giờ đó."""
    g = _GIO_CHON.get(che_do or "")
    if g:
        for l in luat_cam.get("luat", []):
            l["gio"] = dict(g)
    return luat_cam


def ap_do_nhay(luat_cam, muc):
    """Nhạy cao → đứng ngắn đã báo; nhạy thấp → đứng lâu hơn mới báo (bỏ người/xe đi lướt)."""
    f = _HE_SO_NHAY.get(muc or "vua", 1.0)
    for l in luat_cam.get("luat", []):
        if l.get("dai_dang_giay"):
            l["dai_dang_giay"] = max(1, round(l["dai_dang_giay"] * f))
    return luat_cam


def tao_luat(view, vung=None, vach=None, tuy_chon=None):
    """Dựng luật đầy đủ cho một cam: preset theo view → lọc đối tượng → khung giờ → độ nhạy → vùng/vạch.
    Kèm 'chon' (lựa chọn của khách) để mở lại màn còn khôi phục đúng form."""
    lc = preset_theo_view(view)
    tc = tuy_chon or {}
    if tc.get("doi_tuong") is not None:
        loc_doi_tuong(lc, tc["doi_tuong"])
    ap_gio(lc, tc.get("gio") or "")
    ap_do_nhay(lc, tc.get("do_nhay") or "vua")
    ap_vung(lc, vung, vach)
    lc["chon"] = {"view": view, "doi_tuong": tc.get("doi_tuong"),
                  "gio": tc.get("gio") or "", "do_nhay": tc.get("do_nhay") or "vua",
                  "vung": vung, "vach": vach}
    return lc


def thu_vien():
    return [{"loai": t["loai"], "ten": t["ten"], "kieu": t["kieu"], "doi_tuong": t["doi_tuong"]} for t in THU_VIEN]


# ---------------- Động cơ ----------------
def _trong_vung(vung, x, y):
    if not vung:
        return True
    n = len(vung)
    trong = False
    j = n - 1
    for i in range(n):
        xi, yi = vung[i]
        xj, yj = vung[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-9) + xi):
            trong = not trong
        j = i
    return trong


def _hhmm(s):
    h, m = str(s).split(":")
    return int(h) + int(m) / 60.0


def _trong_gio(gio, g):
    if not gio:
        return True
    tu, den = _hhmm(gio["tu"]), _hhmm(gio["den"])
    return (tu <= g < den) if tu <= den else (g >= tu or g < den)


def _gio_hien(khung):
    if khung.get("gio") is not None:
        return float(khung["gio"])
    import time
    lt = time.localtime(khung.get("luc", 0))
    return lt.tm_hour + lt.tm_min / 60.0


def _canh(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


class DongCo:
    """Giữ trạng thái giữa các khung để đo 'dai dẳng' và 'chống lặp'. Mỗi cam một động cơ."""

    def __init__(self, luat_cam):
        self.luat = [l for l in (luat_cam or {}).get("luat", []) if l.get("bat", True)]
        self.vao = {}    # (ri, id) -> lúc bắt đầu ở liên tục trong vùng
        self.bao = {}    # (ri, id) -> lúc báo gần nhất (chống lặp)
        self.phia = {}   # (ri, id) -> dấu phía so với vạch

    def nhan(self, khung):
        luc = float(khung.get("luc", 0))
        g = _gio_hien(khung)
        ds = khung.get("ds", [])
        out = []
        for ri, l in enumerate(self.luat):
            if not _trong_gio(l.get("gio"), g):
                for k in [k for k in list(self.vao) if k[0] == ri]:
                    self.vao.pop(k, None)
                continue
            loc = [d for d in ds if d.get("doi_tuong") == l["doi_tuong"]
                   and float(d.get("do_tin", 1)) >= l.get("do_tin", 0)
                   and float(d.get("w", 0)) * float(d.get("h", 0)) >= l.get("min_area", 0)]
            kieu = l.get("kieu")
            cl = l.get("chong_lap_phut", 0) * 60

            if kieu == "xuat_hien":
                key = (ri, "_x")
                if loc:
                    self.vao.setdefault(key, luc)
                    if luc - self.vao[key] >= l.get("dai_dang_giay", 0) and luc - self.bao.get(key, -1e9) >= cl:
                        self.bao[key] = luc
                        out.append(self._bao(l, luc, None))
                else:
                    self.vao.pop(key, None)
                continue

            if kieu == "vuot_vach":
                v = l.get("vach") or {}
                a, b, huong = v.get("a"), v.get("b"), v.get("huong", "hai")
                if not (a and b):
                    continue
                for d in loc:
                    key = (ri, d.get("id"))
                    dau = 1 if _canh(a, b, (float(d["x"]), float(d["y"]))) >= 0 else -1
                    cu = self.phia.get(key)
                    self.phia[key] = dau
                    if cu is not None and cu != dau:
                        qua_ab = cu > 0 and dau < 0      # dương(trái vạch) -> âm(phải) = chiều a→b
                        ok = huong == "hai" or (huong == "ab" and qua_ab) or (huong == "ba" and not qua_ab)
                        if ok and luc - self.bao.get(key, -1e9) >= cl:
                            self.bao[key] = luc
                            out.append(self._bao(l, luc, d.get("id")))
                continue

            # trong_vung / tu_tap
            trong = [d for d in loc if _trong_vung(l.get("vung"), float(d["x"]), float(d["y"]))]
            ids = {d.get("id") for d in trong}
            for d in trong:
                self.vao.setdefault((ri, d.get("id")), luc)
            for k in [k for k in list(self.vao) if k[0] == ri and k[1] not in ids and k[1] != "_x"]:
                self.vao.pop(k, None)
            du = [d for d in trong if d.get("thay", luc) - self._tu_luc(ri, l, d) >= l.get("dai_dang_giay", 0)]      # chỉ tính tới lúc CÒN THẤY

            if kieu == "tu_tap":
                key = (ri, "_g")
                if len(du) >= l.get("so_luong", 1) and luc - self.bao.get(key, -1e9) >= cl:
                    self.bao[key] = luc
                    out.append(self._bao(l, luc, None))
            else:
                for d in du:
                    key = (ri, d.get("id"))
                    if luc - self.bao.get(key, -1e9) >= cl:
                        self.bao[key] = luc
                        out.append(self._bao(l, luc, d.get("id")))
        return out

    def _tu_luc(self, ri, l, d):
        """Mốc bắt đầu đếm: vào vùng; riêng luật đỗ xe còn phải ĐỨNG YÊN (có 'dung_tu' khi qua BamVet)."""
        vao = self.vao[(ri, d.get("id"))]
        return max(vao, d.get("dung_tu", vao)) if l["loai"] == "do_xe_lau" else vao

    def tien_do(self, d, luc):
        """Đồng hồ của một đối tượng để vẽ lên video (2.29.0): (muc, số giây, cần bao nhiêu giây, luật).
        muc: do = đã báo và còn trong vùng · vang = đang đếm · xam = không có luật nào canh nó lúc này."""
        tot = None
        for ri, l in enumerate(self.luat):
            if (ri, d.get("id")) not in self.vao or l.get("kieu") != "trong_vung" or l["doi_tuong"] != d["doi_tuong"]:
                continue
            can = l.get("dai_dang_giay", 0)
            giay = max(0, min(can, int(d.get("thay", luc) - self._tu_luc(ri, l, d) + 1e-6)))
            if (ri, d.get("id")) in self.bao:
                return "do", can, can, l
            if can >= 20 and giay < 5:      # mới ghé qua: chưa đáng hiện đồng hồ (xe chạy ngang thì đừng nháy vàng)
                continue
            if tot is None or giay / (can or 1) > tot[1] / (tot[2] or 1):
                tot = ("vang", giay, can, l)
        return tot or ("xam", 0, 0, None)

    def _bao(self, l, luc, idd):
        return {"loai": l["loai"], "ten": l["ten"], "doi_tuong": l["doi_tuong"], "luc": luc, "id": idd}


# ---------------- Kênh cảnh báo (anh Huan bổ sung 14/12/2026): đẩy sang Zalo / SMS / app ----------------
# Gửi THẬT (ZNS/SMS) nằm ở server điều phối (giữ key OA/nhà mạng) — lớp này chỉ quản cấu hình + soạn nội dung.
# Khách tự chọn kênh theo chi phí (anh Huan chốt 14/12): không chọn gì = chỉ nằm trong app, không đẩy đi đâu.
#   app      — miễn phí, KHÔNG đẩy ra ngoài (thông báo trong app). Mặc định, luôn có.
#   telegram — miễn phí nhưng khách phải cài app Telegram + kết nối.
#   zalo/sms — TRẢ PHÍ (khách mua gói trả cho mình); mỗi tin tốn tiền ZNS/SMS.
KENH = [
    {"ma": "app", "ten": "Thông báo trong app", "mien_phi": True, "ngoai_app": False, "can_cai": False},
    {"ma": "telegram", "ten": "Telegram", "mien_phi": True, "ngoai_app": True, "can_cai": True},
    {"ma": "zalo", "ten": "Zalo (OA ZNS)", "mien_phi": False, "ngoai_app": True, "can_cai": False},
    {"ma": "sms", "ten": "Tin nhắn SMS", "mien_phi": False, "ngoai_app": True, "can_cai": False},
]


def kenh_thu_vien():
    return [dict(k) for k in KENH]


def kenh_tra_phi():
    return [k["ma"] for k in KENH if not k["mien_phi"]]


def kenh_mac_dinh():
    return [{"loai": "app", "bat": True}]      # không chọn gì = chỉ thông báo trong app, không đẩy ra ngoài


def soan_tin(cb, ten_cam, ten_diem=""):
    """Nội dung một cảnh báo để đẩy đi: loại sự kiện · cam · (điểm) · giờ."""
    import time
    gio = time.strftime("%H:%M", time.localtime(cb.get("luc", 0)))
    noi = f"⚠ {cb.get('ten', 'Cảnh báo')} — {ten_cam}"
    if ten_diem:
        noi += f" ({ten_diem})"
    return noi + f" lúc {gio}."


def ap_vung(luat_cam, vung=None, vach=None):
    """Khách vẽ MỘT vùng (và/hoặc một vạch) trên khung hình cam → áp cho các luật tương ứng của cam đó."""
    for l in (luat_cam or {}).get("luat", []):
        if l.get("kieu") == "trong_vung" and vung:
            l["vung"] = vung
        if l.get("kieu") == "vuot_vach" and vach:
            l["vach"] = vach
    return luat_cam


def con_hien(d, luc):
    """Đối tượng không có gì phải báo mà model vừa hụt thì giữ khung bao lâu."""
    return luc - d["thay"] <= (0.7 if tuple(d.get("v", (0.0, 0.0))) == (0.0, 0.0) else 0.5)      # đang chạy mà mất dấu thì tắt sớm, kẻo thành khung ma


def mo_ta_khung(luat_cam, dong_co, ds, luc):
    """Mọi thứ màn hình cần để vẽ lên video cho một khung: vùng/vạch + từng đối tượng (hộp, màu, nhãn) + một câu tóm tắt."""
    chon = (luat_cam or {}).get("chon") or {}
    vung = vung_canh(luat_cam)
    ds = [d for d in ds if not d.get("ngo")]
    ve, dem, do, vang = [], {}, [], []
    for d in ds:
        if vung and not _trong_vung(vung, d["x"], d["y"]):
            continue      # ngoài vùng cần canh: không vẽ, không kể
        muc, giay, can, l = dong_co.tien_do(d, luc)
        ten = d.get("ten") or "Đối tượng"
        nhan = ten if muc == "xam" else (f"{ten} · đã báo" if muc == "do" else f"{ten} · {giay}/{can} giây")
        ve.append({"id": d["id"], "ten": ten, "muc": muc, "nhan": nhan, "v": [round(x, 4) for x in d.get("vc", (0.0,) * 4)], "cu": round(luc - d.get("thay", luc), 3),
                   "hien": muc != "xam" or con_hien(d, luc),      # hụt một hai nhịp thì giữ khung, đừng chớp tắt
                   "hop": [round(x, 4) for x in (d["x"] - d["w"] / 2, d["y"] - d["h"], d["x"] + d["w"] / 2, d["y"])]})
        if con_hien(d, luc):      # số đếm = số khung đang thấy trên hình, không đếm xe đã chạy mất
            dem[ten.lower()] = dem.get(ten.lower(), 0) + 1
        if muc == "do":
            do.append(f"{ten.lower()} — {l['ten'].lower()}")
        elif muc == "vang":
            vang.append((giay / (can or 1), f"{ten} trong vùng: {giay}/{can} giây"))
    if do:
        cau = "Đã báo: " + do[0]
    elif vang:
        cau = max(vang)[1]
    elif dem:
        cau = "Thấy " + ", ".join(f"{n} {t}" for t, n in dem.items()) + " · chưa có gì phải báo"
    else:
        cau = "Vùng canh đang trống" if vung else "Chưa thấy người / xe"
    return {"bat": True, "vung": vung, "vach": chon.get("vach"), "ds": ve, "muc": "do" if do else ("vang" if vang else "xanh"), "cau": cau}
