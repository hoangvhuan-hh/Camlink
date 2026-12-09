# CamLink — dự án MỘT ĐỊA ĐIỂM (loại B: có đầu ghi · loại C: cam lẻ). GĐ1 anh Huan chốt 09/12/2026.
# TÁCH HẲN khỏi loại A (Tân Triều, Phú Lý, Tà Lài): file riêng, thư mục dữ liệu riêng, không sửa luồng cũ.
# Bài thử: tools/thu_phuongan_dd.py (lập phương án), tools/thu_giu_loai_a.py (loại A không đổi).
import re

# Cổng dịch vụ của hãng trên đầu ghi (app xem của hãng — iVMS / DMSS — đi qua cổng này)
CONG_DICH_VU = {"hik": 8000, "dahua": 37777, "kbvision": 37777, "unv": 7070}
WEB_NGOAI_DAU = 8080          # cổng web ngoài đầu tiên (như loại A: 8080+n)
RTSP_NGOAI_DAU = [554] + [5540 + i for i in range(1, 60)]   # 554, 5541, 5542, … (như loại A)
DHCP_TOI_THIEU = 50           # dải modem tự cấp còn lại ít nhất 50 địa chỉ cho điện thoại / máy tính


def _duoi(ip):
    return int(str(ip).split(".")[-1])


def _mang(ip):
    return ".".join(str(ip).split(".")[:3])


def _chon_khoi(can, modem_duoi, dhcp, giu):
    """Chọn khối IP tĩnh liền nhau đủ `can` địa chỉ. Ưu tiên .200 trở lên (như loại A), không đủ thì từ .20.
    Trả (đầu khối, dải tự cấp mới hoặc None)."""
    bat = set(giu) | {modem_duoi}
    for dau in (200, 20):
        cuoi = dau + can - 1
        if cuoi > 254:
            continue
        if any(x in bat for x in range(dau, cuoi + 1) if x not in giu):
            continue
        if not dhcp or cuoi < dhcp[0] or dau > dhcp[1]:
            return dau, None
        # khối chạm dải tự cấp → thu hẹp dải về phía còn lại, phải còn ≥ DHCP_TOI_THIEU
        tren = (max(dhcp[0], cuoi + 1 + 10), dhcp[1])          # chừa 10 địa chỉ đệm
        duoi = (dhcp[0], min(dhcp[1], dau - 1 - 10))
        for a, b in (tren, duoi):
            if b - a + 1 >= DHCP_TOI_THIEU:
                return dau, [a, b]
    return None, None


class _Cong:
    """Cấp cổng ngoài không trùng: tránh cổng đã có luật khác trên modem và cổng đã cấp trong phương án."""

    def __init__(self, dang_dung):
        self.dung = set(int(x) for x in dang_dung or [])

    def lay(self, mong, du_phong):
        for c in [mong] + list(du_phong):
            if c and c not in self.dung:
                self.dung.add(c)
                return c
        raise ValueError("hết cổng ngoài trống")


def lap_phuong_an(tb, tuy):
    """tb: {"modem": {"ip","dhcp":[a,b]|None}, "dau_ghi": [...], "cam": [...], "sau_dau_ghi": n, "cong_ngoai_dang_dung": [...]}
    tuy: {"che_do": "qua_dau_ghi"|"tung_cam", "cam_rieng": [id], "so_du_kien": n}
    Trả phương án đầy đủ để màn Phương án hiện và luồng cài làm theo."""
    modem = tb.get("modem") or {}
    mang = _mang(modem.get("ip", "192.168.1.1"))
    dhcp = modem.get("dhcp")
    dgs, cams = list(tb.get("dau_ghi") or []), list(tb.get("cam") or [])
    che_do = tuy.get("che_do") or ("qua_dau_ghi" if dgs else "tung_cam")
    if not dgs:
        che_do = "tung_cam"
    rieng = set(tuy.get("cam_rieng") or [])
    loi = []

    # ---- IP tĩnh: giữ thiết bị đang đúng (IP tĩnh, cùng mạng, không trùng ai), còn lại cấp trong một khối liền
    tb_all = [("dg", d) for d in dgs] + [("cam", c) for c in cams]
    dem_ip = {}
    for _, x in tb_all:
        dem_ip[x["ip"]] = dem_ip.get(x["ip"], 0) + 1
    kenh_cua = {}
    for d in dgs:
        for ipk, k in (d.get("kenh_cua") or {}).items():
            kenh_cua[ipk] = (d["id"], k)
    giu = {}
    for loai, x in tb_all:
        if loai == "cam" and x["ip"] in kenh_cua and dem_ip[x["ip"]] == 1:
            giu[id(x)] = _duoi(x["ip"])      # đã có kênh trong đầu ghi theo IP này: KHÔNG đổi IP
            continue
        if x.get("tinh") and _mang(x["ip"]) == mang and dem_ip[x["ip"]] == 1 and not (dhcp and dhcp[0] <= _duoi(x["ip"]) <= dhcp[1]):
            giu[id(x)] = _duoi(x["ip"])
    can = len(tb_all)
    dau, dhcp_moi = _chon_khoi(can, _duoi(modem.get("ip", mang + ".1")), dhcp, set(giu.values()))
    if dau is None:
        loi.append(f"Không đủ chỗ cho {can} IP tĩnh trong mạng {mang}.x")
        dau = 20
    khoi = [x for x in range(dau, dau + can) if x not in giu.values()]
    cap = iter(khoi)

    def ip_cho(x):
        return f"{mang}.{giu[id(x)]}" if id(x) in giu else f"{mang}.{next(cap)}"

    cong = _Cong(tb.get("cong_ngoai_dang_dung"))
    web_du = range(WEB_NGOAI_DAU + 1, WEB_NGOAI_DAU + 400)
    luat, out_dg, out_cam = [], [], []

    # ---- đầu ghi
    kenh_ke = {}
    for i, d in enumerate(dgs):
        ip = ip_cho(d)
        w = cong.lay(WEB_NGOAI_DAU + i, web_du)
        r = cong.lay(RTSP_NGOAI_DAU[i] if i < len(RTSP_NGOAI_DAU) else None, RTSP_NGOAI_DAU[1:])
        dv_trong = int(d.get("dich_vu") or CONG_DICH_VU.get(d.get("hang"), 0))
        dv = cong.lay(dv_trong + i if dv_trong else None, range(dv_trong + 1, dv_trong + 50)) if dv_trong else None
        viec = [] if id(d) in giu else ["doi_ip"]
        out_dg.append({"id": d["id"], "ip": d["ip"], "ip_moi": ip, "http_ngoai": w, "rtsp_ngoai": r, "dich_vu_ngoai": dv, "viec": viec})
        luat += [{"ten": f"daughi{i + 1}_web", "ngoai": w, "trong_ip": ip, "trong_cong": int(d.get("http") or 80)},
                 {"ten": f"daughi{i + 1}_rtsp", "ngoai": r, "trong_ip": ip, "trong_cong": int(d.get("rtsp") or 554)}]
        if dv:
            luat.append({"ten": f"daughi{i + 1}_dv", "ngoai": dv, "trong_ip": ip, "trong_cong": dv_trong})
        kenh_ke[d["id"]] = int(d.get("kenh_dung") or 0)

    # ---- cam trên mạng modem
    so_rieng = 0
    for c in cams:
        ip = ip_cho(c)
        viec = []
        if c.get("trang_thai") == "chua_kich_hoat":
            viec.append("kich_hoat")
        if c.get("trang_thai") == "sai_mk":
            viec.append("thu_lai_mk")
        if id(c) not in giu:
            viec.append("doi_ip")
        x = {"id": c["id"], "ip": c["ip"], "ip_moi": ip, "hang": c.get("hang", ""), "viec": viec, "mo_cong": False, "kenh": None,
             "http_ngoai": None, "rtsp_ngoai": None}
        if che_do == "qua_dau_ghi" and c["ip"] in kenh_cua and id(c) in giu:
            x["kenh"] = kenh_cua[c["ip"]][1]          # đã ở trong đầu ghi → giữ kênh, không thêm lại
        elif che_do == "qua_dau_ghi":
            d0 = dgs[0]
            if kenh_ke[d0["id"]] < int(d0.get("kenh_tong") or 0):
                kenh_ke[d0["id"]] += 1
                x["kenh"] = kenh_ke[d0["id"]]
                x["viec"].append("them_vao_dau_ghi")
            else:
                x["kenh"] = None
        if che_do == "tung_cam" or c["id"] in rieng:
            so_rieng += 1
            w = cong.lay(WEB_NGOAI_DAU + len(dgs) + so_rieng - 1, web_du)
            r = cong.lay(RTSP_NGOAI_DAU[min(len(dgs) + so_rieng - 1, len(RTSP_NGOAI_DAU) - 1)], RTSP_NGOAI_DAU[1:])
            x.update(mo_cong=True, http_ngoai=w, rtsp_ngoai=r)
            luat += [{"ten": f"cam_{c['id']}_web", "ngoai": w, "trong_ip": ip, "trong_cong": int(c.get("http") or 80)},
                     {"ten": f"cam_{c['id']}_rtsp", "ngoai": r, "trong_ip": ip, "trong_cong": int(c.get("rtsp") or 554)}]
        out_cam.append(x)
    khong_kenh = [c for c in out_cam if che_do == "qua_dau_ghi" and c["kenh"] is None]
    if khong_kenh:
        loi.append(f"Đầu ghi hết kênh: còn {len(khong_kenh)} cam chưa có kênh (đầu ghi {dgs[0].get('kenh_tong')} kênh)")

    sau = int(tb.get("sau_dau_ghi") or 0)
    tim_thay = sau + len(cams)
    tu_lam = {"kich_hoat": sum("kich_hoat" in c["viec"] for c in out_cam),
              "doi_ip": sum("doi_ip" in c["viec"] for c in out_cam) + sum("doi_ip" in d["viec"] for d in out_dg),
              "thu_lai_mk": sum("thu_lai_mk" in c["viec"] for c in out_cam),
              "tim_thieu": max(0, int(tuy.get("so_du_kien") or 0) - tim_thay),
              "thu_hep_dhcp": dhcp_moi}
    xem = (sau + sum(1 for c in out_cam if c["kenh"])) if che_do == "qua_dau_ghi" else 0
    return {"che_do": che_do, "dau_ghi": out_dg, "cam": out_cam, "modem_luat": luat, "dhcp_moi": dhcp_moi,
            "ten_mien_tren": "dau_ghi" if dgs else "cam",
            "tom_tat": {"tim_thay": tim_thay, "xem_qua_dau_ghi": xem, "cong_mo": len(luat),
                        "khoi_ip": f"{mang}.{dau}–{dau + can - 1}" if can else ""},
            "tu_lam": tu_lam, "loi": loi}


# ------------------------------------------------------------------ QUÉT MẠNG (chỉ đọc)
def _hang_onvif(h):
    h = (h or "").lower()
    for k, v in (("hik", "hik"), ("dahua", "dahua"), ("kbvision", "dahua"), ("imou", "dahua"), ("uniview", "unv"), ("unv", "unv"), ("oryza", "oryza"), ("ezviz", "hik")):
        if k in h:
            return v
    return "onvif"


def quet_mang(user, pw, log=print, gw=None, may=None, _quet=None, _do_onvif=None):
    """Tìm và phân loại thiết bị trong mạng modem (CHỈ ĐỌC). Trả dữ liệu đúng dạng lap_phuong_an cần:
    {"modem": {"ip","dhcp"}, "dau_ghi": [...], "cam": [...], "sau_dau_ghi": n, "la": [thiết bị không nhận ra]}"""
    import ipaddress
    from concurrent.futures import ThreadPoolExecutor
    import camlink_dt as C, camlink_daughi as DG
    gw = gw or C.GW or "192.168.1.1"
    may = may or C.ip_may()
    mang = str(ipaddress.ip_network(f"{gw}/24", strict=False))
    tien_to = gw.rsplit(".", 1)[0]
    log(f"Đang quét mạng {mang} …")
    tim = dict((_quet or C.quet)(mang, {gw, may}))
    for ip, port in ((_do_onvif or C.do_onvif)() or {}).items():
        tim.setdefault(ip, port)

    def mot(ip_port):
        ip, port = ip_port
        try:
            h = DG.doc(ip, port, user, pw, tien_to)
        except Exception:
            h = None
        if h and h.get("la_dau_ghi"):
            return ("dau_ghi", {"id": f"dg_{ip}", "ip": ip, "http": port, "rtsp": 554, "hang": "hik", "model": h["model"], "kenh_tong": h["kenh_tong"],
                                "kenh_dung": h["kenh_dung"], "kenh_cua": h["kenh_cua"], "sau_dau_ghi": h["sau_dau_ghi"], "lan": h["lan"]})
        if h and h.get("trang_thai") == "sai_mk":
            return ("cam", {"id": f"c_{ip}", "ip": ip, "http": port, "rtsp": 554, "hang": "hik", "trang_thai": "sai_mk"})
        ov = C.Onvif(ip, port, user, pw)
        if not ov.co():
            return ("la", {"ip": ip, "http": port})
        try:
            tt = ov.thong_tin()
            return ("cam", {"id": f"c_{ip}", "ip": ip, "http": port, "rtsp": 554, "hang": _hang_onvif(tt.get("hang")), "model": tt.get("model", ""), "trang_thai": "ok"})
        except Exception as e:
            sai = re.search(r"not ?auth|unauthori|sender|401|password", str(e), re.I)
            return ("cam", {"id": f"c_{ip}", "ip": ip, "http": port, "rtsp": 554, "hang": "onvif", "trang_thai": "sai_mk" if sai else "loi"})

    with ThreadPoolExecutor(16) as ex:
        kq = list(ex.map(mot, sorted(tim.items())))
    dgs = [x for k, x in kq if k == "dau_ghi"]
    cams = [x for k, x in kq if k == "cam"]
    la = [x for k, x in kq if k == "la"]
    sau = sum(d.get("sau_dau_ghi", 0) for d in dgs)
    log(f"Thấy {len(dgs)} đầu ghi · {len(cams)} cam trên mạng modem · {sau} cam sau đầu ghi")
    return {"modem": {"ip": gw, "dhcp": None}, "dau_ghi": dgs, "cam": cams, "sau_dau_ghi": sau, "la": la}
