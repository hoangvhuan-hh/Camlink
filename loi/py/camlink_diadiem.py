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
    noi_bo = bool(tuy.get("noi_bo"))      # 30/12: điểm không modem / không Internet — chỉ xem tại chỗ qua đầu ghi: không luật modem, không tên miền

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
        if loai == "cam" and x.get("tay"):
            giu[id(x)] = _duoi(x["ip"])      # 2.21.0 cam hãng lạ thợ nhập tay: app không vào được cam → không bao giờ đổi IP
            continue
        if loai == "cam" and x["ip"] in kenh_cua and dem_ip[x["ip"]] == 1:
            giu[id(x)] = _duoi(x["ip"])      # đã có kênh trong đầu ghi theo IP này: KHÔNG đổi IP
            continue
        if x.get("tinh") and _mang(x["ip"]) == mang and dem_ip[x["ip"]] == 1 and not (dhcp and dhcp[0] <= _duoi(x["ip"]) <= dhcp[1]):
            giu[id(x)] = _duoi(x["ip"])
        elif loai == "dg" and dem_ip[x["ip"]] == 1 and _mang(x["ip"]) == mang and (noi_bo or x.get("hang") == "dahua"):
            giu[id(x)] = _duoi(x["ip"])      # 30/12: nội bộ không cần đổi IP đầu ghi; đầu ghi Dahua app chưa có lệnh đổi IP → giữ
    can = len(tb_all)
    if noi_bo:
        # không có modem để hỏi dải tự cấp → cấp IP tĩnh vào các địa chỉ CHƯA có máy nào dùng (thiết bị đã thấy, điện thoại, máy lạ), không cần liền khối
        ban = set(giu.values()) | {_duoi(modem.get("ip", mang + ".1"))} | {int(x) for x in tb.get("tranh") or []} | {_duoi(x["ip"]) for _, x in tb_all if _mang(x["ip"]) == mang}
        can_cap, khoi, dhcp_moi = can - len(giu), [], None
        for dau in (200, 20, 2):
            khoi = [x for x in range(dau, 255) if x not in ban][:can_cap]
            if len(khoi) >= can_cap:
                break
        if len(khoi) < can_cap:
            loi.append(f"Không đủ chỗ cho {can} IP tĩnh trong mạng {mang}.x")
        dau = khoi[0] if khoi else 200
    else:
        dau, dhcp_moi = _chon_khoi(can, _duoi(modem.get("ip", mang + ".1")), dhcp, set(giu.values()))
        if dau is None:
            loi.append(f"Không đủ chỗ cho {can} IP tĩnh trong mạng {mang}.x")
            dau = 20
        khoi = [x for x in range(dau, dau + can) if x not in giu.values()]
    cap = iter(khoi)

    def ip_cho(x):
        return f"{mang}.{giu[id(x)]}" if id(x) in giu else f"{mang}.{next(cap, 254)}"

    cong = _Cong(tb.get("cong_ngoai_dang_dung"))
    web_du = range(WEB_NGOAI_DAU + 1, WEB_NGOAI_DAU + 400)
    luat, out_dg, out_cam = [], [], []

    # ---- đầu ghi
    kenh_ke, kenh_trong = {}, {}
    for i, d in enumerate(dgs):
        ip = ip_cho(d)
        w = cong.lay(WEB_NGOAI_DAU + i, web_du)
        r = cong.lay(RTSP_NGOAI_DAU[i] if i < len(RTSP_NGOAI_DAU) else None, RTSP_NGOAI_DAU[1:])
        dv_trong = int(d.get("dich_vu") or CONG_DICH_VU.get(d.get("hang"), 0))
        dv = cong.lay(dv_trong + i if dv_trong else None, range(dv_trong + 1, dv_trong + 50)) if dv_trong else None
        viec = [] if id(d) in giu else ["doi_ip"]
        if noi_bo:      # xem tại chỗ: "cổng ngoài" chính là cổng của đầu ghi trong mạng nội bộ
            w, r, dv = int(d.get("http") or 80), int(d.get("rtsp") or 554), None
        out_dg.append({"id": d["id"], "ip": d["ip"], "ip_moi": ip, "http_ngoai": w, "rtsp_ngoai": r, "dich_vu_ngoai": dv, "viec": viec})
        luat += [{"ten": f"daughi{i + 1}_web", "ngoai": w, "trong_ip": ip, "trong_cong": int(d.get("http") or 80)},
                 {"ten": f"daughi{i + 1}_rtsp", "ngoai": r, "trong_ip": ip, "trong_cong": int(d.get("rtsp") or 554)}]
        if dv:
            luat.append({"ten": f"daughi{i + 1}_dv", "ngoai": dv, "trong_ip": ip, "trong_cong": dv_trong})
        kenh_ke[d["id"]] = int(d.get("kenh_dung") or 0)
        if d.get("kenh_trong") is not None:      # 30/12: đầu ghi cho biết kênh nào TRỐNG → cam mới chỉ xếp vào đó (số kênh đang dùng không nhất thiết liền nhau)
            kenh_trong[d["id"]] = list(d["kenh_trong"])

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
             "http_ngoai": None, "rtsp_ngoai": None, "dau_ghi": None}
        tay = bool(c.get("tay"))
        if tay:
            x["viec"] = []                             # cam nhập tay: app không làm gì trên cam, chỉ mở cổng modem và kiểm từ ngoài
        elif che_do == "qua_dau_ghi" and c["ip"] in kenh_cua and id(c) in giu:
            x["dau_ghi"], x["kenh"] = kenh_cua[c["ip"]]      # đã ở trong đầu ghi → giữ kênh, không thêm lại
        elif che_do == "qua_dau_ghi":
            d0 = next((d for d in dgs if (kenh_trong[d["id"]] if d["id"] in kenh_trong else kenh_ke[d["id"]] < int(d.get("kenh_tong") or 0))), None)      # 2.21.0: hết kênh đầu ghi này thì sang đầu ghi kế
            if d0:
                kenh_ke[d0["id"]] += 1
                x["dau_ghi"], x["kenh"] = d0["id"], (kenh_trong[d0["id"]].pop(0) if d0["id"] in kenh_trong else kenh_ke[d0["id"]])
                x["viec"].append("them_vao_dau_ghi")
        if (che_do == "tung_cam" or c["id"] in rieng or tay) and not noi_bo:
            so_rieng += 1
            w = cong.lay(WEB_NGOAI_DAU + len(dgs) + so_rieng - 1, web_du)
            r = cong.lay(RTSP_NGOAI_DAU[min(len(dgs) + so_rieng - 1, len(RTSP_NGOAI_DAU) - 1)], RTSP_NGOAI_DAU[1:])
            x.update(mo_cong=True, http_ngoai=w, rtsp_ngoai=r)
            luat += [{"ten": f"cam_{c['id']}_web", "ngoai": w, "trong_ip": ip, "trong_cong": int(c.get("http") or 80)},
                     {"ten": f"cam_{c['id']}_rtsp", "ngoai": r, "trong_ip": ip, "trong_cong": int(c.get("rtsp") or 554)}]
        out_cam.append(x)
    khong_kenh = [c for c in out_cam if che_do == "qua_dau_ghi" and c["kenh"] is None and not c["mo_cong"]]
    if khong_kenh:
        loi.append(f"Đầu ghi hết kênh: còn {len(khong_kenh)} cam chưa có kênh ({len(dgs)} đầu ghi, tổng {sum(int(d.get('kenh_tong') or 0) for d in dgs)} kênh)")

    sau = int(tb.get("sau_dau_ghi") or 0)
    tim_thay = sau + len(cams)
    tu_lam = {"kich_hoat": sum("kich_hoat" in c["viec"] for c in out_cam),
              "doi_ip": sum("doi_ip" in c["viec"] for c in out_cam) + sum("doi_ip" in d["viec"] for d in out_dg),
              "thu_lai_mk": sum("thu_lai_mk" in c["viec"] for c in out_cam),
              "tim_thieu": max(0, int(tuy.get("so_du_kien") or 0) - tim_thay),
              "thu_hep_dhcp": dhcp_moi}
    xem = (sau + sum(1 for c in out_cam if c["kenh"])) if che_do == "qua_dau_ghi" else 0
    if noi_bo:
        luat = []
    pa = {"che_do": che_do, "dau_ghi": out_dg, "cam": out_cam, "modem_luat": luat, "dhcp_moi": dhcp_moi,
          "ten_mien_tren": "dau_ghi" if dgs else "cam",
          "tom_tat": {"tim_thay": tim_thay, "xem_qua_dau_ghi": xem, "cong_mo": len(luat),
                      "khoi_ip": (f"{mang}.{dau}–{dau + can - 1}" if not noi_bo else (f"{mang}.{khoi[0]}–{khoi[-1]}" if khoi else "giữ nguyên")) if can else ""},
          "tu_lam": tu_lam, "loi": loi}
    if noi_bo:
        pa["noi_bo"] = True
    return pa


# ------------------------------------------------------------------ QUÉT MẠNG (chỉ đọc)
def _hang_onvif(h):
    h = (h or "").lower()
    for k, v in (("hik", "hik"), ("dahua", "dahua"), ("kbvision", "dahua"), ("imou", "dahua"), ("uniview", "unv"), ("unv", "unv"), ("oryza", "oryza"), ("ezviz", "hik")):
        if k in h:
            return v
    return "onvif"


def quet_mang(user, pw, log=print, gw=None, may=None, _quet=None, _do_onvif=None, noi_bo=False):
    """Tìm và phân loại thiết bị trong mạng modem (CHỈ ĐỌC). Trả dữ liệu đúng dạng lap_phuong_an cần:
    {"modem": {"ip","dhcp"}, "dau_ghi": [...], "cam": [...], "sau_dau_ghi": n, "la": [thiết bị không nhận ra]}"""
    import ipaddress
    from concurrent.futures import ThreadPoolExecutor
    import camlink_dt as C, camlink_daughi as DG
    may = may or C.ip_may()
    if noi_bo and not gw and may:      # 30/12: mạng không có modem (đầu ghi + switch) → lấy dải mạng theo IP của chính điện thoại
        gw = may.rsplit(".", 1)[0] + ".1"
    gw = gw or C.GW or "192.168.1.1"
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
            dg = {"id": f"dg_{ip}", "ip": ip, "http": port, "rtsp": 554, "hang": h.get("hang") or "hik", "model": h["model"], "kenh_tong": h["kenh_tong"],
                  "kenh_dung": h["kenh_dung"], "kenh_cua": h["kenh_cua"], "sau_dau_ghi": h["sau_dau_ghi"], "lan": h["lan"]}
            for k in ("kenh_trong", "kenh_ct"):      # 30/12: kênh trống thật + model / seri từng kênh (đầu ghi nào đọc được thì có)
                if h.get(k) is not None:
                    dg[k] = h[k]
            return ("dau_ghi", dg)
        if h and h.get("trang_thai") == "sai_mk":
            return ("cam", {"id": f"c_{ip}", "ip": ip, "http": port, "rtsp": 554, "hang": h.get("hang") or "hik", "trang_thai": "sai_mk"})
        ov = C.Onvif(ip, port, user, pw)
        if not ov.co():
            return ("la", {"ip": ip, "http": port})
        try:
            tt = ov.thong_tin()
            try:
                mac = str(ov.token_mang()[1] or "").strip().lower()
            except Exception:
                mac = ""
            return ("cam", {"id": f"c_{ip}", "ip": ip, "http": port, "rtsp": 554, "hang": _hang_onvif(tt.get("hang")), "model": tt.get("model", ""), "trang_thai": "ok",
                            "serial": tt.get("serial", ""), "mac": mac})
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
    tb = {"modem": {"ip": gw, "dhcp": None}, "dau_ghi": dgs, "cam": cams, "sau_dau_ghi": sau, "la": la}
    if noi_bo:
        tb["modem"]["khong_co"] = True
        tb["tranh"] = sorted({_duoi(x["ip"]) for x in la} | ({_duoi(may)} if may else set()))
    return tb


# ------------------------------------------------------------------ CÀI TỰ ĐỘNG (bộ điều phối — không nói chuyện trực tiếp với thiết bị)
# Anh Huan 09/12/2026: CHỈ dừng hỏi khi lỗi WiFi hoặc modem. Lỗi cam nào thì bỏ qua, chạy ngầm vòng 2. Tick đồng ý xong app tự chạy hết.
# `drv` = trình nói chuyện với thiết bị (thật: camlink_dd_trinh.TrinhThat · bài thử: TrinhGia trong tools/thu_cai_dd.py).
def cai(tb, pa, tk, drv, log=print, tien_do=None, v2_lan=3, v2_cho=120, ngu=None):
    import time
    from concurrent.futures import ThreadPoolExecutor
    ngu = ngu or time.sleep
    td = tien_do or (lambda pct, chu="": None)
    gw = tb["modem"]["ip"]
    mang = _mang(gw)
    u, mk = tk.get("cam_user") or "admin", tk.get("cam_pw") or ""
    dom = tk.get("domain") or ""
    kq = {"dung": None, "cau": "", "cam": {}, "tong": 0, "len_hinh": 0, "ngoai_ok": False, "luat": 0, "vong2": 0, "dau_ghi_ok": None}
    noi_bo = bool(pa.get("noi_bo"))      # 30/12: điểm không modem / không Internet → bỏ bước modem, tên miền, mở cổng, kiểm từ ngoài; xác nhận hình ngay trên đầu ghi
    m = None
    if noi_bo:
        kq["noi_bo"] = True
        dom = ""
        try:
            drv.noi_bo = True
        except Exception:
            pass
        log("-- Chế độ nội bộ: điểm không modem / không Internet → bỏ qua modem, tên miền, mở cổng; chỉ cài cam và đầu ghi")
    else:
        # ---- Bước 1 · WiFi
        log("-- Bước 1/6 · WiFi điểm")
        if not drv.wifi_ok(gw):
            return dict(kq, dung="wifi", cau="Điện thoại chưa vào WiFi của điểm này (không thấy modem)")
        # ---- Bước 2 · Modem
        log("-- Bước 2/6 · Đăng nhập modem")
        td(8, "Đăng nhập modem")
        m, cau = drv.modem_vao(gw, tk.get("modem_user") or "admin", tk.get("modem_pw") or "", log)
        if m is None:
            return dict(kq, dung="modem", cau=cau or "Không vào được modem")

    che_do = pa["che_do"]
    dgp = pa["dau_ghi"][0] if pa["dau_ghi"] else None
    dgt = tb["dau_ghi"][0] if tb.get("dau_ghi") else None
    DGP = {d["id"]: d for d in pa["dau_ghi"]}
    DGT = {d["id"]: d for d in (tb.get("dau_ghi") or [])}
    luat = list(pa["modem_luat"])
    goc = {c["id"]: c for c in tb.get("cam", [])}
    S = {}
    for c in pa["cam"]:
        S[c["id"]] = {"tt": "cho", "ip": c["ip"], "ip_moi": c["ip_moi"], "kenh": c.get("kenh"), "hang": c.get("hang", ""), "pw": None, "vong": 1,
                      "http": int(goc.get(c["id"], {}).get("http") or 80), "can_them": "them_vao_dau_ghi" in c["viec"],
                      "rtsp_ngoai": c.get("rtsp_ngoai"), "len": False,
                      "dg": c.get("dau_ghi") or (dgp["id"] if dgp else None), "tay": bool(goc.get(c["id"], {}).get("tay"))}

    def mot_cam(s, ds_pw):
        """Đăng nhập → kích hoạt nếu cần → đặt IP. Lỗi thì ghi trạng thái, KHÔNG ném lỗi ra ngoài."""
        if s.get("tay"):      # cam hãng lạ nhập tay: không đăng nhập, không đổi gì
            s["tt"], s["pw"] = "ok", mk
            return
        try:
            st, pw = drv.cam_trang_thai(s["ip"], s["http"], u, ds_pw)
            if st == "chua_kich_hoat":
                if not drv.cam_kich_hoat(s["ip"], s["http"], mk, s["hang"]):
                    s["tt"] = "chua_kich_hoat"; return
                st, pw = drv.cam_trang_thai(s["ip"], s["http"], u, ds_pw)
            if st != "ok":
                s["tt"] = st; return
            s["pw"] = pw
            if s["ip"] != s["ip_moi"]:
                if not drv.cam_dat_ip(s["ip"], s["http"], u, pw, s["ip_moi"]):
                    s["tt"] = "loi_ip"; return
                s["ip"] = s["ip_moi"]
            s["tt"] = "ok"
        except Exception as e:
            s["tt"], s["loi"] = "loi", str(e)[:120]

    def luot_cam(ds, ds_pw):
        """Một lượt qua các cam `ds`: cam trùng IP đi lần lượt từng con (đổi IP con này xong con kế mới trả lời), nhóm khác nhau chạy song song 8."""
        nhom = {}
        for s in ds:
            nhom.setdefault(s["ip"], []).append(s)
        dang_o = {s["ip"] for s in S.values()}

        def chay_nhom(nh):
            ket = False
            for s in nh:
                if ket:
                    s["tt"] = "ket_ip"; continue        # con trước còn chiếm IP chung → vòng 2
                dich_ban = s["ip_moi"] != s["ip"] and s["ip_moi"] in dang_o and any(o is not s and o["ip"] == s["ip_moi"] for o in S.values())
                if dich_ban:
                    s["tt"] = "ket_ip"; continue        # IP đích còn cam khác đang đứng → vòng sau
                mot_cam(s, ds_pw)
                if s["tt"] != "ok" and len(nh) > 1 and s["ip"] != s["ip_moi"]:
                    ket = True
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(chay_nhom, nhom.values()))

    def vao_dau_ghi(ds):
        if not dgp:
            return
        for s in ds:
            if s["tt"] == "ok" and s["can_them"] and s["kenh"]:
                p_, t_ = DGP.get(s.get("dg"), dgp), DGT.get(s.get("dg"), dgt)
                try:
                    ok = drv.dg_them_kenh(p_["ip_moi"], int(t_.get("http") or 80), u, mk, s["kenh"], s["ip"], u, s["pw"], s["hang"])
                except Exception as e:
                    ok, s["loi"] = False, str(e)[:120]
                if ok:
                    s["can_them"] = False
                    if isinstance(ok, int) and not isinstance(ok, bool) and ok > 0:
                        s["kenh"] = ok      # 30/12: trình trả số kênh THẬT (kênh dự kiến đang có cam khác thì đầu ghi được thêm vào kênh trống khác)
                else:
                    s["tt"] = "chua_vao_dau_ghi"

    def kenh_co_hinh(p_, t_, k):
        """Nội bộ: hỏi thẳng đầu ghi trong mạng (trạng thái kênh + luồng hình của kênh)."""
        f = getattr(drv, "kenh_len_noi_bo", None)
        if f:
            return bool(f(p_["ip_moi"], int(t_.get("http") or 80), int(t_.get("rtsp") or 554), k, u, mk))
        return bool(drv.kenh_len(p_["ip_moi"], int(t_.get("rtsp") or 554), k, u, mk))

    def do_len(ds):
        for s in ds:
            if s["tt"] != "ok":
                s["len"] = False; continue
            if noi_bo:
                try:
                    if che_do == "qua_dau_ghi" and s["kenh"]:
                        s["len"] = kenh_co_hinh(DGP.get(s.get("dg"), dgp), DGT.get(s.get("dg"), dgt), s["kenh"])
                    else:
                        s["len"] = bool(drv.cam_len(s["ip"], 554, u, s["pw"]))
                except Exception:
                    s["len"] = False
                if s["len"]:      # chỉ ghi ✔ khi đã đọc lại thấy hình
                    log(f"   ✔ Cam {s['ip']}" + (f" → kênh {s['kenh']}: đầu ghi đang có hình" if s["kenh"] else ": có hình"))
                elif s["kenh"]:
                    log(f"   ⚠ Cam {s['ip']} đã vào kênh {s['kenh']} nhưng đầu ghi chưa có hình")
                continue
            try:
                if che_do == "qua_dau_ghi" and s["kenh"]:
                    s["len"] = bool(drv.kenh_len(dom, DGP.get(s.get("dg"), dgp)["rtsp_ngoai"], s["kenh"], u, mk))
                elif s["rtsp_ngoai"]:
                    s["len"] = bool(drv.cam_len(dom, s["rtsp_ngoai"], u, s["pw"]))
            except Exception:
                s["len"] = False

    # ---- Bước 3 · cam
    log(f"-- Bước 3/6 · Đăng nhập, kích hoạt, đặt IP {len(S)} cam")
    td(15, f"Đặt IP {len(S)} cam")
    cho = [s for s in S.values()]
    for _ in range(3):            # vài lượt để gỡ dần các cam "kẹt IP" (đích còn cam khác đứng)
        luot_cam(cho, [mk])
        cho = [s for s in S.values() if s["tt"] == "ket_ip"]
        if not cho:
            break
    log(f"   {sum(s['tt'] == 'ok' for s in S.values())}/{len(S)} cam xong; cam chưa được để vòng 2 (không dừng)")
    # ---- Bước 4 · đầu ghi + tên miền
    log("-- Bước 4/6 · Đầu ghi, tên miền")
    td(55, "Đầu ghi + tên miền")
    if dgp:
        try:
            kq["dau_ghi_ok"] = True
            for p_ in pa["dau_ghi"]:          # 2.21.0: 2–4 đầu ghi, mỗi đầu ghi đặt IP riêng
                if p_["ip_moi"] != p_["ip"]:
                    kq["dau_ghi_ok"] = bool(drv.dg_dat_ip(DGT[p_["id"]], u, mk, p_["ip_moi"])) and kq["dau_ghi_ok"]
        except Exception as e:
            kq["dau_ghi_ok"] = False; log(f"   ✖ Đặt IP đầu ghi: {str(e)[:100]}")
        vao_dau_ghi(S.values())

    def dat_ten_mien():
        if not dom:
            return
        try:
            if dgp:
                drv.dat_ddns("dau_ghi", dgp["ip_moi"], int(dgt.get("http") or 80), u, mk, dgt.get("hang", "hik"), dom, tk.get("ddns_u", ""), tk.get("ddns_p", ""))
            else:
                dau = next((s for s in S.values() if s["tt"] == "ok"), None)
                if dau:
                    drv.dat_ddns("cam", dau["ip"], dau["http"], u, dau["pw"], dau["hang"], dom, tk.get("ddns_u", ""), tk.get("ddns_p", ""))
        except Exception as e:
            log(f"   ✖ Đặt tên miền: {str(e)[:100]}")
    if noi_bo:
        log("-- Đọc lại đầu ghi: kênh nào có hình")
        td(75, "Kiểm hình trên đầu ghi")
        kq["ngoai_ok"] = True      # không có "từ ngoài" để kiểm; kết quả tính bằng hình đọc lại trên đầu ghi
    else:
        dat_ten_mien()
        # ---- Bước 5 · modem
        log(f"-- Bước 5/6 · Mở {len(luat)} cổng trên modem")
        td(70, "Mở cổng modem")
        try:
            kq["luat"] = int(drv.modem_mo(m, luat, log) or 0)
        except Exception as e:
            log(f"   ✖ Mở cổng modem: {str(e)[:100]}")
        # ---- Bước 6 · kiểm từ ngoài
        log("-- Bước 6/6 · Kiểm từ ngoài")
        td(80, "Kiểm từ ngoài")
        try:
            ng = drv.kiem_ngoai(dom, luat, log) or {}
            kq["ngoai_ok"] = bool(ng) and all(ng.values())
        except Exception:
            kq["ngoai_ok"] = False
    do_len(S.values())

    # ---- Vòng 2 (chạy ngầm): cam sai mật khẩu → thử mật khẩu khác đã biết; cam chưa thấy → quét lại; cam cắm sau → cấp IP + kênh kế tiếp
    du_kien = int(pa["tu_lam"].get("tim_thieu") or 0)
    ds_pw2 = [mk] + [p for p in (tk.get("mk_them") or []) if p and p != mk]
    for lan in range(v2_lan):
        ton = [s for s in S.values() if s["tt"] != "ok"]
        if not ton and du_kien <= 0:
            break
        kq["vong2"] = lan + 1
        td(85 + lan * 4, f"Vòng 2 · lượt {lan + 1}")
        ngu(v2_cho)
        moi = []
        if du_kien > 0:
            biet = {s["ip"] for s in S.values()} | {gw} | ({dgp["ip_moi"], dgp["ip"]} if dgp else set())
            try:
                tim = drv.quet_moi(biet, u, mk) or []
            except Exception:
                tim = []
            dung = {_duoi(s["ip_moi"]) for s in S.values()} | ({_duoi(dgp["ip_moi"])} if dgp else set()) | {_duoi(gw)}
            for c in tim:
                if c["id"] in S:
                    continue
                d = max(dung) + 1
                while d in dung or d > 254:
                    d = d + 1 if d < 254 else 20
                dung.add(d)
                kenh = None
                if che_do == "qua_dau_ghi":
                    k_max = max([s["kenh"] or 0 for s in S.values()] + [int(dgt.get("kenh_dung") or 0)])
                    kenh = k_max + 1 if k_max + 1 <= int(dgt.get("kenh_tong") or 0) else None
                s = {"tt": "cho", "ip": c["ip"], "ip_moi": f"{mang}.{d}", "kenh": kenh, "hang": c.get("hang", ""), "pw": None, "vong": 2,
                     "http": int(c.get("http") or 80), "can_them": bool(kenh), "rtsp_ngoai": None, "len": False}
                if che_do == "tung_cam" and not noi_bo:
                    # 2.22.0: cam này đã được mở cổng ở lượt cài trước (luật lưu trong phương án) → dùng lại đúng cổng + IP đó, không cấp bộ cổng mới
                    cu = {l["ten"]: l for l in luat if l.get("ten") in (f"cam_{c['id']}_web", f"cam_{c['id']}_rtsp")}
                    if len(cu) == 2:
                        them = [cu[f"cam_{c['id']}_web"], cu[f"cam_{c['id']}_rtsp"]]
                        s["ip_moi"] = them[0]["trong_ip"]; s["rtsp_ngoai"] = them[1]["ngoai"]
                        dung.add(_duoi(s["ip_moi"]))
                    else:
                        cg = _Cong([l["ngoai"] for l in luat])
                        w = cg.lay(WEB_NGOAI_DAU, range(WEB_NGOAI_DAU + 1, WEB_NGOAI_DAU + 400)); r = cg.lay(None, RTSP_NGOAI_DAU)
                        s["rtsp_ngoai"] = r
                        them = [{"ten": f"cam_{c['id']}_web", "ngoai": w, "trong_ip": s["ip_moi"], "trong_cong": s["http"]},
                                {"ten": f"cam_{c['id']}_rtsp", "ngoai": r, "trong_ip": s["ip_moi"], "trong_cong": int(c.get("rtsp") or 554)}]
                        luat += them
                    try:
                        drv.modem_mo(m, them, log)
                    except Exception:
                        pass
                S[c["id"]] = s; moi.append(s); du_kien -= 1
        for s in ton:
            s["vong"] = 2
        luot_cam(ton + moi, ds_pw2)
        vao_dau_ghi(ton + moi)
        if not dgp and dom and not noi_bo and not any(x["len"] for x in S.values()):
            dat_ten_mien()
        do_len(ton + moi)

    # ---- Tổng kết
    sau = int(tb.get("sau_dau_ghi") or 0)
    sau_len = 0
    if dgp and sau:
        da = {s["kenh"] for s in S.values() if s["kenh"]} | set((dgt.get("kenh_cua") or {}).values())
        ds_k = dgt.get("kenh_poe") or [k for k in range(1, int(dgt.get("kenh_dung") or 0) + 1) if k not in da][:sau]
        for k in ds_k:
            try:
                sau_len += 1 if (kenh_co_hinh(dgp, dgt, k) if noi_bo else drv.kenh_len(dom, dgp["rtsp_ngoai"], k, u, mk)) else 0
            except Exception:
                pass
    for i, s in S.items():
        kq["cam"][i] = {k: s[k] for k in ("tt", "ip", "kenh", "vong", "len")}
        kq["cam"][i]["dg"] = s.get("dg")
        if s.get("loi"):
            kq["cam"][i]["loi"] = s["loi"]
    kq["tong"] = sau + len(S)
    kq["len_hinh"] = sau_len + sum(1 for s in S.values() if s["len"])
    kq["chua_duoc"] = {i: s["tt"] for i, s in S.items() if s["tt"] != "ok"}
    kq["thieu"] = max(0, du_kien)
    kq["luat_them"] = [l for l in luat if l not in pa["modem_luat"]]      # cổng mở thêm ở vòng 2 (cam cắm sau) — dd_cai lưu vào phương án để "mở lại cổng" có đủ
    td(100, "Xong")
    log(f"✔ Xong: {kq['len_hinh']}/{kq['tong']} cam lên hình" + (f" · {len(kq['chua_duoc'])} cam chưa được" if kq["chua_duoc"] else ""))
    return kq


# ------------------------------------------------------------------ DỰ ÁN MỘT ĐỊA ĐIỂM — lưu riêng ở <GOC>/diadiem/, màn hình DiaDiemActivity gọi các hàm dd_*
import os, json
_TRINH = None         # bài thử gán trình giả vào đây


def _thu_muc():
    import camlink_core as K
    p = os.path.join(K.GOC, "diadiem")
    os.makedirs(p, exist_ok=True)
    return p


def _doc(ma):
    with open(os.path.join(_thu_muc(), ma + ".json"), encoding="utf-8") as fh:
        return json.load(fh)


def _ghi(ma, da):
    p = os.path.join(_thu_muc(), ma + ".json")
    with open(p + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(da, fh, ensure_ascii=False)
    os.replace(p + ".tmp", p)


def dd_ds():
    out = []
    for f in sorted(os.listdir(_thu_muc())):
        if f.endswith(".json"):
            try:
                da = _doc(f[:-5]); kq = da.get("kq") or {}
                e = da.get("loai") == "E"
                out.append({"ma": f[:-5], "ten": da.get("ten", ""), "loai": da.get("loai", "B"), "chuoi": da.get("chuoi", ""),
                            "len": int(kq.get("len_hinh") or 0), "tong": int(kq.get("tong") or 0),
                            "tom_tat": ("chỉ giám sát · " if e else "") + (f"{kq.get('len_hinh', 0)}/{kq.get('tong', 0)} cam lên" if kq.get("tong")
                                                                          else ("chưa kiểm" if e else "chưa cài"))})
            except Exception:
                pass
    return json.dumps(out, ensure_ascii=False)


def dd_tao(ten, loai, cam_pw, so_du_kien, domain="", ddns_u="", ddns_p="", cam_user="admin"):
    ma = re.sub(r"[^a-z0-9]+", "-", _khong_dau(ten).lower()).strip("-") or "dia-diem"
    goc, i = ma, 2
    while os.path.exists(os.path.join(_thu_muc(), ma + ".json")):
        ma = f"{goc}-{i}"; i += 1
    _ghi(ma, {"ten": ten.strip(), "loai": loai or "B", "so_du_kien": int(so_du_kien or 0),
              "tk": {"cam_user": cam_user or "admin", "cam_pw": cam_pw, "modem_user": "admin", "modem_pw": "", "domain": domain.strip(),
                     "ddns_u": ddns_u.strip(), "ddns_p": ddns_p, "mk_them": []}})
    return ma


def _khong_dau(s):
    import unicodedata
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def dd_dat(ma, khoa, gia_tri):
    """Sửa một ô tài khoản: modem_pw, modem_user, cam_pw, domain, ddns_u, ddns_p; khoa='mk_them' thì thêm vào danh sách mật khẩu thử ở vòng 2."""
    da = _doc(ma)
    if khoa == "chuoi":
        da["chuoi"] = str(gia_tri or "").strip()
    elif khoa == "noi_bo":      # 30/12: người dùng chốt "điểm này không ra Internet" (hoặc bỏ chốt) — lần quét kế lập phương án theo đó
        da["noi_bo_tay"] = str(gia_tri).strip().lower() in ("1", "true", "co")
    elif khoa == "mk_them":
        if gia_tri and gia_tri not in da["tk"]["mk_them"]:
            da["tk"]["mk_them"].append(gia_tri)
    else:
        da["tk"][khoa] = gia_tri
    _ghi(ma, da)
    return True


def _cb(x):
    """Hàm ghi nhật ký từ Android (đối tượng có .ghi) hoặc hàm Python."""
    if x is None:
        return lambda *_: None
    return getattr(x, "ghi", x)


def _mang_may(may_ip, gw, log):
    import camlink_dt as C
    C.LOG_CB = log
    if gw:
        C.GW = gw
    if may_ip:
        os.environ["CAMLINK_MAY"] = may_ip


def dd_quet(ma, may_ip="", gw="", log=None):
    """Quét mạng + lập phương án (CHỈ ĐỌC thiết bị). Trả JSON cho màn Phương án."""
    log = _cb(log)
    da = _doc(ma); tk = da["tk"]
    # 30/12: nội bộ = người dùng chốt, hoặc điện thoại không có cổng mạng nào (mạng chỉ có đầu ghi + switch). Có cổng mạng thì app KHÔNG tự đoán — giữ luồng cũ.
    noi_bo = bool(da.get("noi_bo_tay")) or not str(gw or "").strip()
    if _TRINH is not None and hasattr(_TRINH, "quet_gia"):
        noi_bo = bool(da.get("noi_bo_tay")) or bool(getattr(_TRINH, "khong_modem", False))      # bài thử: mạng giả tự khai có modem hay không
        tb = _TRINH.quet_gia()
    else:
        _mang_may(may_ip, gw, log)
        tb = quet_mang(tk["cam_user"], tk["cam_pw"], log, gw=gw or None, may=may_ip or None, noi_bo=noi_bo)
    pa = lap_phuong_an(tb, {"che_do": "qua_dau_ghi" if tb["dau_ghi"] else "tung_cam", "so_du_kien": da.get("so_du_kien"), "noi_bo": noi_bo})
    da["tb"], da["pa"], da["noi_bo"] = tb, pa, noi_bo
    da["loai"] = "B" if tb["dau_ghi"] else "C"
    _ghi(ma, da)
    return dd_phuong_an(ma)


def dd_phuong_an(ma):
    da = _doc(ma); tb, pa, tk = da.get("tb"), da.get("pa"), da["tk"]
    if not pa:
        return ""
    t, tl = pa["tom_tat"], pa["tu_lam"]
    so_cam = t["tim_thay"]
    noi_bo = bool(pa.get("noi_bo"))
    if noi_bo:
        dong = [["Khách xem", f"{t['xem_qua_dau_ghi']} cam qua đầu ghi, tại chỗ" if pa["che_do"] == "qua_dau_ghi" else f"{len(pa['cam'])} cam, xem tại chỗ"],
                ["IP tĩnh", t["khoi_ip"]],
                ["Ra Internet", "Không — app bỏ qua modem, địa chỉ xem từ xa và mở cổng"]]
    else:
        dong = [["Khách xem", f"{t['xem_qua_dau_ghi']} cam qua đầu ghi" if pa["che_do"] == "qua_dau_ghi" else f"{len(pa['cam'])} cam, mỗi cam một cổng"],
                ["IP tĩnh", t["khoi_ip"]],
                ["Tên miền", tk.get("domain") or "chưa nhập — kiểm bằng IP của điểm"],
                ["Mở trên modem", f"{t['cong_mo']} cổng"]]
    tu = []
    for nhan, k in (("Kích hoạt cam mới", "kich_hoat"), ("Đặt IP tĩnh", "doi_ip"), ("Thử lại cam sai mật khẩu (vòng 2)", "thu_lai_mk"), ("Tìm lại cam chưa thấy (vòng 2)", "tim_thieu")):
        if tl.get(k):
            tu.append([nhan, str(tl[k])])
    them = sum(1 for c in pa["cam"] if "them_vao_dau_ghi" in c["viec"])
    if them:
        tu.append(["Thêm cam vào kênh đầu ghi", str(them)])
    dg = tb["dau_ghi"][0] if tb["dau_ghi"] else None
    chi_tiet = ([f"Đầu ghi {dg.get('model', '')}: {pa['dau_ghi'][0]['ip']} → {pa['dau_ghi'][0]['ip_moi']} · web {pa['dau_ghi'][0]['http_ngoai']} · video {pa['dau_ghi'][0]['rtsp_ngoai']}"] if dg else [])
    if noi_bo and dg:
        chi_tiet = [f"Đầu ghi {dg.get('model', '')}: {pa['dau_ghi'][0]['ip_moi']} (giữ nguyên)"]
    for c in pa["cam"]:
        chi_tiet.append(f"Cam {c['ip']} → {c['ip_moi']}" + (f" · kênh {c['kenh']}" if c.get("kenh") else "") + (f" · web {c['http_ngoai']} · video {c['rtsp_ngoai']}" if c.get("mo_cong") else ""))
    return json.dumps({"tieu_de": f"Tìm thấy {so_cam}" + (f"/{da['so_du_kien']}" if da.get("so_du_kien") else "") + " cam",
                       "thiet_bi": (f"1 đầu ghi {dg.get('model', '')} ({dg['kenh_dung']}/{dg['kenh_tong']} kênh) · " if dg else "Không có đầu ghi · ")
                                   + f"{len(tb['cam'])} cam trên mạng {'nội bộ' if noi_bo else 'modem'}" + (f" · {tb['sau_dau_ghi']} cam sau đầu ghi" if tb["sau_dau_ghi"] else ""),
                       "dong": dong, "tu_lam": tu, "loi": pa["loi"], "chi_tiet": chi_tiet, "so_cam": so_cam, "noi_bo": noi_bo}, ensure_ascii=False)


def dd_cai(ma, may_ip="", gw="", log=None):
    """Chạy cài tự động. Trả JSON kết quả; dung = 'wifi' | 'modem' | None."""
    log = _cb(log)
    da = _doc(ma); tb, pa, tk = da["tb"], da["pa"], da["tk"]
    if _TRINH is not None:
        drv = _TRINH
    else:
        _mang_may(may_ip, gw or tb["modem"]["ip"], log)      # nội bộ: điện thoại không có cổng mạng → dùng dải mạng đã quét, không dùng cổng mạng cũ của lượt khác
        import camlink_dd_trinh
        drv = camlink_dd_trinh.TrinhThat(tb["modem"]["ip"], (tb["dau_ghi"][0].get("hang") if tb["dau_ghi"] else "hik"))
    nk = []

    def ghi(s):
        nk.append(s)
        log(s)
    kq = cai(tb, pa, tk, drv, ghi, tien_do=lambda pct, chu="": log(f"TIEN_DO {int(pct)}|{chu}"),
             **({"ngu": _TRINH.ngu, "v2_cho": 0} if _TRINH is not None and hasattr(_TRINH, "ngu") else {}))
    da = _doc(ma)
    co = {l["ngoai"] for l in da["pa"].get("modem_luat") or []}
    da["pa"]["modem_luat"] = list(da["pa"].get("modem_luat") or []) + [l for l in kq.pop("luat_them", []) if l["ngoai"] not in co]
    da["kq"], da["nhat_ky"] = kq, nk[-400:]
    da["host_ngoai"] = getattr(drv, "host_ngoai", "") or tk.get("domain", "")
    if kq.get("noi_bo"):      # xem tại chỗ: địa chỉ xem là chính đầu ghi trong mạng nội bộ
        da["host_ngoai"] = da["pa"]["dau_ghi"][0]["ip_moi"] if da["pa"]["dau_ghi"] else ""
    da["cai_luc"] = __import__("time").strftime("%d/%m/%Y %H:%M")
    _ghi(ma, da)
    return dd_ket_qua(ma)


def dd_ket_qua(ma):
    da = _doc(ma); kq = da.get("kq")
    if not kq:
        return ""
    ten = {"sai_mk": "sai mật khẩu", "khong_thay": "không thấy trên mạng", "chua_kich_hoat": "chưa kích hoạt được", "ket_ip": "kẹt IP trùng",
           "chua_vao_dau_ghi": "chưa thêm được vào đầu ghi", "loi_ip": "chưa đổi được IP", "loi": "lỗi khác", "cho": "chưa xử lý"}
    con = [f"Cam {kq['cam'][i]['ip']}: {ten.get(tt, tt)}" for i, tt in (kq.get("chua_duoc") or {}).items()]
    cho_xem = "trên đầu ghi" if kq.get("noi_bo") else "từ ngoài"
    khong_len = [f"Cam {c['ip']}" + (f" (kênh {c['kenh']})" if c.get("kenh") else "") + f": cài xong nhưng chưa thấy hình {cho_xem}"
                 for c in kq["cam"].values() if c["tt"] == "ok" and not c["len"]]
    return json.dumps({"dung": kq["dung"], "cau": kq["cau"], "len_hinh": kq["len_hinh"], "tong": kq["tong"], "chua_duoc": len(kq.get("chua_duoc") or {}),
                       "thieu": kq.get("thieu", 0), "con": con + khong_len, "vong2": kq.get("vong2", 0), "ngoai_ok": kq.get("ngoai_ok", False),
                       "luat": kq.get("luat", 0), "noi_bo": bool(kq.get("noi_bo"))}, ensure_ascii=False)


_LY_DO = {"sai_mk": "sai mật khẩu", "khong_thay": "không thấy trên mạng", "chua_kich_hoat": "chưa kích hoạt", "ket_ip": "kẹt IP trùng",
          "chua_vao_dau_ghi": "chưa thêm được vào đầu ghi", "loi_ip": "chưa đổi được IP", "loi": "lỗi khác", "cho": "chưa xử lý"}


_TEN_HANG = {"hik": "Hikvision", "dahua": "Dahua", "unv": "Uniview", "oryza": "Oryza", "onvif": "ONVIF"}


def dd_danh_sach_du_lieu(ma):
    """30/12 — danh sách bàn giao: mỗi cam / mỗi kênh một dòng (kênh, IP, hãng, model, số seri, MAC, trạng thái). KHÔNG chứa mật khẩu.
    Nguồn: lượt quét (model / seri / MAC đọc qua mạng), kết quả cài (IP sau khi cài, kênh thật), đầu ghi (model / seri cam sau cổng PoE — đầu ghi nào trả thì có)."""
    da = _doc(ma); tb, pa, kq = da.get("tb") or {}, da.get("pa") or {}, da.get("kq") or {}
    goc = {c["id"]: c for c in tb.get("cam") or []}
    ke = {c["id"]: c for c in pa.get("cam") or []}
    nhieu = len(tb.get("dau_ghi") or []) > 1
    ten_dg = {d["id"]: f"ĐG{i}" for i, d in enumerate(tb.get("dau_ghi") or [], 1)}
    dong, co_ip = [], set()
    for i in list(ke) + [x for x in (kq.get("cam") or {}) if x not in ke]:
        g, p, r = goc.get(i, {}), ke.get(i, {}), (kq.get("cam") or {}).get(i, {})
        tt = r.get("tt")
        if tt == "ok":
            trang = "có hình" if r.get("len") else "đã cài, chưa có hình"
        elif tt:
            trang = "chưa xong: " + _LY_DO.get(tt, tt)
        else:
            trang = "chưa cài" if g.get("trang_thai") in (None, "ok") else "chưa cài: " + _LY_DO.get(g.get("trang_thai"), str(g.get("trang_thai")))
        ip = r.get("ip") or p.get("ip") or g.get("ip", "")
        can_them = "them_vao_dau_ghi" in (p.get("viec") or [])
        kenh = (r.get("kenh") or p.get("kenh")) if (tt == "ok" or not can_them) else None      # chỉ ghi số kênh khi cam ĐANG nằm trong kênh đó (kênh dự kiến chưa thêm được thì để trống)
        co_ip.add(ip)
        dong.append({"kenh": (f"{ten_dg.get(r.get('dg') or p.get('dau_ghi'), '')} " if nhieu and kenh else "") + (str(kenh) if kenh else ""), "ip": ip, "hang": _TEN_HANG.get(g.get("hang", ""), g.get("hang", "")),
                     "model": g.get("model", ""), "serial": g.get("serial", ""), "mac": g.get("mac", ""), "trang_thai": trang, "_k": int(kenh or 9999)})
    for d in tb.get("dau_ghi") or []:      # cam cắm cổng PoE sau đầu ghi / kênh có sẵn mà app không thấy trên mạng
        for k in d.get("kenh_ct") or []:
            if k.get("ip") and k["ip"] not in co_ip:
                dong.append({"kenh": (f"{ten_dg.get(d['id'], '')} " if nhieu else "") + str(k["kenh"]), "ip": k["ip"], "hang": "", "model": k.get("model", ""),
                             "serial": k.get("serial", ""), "mac": k.get("mac", ""), "trang_thai": "có sẵn trong đầu ghi (app không đổi gì)", "_k": int(k["kenh"])})
    dong.sort(key=lambda x: (x["_k"], x["ip"]))
    dg = [f"Đầu ghi {_TEN_HANG.get(d.get('hang', ''), '')} {d.get('model', '')} · {next((p['ip_moi'] for p in pa.get('dau_ghi') or [] if p['id'] == d['id']), d['ip'])} · {d.get('kenh_tong', 0)} kênh" for d in tb.get("dau_ghi") or []]
    return {"du_an": da.get("ten", ""), "lap_luc": __import__("time").strftime("%d/%m/%Y %H:%M"), "cai_luc": da.get("cai_luc", ""), "dau_ghi": dg,
            "cot": ["STT", "Kênh", "IP", "Hãng", "Model", "Số seri", "MAC", "Trạng thái"],
            "dong": [[n, x["kenh"], x["ip"], x["hang"], x["model"], x["serial"], x["mac"], x["trang_thai"]] for n, x in enumerate(dong, 1)]}


def dd_danh_sach(ma):
    """Xuất danh sách bàn giao ra Excel, trả đường dẫn file."""
    import openpyxl
    from openpyxl.styles import Font, Alignment, PatternFill
    m = dd_danh_sach_du_lieu(ma)
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Danh sach cam"
    ws.append([f"DANH SÁCH CAMERA — {m['du_an']}"]); ws["A1"].font = Font(bold=True, size=14)
    ws.append([f"Lập lúc {m['lap_luc']}" + (f" · cài lúc {m['cai_luc']}" if m["cai_luc"] else "") + " · Thực hiện bằng app CamLink"])
    for d in m["dau_ghi"]:
        ws.append([d])
    ws.append([])
    ws.append(m["cot"])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True); c.fill = PatternFill("solid", fgColor="DDE5EE"); c.alignment = Alignment(horizontal="center")
    for r in m["dong"]:
        ws.append(r)
    for cot, rong in zip("ABCDEFGH", (6, 9, 16, 10, 24, 22, 20, 34)):
        ws.column_dimensions[cot].width = rong
    kq_dir = os.path.join(os.path.dirname(_thu_muc().rstrip("/")), "ketqua")
    os.makedirs(kq_dir, exist_ok=True)
    f = os.path.join(kq_dir, f"camlink_danhsach_{ma}.xlsx")
    wb.save(f)
    return f


def dd_giam_sat(ma):
    """Kết quả theo đúng dạng màn Giám sát (GiamSatActivity) đọc: mỗi 16 kênh là một nhóm."""
    da = _doc(ma); kq, pa, tb, tk = da.get("kq") or {}, da["pa"], da["tb"], da["tk"]
    h = da.get("host_ngoai") or tk.get("domain") or ""
    u, mk = tk["cam_user"], tk["cam_pw"]
    from urllib.parse import quote
    tkq = f"{quote(u, safe='')}:{quote(mk, safe='')}@"
    cams = []
    if pa["che_do"] == "qua_dau_ghi":
        nhieu = len(pa["dau_ghi"]) > 1
        dgt_theo = {d["id"]: d for d in tb["dau_ghi"]}
        so = 0
        for n, dgp in enumerate(pa["dau_ghi"], 1):          # 2.21.0: lưới theo kênh của TỪNG đầu ghi
            dgt = dgt_theo.get(dgp["id"], tb["dau_ghi"][0])
            len_theo_kenh = {c["kenh"]: c["len"] for c in (kq.get("cam") or {}).values()
                             if c.get("kenh") and (c.get("dg") or pa["dau_ghi"][0]["id"]) == dgp["id"]}
            tong_kenh = max([int(dgt.get("kenh_dung") or 0)] + list(len_theo_kenh))
            dahua = dgt.get("hang") == "dahua"
            for k in range(1, tong_kenh + 1):
                duong = (lambda s_, k=k: f"/cam/realmonitor?channel={k}&subtype={s_}") if dahua else (lambda s_, k=k: f"/Streaming/Channels/{k}0{s_ + 1}")
                so += 1
                cams.append({"so": so, "nhan": (f"ĐG{n} · " if nhieu else "") + f"Kênh {k}", "muc": "xanh" if len_theo_kenh.get(k, True) else "do",
                             "http": dgp["http_ngoai"], "live": f"rtsp://{tkq}{h}:{dgp['rtsp_ngoai']}{duong(0)}",
                             "live_phu": f"rtsp://{tkq}{h}:{dgp['rtsp_ngoai']}{duong(1)}"})
    else:
        for i, c in enumerate(pa["cam"], 1):
            s = (kq.get("cam") or {}).get(c["id"], {})
            if da.get("noi_bo"):      # 30/12: xem tại chỗ → thẳng IP cam trong mạng nội bộ
                cams.append({"so": i, "nhan": f"Cam {i}", "muc": "xanh" if s.get("len") else "do", "http": 80,
                             "live": f"rtsp://{tkq}{s.get('ip') or c['ip_moi']}:554/", "live_phu": ""})
                continue
            cams.append({"so": i, "nhan": f"Cam {i}", "muc": "xanh" if s.get("len") else "do", "http": c["http_ngoai"],
                         "live": f"rtsp://{tkq}{h}:{c['rtsp_ngoai']}/", "live_phu": ""})
    diem = []
    for i in range(0, len(cams), 16):
        nh = cams[i:i + 16]
        diem.append({"stt": str(i // 16 + 1), "so_hien": str(i // 16 + 1), "ten": f"{nh[0]['nhan']}–{nh[-1]['so']}", "domain": h,
                     "muc": "xanh" if all(c["muc"] == "xanh" for c in nh) else "vang", "cam": nh})
    return json.dumps({"du_an": da["ten"], "luc": "", "diem": diem, "so_diem_tm": len(diem)}, ensure_ascii=False)


# ------------------------------------------------------------------ 2.21.0 — loại E (chỉ giám sát), chuỗi chi nhánh, thay modem, hồ sơ theo kênh, cam nhập tay
_RTSP = None          # bài thử gán hàm giả (host, port, đường, user, pw) → (mã, …)


def dd_tao_giam_sat(ten, domain, cam_user, cam_pw, kieu, http, rtsp, so, hang=""):
    """Loại E — hệ có sẵn, app KHÔNG cài gì: chỉ nhập tên miền + cổng để có lưới Giám sát. kieu: "dau_ghi" (so = số kênh) | "cam_le" (so = số cam)."""
    ma = dd_tao(ten, "E", cam_pw, int(so or 0), domain, "", "", cam_user or "admin")
    da = _doc(ma)
    http, rtsp, so = int(http or 80), int(rtsp or 554), max(1, int(so or 1))
    if kieu == "dau_ghi":
        da["tb"] = {"modem": {}, "sau_dau_ghi": so, "cam": [], "dau_ghi": [{"id": "dg", "hang": hang or "hik", "kenh_dung": so, "kenh_tong": so}]}
        da["pa"] = {"che_do": "qua_dau_ghi", "cam": [], "modem_luat": [], "dau_ghi": [{"id": "dg", "http_ngoai": http, "rtsp_ngoai": rtsp}]}
    else:
        ds_r = [rtsp] + [5540 + i for i in range(1, so)] if rtsp == 554 else [rtsp + i for i in range(so)]
        da["tb"] = {"modem": {}, "sau_dau_ghi": 0, "dau_ghi": [], "cam": []}
        da["pa"] = {"che_do": "tung_cam", "dau_ghi": [], "modem_luat": [],
                    "cam": [{"id": f"c{i + 1}", "ip": "", "http_ngoai": http + i, "rtsp_ngoai": ds_r[i], "kenh": None} for i in range(so)]}
    da["host_ngoai"] = domain.strip()
    _ghi(ma, da)
    return ma


def dd_kiem_giam_sat(ma, log=None):
    """Đo lại từng kênh / cam từ ngoài (RTSP DESCRIBE, chỉ đọc) rồi lưu kết quả để lưới Giám sát và hồ sơ dùng. Trả JSON {len_hinh, tong}."""
    from urllib.parse import urlsplit, unquote
    da = _doc(ma); pa, tk = da["pa"], da["tk"]
    hoi = _RTSP
    if hoi is None:
        import camlink_tuxa
        hoi = camlink_tuxa.rtsp_describe
    gs = json.loads(dd_giam_sat(ma))
    cams, i = {}, 0
    thu_tu = []
    if pa["che_do"] == "qua_dau_ghi":
        tb_dg = {d["id"]: d for d in da["tb"]["dau_ghi"]}
        cu = {(c.get("dg") or pa["dau_ghi"][0]["id"], c["kenh"]) for c in ((da.get("kq") or {}).get("cam") or {}).values() if c.get("kenh")}
        for d in pa["dau_ghi"]:
            n = max([int(tb_dg.get(d["id"], {}).get("kenh_dung") or 0)] + [k for g, k in cu if g == d["id"]])
            thu_tu += [(d["id"], k) for k in range(1, n + 1)]
    for diem in gs["diem"]:
        for c in diem["cam"]:
            u = urlsplit(c["live"])
            try:
                len_ = hoi(u.hostname, u.port or 554, u.path + (("?" + u.query) if u.query else ""), unquote(u.username or ""), unquote(u.password or ""))[0] == 200
            except Exception:
                len_ = False
            if pa["che_do"] == "qua_dau_ghi":
                g, k = thu_tu[i]
                cams[f"{g}_{k}"] = {"tt": "ok", "ip": "", "kenh": k, "dg": g, "vong": 1, "len": len_}
            else:
                cams[pa["cam"][i]["id"]] = {"tt": "ok", "ip": pa["cam"][i].get("ip", ""), "kenh": None, "dg": None, "vong": 1, "len": len_}
            i += 1
    kq = dict(da.get("kq") or {"dung": None, "cau": "", "vong2": 0, "luat": 0, "ngoai_ok": True, "chua_duoc": {}, "thieu": 0})
    kq.update(cam=cams, tong=len(cams), len_hinh=sum(1 for c in cams.values() if c["len"]))
    da["kq"] = kq
    da["kiem_luc"] = __import__("time").strftime("%d/%m/%Y %H:%M")
    _ghi(ma, da)
    return json.dumps({"len_hinh": kq["len_hinh"], "tong": kq["tong"]}, ensure_ascii=False)


def dd_chuoi():
    """Loại D — chuỗi chi nhánh: gom các địa điểm theo tên chuỗi. Địa điểm không thuộc chuỗi nào nằm ở nhóm tên rỗng, xếp cuối."""
    nhom = {}
    for x in json.loads(dd_ds()):
        nhom.setdefault(x.get("chuoi") or "", []).append(x)
    out = [{"ten": t, "so_dia_diem": len(ds), "len": sum(x["len"] for x in ds), "tong": sum(x["tong"] for x in ds), "dia_diem": ds}
           for t, ds in sorted(nhom.items(), key=lambda kv: (kv[0] == "", kv[0]))]
    return json.dumps(out, ensure_ascii=False)


def dd_them_cam_tay(ma, ip, http, rtsp):
    """Cam hãng lạ không có ONVIF: thợ nhập IP + cổng web + cổng hình. App không vào cam, chỉ mở cổng modem và kiểm từ ngoài. Lập lại phương án."""
    da = _doc(ma)
    tb = da.setdefault("tb", {"modem": {"ip": ".".join(ip.split(".")[:3]) + ".1", "dhcp": None}, "dau_ghi": [], "cam": [], "sau_dau_ghi": 0, "cong_ngoai_dang_dung": []})
    ip = ip.strip()
    if not re.match(r"^\d+\.\d+\.\d+\.\d+$", ip):
        raise ValueError("IP cam không đúng dạng, vd 192.168.1.50")
    tb["cam"] = [c for c in tb["cam"] if c["ip"] != ip]
    tb["cam"].append({"id": "tay_" + ip.replace(".", "_"), "ip": ip, "http": int(http or 80), "rtsp": int(rtsp or 554), "hang": "tay", "trang_thai": "tay", "tay": True, "tinh": True})
    da["pa"] = lap_phuong_an(tb, {"so_du_kien": da.get("so_du_kien", 0), "noi_bo": bool(da.get("noi_bo"))})
    _ghi(ma, da)
    return dd_phuong_an(ma)


def dd_mo_lai_cong(ma, may_ip="", gw="", log=None):
    """Nhà mạng thay modem: mở lại TOÀN BỘ cổng theo phương án đã lưu trên modem mới. Không đụng cam / đầu ghi.
    Trả JSON {"dung": None|"wifi"|"modem", "cau", "mo", "ngoai_ok"}."""
    log = _cb(log)
    da = _doc(ma); tb, pa, tk = da["tb"], da["pa"], da["tk"]
    luat = list(pa.get("modem_luat") or [])
    if not luat:
        return json.dumps({"dung": None, "cau": "Dự án này chưa có cổng nào cần mở.", "mo": 0, "ngoai_ok": False}, ensure_ascii=False)
    if _TRINH is not None:
        drv = _TRINH
    else:
        _mang_may(may_ip, gw, log)
        import camlink_dd_trinh
        drv = camlink_dd_trinh.TrinhThat(tb["modem"]["ip"], (tb["dau_ghi"][0].get("hang") if tb["dau_ghi"] else "hik"))
    g = tb["modem"]["ip"]
    if not drv.wifi_ok(g):
        return json.dumps({"dung": "wifi", "cau": "Điện thoại chưa vào WiFi của điểm này (không thấy modem)", "mo": 0, "ngoai_ok": False}, ensure_ascii=False)
    m, cau = drv.modem_vao(g, tk.get("modem_user") or "admin", tk.get("modem_pw") or "", log)
    if m is None:
        return json.dumps({"dung": "modem", "cau": cau or "Không vào được modem mới — nhập user / mật khẩu của modem mới", "mo": 0, "ngoai_ok": False}, ensure_ascii=False)
    mo = int(drv.modem_mo(m, luat, log) or 0)
    try:
        ng = drv.kiem_ngoai(tk.get("domain") or "", luat, log) or {}
    except Exception:
        ng = {}
    ok = bool(ng) and all(ng.values())
    cau = (f"Đã mở lại {mo} cổng trên modem mới, kiểm từ ngoài đạt đủ." if ok
           else f"Đã gửi {mo} cổng lên modem mới nhưng từ ngoài chưa vào đủ: " + ", ".join(str(p) for p, v in ng.items() if not v) + " — chờ vài phút rồi bấm lại.")
    log(("✔ " if ok else "⚠ ") + cau)
    return json.dumps({"dung": None, "cau": cau, "mo": mo, "ngoai_ok": ok}, ensure_ascii=False)


def dd_ho_so_du_lieu(ma):
    """Dữ liệu hồ sơ theo kênh / theo cam của một địa điểm — KHÔNG chứa mật khẩu (hồ sơ là thứ đưa ra ngoài)."""
    da = _doc(ma); pa, tb, tk = da["pa"], da["tb"], da["tk"]
    h = da.get("host_ngoai") or tk.get("domain") or ""
    gs = json.loads(dd_giam_sat(ma))
    co_kq = bool((da.get("kq") or {}).get("cam"))
    dong = []
    for diem in gs["diem"]:
        for c in diem["cam"]:
            tt = ("đang lên" if c["muc"] == "xanh" else "chưa lên") if co_kq else "chưa kiểm"
            cong_hinh = re.search(r":(\d+)/", c["live"].split("@", 1)[-1])
            dong.append([c["nhan"], f"http://{h}:{c['http']}" if h else f"cổng {c['http']}", cong_hinh.group(1) if cong_hinh else "", tt])
    dg = [f"Đầu ghi {i}: web {d['http_ngoai']} · hình {d['rtsp_ngoai']}" for i, d in enumerate(pa["dau_ghi"], 1)]
    return {"tieu_de": "HỒ SƠ HỆ THỐNG CAMERA HIỆN TẠI", "du_an": da.get("ten", ""), "chuoi": da.get("chuoi", ""), "ten_mien": h,
            "lap_luc": __import__("time").strftime("%d/%m/%Y %H:%M"), "kiem_luc": da.get("kiem_luc", ""), "dau_ghi": dg,
            "cot": ["Kênh / cam", "Trang web", "Cổng hình (RTSP)", "Trạng thái"], "dong": dong,
            "ghi_chu": "Tài khoản xem do chủ hệ thống cấp, không in trong hồ sơ này.", "thuc_hien": "Thực hiện bằng app CamLink"}


def dd_ho_so(ma):
    """Vẽ PDF hồ sơ theo kênh, trả đường dẫn file."""
    import camlink_theodoi as TD
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    m = dd_ho_so_du_lieu(ma)
    thuong, dam = TD._font()
    P = lambda t, co=10, f=thuong, mau=colors.black, giua=0: Paragraph(str(t).replace("&", "&amp;").replace("<", "&lt;"),
                                                                    ParagraphStyle("x", fontName=f, fontSize=co, leading=co * 1.35, textColor=mau, alignment=giua))
    MO, VIEN = colors.HexColor("#5B6776"), colors.HexColor("#C9D1DA")
    e = [P(m["tieu_de"], 16, dam, giua=1), Spacer(1, 2 * mm), P(m["du_an"] + (f" — {m['chuoi']}" if m["chuoi"] else ""), 13, dam, giua=1), Spacer(1, 1.5 * mm),
         P(m["thuc_hien"], 12, dam, colors.HexColor("#0B6BCB"), 1), Spacer(1, 2 * mm),
         P(f"Lập lúc {m['lap_luc']}" + (f"   ·   Lượt kiểm gần nhất: {m['kiem_luc']}" if m["kiem_luc"] else ""), 9.5, mau=MO, giua=1), Spacer(1, 4 * mm)]
    if m["ten_mien"]:
        e.append(P(f"Tên miền: {m['ten_mien']}", 11, dam))
    e += [P(x, 10) for x in m["dau_ghi"]] + [Spacer(1, 3 * mm)]
    xanh, do = colors.HexColor("#067647"), colors.HexColor("#B42318")
    bang = [[P(c, 9.5, dam) for c in m["cot"]]] + [[P(r[0], 9.5), P(r[1], 9), P(r[2], 9.5), P(r[3], 9.5, dam, xanh if r[3] == "đang lên" else (do if r[3] == "chưa lên" else MO))]
                                                   for r in m["dong"]]
    t = Table(bang, colWidths=[38 * mm, 78 * mm, 30 * mm, 28 * mm], repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, VIEN), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF1F4")),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    e += [t, Spacer(1, 4 * mm), P(m["ghi_chu"], 9, mau=MO)]
    kq_dir = os.path.join(os.path.dirname(_thu_muc().rstrip("/")), "ketqua")      # thư mục app được phép chia sẻ file ra ngoài
    os.makedirs(kq_dir, exist_ok=True)
    f = os.path.join(kq_dir, f"camlink_hoso_{ma}.pdf")
    SimpleDocTemplate(f, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=14 * mm, title=m["tieu_de"]).build(e)
    return f
