# -*- coding: utf-8 -*-
"""Cầu nối giữa giao diện Android và lõi camlink_dt.py — hỗ trợ nhiều dự án.

Mỗi file khảo sát Excel = 1 dự án, lưu riêng ở <app>/duan/<mã>.json:
  {"ten": tên dự án, "diem": {stt: {...}}, "toa_do": {stt: [lat, lng]}, "da_xong": {stt: "dd/mm hh:mm"}}
User/pass cam + modem dùng chung cho mọi dự án (camlink_caidat.json).
GPS tìm điểm gần nhất trên TẤT CẢ dự án → tự chọn đúng dự án + điểm.
"""
import threading
import json, os, re, time, unicodedata
import camlink_dt as C

import camlink_phien_ban as PB
from camlink_phien_ban import PHIEN_BAN as PHIEN_BAN_LOI  # phiên bản lõi ở camlink_phien_ban.py
KENH_CAP_NHAT = "https://raw.githubusercontent.com/hoangvhuan-hh/Camlink/apk/loi"   # kênh cập nhật (đổi được bằng gói zip, không cần APK)   # phiên bản phần logic Python (cập nhật đè được, vài trăm KB)

GOC = None


def _cb(x):
    """Nhận hàm ghi nhật ký từ Android (đối tượng có .ghi) hoặc hàm Python; None → bỏ qua."""
    if x is None:
        return lambda *_: None
    return getattr(x, "ghi", x)


def _thu_muc_du_an():
    return os.path.join(GOC, "duan")


def khoi_tao(thu_muc):
    import camlink_litemark as L
    L.khoi_tao(thu_muc)
    import camlink_theodoi as TD
    TD.khoi_tao(thu_muc)
    TD.KHI_BAO = _theodoi_bao_lm
    import camlink_chandoan as CD
    CD.khoi_tao(thu_muc)
    import camlink_quantri as QT
    QT.khoi_tao(thu_muc)
    global GOC
    GOC = thu_muc
    os.makedirs(os.path.join(GOC, "ketqua"), exist_ok=True)
    os.makedirs(_thu_muc_du_an(), exist_ok=True)
    C.thu_muc_ra = lambda: os.path.join(GOC, "ketqua")
    _chuyen_du_lieu_cu()


def _chuyen_du_lieu_cu():
    """Bản 1.0 chỉ có 1 dự án (diem.json) → chuyển thành dự án riêng, không mất gì."""
    cu = os.path.join(GOC, "diem.json")
    if not os.path.exists(cu) or _cac_du_an():
        return
    try:
        with open(cu, encoding="utf-8") as f:
            diem = json.load(f)
    except (OSError, ValueError):
        return
    cd = C.doc_cai_dat()
    _ghi_du_an("du-an-1", {"ten": "Dự án 1", "diem": diem, "toa_do": cd.get("toa_do", {}),
                           "da_xong": cd.get("da_xong", {})})


def _ma(ten):
    s = unicodedata.normalize("NFD", ten.lower()).replace("đ", "d")
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40] or "du-an"


def _ten_tu_file(ten_file):
    t = os.path.splitext(os.path.basename(ten_file or "Dự án"))[0]
    t = re.sub(r"^(ks|khao[ _-]?sat)[ _-]*", "", t, flags=re.I)
    t = re.sub(r"[_]+", " ", t).strip()
    t = re.sub(r"\s*[\(\[]\d+[\)\]]$|\s*-\s*(copy|bản sao)(\s*\d+)?$", "", t, flags=re.I).strip()  # "(1)", "(2)", "- Copy" do tải trùng
    return t or "Dự án"


def _cac_du_an():
    out = {}
    for f in sorted(os.listdir(_thu_muc_du_an())):
        if f.endswith(".json"):
            try:
                with open(os.path.join(_thu_muc_du_an(), f), encoding="utf-8") as fh:
                    out[f[:-5]] = json.load(fh)
            except (OSError, ValueError):
                pass
    return out


# ---- 2.32.2: GHI DỮ LIỆU DỰ ÁN AN TOÀN. Trước đây ai đọc file trước rồi ghi sau cùng thì đè mất phần người khác vừa thêm
# (lượt cài đọc lúc bắt đầu, vài phút sau ghi lại cả file → tên miền thêm giữa chừng biến mất).
_KHOA_DA = threading.RLock()
_THIEU = object()


class _DuAn(dict):
    """Dự án đọc từ máy, nhớ kèm bản lúc đọc để khi ghi biết CHÍNH MÌNH đã đổi gì."""
    luc_doc = None


def _ma_that(ma):
    """Trang chủ gộp / đổi tên file dự án theo tên dự án (ds_du_an) trong khi màn khác còn giữ mã cũ → mã cũ dẫn tới file mới."""
    d = _thu_muc_du_an()
    if os.path.exists(os.path.join(d, ma + ".json")) or not os.path.exists(os.path.join(d, ma + ".json.cu")):
        return ma
    try:
        with open(os.path.join(d, ma + ".json.cu"), encoding="utf-8") as f:
            moi = _ma(_ten_tu_file(json.load(f).get("ten", "") + ".xlsx"))
        return moi if os.path.exists(os.path.join(d, moi + ".json")) else ma
    except (OSError, ValueError):
        return ma


def _doc_du_an(ma):
    ma = _ma_that(ma)
    with _KHOA_DA, open(os.path.join(_thu_muc_du_an(), ma + ".json"), encoding="utf-8") as f:
        tho = f.read()
    da = _DuAn(json.loads(tho))
    da.luc_doc = tho
    _so_cam_theo_ho_so(da)
    return da


def _tron(g, m, d, duong=()):
    """Trộn 3 bên: g = lúc đọc, m = bản của mình, d = trên máy bây giờ. Ai đổi phần nào giữ phần đó; cùng đổi một chỗ thì người ghi sau."""
    if d is _THIEU:
        return _THIEU if m == g else m
    if m is _THIEU:
        return _THIEU if d == g else d
    if m == g:
        return d
    if d == g or m == d:
        return m
    if isinstance(m, dict) and isinstance(d, dict):
        g = g if isinstance(g, dict) else {}
        ra = {}
        for k in list(d) + [k for k in m if k not in d]:
            v = _tron(g.get(k, _THIEU), m.get(k, _THIEU), d.get(k, _THIEU), duong + (k,))
            if v is not _THIEU:
                ra[k] = v
        if len(duong) == 2 and duong[0] == "diem":      # tên miền + user + pass là MỘT bộ: không lấy tên miền bên này với mật khẩu bên kia
            bo = ("domain", "u", "p", "dom_nguon")
            nguon = m if any(m.get(k) != g.get(k) for k in bo[:3]) else d
            for k in bo:
                if k in nguon:
                    ra[k] = nguon[k]
                else:
                    ra.pop(k, None)
        return ra
    if duong == ("kho_ddns",) and isinstance(m, list) and isinstance(d, list):
        ten = lambda x: str((x or {}).get("domain") or "").lower()
        gt, mt = {ten(x): x for x in (g if isinstance(g, list) else [])}, {ten(x): x for x in m}
        ra = [_tron(gt.get(ten(x), {}), mt[ten(x)], x, duong + (0,)) if ten(x) in mt else x for x in d]
        co = {ten(x) for x in d}
        return ra + [x for x in m if ten(x) not in co]
    return m


def _giu_ten_mien(cu, moi):
    """Tên miền đã có trên máy thì KHÔNG BAO GIỜ mất: điểm không dùng nữa thì về danh sách kèm user/pass."""
    def tat(da):
        out = {}
        for s, x in list((da.get("diem") or {}).items()) + [("", k) for k in da.get("kho_ddns") or []]:
            dm = str((x or {}).get("domain") or "").strip().lower()
            if dm:
                o = out.setdefault(dm, {"u": "", "p": "", "x": x})
                if x.get("u") and not o["u"]:
                    o["u"], o["p"] = x.get("u", ""), x.get("p", "")
        return out
    a, b = tat(cu), tat(moi)
    for dm, o in a.items():
        if dm not in b:
            kho = moi.setdefault("kho_ddns", [])
            kho.append({"no": str(len(kho) + 1), "ma": str(o["x"].get("ma") or ""), "ten": o["x"].get("ten", "") if "no" in o["x"] else dm.split(".")[0].replace("-", " "), "domain": dm, "u": o["u"], "p": o["p"],
                        "so": 0, "bs": 0, "map": o["x"].get("map", "") if "no" in o["x"] else "", "toa_do": o["x"].get("toa_do"), "dung": "", "nguon": f"app giữ lại {time.strftime('%d/%m %H:%M')}"})
        elif o["u"] and not b[dm]["u"]:      # còn tên miền mà mất user/pass → trả lại
            for x in [*(moi.get("diem") or {}).values(), *(moi.get("kho_ddns") or [])]:
                if str(x.get("domain") or "").strip().lower() == dm and not x.get("u"):
                    x["u"], x["p"] = o["u"], o["p"]


def _cot_loi(da):
    return ({s: [d.get(k) for k in ("ten", "domain", "u", "p", "lm_stt")] for s, d in (da.get("diem") or {}).items()}, da.get("toa_do"),
            sorted([str(k.get("domain")), str(k.get("u")), str(k.get("p"))] for k in da.get("kho_ddns") or []))


SAO_LUU_TOI_DA = 40


def _sao_luu(ma, tho):
    tm = os.path.join(GOC, "sao_luu", ma)
    os.makedirs(tm, exist_ok=True)
    goc = time.strftime("%Y%m%d_%H%M%S")
    i, f = 0, os.path.join(tm, goc + "_000.json")
    while os.path.exists(f):
        i += 1
        f = os.path.join(tm, f"{goc}_{i:03d}.json")
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(tho)
    for x in sorted(os.listdir(tm))[:-SAO_LUU_TOI_DA]:
        os.remove(os.path.join(tm, x))


def _so_cam_theo_ho_so(da):
    """Số cam của điểm không được ÍT hơn số cam app đã tự tay cài tại điểm đó (hồ sơ lúc cài). Dự án lấy từ ghim LiteMark ghi "0 cam"
    → lưới Giám sát chỉ vẽ 1 ô dù điểm có 2 cam. Chỉ nâng lên, không giảm; giá trị gốc của file giữ ở "goc"."""
    try:
        for stt, hs in (da.get("ho_so") or {}).items():
            d = (da.get("diem") or {}).get(stt)
            n = len((hs or {}).get("cam") or [])
            if d is None or n <= int(d.get("so") or 0):
                continue
            if d.get("so_tay") or any(str(h.get("ly_do", "")).startswith("Người dùng xác nhận") for h in d.get("hieu_chinh") or []):
                continue      # 18/12 TT36: người dùng đã chốt số cam thì hồ sơ lượt cài (kể cả lượt hỏng) không được nâng lại
            cu = int(d.get("so") or 0)
            d.setdefault("goc", {"so": d.get("so"), "bs": d.get("bs")})
            d["so"], d["so_thuc"] = n, n
            ds = d.setdefault("hieu_chinh", [])
            if not any(h.get("ly_do") == "theo hồ sơ lúc cài tại chỗ" and h.get("moi") == n for h in ds):
                ds.append({"luc": str((hs or {}).get("luc", "")), "ly_do": "theo hồ sơ lúc cài tại chỗ", "cu": cu, "moi": n})
    except Exception:
        pass


def _ghi_du_an(ma, da):
    """Chỗ ghi file dự án DUY NHẤT: khoá · trộn với phần người khác vừa ghi · không để mất tên miền · sao lưu · ghi tạm rồi thay nguyên khối."""
    ma = _ma_that(ma)
    f = os.path.join(_thu_muc_du_an(), ma + ".json")
    with _KHOA_DA:
        tho = None
        try:
            with open(f, encoding="utf-8") as fh:
                tho = fh.read()
            tren_may = json.loads(tho)
        except FileNotFoundError:
            tren_may = None
        except (OSError, ValueError):      # file đang hỏng: cất lại, không vứt
            tren_may = None
            if tho:
                _sao_luu(ma, tho)
        ra = da
        if tren_may is not None:
            goc = getattr(da, "luc_doc", None)
            if goc is not None and goc != tho:
                ra = _tron(json.loads(goc), dict(da), tren_may)
            _giu_ten_mien(tren_may, ra)
            if ra is not da or ra.get("kho_ddns"):
                _dong_bo_kho(ra)
            if _cot_loi(tren_may) != _cot_loi(ra):
                _sao_luu(ma, tho)
        moi = json.dumps(ra, ensure_ascii=False)
        with open(f + ".tmp", "w", encoding="utf-8") as fh:
            fh.write(moi)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(f + ".tmp", f)
        if isinstance(da, _DuAn):      # người gọi ghi tiếp lần nữa thì tính từ bản này
            if ra is not da:
                da.clear()
                da.update(ra)
            da.luc_doc = moi


def _chuan(s):
    return re.sub(r"\s+", " ", str(s or "")).strip().lower()


def nhap_excel(duong_dan, ten_file, log):
    """Đọc file khảo sát (cột No, Tên, link bản đồ, Camera, Camera BS, Domain, USER, PW) thành 1 dự án.
    Nhập lại file cùng tên = cập nhật dự án đó (giữ dấu điểm đã xong)."""
    import openpyxl
    log = _cb(log)
    C.LOG_CB = log
    wb = openpyxl.load_workbook(duong_dan, data_only=True)
    for ws in wb.worksheets:
        for r in range(1, min(ws.max_row, 15) + 1):
            cot = {_chuan(ws.cell(r, c).value): c for c in range(1, ws.max_column + 1) if ws.cell(r, c).value is not None}
            if "domain" in cot:
                break
        else:
            continue

        def tim(*ten):
            for t in ten:
                for k, v in cot.items():
                    if k == t or k.startswith(t):
                        return v
        c_no, c_ten = tim("no", "stt"), tim("tên", "vị trí")
        c_map = next((c for c in range(1, ws.max_column + 1)
                      if any(re.search(r"goo\.gl|google\.[a-z.]+/maps|maps\.app", str(ws.cell(x, c).value or ""))
                             for x in range(r + 1, min(ws.max_row, r + 15) + 1))), None)
        c_cam, c_bs, c_dom = tim("camera"), tim("camera bs"), tim("domain")
        c_u, c_p = tim("user"), tim("pw", "pass")
        ds = {}
        for rr in range(r + 1, ws.max_row + 1):
            g = lambda c: ws.cell(rr, c).value if c else None
            dom = g(c_dom)
            if not dom or "." not in str(dom):
                continue
            k = str(g(c_no) or len(ds) + 1).strip()
            ds[k] = {"ten": str(g(c_ten) or "").strip(), "domain": str(dom).strip().lower(),
                     "u": str(g(c_u) or ""), "p": str(g(c_p) or ""),
                     "so": int(g(c_cam) or 0) + int(g(c_bs) or 0), "bs": int(g(c_bs) or 0), "map": str(g(c_map) or "")}
        if not ds:
            continue
        ten = _ten_tu_file(ten_file)
        ma = _ma(ten)
        # dự án cũ nạp từ bản tải trùng "(1)" → gộp làm MỘT dự án
        for ma_cu, da_cu in _cac_du_an().items():
            if ma_cu != ma and _ma(_ten_tu_file(da_cu.get("ten", "") + ".xlsx")) == ma:
                os.replace(os.path.join(_thu_muc_du_an(), ma_cu + ".json"), os.path.join(_thu_muc_du_an(), ma + ".json"))
                break
        cu = {}
        try:
            cu = _doc_du_an(ma)
        except (OSError, ValueError):
            pass
        log(f"Dự án: {ten} — {len(ds)} điểm, {sum(v['so'] for v in ds.values())} cam"
            + (" (cập nhật dự án đã có)" if cu else ""))
        log("Đang lấy toạ độ từ link bản đồ ...")
        toa_do = {}
        for k, v in ds.items():
            td = C.toa_do_tu_link(v["map"]) if v["map"].startswith("http") else None
            if td:
                toa_do[k] = td
            log(f"  {k}. {v['ten']}: {'%.5f, %.5f' % tuple(td) if td else 'không có toạ độ'}")
        for k, v in ds.items():   # giữ hiệu chỉnh theo thực tế đã ghi trong app
            dc = (cu.get("diem") or {}).get(k, {})
            if dc.get("so_thuc"):
                v["so_thuc"] = dc["so_thuc"]
                v["goc"] = {"so": v.get("so"), "bs": v.get("bs")}
                v["so"], v["bs"] = dc.get("so", v.get("so")), dc.get("bs", v.get("bs"))
                v["hieu_chinh"] = dc.get("hieu_chinh", [])
            if dc.get("rieng"):      # nạp lại file không làm mất user/pass riêng đã nhập cho điểm
                v["rieng"] = dc["rieng"]
        # 2.32.2: nạp lại file chỉ CẬP NHẬT: giữ danh sách tên miền, liên kết LiteMark, dấu vết cam, và điểm đã thêm trong app
        mien = {v["domain"] for v in ds.values()}
        for k, d0 in (cu.get("diem") or {}).items():
            if k not in ds:
                if not d0.get("domain") or str(d0["domain"]).lower() not in mien:
                    ds[k] = d0
            else:
                for x, gt in d0.items():
                    if x.startswith("lm_") or x in ("so_lm", "chung"):
                        ds[k].setdefault(x, gt)
        td_cu = {k: v for k, v in (cu.get("toa_do_goc") or cu.get("toa_do") or {}).items() if k in ds}
        moi = dict(cu, ten=ten, diem=ds, da_xong=cu.get("da_xong", {}), ho_so=cu.get("ho_so", {}))
        if cu.get("litemark"):      # vị trí đang theo ghim LiteMark: toạ độ trong file chỉ để đối chiếu
            moi["toa_do_goc"] = {**td_cu, **toa_do}
        else:
            moi["toa_do"] = {**td_cu, **toa_do}
        _ghi_du_an(ma, moi)
        canh = _diem_trung_vi_tri(ma, toa_do)
        for c in canh:
            log("⚠ " + c)
        return f"{ten} ({len(ds)} điểm)"
    raise ValueError("Không thấy bảng có cột 'Domain' trong file.")


def _diem_trung_vi_tri(ma_moi, toa_do_moi):
    """Cảnh báo khi điểm của dự án mới nằm sát (< 400 m) điểm của dự án khác → GPS có thể nhầm."""
    out = []
    for ma, da in _cac_du_an().items():
        if ma == ma_moi:
            continue
        for k1, a in toa_do_moi.items():
            for k2, b in da.get("toa_do", {}).items():
                m = C.khoang_cach(a, b)
                if m < 400:
                    out.append(f"Điểm {k1} gần điểm {k2} của dự án {da['ten']} ({int(m)} m) — tới đó app sẽ hỏi chọn.")
    return out


def co_du_lieu():
    return bool(_cac_du_an())


def so_du_an():
    return len(_cac_du_an())


def _chum_khoa(cd, cd0, loai):
    """Khoá thử thêm cho cam / modem của một điểm, sau mật khẩu đang dùng cho điểm: [(user, pass, nhãn)].
    Chỉ có khi điểm được nhập mật khẩu RIÊNG khác mặc định → thử thêm mật khẩu mặc định của hệ thống.
    (Mật khẩu xuất xưởng của hãng do trình từng hãng tự thử. Không có danh sách mật khẩu nào khác — Huan chốt 25/11.)"""
    u, p = cd.get(loai + "_user") or "admin", cd.get(loai + "_pw") or ""
    u0, p0 = cd0.get(loai + "_user") or "admin", cd0.get(loai + "_pw") or ""
    if p0 and (u0, p0) != (u, p):
        return [(u0, p0, f"mật khẩu {'cam' if loai == 'cam' else 'modem'} mặc định của hệ thống")]
    return []


def viec_con(ma, stt):
    """Sau lượt cài: các việc app chưa làm được (mỗi dòng một việc). Rỗng = app làm trọn."""
    if C.KQ_CUOI.get("stt") != stt:
        return ""
    return "\n".join(f"{i}. {v}" for i, v in enumerate(C.KQ_CUOI.get("viec_con") or [], 1))


def co_cai_dat():
    return "cam_pw" in C.doc_cai_dat()


def lay_cai_dat():
    cd = C.doc_cai_dat()
    return [cd.get("cam_user", "admin"), cd.get("cam_pw", ""), cd.get("modem_user", "admin"), cd.get("modem_pw", "admin")]


def luu_cai_dat(cu, cp, mu, mp):
    cd = C.doc_cai_dat()
    cd.update(cam_user=cu or "admin", cam_pw=cp, modem_user=mu or "admin", modem_pw=mp or "admin")
    C.ghi_cai_dat(cd)


def _cac_diem():
    """[(mã dự án, tên dự án, stt, điểm, đã xong)] theo thứ tự dự án → điểm."""
    out = []
    for ma, da in _cac_du_an().items():
        for k, v in da["diem"].items():
            out.append((ma, da["ten"], k, v, da.get("da_xong", {}).get(k)))
    return out


def danh_sach():
    nhieu = so_du_an() > 1
    return [(f"[{ten}] " if nhieu else "") + f"{k}. {v['ten']} ({v['so']} cam)" + (f"  ✔ {xong}" if xong else "")
            for ma, ten, k, v, xong in _cac_diem()]


def khoa_theo_so_thu_tu(i):
    ma, _, k, _, _ = _cac_diem()[i]
    return [ma, k]


def diem_gan(lat, lng):
    """Trả [mã dự án, stt, tên dự án, tên điểm, mét, có_điểm_khác_sát_bên] hoặc None."""
    ung = []
    for ma, da in _cac_du_an().items():
        for k, td in da.get("toa_do", {}).items():
            ung.append((C.khoang_cach((lat, lng), td), ma, k, da))
    if not ung:
        return None
    ung.sort(key=lambda x: x[0])
    m, ma, k, da = ung[0]
    # ghim dùng chung modem (không có modem riêng) không phải là một điểm để cài → không tính là "điểm khác sát bên"
    khac = [u for u in ung[1:] if not _chung(u[3]["diem"].get(u[2])) and not (_chung(da["diem"].get(k)) and u[1] == ma
                                                                               and str(_chung(da["diem"][k])["stt"]) == str(u[2]))]
    sat = bool(khac) and khac[0][0] - m < 150 and khac[0][0] <= 400
    return [ma, k, da["ten"], da["diem"][k]["ten"], int(m), sat]


def dang_dung(ds_ma, lat, lng, toi_da=300):
    """2.32.1 — người dùng đang đứng ở điểm nào trong các dự án ds_ma (JSON). Trả JSON {ma, stt, ten, so, m}; {} = không đứng gần điểm nào (quá toi_da mét)."""
    gan = None
    for ma in json.loads(ds_ma):
        try:
            da = _doc_du_an(ma)
        except (OSError, ValueError):
            continue
        for k, td in (da.get("toa_do") or {}).items():
            d = (da.get("diem") or {}).get(k)
            if not d or not td or d.get("lm_mat"):      # điểm không còn trên LiteMark: không kéo về
                continue
            m = C.khoang_cach((float(lat), float(lng)), td)
            if m <= toi_da and (gan is None or m < gan[0]):
                chinh = str((d.get("chung") or {}).get("stt") or k)      # ghim dùng chung modem → cam nằm ở điểm có modem
                gan = (m, ma, chinh if chinh in da["diem"] else k, da)
    if not gan:
        return "{}"
    m, ma, k, da = gan
    ke = []      # 2.33.3: điểm sát bên (TT07 – TT08 cách 31 m) để người dùng đổi khi GPS lệch
    for x, td in (da.get("toa_do") or {}).items():
        d = da["diem"].get(x)
        if d and td and x != k and not d.get("lm_mat") and not d.get("chung"):
            kc = C.khoang_cach((float(lat), float(lng)), td)
            if kc <= min(m + 60, 150):
                ke.append({"stt": x, "ten": d.get("ten", ""), "so": str(d.get("so_lm") or x), "m": int(kc)})
    ke.sort(key=lambda x: x["m"])
    return json.dumps(dict(_the_diem(ma, da, k), m=int(m), gan=ke[:3]), ensure_ascii=False)


def _the_diem(ma, da, k):
    d = da["diem"][k]
    r = next((r for r in _tien_do_tung_diem(ma, da, _lich_su_kiem(ma)) if r["stt"] == k), {})
    return {"ma": ma, "stt": k, "ten": d.get("ten", ""), "so": str(d.get("so_lm") or k), "domain": d.get("domain", ""), "cai": r.get("cai", 0), "tong": r.get("tong", 0)}


def tim_diem(ma, q):
    """Tìm nhanh một điểm theo số điểm, mã TT, tên, tên miền (bỏ dấu, gõ một phần). Trống = mọi điểm, mới cài trước."""
    import camlink_litemark as L
    da, ls = _doc_du_an(str(ma)), _lich_su_kiem(str(ma))
    gon = lambda t: re.sub(r"[^a-z0-9]", "", L._chuan(str(t or "")))
    k, ra = gon(q), []
    for r in _tien_do_tung_diem(str(ma), da, ls):
        if r["mat"]:
            continue
        d = da["diem"][r["stt"]]
        so, ten, dom = str(r["so_hien"]), gon(d.get("ten")), gon(str(d.get("domain") or "").split(".")[0])
        hang = 0 if not k or k == so or k == ten else 1 if ten.startswith(k) else 2 if k in ten or k in dom else 9
        if hang < 9:
            ra.append((hang, -_cai_luc(da, r["stt"]), int(so) if so.isdigit() else 9999, dict(_the_diem(str(ma), da, r["stt"]), m=-1, gan=[])))
    return json.dumps([x[3] for x in sorted(ra, key=lambda x: x[:3])], ensure_ascii=False)


def the_diem(ma, stt):
    """Thông tin một điểm cho hộp 'Chỗ tôi đứng' khi người dùng đổi sang điểm sát bên."""
    return json.dumps(dict(_the_diem(str(ma), _doc_du_an(str(ma)), str(stt)), m=-1, gan=[]), ensure_ascii=False)


def da_cai_xong(kq, dung):
    """Điểm chỉ tính ĐÃ CÀI XONG khi lượt cài chạy trọn 6 bước (không dừng ở bước nào) và mọi cam đều đạt."""
    return not dung and bool(kq.get("cam")) and all(c.get("ok") for c in kq["cam"]) and not kq.get("thieu_cam")


def _ghi_chot(x, n, ly_do):
    """MỘT chỗ ghi số cam người dùng chốt cho điểm: so = so_thuc = n, đánh dấu so_tay, ghi vào hiệu chỉnh (lần chốt sau cùng là số có hiệu lực)."""
    n = int(n)
    x.setdefault("goc", {"so": x.get("so"), "bs": x.get("bs")})
    cu = int(x.get("so") or 0)
    x["so"], x["so_thuc"], x["so_tay"] = n, n, True
    x.setdefault("hieu_chinh", []).append({"luc": time.strftime("%d/%m/%Y %H:%M"), "ly_do": "Người dùng xác nhận số cam " + ly_do, "cu": cu, "moi": n})


def sua_so_da_chot(ma):
    """Dữ liệu cũ: điểm người dùng đã chốt N cam mà lượt cài sau tự nâng so / so_thuc → trả về đúng số đã chốt. Trả số điểm đã sửa."""
    import camlink_tuxa as T
    da, n_sua = _doc_du_an(str(ma)), 0
    for x in da.get("diem", {}).values():
        c = T.so_chot(x)
        if c is not None and (int(x.get("so") or 0) != c or int(x.get("so_thuc") or c) != c):
            x.setdefault("goc", {"so": x.get("so"), "bs": x.get("bs")})
            x["so"], x["so_thuc"] = c, c
            n_sua += 1
    if n_sua:
        _ghi_du_an(str(ma), da)
    return n_sua


def chot_so_cam(ma, stt, n):
    """2.17.4 — file ghi dư cam (vd Phú Lý điểm 4): người dùng xác nhận "điểm chỉ có N cam" → sửa số cam của điểm, lần cài sau không hỏi lại."""
    try:
        da = _doc_du_an(ma)
        if str(stt) in da.get("diem", {}):
            _ghi_chot(da["diem"][str(stt)], n, "(điểm chỉ có N cam)")
            _ghi_du_an(ma, da)
    except (OSError, ValueError):
        pass
    if str(stt) in C.PHU_LY:
        C.PHU_LY[str(stt)]["so"] = int(n)


def dat_cai_thieu():
    """2.17.4 — người dùng chọn "Cài N cam trước" ở hộp thiếu cam: lượt cài kế cài số cam đang có, điểm ghi tồn phần thiếu (dùng một lần)."""
    C.CAI_THIEU = True


def buoc_dung():
    """2.15.0 — lượt cài vừa rồi DỪNG ở bước nào (JSON {buoc, loai, cau, ...}) hoặc "" nếu chạy trọn. Màn hình dùng để hỏi nhập lại."""
    return json.dumps(C.DUNG, ensure_ascii=False) if C.DUNG else ""


def tom_tat_dung():
    """Tổng kết lượt cài bị dừng cho hộp thoại: các bước đã xong ✔ và bước còn tồn ✖ kèm việc cần làm."""
    dong = []
    for b in C.KQ_CUOI.get("bao_cao") or []:
        if b.get("ghi_chu"):
            continue
        dong.append(("✔ " if b.get("xong") else "✖ ") + (b.get("ngan") or b.get("viec", "")) + ("" if b.get("xong") else f" — {b.get('ly_do', '')}"))
    cam = C.KQ_CUOI.get("cam") or []
    if cam:
        dong.append(f"Cam đã cài: {sum(1 for c in cam if c.get('ok'))}/{len(cam)}")
    return "\n".join(dong)


def lam_moi_so_cam(ma, stt, log=print):
    """2.17.5 — lấy số cam mới nhất của ghim LiteMark ghép với điểm, ghi vào dự án. Trả số cam hoặc None (giữ số cũ)."""
    import camlink_litemark as L
    log = _cb(log)
    da = _doc_du_an(ma)
    r = L.so_cam_moi(da, stt, log)
    if not r:
        return None
    so, g = r
    d = da["diem"][stt]
    cu = int(d.get("so") or 0)
    if so > 0:
        if L.sua_dem_trung(da, stt, g, _cam_dang_thay(da, ma).get(stt, 0)):
            so = int(d["so"])
        d["so"] = d["lm_so"] = so
    d["lm_stt"] = d["so_lm"] = str(g.get("stt"))
    _ghi_du_an(ma, da)
    log(f"   Số cam theo ghim LiteMark {g.get('stt')} «{g.get('ten') or '—'}»: {so}" + (f" (trước lưu {cu})" if so != cu else ""))
    return so if so > 0 else None


_SO_LM_LUC = {}      # lần gần nhất hỏi LiteMark số ghim của từng dự án (trong bộ nhớ)


def _cam_dang_thay(da, ma):
    """{điểm: số cam thật sự thấy} — cam app đã cài (đếm theo MAC) hoặc đang trả lời ở lần kiểm gần nhất."""
    ls, ra = _lich_su_kiem(ma), {}
    for s in da.get("diem", {}):
        hs = ((da.get("ho_so") or {}).get(s) or {}).get("cam") or []
        ra[s] = max(len({c.get("mac") or f"#{c.get('so')}" for c in hs if c.get("ok") is not False}), sum(1 for c in (ls.get(s) or {}).get("cam", []) if c.get("muc") == "xanh"))
    return ra


def _xong_vi_dem_trung(da, ds):
    """Điểm cài trọn rồi mà chỉ còn tồn "đủ số cam" vì app đếm dư → nay là đã xong."""
    for s in ds or []:
        hs = (da.get("ho_so") or {}).get(s) or {}
        ton = [b for b in hs.get("bao_cao") or [] if not b.get("xong") and not b.get("ghi_chu")]
        cam = hs.get("cam") or []
        if ton and all(b.get("ngan") == "Đủ số cam" for b in ton) and len(cam) >= int(da["diem"][s].get("so") or 0) and all(c.get("ok") is not False for c in cam):
            for b in ton:
                b["xong"], b["ly_do"] = True, ""
            hs["viec_con"] = [v for v in hs.get("viec_con") or [] if "thiếu" not in v]
            da.setdefault("da_xong", {})[s] = hs.get("luc") or time.strftime("%d/%m %H:%M")


def _bo_o_cam_du(ma, da, ds):
    """Bỏ khỏi kết quả kiểm gần nhất các ô cam vượt số cam thật của điểm mà chưa lần nào trả lời."""
    if not ds:
        return
    import camlink_tuxa as T

    def sua(ls):
        for p in list(ls.get("diem") or []) + list((ls.get("ngoai_luot") or {}).values()):
            s = str(p.get("stt"))
            if s not in ds:
                continue
            n = int(da["diem"][s].get("so") or 0)
            p["cam"] = [c for c in p.get("cam") or [] if int(c.get("so") or 0) <= n or c.get("muc") == "xanh"]
            hong = [c for c in p["cam"] if c.get("muc") != "xanh"]
            p["so"] = len(p["cam"])
            p["muc"] = "do" if any(c.get("muc") == "do" for c in hong) else ("vang" if hong else "xanh")
            p["tong"] = "ĐẠT" if not hong else f"{len(p['cam']) - len(hong)}/{len(p['cam'])} cam đạt"
    T.sua_lich_su(GOC, ma, sua)


def lam_moi_so_ghim(ma, log=print, ep=False):
    """2.17.8 — số điểm HIỆN cho người dùng theo LiteMark hiện tại (LiteMark đánh số lại; thật: TT06 CamLink '26' = LiteMark 29).
    Lấy lại danh sách ghim (tối đa 10 phút/lần, ep=True thì lấy ngay), ghép theo mã TT / toạ độ, ghi d["so_lm"].
    Số nội bộ (khoá lịch sử, tên file nhật ký, tên miền) giữ nguyên. LiteMark không trả lời → giữ số lần trước."""
    import camlink_litemark as L, time as _t
    log = _cb(log)
    da = _doc_du_an(ma)
    id_ct = (da.get("litemark") or {}).get("id")
    if not id_ct or (not ep and _t.time() - max(float(da.get("so_lm_luc") or 0), _SO_LM_LUC.get(ma, 0)) < 600):
        return 0
    try:
        ds = L._goi(f"/api/camlink/cong-trinh/{id_ct}/diem", cho=6).get("diem", [])
    except Exception as e:
        log(f"⚠ Chưa lấy được số ghim LiteMark mới nhất ({e}) → giữ số đang hiện")
        return 0
    if da.get("nguon") == "litemark":      # 2.32.2: đồng bộ luôn tên + vị trí, ghép theo mã TT / chỗ đứng chứ không theo số ghim
        _SO_LM_LUC[ma] = _t.time()
        so_cu = {s: str(d.get("so_lm") or "") for s, d in da["diem"].items()}
        try:
            bc = L.dong_bo_an_toan(da, ds, _cam_dang_thay(da, ma))
        except RuntimeError as e:
            log(f"⚠ {e}")
            return 0
        doi = sum(1 for s, d in da["diem"].items() if str(d.get("so_lm") or "") != so_cu.get(s))
        if doi or bc["doi"]:
            da["so_lm_luc"] = _t.time()
            _xong_vi_dem_trung(da, bc.get("giam_cam"))
            _ghi_du_an(ma, da)
            _bo_o_cam_du(ma, da, bc.get("giam_cam"))
            L.doi_hang_doi(ma, da)
            for c in L.ke_dong_bo(bc):
                log("🔗 " + c)
        return doi
    doi = 0
    for st in da.get("diem", {}):
        g, _ = L.ghim_moi_cua(da, st, ds)
        if g is not None and str(g.get("stt")) != str(da["diem"][st].get("so_lm") or ""):
            da["diem"][st]["so_lm"] = str(g.get("stt")); doi += 1
    _SO_LM_LUC[ma] = _t.time()
    if doi:      # 2.21.1: không đổi số nào thì KHÔNG ghi lại file dự án (nhịp 10 phút nhớ trong bộ nhớ) — file không đổi thì đừng làm nó trông như mới
        da["so_lm_luc"] = _t.time()
        _ghi_du_an(ma, da)
    return doi


def lam_moi_so_ghim_tat_ca():
    """Gọi nền khi mở app: làm mới số điểm theo LiteMark cho mọi dự án nối LiteMark (mỗi dự án tối đa 10 phút/lần)."""
    n = 0
    try:
        ten = os.listdir(_thu_muc_du_an())
    except OSError:
        ten = []
    for f in ten:
        if f.endswith(".json"):
            try:
                n += lam_moi_so_ghim(f[:-5], lambda s: None)
            except Exception:
                pass
    return n


def _so_hien(d, stt):
    return str((d or {}).get("so_lm") or stt)


def _cai_luc(da, k):
    """Giờ cài điểm (giây), 0 = không rõ / cài từ trước khi dùng app."""
    t = (da.get("cai_luc") or {}).get(str(k))
    if t:
        return float(t)
    try:
        hs = (da.get("ho_so") or {}).get(str(k)) or {}
        return time.mktime(time.strptime(hs["luc"], "%d/%m/%Y %H:%M")) if any(c.get("ok") is not False for c in hs.get("cam") or []) else 0
    except (KeyError, ValueError):
        return 0


def gan_so_hien(ma, kq):
    """Gắn "so_hien" (số LiteMark hiện tại) vào từng điểm của kết quả kiểm — màn Kiểm tra từ xa / Giám sát hiện số này."""
    try:
        da = _doc_du_an(ma)
        dm = da.get("diem", {})
    except Exception:
        da, dm = {}, {}
    for p in (kq or {}).get("diem", []):
        d = dm.get(str(p.get("stt")))
        p["so_hien"] = _so_hien(d, p.get("stt"))
        p["cai_luc"] = _cai_luc(da, p.get("stt"))
        if d and da.get("nguon") == "litemark":      # 2.32.2: kết quả quét cũ vẫn hiện đúng tên, vị trí hiện tại của LiteMark
            p["ten"] = d.get("ten") or p.get("ten", "")
            td = (da.get("toa_do") or {}).get(str(p.get("stt")))
            if td:
                p["lat"], p["lng"] = td
                p["map"] = f"https://maps.google.com/?q={td[0]:.6f},{td[1]:.6f}"
    return kq


def so_cam_toi_da(ma):
    """Số cam tối đa mỗi điểm của dự án: anh đặt tay thì theo anh, chưa đặt thì = số cam lớn nhất các điểm; không quá số suất IP/cổng."""
    da = _doc_du_an(ma)
    n = int(da.get("max_cam") or 0) or max([int(x.get("so") or 0) for x in da.get("diem", {}).values()] or [0])
    return max(1, min(n or len(C.HTTP), len(C.HTTP)))


def dat_so_cam_toi_da(ma, n):
    da = _doc_du_an(ma)
    da["max_cam"] = max(1, min(int(n), len(C.HTTP)))
    _ghi_du_an(ma, da)
    return da["max_cam"]


# ------------------------------------------------------------------ 2.19.0: mẫu thiết bị tự gửi về kho nhận của VINA LITE
# Kho nhận bật 10/12/2026 (Cloudflare Worker camlink-ai + KV camlink-kho-mau, tài khoản của anh Huan). Mã k= là mã nhận diện app, không phải mật khẩu:
# chỉ cho GỬI mẫu vào kho; xem / tải mẫu cần đăng nhập Cloudflare. Bộ thử đặt CAMLINK_MAU_URL rỗng → không bao giờ gọi ra kho thật.
MAU_URL = os.environ.get("CAMLINK_MAU_URL", "https://camlink-ai.hoangvhuan.workers.dev/mau?k=cloo1nb3zfrs4i5vovhq7rjj")
MAU_TOI_DA = 20 * 1024 * 1024
_KHOA_GUI_MAU = threading.Lock()


def _so_mau_da_gui():
    f = os.path.join(GOC, "ketqua", "mau_da_gui.json")
    try:
        with open(f, encoding="utf-8") as fh:
            return f, json.load(fh)
    except (OSError, ValueError):
        return f, {}


def _tep_dong_y():
    return os.path.join(GOC, "ketqua", "mau_dong_y.json")


def mau_dong_y():
    """Người dùng đã chọn gì về việc gửi mẫu cấu hình: "" (chưa được hỏi) · "co" · "khong"."""
    try:
        with open(_tep_dong_y(), encoding="utf-8") as fh:
            return "co" if json.load(fh).get("dong_y") else "khong"
    except (OSError, ValueError):
        return ""


def dat_mau_dong_y(co):
    """Ghi lựa chọn của người dùng (hộp hỏi lần đầu hoặc công tắc trong Cài đặt). Đổi lại lúc nào cũng được."""
    os.makedirs(os.path.dirname(_tep_dong_y()), exist_ok=True)
    tam = _tep_dong_y() + ".tam"
    with open(tam, "w", encoding="utf-8") as fh:
        json.dump({"dong_y": bool(co), "luc": time.strftime("%d/%m/%Y %H:%M")}, fh)
    os.replace(tam, _tep_dong_y())
    return mau_dong_y()


def mau_gui_gi():
    """Nội dung nút 'Xem gửi những gì' — nói đủ: gửi gì, không gửi gì, ai nhận, để làm gì, tắt ở đâu."""
    return ("Chỉ gửi khi app gặp modem / camera / đầu ghi mà nó chưa xử lý được:\n"
            "• Các trang cấu hình của thiết bị đó (đã che mật khẩu) và nhật ký lượt cài.\n"
            "• Trong đó có địa chỉ IP, tên miền, tên WiFi và số serial của thiết bị.\n"
            "KHÔNG gửi: mật khẩu, hình ảnh camera, danh bạ, vị trí hay dữ liệu nào khác trên điện thoại.\n"
            "Nơi nhận: CamLink, do Công ty TNHH VINA LITE vận hành. Chỉ dùng để dạy app xử lý đúng loại thiết bị này.\n"
            "Đổi ý lúc nào cũng được: mục 'Gửi mẫu cấu hình về CamLink' trong phần Dự án & cài đặt.")


def gui_mau_cho(log=print):
    """Gửi các file mẫu (camlink_mau_*.zip) CHƯA gửi về kho nhận. Mất mạng / kho lỗi → giữ nguyên hàng chờ, lần sau gửi lại.
    Trả JSON {"gui": số vừa gửi, "cho": số còn chờ}. Chỉ gửi file mẫu (đã che mật khẩu lúc thu), không gửi gì khác."""
    import urllib.request
    log = _cb(log)
    if not _KHOA_GUI_MAU.acquire(blocking=False):
        return json.dumps({"gui": 0, "cho": -1})
    try:
        d = os.path.join(GOC, "ketqua")
        f_so, so = _so_mau_da_gui()
        cho = [x for x in sorted(os.listdir(d)) if x.startswith("camlink_mau_") and x.endswith(".zip") and x not in so] if os.path.isdir(d) else []
        gui = 0
        dy = mau_dong_y()
        if dy != "co":      # 2.19.2: chưa được người dùng đồng ý thì KHÔNG gửi gì; chưa từng hỏi + có mẫu + có kho → màn hình hỏi một lần
            return json.dumps({"gui": 0, "cho": len(cho), "can_hoi": bool(dy == "" and cho and MAU_URL)})
        for ten in list(cho) if MAU_URL else []:
            p = os.path.join(d, ten)
            try:
                if os.path.getsize(p) > MAU_TOI_DA:
                    so[ten] = {"bo": "quá lớn"}
                    cho.remove(ten)
                    continue
                with open(p, "rb") as fh:
                    than = fh.read()
                req = urllib.request.Request(MAU_URL, data=than, method="POST", headers={
                    "Content-Type": "application/zip", "X-Ten": ten, "X-Phien-Ban": PHIEN_BAN_LOI, "User-Agent": "CamLink"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    ma = str(json.loads(r.read().decode("utf-8") or "{}").get("ma") or "")
                if not ma:
                    break
                so[ten] = {"ma": ma, "luc": time.strftime("%d/%m/%Y %H:%M")}
                cho.remove(ten)
                gui += 1
                log(f"✔ Đã gửi mẫu cấu hình để CamLink hỗ trợ — mã số {ma}")
            except Exception:
                break      # mất mạng / kho lỗi: dừng lượt này, file vẫn nằm hàng chờ
        if gui or any("bo" in v for v in so.values()):
            tam = f_so + ".tam"
            with open(tam, "w", encoding="utf-8") as fh:
                json.dump(so, fh, ensure_ascii=False)
            os.replace(tam, f_so)
        return json.dumps({"gui": gui, "cho": len(cho), "can_hoi": False})
    finally:
        _KHOA_GUI_MAU.release()


_KHOA_CAI = threading.Lock()      # 2.18.2 — một lúc MỘT lượt cài: lõi dùng chung nhật ký / kết quả, hai lượt chồng nhau là ghi lẫn (TT06 10/12)
_DANG_CAI = {}


def dang_cai():
    """Số nội bộ của điểm đang cài ('' nếu không có lượt cài nào đang chạy)."""
    return str(_DANG_CAI.get("stt") or "")


# ---------- 2.22.1: app tự đo — mỗi lượt cài thật ghi một dòng, để có con số "bao nhiêu điểm cài trọn ngay lần đầu, mất mấy phút" thay cho cảm nhận
_dong_ho = time.time
_KHOA_LUOT = threading.Lock()


def _f_luot_cai():
    return os.path.join(GOC, "luot_cai.json")      # ngoài ketqua/ (không lẫn vào file gửi đi); chỉ có mã dự án, số điểm, giờ, đạt/chưa, nguồn — không có mật khẩu


def _doc_luot_cai():
    try:
        with open(_f_luot_cai(), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def _ghi_luot_cai(ma, stt, giay, nguon):
    """Ghi một lượt cài vừa chạy xong. Đạt = điểm đang nằm trong da_xong (lõi chỉ ghi vào đó khi chạy trọn và mọi cam đạt). Không bao giờ ném lỗi."""
    try:
        dat = str(stt) in (_doc_du_an(ma).get("da_xong") or {})
        with _KHOA_LUOT:
            ds = _doc_luot_cai()
            ds.append({"ma": str(ma), "stt": str(stt), "luc": time.strftime("%d/%m/%Y %H:%M"), "giay": int(max(0, giay)), "dat": bool(dat), "nguon": str(nguon or "")[:40]})
            tam = _f_luot_cai() + ".tam"
            with open(tam, "w", encoding="utf-8") as fh:
                json.dump(ds[-500:], fh, ensure_ascii=False)
            os.replace(tam, _f_luot_cai())
    except Exception:
        pass


def thong_ke_cai():
    """Số đo từ mọi lượt cài app đã chạy: {luot, diem (số điểm đã thử), tron_lan_dau, ti_le (% điểm trọn ngay lần đầu, None nếu chưa có lượt),
    dat (điểm hiện đã đạt), phut_tb (phút trung bình của lượt đạt), theo_nguon, du_an:[{ma, ten, luot, diem, tron_lan_dau, ti_le}]}."""
    ds = _doc_luot_cai()
    dau, cuoi, theo_da, nguon = {}, {}, {}, {}
    for r in ds:
        k = (r.get("ma"), r.get("stt"))
        dau.setdefault(k, bool(r.get("dat")))
        cuoi[k] = bool(r.get("dat"))
        theo_da.setdefault(r.get("ma"), []).append(r)
        nguon[r.get("nguon") or "không rõ"] = nguon.get(r.get("nguon") or "không rõ", 0) + 1
    giay_dat = [r.get("giay", 0) for r in ds if r.get("dat")]

    def _tl(a, b):
        return int(round(a * 100.0 / b)) if b else None
    da_ = []
    for ma, rs in theo_da.items():
        kk = [k for k in dau if k[0] == ma]
        try:
            ten = _doc_du_an(ma).get("ten") or ma
        except Exception:
            ten = ma
        tron = sum(1 for k in kk if dau[k])
        da_.append({"ma": ma, "ten": ten, "luot": len(rs), "diem": len(kk), "tron_lan_dau": tron, "ti_le": _tl(tron, len(kk))})
    tron = sum(1 for v in dau.values() if v)
    return json.dumps({"luot": len(ds), "diem": len(dau), "tron_lan_dau": tron, "ti_le": _tl(tron, len(dau)), "dat": sum(1 for v in cuoi.values() if v),
                       "phut_tb": round(sum(giay_dat) / 60.0 / len(giay_dat), 1) if giay_dat else None, "theo_nguon": nguon,
                       "du_an": sorted(da_, key=lambda x: -x["luot"])}, ensure_ascii=False)


def thong_ke_cai_chu():
    """Câu chữ cho hộp 'Tỉ lệ cài trọn' ở tab Thêm."""
    t = json.loads(thong_ke_cai())
    if not t["luot"]:
        return "Chưa có lượt cài nào được ghi.\nApp bắt đầu đếm từ bản này: mỗi lần bấm Cài điểm (hoặc tự cài) là một lượt."
    so = lambda x: str(x).replace(".", ",")
    dong = [f"Trọn ngay lần đầu: {t['tron_lan_dau']}/{t['diem']} điểm ({t['ti_le']}%)",
            f"Hiện đã đạt: {t['dat']}/{t['diem']} điểm · tổng {t['luot']} lượt cài"]
    if t["phut_tb"] is not None:
        dong.append(f"Mỗi lượt đạt mất trung bình {so(t['phut_tb'])} phút")
    dong.append("")
    for d in t["du_an"]:
        dong.append(f"• {d['ten']}: {d['tron_lan_dau']}/{d['diem']} điểm trọn lần đầu ({d['ti_le']}%) · {d['luot']} lượt")
    dong += ["", "Chỉ đếm lượt cài bằng app trên máy này, từ bản 2.22.1. Điểm cài tay ngoài app không tính."]
    return "\n".join(dong)


_NHAP_CUOI = {}    # lượt cài thủ công gần nhất: {"khoa": (dự án, điểm), "n": số cam đã nhập}
_SO_NHAP = {}      # (dự án, điểm) → số cam người cài vừa nhập, dùng cho ĐÚNG lượt cài kế tiếp của điểm đó


def dat_so_cam_nhap(ma, stt, n):
    """18/12 (anh Huan): cài thủ công thì người cài nhập số cam của điểm; app đổi IP đúng bấy nhiêu cam, không quét để đếm. Trả '' nếu nhận."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return "Số cam không hợp lệ."
    if not 1 <= n <= len(C.HTTP):
        return f"Số cam phải từ 1 đến {len(C.HTTP)}."
    da = _doc_du_an(ma)
    x = da.get("diem", {}).get(str(stt))
    if x is None:
        return "Không tìm thấy điểm này trong dự án."
    import camlink_tuxa as T
    if T.so_chot(x) != n or int(x.get("so") or 0) != n:
        _ghi_chot(x, n, "lúc bấm Cài điểm này")
        _ghi_du_an(ma, da)
    _SO_NHAP[(str(ma), str(stt))] = n
    return ""


def so_cam_goi_y(ma, stt):
    """Hộp "Điểm này mấy cam?": 'số đang ghi|số tối đa chọn được'."""
    try:
        x = _doc_du_an(ma).get("diem", {}).get(str(stt)) or {}
        n = max(int(x.get("so") or 0), int(x.get("so_thuc") or 0))
    except (OSError, ValueError, TypeError):
        n = 0
    return f"{min(n, len(C.HTTP))}|{len(C.HTTP)}"


def chay(ma, stt, may_ip, gw, log, nguon=""):
    """Cài một điểm. Đang có lượt cài khác → trả "BAN|<câu báo>" ngay, không đụng gì tới lượt đang chạy. Xong thì trả ""."""
    if _sua_khung_dang(ma, stt):
        return "BAN|Điểm này đang được sửa từ xa — chờ sửa xong rồi mới cài."
    if not _KHOA_CAI.acquire(blocking=False):
        try:
            ten = ten_diem(_DANG_CAI.get("ma"), _DANG_CAI.get("stt"))
        except Exception:
            ten = f"điểm {_DANG_CAI.get('stt', '?')}"
        cau = f"Đang cài {ten} — chờ lượt này xong rồi mới cài điểm khác."
        try:
            _cb(log)("⛔ " + cau)
        except Exception:
            pass
        return "BAN|" + cau
    _DANG_CAI.update(ma=ma, stt=str(stt))
    try:
        chon_du_an(ma)      # Trang chủ hiện tiến độ của dự án đang làm
    except OSError:
        pass
    t0 = _dong_ho()
    try:
        _chay_that(ma, stt, may_ip, gw, log, nguon)
    finally:
        _DANG_CAI.clear()
        _KHOA_CAI.release()
        _ghi_luot_cai(ma, stt, _dong_ho() - t0, nguon)
    if MAU_URL and mau_dong_y() == "co":      # lượt cài vừa tự thu mẫu, người dùng đã đồng ý từ trước → gửi nền (không bắt người dùng chờ; mất mạng thì lần mở app sau gửi)
        threading.Thread(target=lambda: gui_mau_cho(log), daemon=True).start()
    return ""


def chinh_sach():
    """2.21.0 — chính sách quyền riêng tư hiện trong app (mục Dự án & cài đặt). Bản nháp kỹ thuật: cần luật sư xem trước khi bán rộng."""
    return ("CHÍNH SÁCH QUYỀN RIÊNG TƯ — CamLink\n"
            "Đơn vị vận hành: Công ty TNHH VINA LITE.\n\n"
            "1. CamLink làm gì với dữ liệu\n"
            "CamLink chạy trên điện thoại của bạn để cài và kiểm tra camera. Dự án, tên miền, user và mật khẩu thiết bị bạn nhập được lưu TRÊN MÁY của bạn; "
            "app dùng chúng để đăng nhập thẳng vào modem, camera, đầu ghi của chính bạn.\n\n"
            "2. Thứ có thể rời khỏi máy — chỉ khi bạn đồng ý\n"
            "Khi gặp thiết bị app chưa xử lý được, app hỏi bạn một lần có gửi 'mẫu cấu hình' hay không. Mẫu gồm các trang cấu hình của thiết bị đó "
            "(đã che mật khẩu) và nhật ký lượt cài; trong đó có địa chỉ IP, tên miền, tên WiFi, số serial thiết bị.\n"
            "KHÔNG gửi: mật khẩu, hình ảnh camera, danh bạ, vị trí hay dữ liệu khác trên điện thoại.\n\n"
            "3. Ai nhận và để làm gì\n"
            "Mẫu được gửi về kho của CamLink đặt trên dịch vụ Cloudflare, do Công ty TNHH VINA LITE quản lý, chỉ dùng để bổ sung cách xử lý cho loại thiết bị đó. "
            "Không bán, không chia sẻ cho bên khác.\n\n"
            "4. Bạn kiểm soát thế nào\n"
            "Bật / tắt bất cứ lúc nào ở mục 'Gửi mẫu cấu hình về CamLink'. Tắt thì mẫu chỉ nằm trên máy. "
            "Muốn xoá mẫu đã gửi: báo mã số mẫu (app hiện lúc gửi) cho VINA LITE, chúng tôi xoá mẫu đó khỏi kho.\n\n"
            "5. Nếu dùng cùng LiteMark\n"
            "Số điểm, số cam và kết quả kiểm tra được đồng bộ với công trình của bạn trên LiteMark theo tài khoản LiteMark của bạn.\n\n"
            "6. Quyền app xin và dịch vụ ngoài app có gọi\n"
            "Vị trí: dùng TRÊN MÁY để biết bạn đang đứng ở điểm nào của dự án (chọn đúng tên miền cho điểm) và để đọc tên WiFi đang nối; app không gửi vị trí của bạn về CamLink. "
            "Khi file dự án chỉ có tên chỗ, app nhờ dịch vụ bản đồ có sẵn của điện thoại tra tên chỗ đó ra toạ độ.\n"
            "Thông báo và chạy nền: chỉ để báo khi camera bạn đang theo dõi bị rớt.\n"
            "Bản đồ nền lấy từ OpenStreetMap. Để biết địa chỉ IP công khai của đường mạng đang dùng, app hỏi các dịch vụ xem địa chỉ IP công khai "
            "(api.ipify.org, checkip.amazonaws.com, ifconfig.me); các dịch vụ này chỉ thấy địa chỉ IP của kết nối.\n\n"
            "7. Liên hệ\n"
            "Công ty TNHH VINA LITE — 59/409C1 Phan Huy Ích, TP.HCM. Email: admin@litemark.vn")


CHINH_SACH_URL = "https://hoangvhuan-hh.github.io/Camlink/chinh-sach.html"      # 2.22.0: link công khai (CH Play bắt buộc), dựng từ đúng câu chữ trên bằng tools/dung_chinh_sach.py


def do_cua_tu_xa(host, log=print):
    """2.20.0 — dò xem địa chỉ WAN này có cửa nào tới cam / modem (chỉ đọc). Trả JSON."""
    import camlink_caixa
    return json.dumps(camlink_caixa.do_cua(camlink_caixa.phan_giai(str(host).strip()) or str(host).strip(), _cb(log)), ensure_ascii=False)


def cai_tu_xa(ma, stt, host, log=print):
    """2.20.0 — cài phần CAM của điểm qua địa chỉ WAN (IP WAN / tên miền) khi modem đã mở cổng tới cam. Chung khoá một-lượt với cài tại chỗ.
    Trả JSON kết quả (dat, dung, cau, cam, nhat_ky) hoặc "BAN|<câu báo>" khi đang có lượt cài khác."""
    import camlink_caixa
    if _sua_khung_dang(ma, stt):
        return "BAN|Điểm này đang được sửa từ xa — chờ sửa xong rồi mới cài."
    if not _KHOA_CAI.acquire(blocking=False):
        try:
            ten = ten_diem(_DANG_CAI.get("ma"), _DANG_CAI.get("stt"))
        except Exception:
            ten = f"điểm {_DANG_CAI.get('stt', '?')}"
        cau = f"Đang cài {ten} — chờ lượt này xong rồi mới cài điểm khác."
        try:
            _cb(log)("⛔ " + cau)
        except Exception:
            pass
        return "BAN|" + cau
    _DANG_CAI.update(ma=ma, stt=str(stt))
    try:
        goc = _cb(log)
        dong = []

        def ghi(s):
            dong.append(str(s))
            goc(s)
        da = _doc_du_an(ma)
        C.PHU_LY.clear()
        C.PHU_LY.update(da["diem"])
        cd = C.cd_diem(da["diem"][str(stt)], C.doc_cai_dat())
        ghi("Khởi động: cài từ xa qua IP WAN")
        try:
            kq = camlink_caixa.cai(C.PHU_LY, str(stt), str(host).strip(), cd["cam_user"], cd["cam_pw"], ghi)
        except Exception as e:
            kq = {"dat": False, "dung": "loi", "cau": f"Lỗi khi cài từ xa: {str(e)[:150]}"}
            ghi("✖ " + kq["cau"])
        try:
            f = os.path.join(GOC, "ketqua", f"camlink_{ma}_diem{stt}_tuxa_{time.strftime('%H%M')}.txt")
            os.makedirs(os.path.dirname(f), exist_ok=True)
            nd = "\n".join(dong)
            for bi_mat in {cd.get("cam_pw", ""), cd.get("modem_pw", ""), str(da["diem"][str(stt)].get("p") or "")}:
                if bi_mat and len(bi_mat) >= 4:
                    nd = nd.replace(bi_mat, "***")
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(nd)
            kq["nhat_ky"] = f
        except OSError:
            pass
        if kq.get("dat"):      # 2.21.0: cài từ xa ĐẠT (đã đo web + hình từ ngoài) → ghi điểm đã cài để Kiểm tra từ xa / Giám sát tự nhận; chưa đạt thì không ghi
            try:
                def _ghi_dat(da2):
                    da2.setdefault("da_xong", {})[str(stt)] = time.strftime("%d/%m/%Y %H:%M") + " (từ xa)"
                    da2.setdefault("cai_tu_xa", {})[str(stt)] = {"host": str(host).strip(), "cam": kq.get("cam") or []}
                da2 = _doc_du_an(ma)
                _ghi_dat(da2)
                _ghi_du_an(ma, da2)
            except Exception as e:
                ghi(f"   · chưa ghi được trạng thái đã cài: {str(e)[:80]}")
        return json.dumps(kq, ensure_ascii=False)
    finally:
        _DANG_CAI.clear()
        _KHOA_CAI.release()


# ---------- 2.23.0: CÀI TỪ XA ĐI TỪ ĐỊA CHỈ (anh Huan chốt 12/12/2026) — người hỗ trợ chỉ có địa chỉ + user + mật khẩu cam khách gửi, không có dự án.
# Dò (chỉ đọc) → người dùng xác nhận đúng thiết bị → MỚI nhận mật khẩu → làm → hỏi lưu. Mặc định không lưu: mật khẩu chỉ nằm trong bộ nhớ của phiên.
_HT = {}


def _tx_tim_diem(host, ip):
    """Địa chỉ này có phải một điểm máy đã biết không (trùng tên miền của điểm, hoặc trùng địa chỉ đã cài từ xa lần trước)."""
    can = {str(host or "").lower(), str(ip or "")} - {""}
    for ma, da in _cac_du_an().items():
        for stt, d in (da.get("diem") or {}).items():
            biet = {str(d.get("domain") or "").strip().lower(), str(((da.get("cai_tu_xa") or {}).get(stt) or {}).get("host") or "")} - {""}
            if can & biet:
                return {"ma": ma, "stt": str(stt), "ten": f"điểm {_so_hien(d, stt)}: {d.get('ten', '')}", "du_an": da.get("ten", ""), "domain": d.get("domain", "")}
    return None


def tx_do(dia_chi, log=print):
    """Bước 1 — dò cửa ở địa chỉ người dùng nhập/dán (CHỈ ĐỌC, không nhận mật khẩu nào). Trả JSON:
    {phien, host, ip, co_cua, cau, cam: [{port, nt, nhan}], modem: [...], biet: điểm đã biết | None}."""
    import secrets
    import camlink_caixa as X
    ghi = _cb(log)
    _HT.clear()
    host, cong = X.tach_dia_chi(dia_chi)
    if not host:
        return json.dumps({"co_cua": False, "cam": [], "cau": "Nhập IP WAN, tên miền, hoặc dán nguyên link của điểm (vd http://113.161.20.5:8081)."}, ensure_ascii=False)
    ip = X.phan_giai(host)
    if not ip:
        return json.dumps({"co_cua": False, "cam": [], "host": host,
                           "cau": f"Tên miền {host} chưa trỏ về đâu — xin khách IP WAN của điểm (xem trên trang modem) rồi nhập lại."}, ensure_ascii=False)
    nb = X.loai_noi_bo(ip)
    if nb:      # 2.24.0 — địa chỉ nội bộ: từ Internet không ai gọi vào được, dò cũng vô ích → nói ngay, không đổ cho modem
        dau = f"{host} trỏ về {ip} — " if ip != host else f"{ip} "
        if nb == "dung_chung":
            cau = (dau + "là địa chỉ nhà mạng cấp dùng chung cho nhiều thuê bao (dải 100.64–100.127), từ Internet không gọi vào được. "
                   "Nhập tên miền DDNS của điểm hoặc IP công khai (mở trang 'IP của tôi' trên một máy đang dùng mạng của điểm). "
                   "Nếu trang modem cũng ghi WAN là địa chỉ này thì điểm đang bị nhà mạng cấp IP dùng chung: xin nhà mạng IP công khai mới cài từ xa được.")
        else:
            cau = (dau + "là địa chỉ nội bộ (chỉ dùng được trong mạng của điểm), không phải IP WAN nên từ xa không gọi vào được. "
                   "Nhập tên miền DDNS của điểm hoặc IP công khai (mở trang 'IP của tôi' trên một máy đang dùng mạng của điểm). "
                   "Đang đứng tại điểm và đã nối WiFi modem thì dùng 'Cài điểm này'.")
        return json.dumps({"co_cua": False, "cam": [], "host": host, "ip": ip, "dung": "noi_bo", "cau": cau}, ensure_ascii=False)
    ghi(f"=== Dò cửa ở {host}" + (f" ({ip})" if ip != host else "") + (f" · thêm cổng {cong} trong link" if cong else "") + " — chỉ đọc, chưa gửi mật khẩu nào ===")
    cua = X.do_cua(ip, ghi, them=(cong,) if cong and cong not in X.CONG_RTSP else ())
    cam = []
    for c in cua["cam"]:
        td = X.tieu_de(ip, c["port"])
        cam.append({"port": c["port"], "nt": c["nt"], "nhan": f"Cam cổng {c['port']} — {X.TEN_NT.get(c['nt'], c['nt'])}" + (f" — «{td}»" if td else "")})
    dung_o = ""
    if cam:
        cau = f"Thấy {len(cam)} cam ở {host}" + ("" if cua["rtsp"] else " · chưa thấy cổng xem hình mở ra ngoài") + ". Kiểm đúng thiết bị của khách rồi mới nhập tài khoản." \
              + (" Có cả trang modem: còn cam khác chưa mở cổng thì bấm 'Mở thêm cam qua modem'." if cua["modem"] else "")
    elif not cua["modem"] and _tx_ip_may() == ip:      # 2.24.0: đang đứng ở chính mạng của điểm → modem không cho gọi vòng ra rồi vào lại
        dung_o = "cung_mang"
        cau = (f"{host} chính là địa chỉ Internet của mạng điện thoại đang dùng — bạn đang ở trong mạng của điểm, nên gọi vòng từ ngoài vào không được. "
               "Đang ở tại điểm thì dùng 'Cài điểm này'; muốn thử đường từ xa thì tắt WiFi, dùng 4G rồi dò lại.")
    elif cua["modem"]:
        cau = (f"Ở {host} thấy trang quản trị modem (cổng {cua['modem'][0]['port']}), chưa có cổng nào mở tới cam. "
               "Nhập tài khoản modem — app sẽ đăng nhập đúng một lần, tự mở cổng tới cam rồi cài tiếp.")
    elif cua.get("tra_loi"):
        cau = (f"Modem ở {host} có trả lời nhưng không mở cổng nào ra ngoài: chưa có luật mở cổng tới cam và trang quản trị modem không mở ra Internet. "
               + (f"(Có cổng {', '.join(map(str, cua['khac']))} mở nhưng app chưa nhận ra là thiết bị gì.) " if cua["khac"] else "")
               + "Cần một người tại chỗ nối WiFi modem và bấm 'Cài điểm này' một lần, hoặc bật 'quản trị từ xa' trên modem rồi dò lại.")
    else:
        cau = (f"Không có gì trả lời ở {host}" + (f" ({ip})" if ip != host else "") + ": địa chỉ sai, điểm đang mất mạng, hoặc nhà mạng cấp IP dùng chung / 4G "
               "nên từ Internet không gọi vào được. Kiểm lại địa chỉ (ưu tiên tên miền DDNS của điểm); đúng địa chỉ mà vẫn vậy thì cần một người tại chỗ bấm 'Cài điểm này' một lần.")
    phien = secrets.token_hex(6)
    co_modem = bool(cua["modem"]) and not cam
    if cam or co_modem:
        _HT.update(phien=phien, host=host, ip=ip, cua=cua, cam=cam)
    return json.dumps({"phien": phien if (cam or co_modem) else "", "co_modem": co_modem, "mo_them": bool(cam) and bool(cua["modem"]), "dung": dung_o,
                       "host": host, "ip": ip, "co_cua": bool(cam), "cau": cau, "cam": cam, "modem": cua["modem"],
                       "rtsp": cua["rtsp"], "biet": _tx_tim_diem(host, ip)}, ensure_ascii=False)


def tx_ho_tro(phien, cong_json, cam_user, cam_pw, ten_mien, ddns_user, ddns_pw, log=print):
    """Bước 2 — làm việc trên đúng các cam người dùng đã tick ở phiên dò `phien`. Mật khẩu chỉ gửi tới địa chỉ IP đã dò và đã xác nhận.
    Không có tên miền → chỉ vào cam + kiểm web/hình, không ghi gì lên cam. Chưa lưu gì xuống máy ngoài nhật ký đã che mật khẩu."""
    import camlink_caixa as X
    goc = _cb(log)
    try:
        chon = [int(p) for p in json.loads(cong_json or "[]")]
    except (ValueError, TypeError):
        chon = []
    co = {c["port"] for c in _HT.get("cam") or []}
    if not phien or _HT.get("phien") != phien or not chon or not set(chon) <= co:
        return json.dumps({"dat": False, "dung": "chua_xac_nhan", "cau": "Chưa xác nhận thiết bị — dò địa chỉ và tick đúng cam cần làm trước khi nhập tài khoản."}, ensure_ascii=False)
    if not _KHOA_CAI.acquire(blocking=False):
        try:
            ten = ten_diem(_DANG_CAI.get("ma"), _DANG_CAI.get("stt"))
        except Exception:
            ten = "một điểm khác"
        return json.dumps({"dat": False, "dung": "ban", "cau": f"Đang cài {ten} — chờ lượt này xong rồi mới làm lượt hỗ trợ."}, ensure_ascii=False)
    _DANG_CAI.update(ma="", stt="")
    try:
        host, ip = _HT["host"], _HT["ip"]
        dom = X.tach_dia_chi(ten_mien)[0]
        dong = []

        def ghi(s):
            dong.append(str(s))
            goc(s)
        ghi("Khởi động: hỗ trợ từ xa theo địa chỉ (không qua dự án)")
        PL = {"ht": {"ten": host, "domain": dom, "u": str(ddns_user or "").strip(), "p": str(ddns_pw or ""), "so": len(chon)}}
        try:
            kq = X.cai(PL, "ht", ip, str(cam_user or "admin").strip(), str(cam_pw or ""), ghi, _ngu=X.NGU, khong_ten_mien=True, chon=chon,
                       _cua=_HT["cua"], nguon="vừa nhập", ten_hien=host)
        except Exception as e:
            kq = {"dat": False, "dung": "loi", "cau": f"Lỗi khi hỗ trợ từ xa: {str(e)[:150]}"}
            ghi("✖ " + kq["cau"])
        kq.pop("cua", None)
        try:
            f = os.path.join(GOC, "ketqua", f"camlink_hotro_{re.sub(r'[^a-z0-9.-]+', '_', host)}_{time.strftime('%H%M')}.txt")
            os.makedirs(os.path.dirname(f), exist_ok=True)
            nd = "\n".join(dong)
            for bi_mat in {str(cam_pw or ""), str(ddns_pw or "")}:
                if bi_mat and len(bi_mat) >= 4:
                    nd = nd.replace(bi_mat, "***")
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(nd)
            kq["nhat_ky"] = f
        except OSError:
            pass
        kq["host"] = host
        _HT.update(kq=kq, chon=chon, cam_user=str(cam_user or "admin").strip(), cam_pw=str(cam_pw or ""), dom=dom,
                   du=str(ddns_user or "").strip(), dp=str(ddns_pw or ""), da_luu=False)
        return json.dumps(kq, ensure_ascii=False)
    finally:
        _DANG_CAI.clear()
        _KHOA_CAI.release()


# ---------- 2.24.0: CÀI TỪ XA QUA CỬA MODEM (anh Huan giao 12/12/2026) — điểm chỉ mở trang quản trị modem, người hỗ trợ có tài khoản modem.
# Đăng nhập đúng MỘT lần mỗi bước (modem VNPT sai 3 lần là khoá) → đọc luật đang có + danh sách máy (chỉ đọc) → người dùng chọn cam →
# thêm luật web + hình tới cam, ĐỌC LẠI từ modem → dò lại từ ngoài → đi tiếp luồng cam đã có. Không đổi mật khẩu, không đụng cấu hình khác của modem.
# Modem thật qua WAN: CHƯA thử trên thiết bị thật (modem giả của bộ thử dựng từ mẫu VNPT AX3000 Tà Lài).
_IP_XUAT_XUONG = ((200, "theo quy ước CamLink"), (13, "Uniview xuất xưởng"), (64, "Hikvision xuất xưởng"), (108, "Dahua xuất xưởng"))


def _tx_ip_may():
    """IP công khai của mạng điện thoại đang dùng ('' nếu không hỏi được). Bộ thử không gọi Internet thật: chỉ dùng khi bài thử gắn hàm giả."""
    f = C.hoi_ip_ngoai
    if os.environ.get("CAMLINK_THU_NOI_BO") and getattr(f, "__name__", "") == "hoi_ip_ngoai":
        return ""
    try:
        return str(f() or "")
    except Exception:
        return ""


def _tx_ghi_modem(dong):
    """Ghi các dòng làm việc với modem ra file nhật ký của lượt hỗ trợ (che mật khẩu) — app bị tắt giữa chừng vẫn còn ghi chép luật đã thêm."""
    try:
        f = os.path.join(GOC, "ketqua", f"camlink_hotro_{re.sub(r'[^a-z0-9.-]+', '_', str(_HT.get('host') or 'diem'))}_modem_{time.strftime('%H%M')}.txt")
        os.makedirs(os.path.dirname(f), exist_ok=True)
        nd = "\n".join(dong)
        mk = str(_HT.get("modem_pw") or "")
        if len(mk) >= 4:
            nd = nd.replace(mk, "***")
        with open(f, "a", encoding="utf-8") as fh:
            fh.write(nd + "\n")
    except OSError:
        pass


def _tx_khoa_ban():
    """Chiếm khoá một-lượt; bận thì trả câu báo."""
    if _KHOA_CAI.acquire(blocking=False):
        _DANG_CAI.update(ma="", stt="")
        return ""
    try:
        ten = ten_diem(_DANG_CAI.get("ma"), _DANG_CAI.get("stt"))
    except Exception:
        ten = "một điểm khác"
    return f"Đang cài {ten} — chờ lượt này xong rồi mới làm lượt hỗ trợ."


def tx_modem_vao(phien, modem_user, modem_pw, log=print):
    """Đăng nhập modem của điểm qua cửa đã dò (đúng 1 lần), đọc luật mở cổng đang có + danh sách máy đang nối (chỉ đọc), rồi đăng xuất.
    Trả JSON {ok, dung, cau, luat: [[cổng, ip]], may: [{ip, ten, mac, nhan, tick}], doc_duoc_may, lan}."""
    import camlink_modem as M
    ghi = _cb(log)

    def tra(**k):
        return json.dumps(k, ensure_ascii=False)
    cua_m = ((_HT.get("cua") or {}).get("modem") or [])
    if not phien or _HT.get("phien") != phien or not cua_m:
        return tra(ok=False, dung="chua_xac_nhan", cau="Chưa dò địa chỉ hoặc địa chỉ này không có trang modem — dò lại trước khi nhập tài khoản modem.")
    if not str(modem_pw or ""):
        return tra(ok=False, dung="thieu", cau="Nhập mật khẩu quản trị modem (không phải mật khẩu WiFi).")
    ban = _tx_khoa_ban()
    if ban:
        return tra(ok=False, dung="ban", cau=ban)
    m = None
    try:
        ip, c = _HT["ip"], cua_m[0]
        user = str(modem_user or "admin").strip()
        ghi(f"-- Đăng nhập modem ở {_HT['host']} cổng {c['port']} (đúng một lần)")
        m, ly = M.vao_tu_xa(ip, c["port"], user, str(modem_pw), c.get("kieu", ""))
        if m is None:
            ghi(f"✖ DỪNG · modem không cho vào: {ly}")
            if "nơi khác" in ly:
                return tra(ok=False, dung="noi_khac", cau="Tài khoản modem này đang được đăng nhập ở nơi khác (ai đó đang mở trang modem trên điện thoại / máy tính). "
                           "Nhờ họ đăng xuất trang modem, hoặc chờ vài phút cho phiên đó tự hết, rồi bấm thử lại. Mật khẩu chưa bị tính là sai; app chưa đổi gì trên modem.")
            if "đang khoá" in ly:
                return tra(ok=False, dung="khoa", cau=f"Modem đang tự khoá đăng nhập vì đã bị nhập sai nhiều lần ({ly.split('(')[-1].split(')')[0]}). "
                           "Chờ hết thời gian khoá (khoảng 3 phút) rồi mới thử lại — thử ngay chỉ làm khoá lâu hơn. App chưa đổi gì trên modem.")
            if "không cho tài khoản" in ly:
                return tra(ok=False, dung="quyen", cau=f"Modem không cho tài khoản này đăng nhập từ xa: {ly}. Cần tài khoản quản trị có quyền cao hơn. App chưa đổi gì trên modem.")
            sai = "không nhận user" in ly or "user/pass" in ly
            return tra(ok=False, dung="sai_pass_modem" if sai else "khong_vao",
                       cau=f"Modem không cho vào: {ly}. App chưa đổi gì trên modem. " + ("Hỏi lại khách đúng user và mật khẩu QUẢN TRỊ modem rồi mới thử lại — modem VNPT sai 3 lần là tự khoá 3 phút." if sai else ""))
        luat = [[int(a), str(b)] for a, b in m.luat()]
        may = M.ds_may(m)
        lan = M.lan_cua(m)[0]
        doc_duoc = bool(may)
        ghi(f"✔ Vào được modem · luật mở cổng đang có: {len(luat)} · " + (f"đọc được {len(may)} máy đang nối" if may else "modem không cho đọc danh sách máy đang nối"))
        co_luat = {b for _, b in luat}
        ds = []
        if may:
            for x in may:
                giong = bool(re.search(r"ipc|cam|hik|dahua|dh-|unv|uniview|oryza|nvr|dvr|kbvision|ezviz|imou|tiandy", x.get("ten", ""), re.I))
                ds.append({"ip": x["ip"], "ten": x.get("ten", ""), "mac": x.get("mac", ""), "tick": giong and x["ip"] not in co_luat,
                           "nhan": f"{x['ip']} — {x.get('ten') or 'không tên'}" + (" (giống cam)" if giong else "") + (" · đã có luật mở cổng" if x["ip"] in co_luat else "")})
        elif lan.count(".") == 3:      # không có danh sách: gợi ý theo dải mạng của modem — KHÔNG tick sẵn, người dùng tự chọn / nhập
            goc3 = lan.rsplit(".", 1)[0]
            for duoi, ly_do in _IP_XUAT_XUONG:
                ipg = f"{goc3}.{duoi}"
                if ipg != lan and ipg not in co_luat:
                    ds.append({"ip": ipg, "ten": "", "mac": "", "tick": False, "nhan": f"{ipg} — {ly_do}"})
        _HT.update(modem_user=user, modem_pw=str(modem_pw), lan=lan, luat=luat, may=[x["ip"] for x in ds], doc_duoc_may=doc_duoc)
        cau = (f"Đã vào modem. Đọc được {len(may)} máy đang nối — tick đúng cam cần mở cổng." if may else
               "Đã vào modem. Modem này không cho đọc danh sách máy đang nối — chọn một IP gợi ý hoặc nhập IP của cam trong mạng (hỏi người lắp, hoặc xem tem / hộp cam).")
        return tra(ok=True, cau=cau, luat=luat, may=ds, doc_duoc_may=doc_duoc, lan=lan)
    except Exception as e:
        ghi(f"✖ Lỗi khi làm việc với modem: {str(e)[:150]}")
        return tra(ok=False, dung="loi", cau=f"Lỗi khi làm việc với modem: {str(e)[:150]}. App chưa thêm gì trên modem.")
    finally:
        M.dong(m)
        _DANG_CAI.clear()
        _KHOA_CAI.release()


def tx_modem_mo(phien, ip_json, log=print):
    """Mở cổng trên modem tới các cam người dùng đã chọn (tối đa 4): mỗi cam một cổng web + một cổng hình, đọc lại từ modem, rồi dò lại từ ngoài.
    Mỗi mục là "IP" hoặc "IP:cổng web của cam". Cam ở IP quy ước CamLink (.200–.205) → cổng theo quy ước (thay modem xong chỉ cần mở lại luật);
    còn lại mặc định web 80, hình 554. Cổng hình mở rồi mà từ ngoài không thông (nhà mạng chặn 554) → tự mở thêm một cổng hình khác.
    Trả JSON như tx_do (co_cua, cam, cau) kèm luat_them: [{ten, ngoai, ip, trong, loai, doc_lai, co_san}]."""
    import ipaddress
    import camlink_caixa as X
    import camlink_modem as M
    goc_ghi = _cb(log)
    dong = []

    def ghi(x):
        dong.append(str(x))
        goc_ghi(x)

    def tra(**k):
        return json.dumps(k, ensure_ascii=False)
    if not phien or _HT.get("phien") != phien or not _HT.get("modem_pw"):
        return tra(co_cua=False, cam=[], dung="chua_xac_nhan", cau="Chưa đăng nhập modem ở phiên này — nhập tài khoản modem trước.")
    lan = _HT.get("lan") or ""
    ds = []      # [(ip, cổng web trong, cổng hình trong, cổng ngoài ưu tiên web, cổng ngoài ưu tiên hình, tĩnh?)]
    hop_le = True
    try:
        muc = [str(x).strip() for x in json.loads(ip_json or "[]")][:4]
    except (ValueError, TypeError):
        muc = []
    for x in muc:
        ipc, _, cg = x.partition(":")
        try:
            a = ipaddress.ip_address(ipc)
            cg = int(cg) if cg else 0
        except ValueError:
            hop_le = False
            break
        if ipc in (lan, _HT.get("ip")) or not (a.is_private or a.is_loopback) or not (0 <= cg < 65536) or (lan and ipc.rsplit(".", 1)[0] != lan.rsplit(".", 1)[0]):
            hop_le = False
            break
        k = int(ipc.rsplit(".", 1)[1]) - 200
        if cg:
            ds.append((ipc, cg, 554, None, None, 0 <= k < len(C.HTTP)))
        elif 0 <= k < len(C.HTTP):      # IP quy ước CamLink: cam n ở .200+n-1, web 8080+n-1, hình theo C.RTSP — cổng ngoài = cổng trong như lúc cài tại chỗ
            ds.append((ipc, C.HTTP[k], C.RTSP[k], C.HTTP[k], C.RTSP[k], True))
        else:
            ds.append((ipc, 80, 554, None, None, False))
    if not ds or not hop_le:
        return tra(co_cua=False, cam=[], dung="ip_sai", cau="IP cam phải là địa chỉ trong mạng của modem"
                   + (f" (dạng {lan.rsplit('.', 1)[0]}.x, khác {lan})" if lan else "") + ", có thể kèm cổng web của cam (vd 192.168.1.13:8088) — kiểm lại rồi nhập lại. App chưa thêm gì trên modem.")
    ban = _tx_khoa_ban()
    if ban:
        return tra(co_cua=False, cam=[], dung="ban", cau=ban)
    m = None
    try:
        ip_wan, cua, c = _HT["ip"], _HT["cua"], _HT["cua"]["modem"][0]
        ghi(f"=== Mở cổng trên modem {_HT['host']} tới {len(ds)} cam: {', '.join(x[0] for x in ds)} — {time.strftime('%d/%m/%Y %H:%M')}")
        m, ly = M.vao_tu_xa(ip_wan, c["port"], _HT["modem_user"], _HT["modem_pw"], c.get("kieu", ""))
        if m is None:
            ghi(f"✖ DỪNG · modem không cho vào lại: {ly}")
            return tra(co_cua=False, cam=[], dung="khong_vao", cau=f"Modem không cho vào lại: {ly}. App chưa thêm gì trên modem.")
        co = [(int(a), str(b)) for a, b in m.luat()]
        ban_cong = {a for a, _ in co} | {x["port"] for x in cua["modem"]} | {x["port"] for x in cua["cam"]} | set(cua["rtsp"]) | set(cua["khac"])
        them, loi = [], []

        def mo_mot(ipc, loai, trong, uu_tien, ung_vien):
            duoi = ipc.rsplit(".", 1)[1]
            ten = f"cam_{duoi}_{loai}" + ("" if not any(t["ten"] == f"cam_{duoi}_{loai}" for t in them) else "_2")
            ung_vien = ([uu_tien] if uu_tien else []) + [p for p in ung_vien if p != uu_tien]
            san = next((a for a, b in co if b == ipc and a in ung_vien and not any(t["ngoai"] == a for t in them)), None)
            ngoai = san or next((p for p in ung_vien if p not in ban_cong), None)
            if ngoai is None:
                loi.append(f"hết cổng {loai} trống cho {ipc}")
                ghi(f"   ✖ {ten}: không còn cổng ngoài nào trống")
                return None
            ban_cong.add(ngoai)
            ok, tb = (True, f"modem đã có sẵn luật {ngoai} → {ipc}") if san else m.them_nat(ten, ngoai, ipc, trong)
            doc_lai = any(a == ngoai and b == ipc for a, b in m.luat()) if ok else False
            ghi(f"   {'✔' if doc_lai else '✖'} {ten}: cổng ngoài {ngoai} → {ipc}:{trong} — {tb}" + (" · đọc lại từ modem: có" if doc_lai and not san else ""))
            if not doc_lai:
                loi.append(f"{ten}: {tb}")
                return None
            r = {"ten": ten, "ngoai": ngoai, "ip": ipc, "trong": trong, "loai": loai, "doc_lai": True, "co_san": bool(san)}
            them.append(r)
            return r
        for ipc, w, r, uw, ur, _ in ds:
            mo_mot(ipc, "web", w, uw, [p for p in X.CONG_WEB if p >= 1024])
            mo_mot(ipc, "rtsp", r, ur, list(X.CONG_RTSP))
        web = [x for x in them if x["loai"] == "web"]
        if not web:
            return tra(co_cua=False, cam=[], dung="khong_mo", luat_them=them, cau="Modem không nhận luật mở cổng: " + "; ".join(loi)[:300] + ".")

        def do_lai():
            cu = None
            for _ in range(max(1, int(X.CHO_LUAT // 3))):      # luật vừa thêm cần vài giây mới có tác dụng; web và hình có thể thông lệch nhau — không kết luận sớm
                cu = X.do_cua(ip_wan, ghi, them=tuple(x["ngoai"] for x in them if x["loai"] == "web"))
                if {x["ngoai"] for x in them if x["loai"] == "web"} <= {x["port"] for x in cu["cam"]} and {x["ngoai"] for x in them if x["loai"] == "rtsp"} <= set(cu["rtsp"]):
                    break
                X.NGU(3)
            return cu
        ghi("-- Dò lại từ ngoài qua các cổng vừa mở (chỉ đọc)")
        cua2 = do_lai()
        chan = []      # cổng hình có luật mà từ ngoài không thông, trong khi web của chính cam đó thông → nhiều khả năng nhà mạng chặn cổng
        for x in [t for t in them if t["loai"] == "rtsp" and t["ngoai"] not in cua2["rtsp"]]:
            w = next((t for t in web if t["ip"] == x["ip"]), None)
            if w and w["ngoai"] in {y["port"] for y in cua2["cam"]}:
                ghi(f"   ⚠ cổng hình {x['ngoai']} đã có luật nhưng từ ngoài không thông (web của cam này thì thông) → mở thêm một cổng hình khác")
                moi_r = mo_mot(x["ip"], "rtsp", x["trong"], None, [p for p in X.CONG_RTSP if p != x["ngoai"]])
                chan.append((x, moi_r))
        if any(r for _, r in chan):
            cua2 = do_lai()
        cam = []
        for x in cua2["cam"]:
            w = next((y for y in web if y["ngoai"] == x["port"]), None)
            cam.append({"port": x["port"], "nt": x["nt"], "nhan": f"Cam cổng {x['port']} — {X.TEN_NT.get(x['nt'], x['nt'])}" + (f" — vừa mở qua modem → {w['ip']}" if w else "")})
        thieu = [y for y in web if y["ngoai"] not in {x["port"] for x in cua2["cam"]}]
        _HT.update(cua=cua2, cam=cam, luat_them=(_HT.get("luat_them") or []) + [x for x in them if not x["co_san"]])
        y_ = []
        if cam:
            y_.append(f"Đã mở cổng trên modem, từ ngoài thấy {len(cam)} cam. Kiểm đúng thiết bị rồi nhập tài khoản cam.")
        for y in thieu:
            y_.append(f"Cổng {y['ngoai']} → {y['ip']}:{y['trong']} " + ("đã có sẵn luật" if y["co_san"] else f"đã mở (luật «{y['ten']}» còn trên modem)")
                      + " nhưng không thấy cam trả lời ở đó: IP này có thể không phải cam, cam đang tắt, hoặc cam dùng cổng web khác — nhập lại dạng IP:cổng.")
        for x, moi_r in chan:
            y_.append(f"Cổng hình {x['ngoai']} có luật nhưng từ ngoài không thông (nhiều khả năng nhà mạng chặn cổng này)"
                      + (f" → đã mở thêm cổng hình {moi_r['ngoai']}" + ("" if moi_r["ngoai"] in cua2["rtsp"] else " nhưng cũng chưa thông") if moi_r else " và không còn cổng hình trống để thay")
                      + f"; luật «{x['ten']}» còn trên modem.")
        tu_dong = [ipc for ipc, _, _, _, _, tinh in ds if not tinh and any(t["ip"] == ipc and t["ngoai"] in {c2["port"] for c2 in cua2["cam"]} for t in web)]
        if tu_dong:
            y_.append(f"Lưu ý: IP {', '.join(tu_dong)} nhiều khả năng do modem cấp tự động nên có thể đổi sau khi cam / modem khởi động lại, lúc đó luật hết tác dụng — "
                      "nên đặt IP tĩnh cho cam hoặc gán cố định IP này cho cam trên modem.")
        if loi:
            y_.append("Chưa làm được: " + "; ".join(loi)[:200] + ".")
        return tra(phien=phien, host=_HT["host"], ip=ip_wan, co_cua=bool(cam), cam=cam, cau=" ".join(y_), luat_them=them, rtsp=cua2["rtsp"], modem=cua2["modem"])
    except Exception as e:
        ghi(f"✖ Lỗi khi mở cổng trên modem: {str(e)[:150]}")
        return tra(co_cua=False, cam=[], dung="loi", cau=f"Lỗi khi mở cổng trên modem: {str(e)[:150]}. Xem Nhật ký lần chạy để biết luật nào đã thêm.")
    finally:
        M.dong(m)
        _tx_ghi_modem(dong)
        _DANG_CAI.clear()
        _KHOA_CAI.release()


def tx_bo():
    """Người dùng chọn KHÔNG LƯU (mặc định): bỏ phiên — tài khoản cam / DDNS của khách chỉ từng nằm trong bộ nhớ, không còn ở đâu trên máy."""
    _HT.clear()
    return ""


def tx_ds_luu():
    """Nơi có thể lưu lượt hỗ trợ: các dự án đang có và điểm của từng dự án (điểm đang mang tên miền khác thì không đưa ra). JSON [{ma, ten, diem: [{stt, nhan}]}]."""
    dom = str(_HT.get("dom") or (_HT.get("kq") or {}).get("ten_mien_cam") or _HT.get("host") or "").lower()
    out = []
    for ma, da in _cac_du_an().items():
        diem = []
        for k in sorted(da.get("diem", {}), key=lambda x: int(x) if str(x).isdigit() else 9999):
            d = da["diem"][k]
            cu = str(d.get("domain") or "").strip().lower()
            if not cu or cu == dom:
                diem.append({"stt": str(k), "nhan": f"Điểm {_so_hien(d, k)}: {d.get('ten', '')}" + (" (chưa có tên miền)" if not cu else " (đúng tên miền này)")})
        out.append({"ma": ma, "ten": da.get("ten", ma), "diem": diem})
    return json.dumps(out, ensure_ascii=False)


def tx_luu(ma, ten_du_an, stt, ten_diem_moi):
    """Lưu lượt hỗ trợ vừa xong thành điểm để theo dõi tiếp: ma="" → dự án MỚI tên `ten_du_an`; stt="" → điểm MỚI tên `ten_diem_moi` trong dự án `ma`.
    Điểm có sẵn đang mang tên miền khác thì từ chối (không ghi đè). Trả JSON {ma, stt, ten} hoặc {loi}."""
    def loi(c):
        return json.dumps({"loi": c}, ensure_ascii=False)
    kq = _HT.get("kq")
    if not kq or _HT.get("da_luu"):
        return loi("Không còn lượt hỗ trợ nào để lưu (đã lưu rồi, hoặc đã chọn không lưu).")
    if not kq.get("cam"):
        return loi("Lượt vừa rồi chưa vào được cam nào nên không có gì để lưu.")
    host, ip = _HT["host"], _HT["ip"]
    dom = _HT.get("dom") or kq.get("ten_mien_cam") or host      # ưu tiên tên miền (IP WAN hay đổi); không có tên miền nào thì dùng chính địa chỉ đã nhập
    ma, stt = str(ma or "").strip(), str(stt or "").strip()
    if ma:
        try:
            da = _doc_du_an(ma)
        except (OSError, ValueError):
            return loi("Không mở được dự án đã chọn.")
    else:
        ten = re.sub(r"\s+", " ", str(ten_du_an or "")).strip() or f"Hỗ trợ {host}"
        goc_ma = ma = _ma(ten)
        i = 2
        while os.path.exists(os.path.join(_thu_muc_du_an(), ma + ".json")):
            ma, i = f"{goc_ma}-{i}", i + 1
        da = {"ten": ten, "diem": {}, "toa_do": {}, "da_xong": {}, "ho_so": {}}
    if stt:
        d = (da.get("diem") or {}).get(stt)
        if d is None:
            return loi("Không thấy điểm đã chọn trong dự án.")
        cu = str(d.get("domain") or "").strip().lower()
        if cu and cu != dom:
            return loi(f"Điểm này đang mang tên miền {cu}, khác {dom} của lượt vừa làm — app không ghi đè. Chọn điểm khác hoặc lưu thành điểm mới.")
    else:
        so = [int(k) for k in da.get("diem", {}) if str(k).isdigit()]
        stt = str(max(so) + 1 if so else 1)
        d = da.setdefault("diem", {}).setdefault(stt, {"ten": re.sub(r"\s+", " ", str(ten_diem_moi or "")).strip() or host, "so": 0, "domain": "", "u": "", "p": ""})
    d["domain"] = dom
    if _HT.get("du") and not d.get("u"):
        d["u"], d["p"] = _HT["du"], _HT.get("dp", "")
    d["so"] = max(int(d.get("so") or 0), len(kq["cam"]))
    cd = C.doc_cai_dat()
    rieng = dict(d.get("rieng") or {})
    for k, mac in (("cam_user", "admin"), ("cam_pw", ""), ("modem_user", "admin"), ("modem_pw", "")):
        if _HT.get(k) and _HT[k] != cd.get(k, mac):
            rieng[k] = _HT[k]
    if rieng:
        d["rieng"] = rieng
    da.setdefault("cai_tu_xa", {})[stt] = {"host": ip, "cam": kq["cam"]}
    if _HT.get("luat_them"):      # 2.24.0: các luật app đã mở trên modem của điểm (tên, cổng ngoài → IP:cổng trong) — để sau này biết cái gì do app thêm
        da["cai_tu_xa"][stt]["luat"] = _HT["luat_them"]
    if kq.get("dat"):
        da.setdefault("da_xong", {})[stt] = time.strftime("%d/%m/%Y %H:%M") + " (từ xa)"
    _ghi_du_an(ma, da)
    _HT.clear()
    _HT.update(da_luu=True)
    return json.dumps({"ma": ma, "stt": stt, "ten": f"{da.get('ten', '')} · {d.get('ten', '')}", "dat": bool(kq.get("dat"))}, ensure_ascii=False)


LUOT_TOI_DA = 3


def _con_do(da, stt, ls=None):
    """Lần cài trước còn việc chưa xong (không tính ghi chú phụ) và chưa thấy cam của điểm chạy → chưa phải "đã cài"."""
    if (da.get("da_xong") or {}).get(stt) or any(c.get("muc") == "xanh" for c in ((ls or {}).get(stt) or {}).get("cam", [])):
        return False
    return any(not b.get("xong") and not b.get("ghi_chu") for b in ((da.get("ho_so") or {}).get(stt) or {}).get("bao_cao") or [])


def _chay_that(ma, stt, may_ip, gw, log, nguon=""):
    log = _cb(log)
    C.LOG_CB, C.GW = log, gw or None
    if may_ip:
        os.environ["CAMLINK_MAY"] = may_ip
    try:
        lam_moi_so_cam(ma, stt, log)      # 2.17.5: đích = số cam ghim LiteMark mới nhất
    except Exception:
        pass
    da = _doc_du_an(ma)
    C.MAX_CAM = so_cam_toi_da(ma)
    C.PHU_LY.clear()
    C.PHU_LY.update(da["diem"])
    C.NHAT_KY.clear()
    C.CAN_MAU.clear()
    log(f"Dự án: {da['ten']}")
    cd = C.cd_diem(da["diem"][stt], C.doc_cai_dat())      # user/pass nhập riêng cho điểm được ưu tiên hơn mặc định
    if da["diem"][stt].get("rieng"):
        log("Điểm này dùng user/pass RIÊNG do người dùng nhập (mặc định của hệ thống giữ nguyên).")
    cd0 = C.doc_cai_dat()
    C.CHUM["cam"], C.CHUM["modem"] = _chum_khoa(cd, cd0, "cam"), _chum_khoa(cd, cd0, "modem")
    do = [b for b in (da.get("ho_so", {}).get(stt, {}).get("bao_cao") or []) if not b.get("xong")]
    if do:      # Huan chốt 25/11: lần cài kế tiếp chỉ đi sửa việc CHƯA xong; việc đã xong kiểm nhanh thấy còn đúng thì giữ nguyên
        log(f"Lần trước còn dở {len(do)} việc: " + ", ".join(b.get("ngan") or b.get("viec", "") for b in do)
            + " → lần này chỉ xử lý các việc đó; việc đã xong giữ nguyên.")
    if nguon:
        C.log(f"Khởi động: {nguon}")      # 2.18.2: lượt cài do đâu bắt đầu (tự cài theo GPS / bấm tay / cài lại) — để đọc nhật ký biết ngay
    C.CAP.clear()      # 2.33.0: sổ cấp IP theo MAC của điểm, lưu xuống máy ngay lúc cấp
    C.CAP.update({m: dict(r) for m, r in ((da.get("cap_ip") or {}).get(stt) or {}).items()})

    def _luu_cap(cap):
        x = _doc_du_an(ma)
        x.setdefault("cap_ip", {})[stt] = cap
        _ghi_du_an(ma, x)
    C.CAP_GHI = _luu_cap
    C.MO_SOM.clear()
    co_ghi_de, co_cai_thieu, truoc = C.GHI_DE_DDNS, C.CAI_THIEU, None
    khoa_n = (str(ma), str(stt))
    n_nhap = _SO_NHAP.pop(khoa_n, 0)      # chỉ lượt cài thủ công vừa nhập số cam mới có; cài tự động thì 0 → quét đếm như cũ
    if not n_nhap and str(nguon).startswith("cài lại") and _NHAP_CUOI.get("khoa") == khoa_n:
        n_nhap = _NHAP_CUOI.get("n", 0)      # chạy lại cùng điểm (nhập lại mật khẩu): vẫn theo số người cài vừa nhập
    _NHAP_CUOI.clear()
    if n_nhap:
        _NHAP_CUOI.update(khoa=khoa_n, n=n_nhap)
    C.SO_NHAP = n_nhap
    C.CAP_TU = time.time()
    try:
        for luot in range(1, LUOT_TOI_DA + len(C.HTTP) + 1):      # 2.33.0: còn cam dở vì chưa lên kịp thì app TỰ làm tiếp, không bắt thợ bấm lại
            C.chay(stt, cd["cam_user"], cd["cam_pw"], cd.get("modem_user", "admin"), cd.get("modem_pw", "admin"))
            con = (C.DUNG.get("cau"), C.DUNG.get("con_goc"), [k.get("ok") for k in C.KQ_CUOI.get("cam", [])])
            if C.DUNG.get("buoc") != "cau_hinh" or C.DUNG.get("loai") not in ("loi", "rtsp") or C.MODEM_TU_CHOI or con == truoc or (luot >= LUOT_TOI_DA and not C.DUNG.get("con_goc")):      # còn cam ở IP gốc thì làm tới hết, không dừng theo số lượt
                break
            truoc = con
            log(f"↻ Còn cam chưa xong → app tự làm tiếp (lượt {luot + 1}/{LUOT_TOI_DA}), không cần bấm lại")
            C.GHI_DE_DDNS, C.CAI_THIEU = co_ghi_de, co_cai_thieu
    finally:
        C.CAP_GHI = None
        C.SO_NHAP = 0
    for loai, kd in list(C.KHOA_DUNG.items()):      # thiết bị vào được bằng khoá dự phòng → ghi nhớ RIÊNG cho điểm (mặc định giữ nguyên)
        r = da["diem"][stt].setdefault("rieng", {})
        r[loai + "_user"], r[loai + "_pw"] = kd[0], kd[1]
        log(f"✎ Điểm {stt}: {loai} vào được bằng mật khẩu mặc định của hệ thống (mật khẩu riêng của điểm không đúng) → đã sửa lại phần riêng của điểm (kiểm tra / sửa từ xa sau này dùng đúng mật khẩu đó).")
    if C.TM_LECH.get("chac") and str(C.TM_LECH.get("stt")) == str(stt):      # 18/12: tên miền trên cam trỏ đúng IP của điểm → là tên miền của điểm, tự nhận
        tm_c, tm_a = C.TM_LECH["cam"], C.TM_LECH.get("app") or "(chưa có)"
        loi_tm = _nhan_tm_cam(da, stt, tm_c, "cam đang chạy tên miền này và nó trỏ đúng IP của điểm, tự nhận lúc cài")
        if loi_tm:
            log("⚠ " + loi_tm)
        else:
            C.TM_LECH = {}
            log(f"✎ Điểm {stt}: tên miền của điểm là {tm_c} (đang chạy trên cam, trỏ đúng IP của điểm). Tên cũ {tm_a} đã trả về danh sách chờ.")
    if C.KQ_CUOI.get("stt") == stt and da_cai_xong(C.KQ_CUOI, C.DUNG):      # trước đây: có chữ "ĐẠT" bất kỳ (kể cả "thử No-IP: ĐẠT") là coi đã cài
        da.setdefault("da_xong", {})[stt] = time.strftime("%d/%m %H:%M")
    else:
        (da.get("da_xong") or {}).pop(stt, None)
    if C.KQ_CUOI.get("stt") == stt:   # hồ sơ điểm: để sau này kiểm tra / sửa từ xa
        k = C.KQ_CUOI
        da.setdefault("ho_so", {})[stt] = {"luc": time.strftime("%d/%m/%Y %H:%M"), "wan": k.get("wan", ""),
                                           "gw": k.get("gw", ""), "upnp": k.get("upnp"), "luat": k.get("luat", []),
                                           "web_modem": k.get("web_modem", 0), "https": k.get("https", []), "viec_con": k.get("viec_con", []), "bao_cao": k.get("bao_cao", []),
                                           "wan_modem": k.get("wan_modem", ""), "ip_ngoai": k.get("ip_ngoai", ""), "modem_kieu": k.get("modem_kieu", ""),
                                           "sua_tu_xa": k.get("sua_tu_xa") or {},
                                           "cam": [{"so": c["so"], "ip": c["ip"], "mac": c.get("mac", ""),
                                                    "model": c.get("model", ""), "ok": bool(c.get("ok"))} for c in k.get("cam", [])]}
        ok = [c["so"] for c in k.get("cam", []) if c.get("ok")]
        if ok:
            _ghi_cam_ok(da, stt, ok, f"app cài {time.strftime('%d/%m')}")
            da.setdefault("cai_luc", {})[stt] = time.time()
            (da.get("cai_tay") or {}).pop(stt, None)
        # Số cam của điểm theo SỰ THẬT vừa đếm tại chỗ: file/ghim ghi ít hơn (vd "0 cam") thì nâng lên, để Giám sát / Kiểm tra từ xa
        # hiện đủ cam. Không tự GIẢM (cam có thể đang mất điện) — giảm thì người dùng sửa tay.
        x_d = da["diem"][stt]
        n_that = max([len(k.get("cam", []))] + [int(c.get("so") or 0) for c in k.get("cam", [])] + [int(r.get("so") or 0) + 1 for r in C.CAP.values()])      # 17/12: kết quả chỉ còn cam 2 thì điểm vẫn là 2 cam
        import camlink_tuxa as T_
        if T_.nguoi_chot_so(x_d):      # 18/12 TT36: số người dùng đã chốt thì lượt cài không tự nâng; thấy nhiều hơn thì báo để người dùng sửa
            if n_that > T_.so_chot(x_d):
                log(f"⚠ Điểm {stt}: lượt cài thấy {n_that} cam, số đã chốt là {T_.so_chot(x_d)} cam → giữ số đã chốt. Điểm thật có {n_that} cam thì sửa số cam của điểm.")
        elif n_that > int(x_d.get("so") or 0):
            x_d.setdefault("goc", {"so": x_d.get("so"), "bs": x_d.get("bs")})
            cu_so = int(x_d.get("so") or 0)
            x_d["so"], x_d["so_thuc"] = n_that, n_that
            x_d.setdefault("hieu_chinh", []).append({"luc": time.strftime("%d/%m/%Y %H:%M"), "ly_do": "đếm thực tế lúc cài tại chỗ", "cu": cu_so, "moi": n_that})
            log(f"✎ Điểm {stt}: ghi nhận {n_that} cam thực tế (trước ghi {cu_so}) → Giám sát và Kiểm tra từ xa sẽ hiện đủ {n_that} cam.")
    _ghi_du_an(ma, da)
    try:   # ghi ngược tên miền + MAC về ghim LiteMark (lúc này đang trong WiFi modem: chỉ xếp hàng, gửi khi có 4G)
        if str(C.TM_LECH.get("stt")) == str(stt) and C.TM_LECH.get("cam"):      # 18/12 (TT08): tên miền còn lệch với cam → chưa ghi gì lên ghim, chờ người dùng chốt
            log(f"   · Chưa ghi tên miền lên ghim LiteMark: cam đang dùng {C.TM_LECH['cam']}, app lưu {C.TM_LECH.get('app') or '(chưa có)'} — chốt tên miền xong app mới ghi")
        else:
            _xep_gan_nguoc(ma, da, stt)
    except Exception as e:
        log(f"⚠ xếp hàng ghi ngược LiteMark: {e}")
    # đổi tên nhật ký cho có tên dự án, tránh lẫn giữa các dự án
    d = os.path.join(GOC, "ketqua")
    for f in sorted(os.listdir(d), key=lambda x: os.path.getmtime(os.path.join(d, x)), reverse=True)[:3]:
        if f.startswith(f"camlink_diem{stt}_") and f.endswith(".txt"):
            os.replace(os.path.join(d, f), os.path.join(d, f"camlink_{ma}_{f[len('camlink_'):]}"))
            break


def thu_mau(may_ip, gw, log):
    log = _cb(log)
    C.LOG_CB, C.GW = log, gw or None
    if may_ip:
        os.environ["CAMLINK_MAY"] = may_ip
    cd = C.doc_cai_dat()
    return C.thu(cd.get("cam_user", ""), cd.get("cam_pw", "")) or ""


def thu_mau_tu_xa(host, port, user, pw, log):
    """2.18.1 — thu mẫu đầu ghi Hik qua tên miền (CHỈ ĐỌC). Trả đường dẫn file zip, "" nếu không thu được."""
    import camlink_daughi as DG
    host = re.sub(r"^https?://", "", (host or "").strip()).split("/")[0]
    if ":" in host:
        host, port = host.rsplit(":", 1)
    return DG.thu_mau_tu_xa(host, int(port or 80), (user or "admin").strip(), pw or "", C.thu_muc_ra(), _cb(log)) or ""


def file_ket_qua_moi_nhat():
    d = os.path.join(GOC, "ketqua")
    fs = sorted((os.path.join(d, f) for f in os.listdir(d)), key=os.path.getmtime, reverse=True)
    out, co_txt, co_zip = [], False, False
    for f in fs:
        if f.endswith(".txt") and not co_txt:
            out.append(f); co_txt = True
        if f.endswith(".zip") and not co_zip and time.time() - os.path.getmtime(f) < 1800:
            out.append(f); co_zip = True
        if f.endswith(".jpg") and os.path.basename(f).startswith("anh_") and time.time() - os.path.getmtime(f) < 1800:
            out.append(f)
    return out


# ------------------------------------------------------------------ 1.2: kiểm tra từ xa + tóm tắt kết quả
def khoang_cach_den(ma, stt, lat, lng):
    """Mét từ vị trí hiện tại tới điểm; -1 nếu điểm không có toạ độ."""
    try:
        td = _doc_du_an(ma).get("toa_do", {}).get(stt)
    except (OSError, ValueError):
        td = None
    return int(C.khoang_cach((lat, lng), td)) if td else -1


def ten_diem(ma, stt):
    da = _doc_du_an(ma)
    d = da["diem"][stt]
    return f"[{da['ten']}] điểm {_so_hien(d, stt)}: {d['ten']} ({d['so']} cam)"


def tom_tat():
    """Đọc nhật ký lượt vừa chạy → [trạng thái 'DAT'|'CHUA'|'LOI', nội dung ngắn]."""
    nk = C.NHAT_KY
    cam = [l for l in nk if re.match(r"^ Cam \d+:", l)]
    dat = [l for l in cam if "ĐẠT" in l]
    luat = next((l.strip() for l in nk if "luật" in l and ("Mở" in l or "UPnP" in l)), "")
    loi = [l.strip() for l in nk if l.strip().startswith("✖")]
    canh = [l.strip() for l in nk if l.strip().startswith("⚠") and "DDNS có thể mất" not in l]
    dong = []
    if cam:
        dong.append(f"Cam đạt: {len(dat)}/{len(cam)}")
    if luat:
        dong.append(luat.lstrip("✔⚠ "))
    dong += loi + canh
    if loi or not cam:
        tt = "LOI"
    elif len(dat) < len(cam) or canh:
        tt = "CHUA"
    else:
        tt = "DAT"
    return [tt, "\n".join(dong) or "Không có kết quả."]


def kiem_tra_tu_xa(ma, stt, log):
    """Chỉ ĐỌC qua Internet (tên miền + port), không thay đổi gì trên thiết bị."""
    import ipaddress, socket
    log = _cb(log)
    C.LOG_CB = log
    C.NHAT_KY.clear()
    global _TUXA
    _TUXA = (ma, stt)
    da = _doc_du_an(ma)
    d = da["diem"][stt]
    dom = d["domain"]
    C.log(f"KIỂM TRA TỪ XA — [{da['ten']}] điểm {stt}: {d['ten']}")
    C.log("Chỉ đọc qua Internet, không thay đổi gì trên cam hay modem.")
    if not dom:
        C.log("✖ Điểm này chưa có tên miền DDNS → chưa kiểm tra từ xa được. Nạp file tên miền hoặc nhập tên miền khi cài điểm.")
        return tom_tat_tu_xa(0, d["so"])
    try:
        ip = socket.gethostbyname(dom)
    except OSError:
        ip = None
    if not ip:
        C.log(f"✖ {dom} không phân giải được → tên miền chưa tạo / hết hạn No-IP, hoặc điện thoại chưa có Internet")
        return tom_tat_tu_xa(0, d["so"])
    a = ipaddress.ip_address(ip)
    if (a.is_private or a in ipaddress.ip_network("100.64.0.0/10")) and not os.environ.get("CAMLINK_THU_NOI_BO"):
        C.log(f"✖ {dom} đang trỏ IP nội bộ {ip} → DDNS trên cam 1 cập nhật sai")
        return tom_tat_tu_xa(0, d["so"])
    C.log(f"✔ {dom} → {ip}")
    cd = C.doc_cai_dat()
    tot = sai_pass = 0
    for i in range(d["so"]):
        http, rtsp = C.HTTP[i], C.RTSP[i]
        mh, mr = C.mo(dom, http, 4), C.mo(dom, rtsp, 4)
        ghi = ""
        if mh:
            ov = C.Onvif(dom, http, cd.get("cam_user", "admin"), cd.get("cam_pw", ""))
            if ov.co():
                try:
                    tt = ov.thong_tin()
                    ghi = f" — {tt['hang']} {tt['model']}".rstrip()
                except Exception:
                    ghi = " — port mở nhưng user/pass cam trong app SAI"
                    sai_pass += 1
        ok = mh and mr and "SAI" not in ghi
        tot += ok
        C.log(f" Cam {i + 1}: HTTP {http} {'mở' if mh else 'ĐÓNG'} · RTSP {rtsp} {'mở' if mr else 'ĐÓNG'}{ghi}  {'ĐẠT' if ok else 'CHƯA'}")
    if tot < d["so"]:
        C.log("⚠ Port ĐÓNG: modem chưa mở port đó, cam đổi IP, hoặc cam mất điện/mất mạng")
    if sai_pass:
        C.log("⚠ User/pass cam lưu trong app không đúng với cam → không chụp được ảnh; sửa ở nút \"User / pass cam và modem\"")
    return tom_tat_tu_xa(tot, d["so"])


_TUXA = ("du-an", "0")


def tom_tat_tu_xa(tot, so):
    try:
        f = os.path.join(GOC, "ketqua", f"camlink_{_TUXA[0]}_tuxa_diem{_TUXA[1]}_{time.strftime('%H%M')}.txt")
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("\n".join(C.NHAT_KY))
    except OSError:
        pass
    loi = [l.strip() for l in C.NHAT_KY if l.strip().startswith(("✖", "⚠"))]
    tt = "DAT" if tot == so and so else ("LOI" if tot == 0 else "CHUA")
    return [tt, "\n".join([f"Cam xem được từ ngoài: {tot}/{so}"] + loi)]


# ------------------------------------------------------------------ 1.3: bằng chứng qua tên miền + dữ liệu sơ đồ
def _file_so_do(ma, stt):
    return os.path.join(GOC, "ketqua", f"sodo_{ma}_{stt}.json")


def _chot_ddns(ma, stt, dat, wan, ip):
    """Bước 6 để dòng "Tên miền DDNS" ở trạng thái ĐANG CHỜ; đo xong ở bước bằng chứng thì chốt ✔ / ✖ vào hồ sơ điểm."""
    try:
        da = _doc_du_an(ma)
        doi = False
        for b in ((da.get("ho_so") or {}).get(stt) or {}).get("bao_cao") or []:
            if b.get("ngan") == "Tên miền DDNS" and b.get("cho"):
                b.pop("cho", None)
                b.pop("ghi_chu", None)
                b["xong"] = bool(dat)
                b["ly_do"] = "" if dat else f"tên miền vẫn trỏ {ip or '(chưa có IP)'}, chưa về IP của điểm {wan} sau {max(1, C.CHO_DDNS // 60)} phút — kiểm tra tài khoản No-IP của tên miền"
                doi = True
        if doi:
            _ghi_du_an(ma, da)
        for b in (C.KQ_CUOI.get("bao_cao") or []) if C.KQ_CUOI.get("stt") == stt else []:
            if b.get("ngan") == "Tên miền DDNS" and b.get("cho"):
                b.pop("cho", None)
                b.pop("ghi_chu", None)
                b["xong"] = bool(dat)
        if C.KQ_CUOI.get("stt") == stt:
            C.KQ_CUOI["cho_ddns"] = 0
    except Exception:
        pass


def bang_chung(ma, stt, log):
    """Gọi vào TÊN MIỀN:port như IOC: đăng nhập cam, chụp ảnh, lấy luồng RTSP.
    Kotlin chạy hàm này qua mạng di động (4G) để là kiểm tra từ ngoài thật."""
    import socket
    log = _cb(log)
    C.LOG_CB = log
    da = _doc_du_an(ma)
    try:   # đang ở 4G: gửi bù tên miền/MAC vừa cài về ghim LiteMark
        import camlink_litemark as L
        L.gui_bu_gan(ma, log)
    except Exception:
        pass
    d = da["diem"][stt]
    dom = d["domain"]
    cd = C.doc_cai_dat()
    kq = dict(C.KQ_CUOI) if C.KQ_CUOI.get("stt") == stt and C.KQ_CUOI.get("domain") == dom else {}
    kq.setdefault("domain", dom)
    kq.setdefault("ten", d["ten"])
    kq.setdefault("stt", stt)
    kq["du_an"] = da["ten"]
    if getattr(C, "LY_DO_0CAM", {}).get("stt") == stt:      # lượt cài vừa rồi không vào được cam nào → nói rõ vì sao
        kq["ly_do"] = C.LY_DO_0CAM.get("ly_do", [])
    kq.setdefault("cam", [{"so": i + 1, "ip": f"…{C.IP_TU + i}", "http": C.HTTP[i], "rtsp": C.RTSP[i],
                           "model": "", "mac": "", "ok": None, "ghi": ""} for i in range(d["so"])])
    C.log("")
    C.log(f"BẰNG CHỨNG TỪ NGOÀI — gọi {dom} như IOC")
    try:
        ip = socket.gethostbyname(dom)
    except OSError:
        ip = ""
    # Tên miền phải trỏ ĐÚNG IP công cộng của điểm thì mới xem được từ ngoài. Vừa nhập DDNS xong, cam cần 1–5 phút báo IP lên No-IP
    # → chờ và kiểm lại, không kết luận vội "modem chặn" khi tên miền còn trỏ IP cũ.
    wan = str(kq.get("wan") or "")
    chua_tro = False
    lech = C.TM_LECH if str(C.TM_LECH.get("stt")) == str(stt) and C.TM_LECH.get("cam") else None
    if lech:      # 18/12: tên miền của điểm chưa chốt → không ngồi chờ 3 phút một tên miền mà cam không dùng
        chua_chot = (f"tên miền của điểm chưa chốt: cam đang dùng {lech['cam']}, app lưu {lech.get('app') or '(chưa có)'} "
                     "→ chọn tên miền trong hộp vừa hiện rồi bấm Kiểm tra từ xa")
        C.log("   ⚠ " + chua_chot)
    if dom and wan and not lech and re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", wan) and ip != wan:
        # 18/12: cam + modem đã xong thì cho xem NGAY qua IP của điểm (đúng đường từ ngoài vào: 4G → modem → cam), không bắt đứng chờ No-IP
        def _qua_ip(c):
            c["anh_ip"] = ""
            try:
                ov = C.Onvif(wan, c["http"], cd.get("cam_user", "admin"), cd.get("cam_pw", ""))
                if not ov.co():
                    raise RuntimeError(f"không vào được {wan}:{c['http']} (port chưa mở / modem chặn)")
                um = ov.url_media()
                jpg = ov.anh_chup(um, ov.profile_dau(um))
                c["anh_ip"] = os.path.join(GOC, "ketqua", f"anh_{ma}_{stt}_cam{c['so']}.jpg")
                with open(c["anh_ip"], "wb") as fh:
                    fh.write(jpg)
                C.log(f"   ✔ Cam {c['so']} xem được từ ngoài qua IP của điểm {wan}:{c['http']} — có ảnh chụp")
                return 1
            except Exception as e:
                C.log(f"   ⚠ Cam {c['so']} qua IP của điểm {wan}:{c['http']}: {str(e)[:120]}")
                return 0
        from concurrent.futures import ThreadPoolExecutor as _TP
        with _TP(max(1, len(kq["cam"]))) as ex_ip:
            qua_ip = sum(ex_ip.map(_qua_ip, kq["cam"]))
        if qua_ip and qua_ip == len(kq["cam"]):
            C.log(f"✔ CAM VÀ MODEM ĐÃ XONG — {qua_ip} cam xem được từ ngoài qua IP của điểm. Chỉ còn chờ No-IP đưa tên miền về (1–5 phút, việc của No-IP).")
        han = float(kq.get("cho_ddns") or 0)
        het = han if han else time.time() + 180
        C.log(f"   {dom} đang trỏ {ip or '(chưa có IP)'}, IP của điểm là {wan} → chờ cam báo IP lên No-IP (còn tối đa {max(0, int(het - time.time()))} giây) …")
        while time.time() < het and ip != wan:
            time.sleep(min(C.NHIP_DDNS, max(1, het - time.time())))
            try:
                ip = socket.gethostbyname(dom)
            except OSError:
                ip = ""
            C.log(f"   chờ tên miền cập nhật: {dom} → {ip or '(chưa có IP)'} (cần {wan}, còn {max(0, int(het - time.time()))} giây)")
        chua_tro = ip != wan
        _chot_ddns(ma, stt, not chua_tro, wan, ip)
        if chua_tro:
            C.log(f"   ✖ Hết giờ chờ, {dom} vẫn trỏ {ip or '(chưa có IP)'}, chưa về IP của điểm {wan} → DDNS trên cam chưa cập nhật được")
        else:
            C.log(f"   ✔ {dom} đã trỏ đúng IP của điểm {wan}")
    if dom and wan and not lech and ip == wan and not chua_tro:
        _chot_ddns(ma, stt, True, wan, ip)
    kq["ip_ten_mien"] = ip
    kq["ten_mien_chua_tro"] = chua_tro
    C.log(f"   {dom} → {ip or 'không phân giải được'}")
    anh_dir = os.path.join(GOC, "ketqua")
    for c in kq["cam"]:
        c["ngoai"] = False
        c["anh"] = ""
        c["live"] = ""
        c["loi_ngoai"] = ""
        if chua_tro and c.get("anh_ip"):
            c["anh"] = c["anh_ip"]      # hình lấy qua IP của điểm: cam + modem thông; chỉ tên miền chưa về
        if lech:
            c["loi_ngoai"] = chua_chot
            continue
        if not ip:
            c["loi_ngoai"] = "tên miền không phân giải được"
            continue
        if chua_tro:
            c["loi_ngoai"] = (f"tên miền đang trỏ IP cũ {ip}, chưa về IP của điểm {wan} → KHÔNG phải do modem chặn. DDNS trên cam chưa báo được lên No-IP: "
                              "chờ thêm 5–10 phút rồi bấm Kiểm tra từ xa; vẫn vậy thì user/pass No-IP của tên miền này sai hoặc tên miền bị khoá")
            C.log(f"   ✖ Cam {c['so']}: {c['loi_ngoai']}")
            continue
        ov = C.Onvif(dom, c["http"], cd.get("cam_user", "admin"), cd.get("cam_pw", ""))
        try:
            if not ov.co():
                raise RuntimeError(f"không vào được {dom}:{c['http']} (port chưa mở / modem chặn)")
            tt = ov.thong_tin()
            c["model"] = c.get("model") or tt.get("model", "")
            c["hang"] = tt.get("hang", "")
            um = ov.url_media()
            tk = ov.profile_dau(um)
            try:
                jpg = ov.anh_chup(um, tk)
                f = os.path.join(anh_dir, f"anh_{ma}_{stt}_cam{c['so']}.jpg")
                with open(f, "wb") as fh:
                    fh.write(jpg)
                c["anh"] = f
                c["anh_url"] = getattr(ov, "anh_url", "")
            except Exception as e:
                c["loi_ngoai"] = f"không lấy được ảnh: {e}"
            try:
                c["live"] = ov.luong_video(um, tk, c["rtsp"])
            except Exception as e:
                c["loi_ngoai"] = (c["loi_ngoai"] + "; " if c["loi_ngoai"] else "") + f"không lấy được RTSP: {e}"
            c["ngoai"] = bool(c["anh"]) or (bool(c["live"]) and C.mo(dom, c["rtsp"], 4))
            C.log(f"   {'✔' if c['ngoai'] else '⚠'} Cam {c['so']} qua {dom}:{c['http']}"
                  + (" — có ảnh chụp" if c["anh"] else "") + (f" — {c['loi_ngoai']}" if c["loi_ngoai"] else ""))
        except Exception as e:
            m = str(e)
            if "not authorized" in m.lower() or "401" in m or "NotAuthorized" in m:
                m = "port vẫn mở nhưng user/pass cam trong app SAI → sửa ở nút User / pass"
            c["loi_ngoai"] = m[:160]
            C.log(f"   ✖ Cam {c['so']}: {c['loi_ngoai']}")
    try:
        _thu_cua_modem(ma, stt, da, kq, ip, chua_tro)      # 2.13.0: đang ở 4G → thử luôn cửa vào modem từ ngoài
    except Exception as e:
        C.log(f"   · Thử cửa vào modem từ xa lỗi: {str(e)[:100]}")
    kq["luc"] = time.strftime("%d/%m/%Y %H:%M")
    with open(_file_so_do(ma, stt), "w", encoding="utf-8") as fh:
        json.dump(kq, fh, ensure_ascii=False)
    n = sum(1 for c in kq["cam"] if c["ngoai"])
    C.log(f"   → Xem được từ ngoài: {n}/{len(kq['cam'])} cam")
    _nho_cam_len(ma, [{"stt": stt, "cam": [{"so": c["so"], "muc": "xanh"} for c in kq["cam"] if c["ngoai"]]}])
    ho_so_tu_dong(ma)      # cam lên → hồ sơ hệ thống tự cập nhật
    return json.dumps(kq, ensure_ascii=False)


def _thu_cua_modem(ma, stt, da, kq, ip_ten_mien, chua_tro):
    """Thử VÀO MODEM TỪ NGOÀI qua cửa đã mở lúc cài (đúng một lần đăng nhập, xong đăng xuất) → ghi 'Sửa modem từ xa: ĐƯỢC / CHƯA + lý do'
    vào kết quả và hồ sơ điểm. Hai IP (IP WAN trên modem, IP nhìn từ ngoài) chỉ dùng để GIẢI THÍCH khi thử không qua."""
    import camlink_modem
    hs = (da.get("ho_so") or {}).get(stt) or {}
    wm = int(kq.get("web_modem") or hs.get("web_modem") or 0)
    truoc = kq.get("sua_tu_xa") or hs.get("sua_tu_xa") or {}
    d = da["diem"][stt]
    dom = d["domain"]
    if not wm:
        if not hs and "web_modem" not in kq:      # điểm cài tay, app chưa từng chạy cài ở đây → không có gì để thử
            return
        kq["sua_tu_xa"] = {"duoc": False, "ly_do": truoc.get("ly_do") or "lúc cài chưa mở được cửa vào modem từ xa"}
    elif not ip_ten_mien or chua_tro:
        kq["sua_tu_xa"] = {"duoc": False, "ly_do": "tên miền chưa trỏ về điểm nên chưa thử được cửa vào modem — bấm Kiểm tra từ xa sau ít phút"}
    else:
        cd = C.cd_diem(d, C.doc_cai_dat())
        C.log(f"   thử vào modem từ ngoài qua {dom}:{wm} …")
        m, ly = camlink_modem.vao_tu_xa(dom, wm, cd.get("modem_user", "admin"), cd.get("modem_pw", ""), kq.get("modem_kieu") or hs.get("modem_kieu") or "")
        if m is not None:
            try:
                m.luat()
                kq["sua_tu_xa"] = {"duoc": True, "ly_do": ""}
            except Exception as e:
                kq["sua_tu_xa"] = {"duoc": False, "ly_do": f"vào được modem từ ngoài nhưng không đọc được bảng mở port ({str(e)[:60]})"}
            finally:
                camlink_modem.dong(m)
        else:
            wan_m, ngoai = str(kq.get("wan_modem") or hs.get("wan_modem") or ""), str(kq.get("ip_ngoai") or hs.get("ip_ngoai") or "")
            if wan_m and ngoai and wan_m != ngoai:
                ly += (f". IP WAN trên modem là {wan_m} nhưng IP nhìn từ ngoài là {ngoai} → nhà mạng đang cấp IP dùng chung, kết nối từ ngoài không tới được modem; "
                       "chỉ nhà mạng gỡ được (xin IP riêng cho đường truyền)")
            kq["sua_tu_xa"] = {"duoc": False, "ly_do": ly}
    st = kq["sua_tu_xa"]
    C.log(f"   {'✔' if st['duoc'] else '✖'} Sửa modem từ xa: {'ĐƯỢC' if st['duoc'] else 'CHƯA — ' + st['ly_do']}")
    for b in kq.get("bao_cao") or []:
        if b.get("ngan") == "Sửa modem từ xa":
            b["xong"], b["ly_do"] = bool(st["duoc"]), "" if st["duoc"] else st["ly_do"]
    if hs:      # lưu vào hồ sơ điểm: lần sau bấm Sửa từ xa app biết điểm này có cửa hay không
        da_moi = _doc_du_an(ma)
        h2 = (da_moi.get("ho_so") or {}).get(stt)
        if h2 is not None:
            h2["sua_tu_xa"] = dict(st)
            for b in h2.get("bao_cao") or []:
                if b.get("ngan") == "Sửa modem từ xa":
                    b["xong"], b["ly_do"] = bool(st["duoc"]), "" if st["duoc"] else st["ly_do"]
            _ghi_du_an(ma, da_moi)


def so_do_gan_nhat():
    d = os.path.join(GOC, "ketqua")
    fs = sorted((os.path.join(d, f) for f in os.listdir(d) if f.startswith("sodo_")), key=os.path.getmtime, reverse=True)
    if not fs:
        return ""
    with open(fs[0], encoding="utf-8") as f:
        return f.read()


# ------------------------------------------------------------------ 1.5: kiểm tra từ xa cả dự án + sửa từ xa
def ds_du_an():
    # gộp các dự án trùng do tải file nhiều lần ("ten (1)") — giữ bản cập nhật gần nhất
    nhom = {}
    for ma, da in _cac_du_an().items():
        nhom.setdefault(_ma(_ten_tu_file(da.get("ten", "") + ".xlsx")), []).append(ma)
    for goc_ma, ds in nhom.items():
        ds.sort(key=lambda m: os.path.getmtime(os.path.join(_thu_muc_du_an(), m + ".json")), reverse=True)
        moi = ds[0]
        for cu in ds[1:]:
            os.replace(os.path.join(_thu_muc_du_an(), cu + ".json"), os.path.join(_thu_muc_du_an(), cu + ".json.cu"))
        if moi != goc_ma:
            da = _doc_du_an(moi)
            da["ten"] = _ten_tu_file(da["ten"] + ".xlsx")
            _ghi_du_an(goc_ma, da)
            os.replace(os.path.join(_thu_muc_du_an(), moi + ".json"), os.path.join(_thu_muc_du_an(), moi + ".json.cu"))
    return [[ma, da["ten"], str(len(da["diem"])), str(sum(int(v.get("so") or 0) for v in da["diem"].values()))]
            for ma, da in _cac_du_an().items()]


def tuxa_chon_diem(ma):
    """2.17.2 — danh sách chọn điểm quét: mọi điểm có tên miền (trừ ghim dùng chung modem), kèm lý do đã cài / chưa;
    tick sẵn điểm ĐÃ CÀI (cài bằng app, có hồ sơ, từng thấy cam). Đã chọn lần trước thì giữ lựa chọn đó (cộng điểm app vừa cài xong)."""
    try:
        lam_moi_so_ghim(ma, lambda s: None)      # 2.17.8: số điểm theo LiteMark hiện tại
    except Exception:
        pass
    da = _doc_du_an(ma)
    ls = _lich_su_kiem(ma)
    chon = da.get("chon_quet")
    out = []
    for k in sorted(da.get("diem", {}), key=lambda x: int(x) if str(x).isdigit() else 9999):
        d = da["diem"][k]
        if not d.get("domain") or (d.get("chung") or {}).get("stt") or d.get("da_bo"):
            continue
        ly = diem_da_cai(da, k, ls)
        moi_cai = bool((da.get("da_xong") or {}).get(k) or ((da.get("ho_so") or {}).get(k) or {}).get("cam"))
        tick = (k in chon or moi_cai) if isinstance(chon, list) else bool(ly)
        out.append({"stt": k, "so_hien": _so_hien(d, k), "ten": d.get("ten", ""), "domain": d["domain"], "da_cai": ly or "chưa thấy dấu hiệu đã cài", "tick": tick})
    # 2.17.7 — điểm thợ CÀI TAY / cam lên SAU lần quét trước: app không có dấu hiệu "đã cài" nên bỏ trống → gõ nhanh tên miền,
    # cam trả lời thì TỰ TICK (anh Huan 08/12: vào tên miền thấy hình mà app không quét tới vì nhớ trạng thái đỏ hôm qua)
    import camlink_tuxa as T
    from concurrent.futures import ThreadPoolExecutor
    can = [x for x in out if not x["tick"]]
    def cong_cua(x):
        p = [C.HTTP[0]]      # cam 1 mọi điểm theo quy ước 8080
        p += [int(c.get("http") or 0) for c in ((ls.get(x["stt"]) or {}).get("cam") or []) if c.get("http")]
        p += [int(c.get("http") or 0) for c in (((da.get("ho_so") or {}).get(x["stt"]) or {}).get("cam") or []) if c.get("http")]
        return list(dict.fromkeys(q for q in p if q))[:3]
    def go(x):
        for q in cong_cua(x):
            try:
                if T.cham(x["domain"], q, 1.5) == "mo":
                    return x, q
            except Exception:
                pass
        return x, None
    if can:
        with ThreadPoolExecutor(min(32, len(can))) as ex:
            for x, q in ex.map(go, can):
                if q:
                    x["tick"], x["da_cai"] = True, f"cam đang trả lời qua tên miền (cổng {q})"
    return json.dumps(out, ensure_ascii=False)


def tuxa_kiem(ma, log, nhanh=True, chon=None):
    """nhanh=True: điểm lần trước toàn ĐẠT lấy lại từ lịch sử (live xác minh), chỉ quét lại điểm có sự cố. nhanh=False: quét hết.
    chon (2.17.2): JSON danh sách số điểm anh chọn quét — app nhớ cho lần sau; điểm không chọn không chạm tới."""
    import camlink_tuxa as T
    log = _cb(log)
    da = _doc_du_an(ma)
    bo_qua = None
    if chon:
        ds_chon = [str(x) for x in (json.loads(chon) if isinstance(chon, str) else list(chon))]
        da["chon_quet"] = ds_chon
        _ghi_du_an(ma, da)
        bo_qua = [k for k in da.get("diem", {}) if k not in ds_chon]
    else:      # tự mở / vào từ thẻ điểm lỗi: dùng đúng các điểm đang tick (đã cài hoặc anh đã chọn); chưa tick điểm nào thì quét hết như cũ
        ds_chon = [x["stt"] for x in json.loads(tuxa_chon_diem(ma)) if x["tick"]]
        if ds_chon:
            bo_qua = [k for k in da.get("diem", {}) if k not in ds_chon]
    kq = T.kiem_du_an(GOC, da, ma, C.doc_cai_dat(), log, nhanh=bool(nhanh), bo_qua=bo_qua)
    # tự ghi hiệu chỉnh vào hồ sơ dự án (giữ giá trị gốc của file để đối chiếu)
    doi = False
    for h in kq.get("hieu_chinh", []):
        d = da["diem"].get(h["stt"])
        if d and (d.get("so") != h["moi"] or d.get("bs") != h["bs_moi"]):
            d.setdefault("goc", {"so": d.get("so"), "bs": d.get("bs")})
            d["so"], d["bs"], d["so_thuc"] = h["moi"], h["bs_moi"], h["moi"]
            d.setdefault("hieu_chinh", []).append({"luc": kq["luc"], "ly_do": h["ly_do"], "cu": h["cu"], "moi": h["moi"], "domain": d.get("domain", "")})
            doi = True
            log(f"✎ Đã tự hiệu chỉnh điểm {h['stt']}: {h['cu']} → {h['moi']} cam ({h['ly_do'][:80]})")
    if doi:
        _ghi_du_an(ma, da)
    import camlink_litemark as L
    # nhận diện điểm theo MAC → IP → tên miền (tên miền chỉ là nhãn), rồi ghi dấu vết lần này
    try:
        L.doi_chieu_vet(da, kq, log)
        L.cap_nhat_vet(da, kq)
        _ghi_du_an(ma, da)
    except Exception as e:
        log(f"⚠ dấu vết điểm: {e}")
    lk = L.lien_ket(ma)
    if lk.get("id"):
        try:
            L.gui_bu_gan(ma, log)
        except Exception:
            pass
        kq["litemark"] = {"id": lk["id"], "ten": lk.get("ten", "")}
        for p in kq.get("diem", []):
            d = da["diem"].get(p["stt"], {})
            p["lm_link"] = L.link_diem(ma, p["stt"], da)
            p["lm_stt"], p["lm_chac"], p["lm_anh"], p["lm_kc"] = d.get("lm_stt", ""), d.get("lm_chac", True), d.get("lm_anh", ""), d.get("lm_kc", 0)
            p["lm_ghim"] = [[g, v.get("ten", "")] for g, v in sorted(da.get("litemark", {}).get("ghim", {}).items(), key=lambda x: int(x[0]) if str(x[0]).isdigit() else 0)]
        try:
            kq["litemark"]["da_gui"] = L.goi_canh_bao(ma, kq, PHIEN_BAN_LOI, log, da)
        except Exception as e:
            log(f"⚠ LiteMark: {e}")
    _nho_cam_len(ma, kq.get("diem", []))
    gan_so_hien(ma, kq)
    kq["so_diem_tm"] = sum(1 for d in da.get("diem", {}).values() if d.get("domain") and not (d.get("chung") or {}).get("stt"))   # 2.17.7 tiêu đề Giám sát
    ho_so_tu_dong(ma)      # sau mỗi lượt kiểm tra từ xa: hồ sơ hệ thống tự cập nhật (người dùng không phải bấm tạo)
    return json.dumps(kq, ensure_ascii=False)


# ---------------- LiteMark ----------------
def lm_trang_thai(ma):
    """[có khoá?, tên công trình đã nối, lúc đồng bộ ghim, số ghim, ghi chú đối chiếu]"""
    import camlink_litemark as L
    lk = L.lien_ket(ma) if ma else {}
    da = _doc_du_an(ma) if ma else {}
    lm = da.get("litemark", {}) if da else {}
    return json.dumps({"co_khoa": bool(L.khoa()), "ten": lk.get("ten", ""), "id": lk.get("id", ""),
                       "luc_dong_bo": lm.get("luc_dong_bo", ""), "so_ghim": lm.get("so_ghim", 0),
                       "ghi_chu": lm.get("ghi_chu", []), "may_chu": L.MAY_CHU}, ensure_ascii=False)


def lm_luu_khoa(k):
    import camlink_litemark as L
    return L.luu_khoa(k)


def lm_xoa_khoa():
    import camlink_litemark as L
    L.xoa_khoa()


def lm_ds_cong_trinh(ma):
    """Danh sách công trình LiteMark, gợi ý khớp dự án `ma` lên đầu (JSON)."""
    import camlink_litemark as L
    ds = L.ds_cong_trinh()
    da = _doc_du_an(ma) if ma else {}
    return json.dumps(L.goi_y(da.get("ten", ""), len(da.get("diem", {})), ds) if da else ds, ensure_ascii=False)


def lm_noi(ma, id_ct, ten_ct, log):
    """Nối dự án với công trình LiteMark rồi đồng bộ ghim ngay."""
    import camlink_litemark as L
    log = _cb(log)
    L.noi(ma, {"id": id_ct, "ten": ten_ct})
    return lm_dong_bo(ma, log)


def lm_dong_bo(ma, log):
    import camlink_litemark as L
    log = _cb(log)
    da = _doc_du_an(ma)
    da, ghi_chu = L.dong_bo_ghim(ma, da, log, _cam_dang_thay(da, ma))
    giam = (da["litemark"].get("bao_cao") or {}).get("giam_cam")
    _xong_vi_dem_trung(da, giam)
    _ghi_du_an(ma, da)
    _bo_o_cam_du(ma, da, giam)
    L.doi_hang_doi(ma, da)
    L.gui_bu(ma, log)
    bc = da["litemark"].get("bao_cao") or {}
    return json.dumps({"ok": True, "doi_ten": bc.get("doi_ten", []), "doi_vi_tri": bc.get("doi_vi_tri", []), "them": bc.get("them", []), "ten": da["litemark"]["ten"], "so_ghim": da["litemark"]["so_ghim"], "ghi_chu": ghi_chu,
                       "bang_ghep": da["litemark"].get("bang_ghep", [])}, ensure_ascii=False)


def lm_xac_minh(ma):
    """Dữ liệu màn Xác minh vị trí: ảnh cam vừa chụp + ghim ứng viên kèm ảnh khảo sát (JSON)."""
    import camlink_litemark as L
    kq = None
    try:
        kq = json.loads(tuxa_gan_nhat(ma) or "null")
    except ValueError:
        pass
    return json.dumps(L.xac_minh(ma, _doc_du_an(ma), kq), ensure_ascii=False)


def lm_dung_tai_day(ma, stt, lat, lng, log):
    import camlink_litemark as L
    da = _doc_du_an(ma)
    g, kc = L.dung_tai_day(ma, da, stt, float(lat), float(lng))
    _ghi_du_an(ma, da)
    r = json.loads(lm_dong_bo(ma, log))
    r["ghim"], r["kc"] = g, kc
    return json.dumps(r, ensure_ascii=False)


def lm_thu_canh_bao(ma, stt, bat, log):
    import camlink_litemark as L
    return L.thu_canh_bao(ma, _doc_du_an(ma), stt, bool(bat), PHIEN_BAN_LOI, _cb(log))


def lm_ds_diem(ma):
    da = _doc_du_an(ma)
    return json.dumps([[s, d.get("ten", ""), d.get("domain", ""), str(d.get("lm_stt", ""))] for s, d in sorted(da["diem"].items(), key=lambda x: int(x[0]) if x[0].isdigit() else 0)], ensure_ascii=False)


# ---- dự án tạo từ LiteMark ----
def lm_cho_nhan():
    """Công trình LiteMark đã 'Chuyển sang CamLink' mà máy này chưa nhận (JSON)."""
    import camlink_litemark as L
    if not L.khoa():
        return "[]"
    return json.dumps(L.ds_cho_nhan(list(_cac_du_an().keys())), ensure_ascii=False)


def lm_nhan_du_an(id_ct, ten_ct, log):
    """Tạo dự án từ công trình LiteMark; đã nhận rồi thì trả dự án cũ (không tạo trùng). Trả mã dự án."""
    import camlink_litemark as L
    log = _cb(log)
    cu = L.ma_da_noi_voi(id_ct, list(_cac_du_an().keys()))
    if cu:
        log(f"Công trình này đã có trong CamLink: {_doc_du_an(cu)['ten']}")
        return cu
    da = L.tao_du_an_tu_lm(id_ct, ten_ct, log)
    ma = _ma(da["ten"])
    while os.path.exists(os.path.join(_thu_muc_du_an(), ma + ".json")):
        ma += "-lm"
    _ghi_du_an(ma, da)
    L.noi(ma, {"id": id_ct, "ten": da["ten"]})
    for c in _diem_trung_vi_tri(ma, da["toa_do"]):
        log("⚠ " + c)
    return ma


def lm_nap_ddns(ma, duong_dan, log):
    """Nạp file tên miền của bên cấp vào dự án (tạo từ LiteMark), ghép theo toạ độ. Trả báo cáo ghép (JSON)."""
    import camlink_litemark as L
    log = _cb(log)
    C.LOG_CB = log
    da = _doc_du_an(ma)
    dong = L.doc_file_ddns(duong_dan, C.toa_do_tu_link, log)
    da, bc = L.ghep_ddns(da, dong, log)
    _ghi_du_an(ma, da)
    return json.dumps(bc, ensure_ascii=False)


def can_chon_ten_mien(ma, stt):
    """Điểm chưa có tên miền mà dự án có kho tên miền → app phải cho chọn trước khi cài."""
    da = _doc_du_an(ma)
    if _dong_bo_kho(da):
        _ghi_du_an(ma, da)
    return (not da["diem"][str(stt)].get("domain")) and bool(da.get("kho_ddns"))


def _dong_bo_kho(da):
    """Dấu "đã dùng" của từng tên miền trong kho phải theo SỰ THẬT: điểm nào đang mang tên miền đó.
    (Dấu cũ có thể sót lại sau khi đổi / nhập tay / lấy theo cam → kho báo "dùng hết" trong khi vẫn còn tên miền trống.)
    Trả True nếu có sửa."""
    giu = {str(d.get("domain") or "").lower(): s for s, d in da["diem"].items() if d.get("domain")}
    doi = False
    for k in da.get("kho_ddns", []):
        dung = giu.get(str(k.get("domain") or "").lower(), "")
        if str(k.get("dung") or "") != dung:
            k["dung"] = dung
            doi = True
    return doi


def ung_vien_ten_mien(ma, stt):
    import camlink_litemark as L
    da = _doc_du_an(ma)
    if _dong_bo_kho(da):
        _ghi_du_an(ma, da)
    return json.dumps(L.ung_vien_ten_mien(da, stt), ensure_ascii=False)


def tat_ca_ten_mien(ma, stt):
    """MỌI tên miền trong kho của dự án, kể cả đã dùng: tên miền nào đang ở điểm nào (để người dùng tự chọn / chuyển, không bị kẹt)."""
    import camlink_litemark as L
    da = _doc_du_an(ma)
    if _dong_bo_kho(da):
        _ghi_du_an(ma, da)
    out = []
    for i, k in enumerate(da.get("kho_ddns", [])):
        giu = str(k.get("dung") or "")
        if k.get("da_bo") or (giu and (da["diem"].get(giu) or {}).get("da_bo")):
            continue      # tên miền của điểm đã bỏ / dời: không đưa ra cho điểm khác chọn (khôi phục điểm thì có lại)
        da_cai = ""
        if giu and giu != str(stt):
            try:
                da_cai = diem_da_cai(da, giu) or ""
            except Exception:
                da_cai = ""
        out.append({"i": i, "domain": k.get("domain", ""), "giu": giu, "ten_giu": (da["diem"].get(giu) or {}).get("ten", "") if giu else "",
                    "da_cai": bool(da_cai), "chay_ip": (k.get("dang_chay") or {}).get("ip", "") if not giu and L.dang_chay_noi_khac(k) else "", "co_pass": bool(k.get("u") and k.get("p"))})
    return json.dumps(out, ensure_ascii=False)


def chuyen_ten_mien(ma, stt, i):
    """Người dùng chọn một tên miền trong kho cho điểm này, kể cả khi đang gán cho điểm khác (điểm kia sẽ thành 'chưa có tên miền').
    Trả tên miền."""
    import camlink_litemark as L
    da = _doc_du_an(ma)
    _dong_bo_kho(da)
    k = da["kho_ddns"][int(i)]
    giu = str(k.get("dung") or "")
    if giu and giu != str(stt):
        x = da["diem"][giu]
        x.update(domain="", u="", p="", dom_nguon=f"tên miền {k.get('domain')} đã chuyển sang điểm {stt} lúc {time.strftime('%d/%m %H:%M')}")
        k["dung"] = ""
    dom = L.gan_ten_mien(da, stt, int(i), "người dùng chọn")
    _ghi_du_an(ma, da)
    _bao_lm_ten_mien(ma, stt, giu if giu != str(stt) else "")
    return dom


def tra_dns(dom):
    """IP công cộng tên miền đang trỏ; '' nếu không tra được."""
    import socket
    try:
        return socket.gethostbyname(dom)
    except OSError:
        return ""


def ip_cho_dung():
    """IP công cộng của mạng điện thoại đang dùng (đứng trong WiFi modem thì là IP của điểm)."""
    try:
        return C.hoi_ip_ngoai()
    except Exception:
        return ""


_SOAT_LUC = {}


def soat_ten_mien(ma):
    """2.32.2 — tên miền nào trong danh sách chờ thật ra ĐÃ có điểm chạy. Tên miền chưa cài đều trỏ chung một IP (nơi bên cấp tạo ra nó);
    cam đã cài thì tự cập nhật về IP riêng của điểm. Chỉ ĐỌC DNS, không đụng thiết bị. Gọi ở luồng nền. Trả JSON {dang_chay: [...], tra_duoc: n}."""
    from concurrent.futures import ThreadPoolExecutor
    da = _doc_du_an(ma)
    cho = [k for k in da.get("kho_ddns", []) if k.get("domain") and not k.get("dung")]
    co = [d["domain"] for d in da["diem"].values() if d.get("domain")]
    if not cho:
        return json.dumps({"dang_chay": [], "tra_duoc": 0})
    with ThreadPoolExecutor(16) as ex:
        ip = dict(zip([k["domain"] for k in cho] + co, ex.map(tra_dns, [k["domain"] for k in cho] + co)))
        day = ip_cho_dung()
    dem = {}
    for v in ip.values():
        if v:
            dem[v] = dem.get(v, 0) + 1
    chung = {v for v, n in dem.items() if n >= 2}      # IP nhiều tên miền cùng trỏ = chưa cài; không có IP chung nào thì không có gì để so → không kết luận
    ds, doi = [], False
    for k in cho:
        v = ip.get(k["domain"])
        if not v:
            if k.get("dang_chay"):
                ds.append(k["domain"])
            continue
        moi = {"ip": v, "luc": time.strftime("%d/%m %H:%M"), "day": v == day} if chung and v not in chung else None
        if bool(moi) != bool(k.get("dang_chay")) or (moi and (moi["ip"], moi["day"]) != (k["dang_chay"].get("ip"), k["dang_chay"].get("day"))):
            doi = True
            if moi:
                k["dang_chay"] = moi
            else:
                k.pop("dang_chay", None)
        if moi:
            ds.append(k["domain"])
    if doi:
        _ghi_du_an(ma, da)
    return json.dumps({"dang_chay": ds, "tra_duoc": sum(1 for v in ip.values() if v)}, ensure_ascii=False)


def gan_ten_mien(ma, stt, i):
    import camlink_litemark as L
    da = _doc_du_an(ma)
    d = L.gan_ten_mien(da, stt, i)
    _ghi_du_an(ma, da)
    _bao_lm_ten_mien(ma, stt)
    return d


# ------------------------------------------------------------------ 2.15.1: chọn tên miền theo GPS chỗ đứng (Huan 04/12)
BAN_KINH_TM = 150      # m (anh Huan 16/12) — chỉ đưa tên miền trong bán kính này quanh chỗ thợ đứng
SO_UNG_VIEN = 3


def can_tra_ban_do(ma):
    """Lúc nạp file tên miền: những dòng CHƯA có toạ độ (file không có link bản đồ) nhưng có tên chỗ → màn hình tra bản đồ
    (dịch vụ bản đồ có sẵn của Android) để ra toạ độ ước tính. Kèm khung tìm [lat_min, lng_min, lat_max, lng_max] quanh vùng dự án."""
    da = _doc_du_an(ma)
    ds = [{"i": i, "ma": k.get("ma", ""), "ten": k.get("ten", ""), "domain": k.get("domain", "")}
          for i, k in enumerate(da.get("kho_ddns", [])) if not k.get("toa_do") and not k.get("toa_do_uoc") and str(k.get("ten") or "").strip()]
    td = list(da.get("toa_do", {}).values())
    khung = [min(t[0] for t in td) - 0.05, min(t[1] for t in td) - 0.05, max(t[0] for t in td) + 0.05, max(t[1] for t in td) + 0.05] if td else []
    return json.dumps({"ds": ds, "khung": khung, "ten_du_an": da.get("ten", "")}, ensure_ascii=False)


def luu_toa_do_uoc(ma, kq_json):
    """Lưu kết quả tra bản đồ theo tên chỗ: [{i, lat, lng, dia_chi}]. Trả báo cáo {tra_duoc, tong, danh_gia}."""
    da = _doc_du_an(ma)
    kho = da.get("kho_ddns", [])
    n = 0
    for x in json.loads(kq_json or "[]"):
        i = int(x["i"])
        if 0 <= i < len(kho) and x.get("lat") is not None:
            kho[i]["toa_do_uoc"] = [float(x["lat"]), float(x["lng"])]
            kho[i]["dia_chi_uoc"] = str(x.get("dia_chi") or "")
            n += 1
    _ghi_du_an(ma, da)
    can = [k for k in kho if not k.get("toa_do") and str(k.get("ten") or "").strip()]
    return json.dumps({"tra_duoc": sum(1 for k in can if k.get("toa_do_uoc")), "tong": len(can), "moi": n,
                       "danh_gia": _danh_gia_uoc(da)}, ensure_ascii=False)


def _danh_gia_uoc(da):
    """Toạ độ ước tính theo tên chỗ có đáng tin không: so với GHIM của những tên miền đã gán cho điểm có toạ độ.
    ≥ 3 mẫu: tin cậy khi ≥ 70% lệch dưới 100 m; ít mẫu hơn: chưa biết (None)."""
    import camlink_litemark as L
    td = da.get("toa_do", {})
    lech = []
    for k in da.get("kho_ddns", []):
        g = td.get(str(k.get("dung") or ""))
        if k.get("toa_do_uoc") and g:
            lech.append(L._khoang_cach(k["toa_do_uoc"][0], k["toa_do_uoc"][1], g[0], g[1]))
    dat = sum(1 for m in lech if m <= BAN_KINH_TM)
    return {"mau": len(lech), "duoi_100m": dat, "tin_cay": (dat >= 0.7 * len(lech)) if len(lech) >= 3 else None}


def danh_gia_uoc(ma):
    return json.dumps(_danh_gia_uoc(_doc_du_an(ma)), ensure_ascii=False)


def _ung_vien_gps(da, stt, lat=None, lng=None):
    """≤ 3 tên miền CHƯA dùng trong 100 m quanh chỗ đứng (GPS; không có GPS thì quanh ghim), gần trước.
    tu_lay = chỉ số tên miền khi trùng CHẮC: gần nhất ≤ 100 m và tên miền kế tiếp (nếu có) xa hơn ≥ 2 lần và ≥ 30 m;
    toạ độ ước tính theo tên chỗ đã đo là không đáng tin thì không tự lấy."""
    import camlink_litemark as L
    _dong_bo_kho(da)
    goc = [lat, lng] if lat is not None and lng is not None else da.get("toa_do", {}).get(str(stt))
    out = []
    if goc:
        for i, k in enumerate(da.get("kho_ddns", [])):
            if k.get("dung") or L.dang_chay_noi_khac(k):
                continue
            if (k.get("dang_chay") or {}).get("day"):      # DNS của nó trỏ đúng về modem đang đứng → chắc nhất
                out.append({"i": i, "domain": k.get("domain", ""), "ten": k.get("ten", ""), "ma": k.get("ma", ""), "kc": 0, "nguon": "modem_nay"})
                continue
            t, nguon = L.toa_do_ten_mien(da, k)
            if not t:
                continue
            kc = int(L._khoang_cach(goc[0], goc[1], t[0], t[1]))
            if kc <= BAN_KINH_TM:
                out.append({"i": i, "domain": k.get("domain", ""), "ten": k.get("ten", ""), "ma": k.get("ma", ""), "kc": kc, "nguon": nguon})
    out.sort(key=lambda x: (x["nguon"] != "modem_nay", x["kc"]))
    out = out[:SO_UNG_VIEN]
    tu = -1
    ma_diem = L._ma_vt(da["diem"][str(stt)].get("ten"))
    ma_tm = (L._ma_vt(out[0]["ma"]) or L._ma_vt(out[0]["ten"])) if out else ""
    if out and out[0]["nguon"] == "modem_nay":
        tu = out[0]["i"]
    elif ma_diem and ma_tm and ma_diem != ma_tm:
        pass      # tên miền của TT khác: chỉ đưa ra cho chọn, không tự lấy
    elif out and (len(out) == 1 or (out[1]["kc"] >= 2 * out[0]["kc"] and out[1]["kc"] - out[0]["kc"] >= 30)):
        if out[0]["nguon"] != "ten_cho" or _danh_gia_uoc(da)["tin_cay"] is not False:
            tu = out[0]["i"]
    co_td = sum(1 for k in da.get("kho_ddns", []) if not k.get("dung") and L.toa_do_ten_mien(da, k)[0])
    return {"ds": out, "tu_lay": tu, "goc": "gps" if lat is not None else ("ghim" if goc else ""), "co_toa_do": co_td}


def ung_vien_gps(ma, stt, lat=None, lng=None):
    return json.dumps(_ung_vien_gps(_doc_du_an(ma), stt, lat, lng), ensure_ascii=False)


def lm_dat_ghim(ma, stt, lm_stt, log):
    """Người dùng chốt điểm CamLink `stt` = ghim LiteMark `lm_stt`, rồi đồng bộ lại."""
    import camlink_litemark as L
    da = L.dat_ghim_tay(ma, _doc_du_an(ma), str(stt), str(lm_stt))
    _ghi_du_an(ma, da)
    return lm_dong_bo(ma, log)


def lm_ngat(ma):
    import camlink_litemark as L
    L.ngat(ma)
    da = _doc_du_an(ma)
    if da.get("toa_do_goc"):
        da["toa_do"] = da.pop("toa_do_goc")
    da.pop("litemark", None)
    _ghi_du_an(ma, da)


def tuxa_khao_sat(ma, json_kq):
    import camlink_tuxa as T
    return T.xuat_khao_sat_hieu_chinh(GOC, _doc_du_an(ma), json.loads(json_kq))


def tuxa_kiem_diem(ma, stt, log):
    import camlink_tuxa as T
    log = _cb(log)
    kq = T.kiem_du_an(GOC, _doc_du_an(ma), ma, C.doc_cai_dat(), log, chi_diem=[stt], tu_sua=False)
    p = kq["diem"][0]
    # cập nhật điểm này vào lịch sử để lần kiểm nhanh sau không lấy lại kết quả cũ sai
    def _thay(ls):
        if any(str(x.get("stt")) == str(p["stt"]) for x in ls.get("diem", [])):
            ls["diem"] = [p if str(x.get("stt")) == str(p["stt"]) else x for x in ls["diem"]]
        else:      # 2.33.3: điểm chưa nằm trong lần quét gần nhất (vừa cài xong) → vẫn giữ kết quả, trước đây bị bỏ
            ls.setdefault("diem", []).append(p)
            (ls.get("ngoai_luot") or {}).pop(str(p["stt"]), None)
    try:
        T.sua_lich_su(GOC, ma, _thay)
    except (OSError, ValueError, KeyError):
        pass
    _nho_cam_len(ma, [p])
    ho_so_tu_dong(ma)
    return json.dumps(p, ensure_ascii=False)


# ---- 2.33.3 (anh Huan 16/12 18:07): MỞ APP LÀ TỰ DÒ DDNS — chỉ chạm cổng, chỉ đọc; cam nào trả lời là đã cài (cài tay hay cài máy như nhau), cam mới lên thì tự lấy hình.
_KHOA_DO = threading.Lock()
_DO_LUC = {}
CHO_DO_LAI = 90        # giây: mở đi mở lại app không dò dồn dập


def _do_cam(dom, http, rtsp):
    """'cam' = trả lời đúng giao thức video · 'web' = chỉ có trang web trả lời (phải vào kiểm mới biết có phải cam) · '' = không trả lời."""
    import camlink_tuxa as T, socket
    for cho in (2, 3):      # 4G hay rớt gói đầu → thử lại một lần
        with T._GIOI_HAN:
            try:
                with socket.create_connection((dom, rtsp), cho) as k:
                    k.settimeout(cho)
                    k.sendall(f"OPTIONS rtsp://{dom}:{rtsp}/ RTSP/1.0\r\nCSeq: 1\r\n\r\n".encode())
                    if k.recv(64).startswith(b"RTSP/"):
                        return "cam"
            except OSError:
                pass
        if T.cham(dom, http, cho) == "mo":
            return "web"
    return ""


def do_ddns(ma, ep=False):
    """Dò mọi điểm có tên miền của dự án. Trả JSON {mang, len: số cam đang lên, diem: số điểm dò, moi: [điểm vừa lấy được hình]}. Gọi ở luồng nền."""
    import camlink_tuxa as T
    from concurrent.futures import ThreadPoolExecutor
    ma = str(ma)
    khong = json.dumps({"mang": False, "len": 0, "diem": 0, "moi": []})
    with _KHOA_DO:
        if _DANG_CAI or not ma:
            return khong
        if not ep and time.time() - _DO_LUC.get(ma, 0) < CHO_DO_LAI:
            d = T.doc_lich_su(GOC, ma).get("do_ddns") or {} if T.doc_lich_su(GOC, ma) else {}
            return json.dumps({"mang": bool(d), "len": sum(len(v) for v in (d.get("diem") or {}).values()), "diem": len(d.get("diem") or {}), "moi": []})
        if not T.mang_dien_thoai_ok():
            return khong
        try:
            sua_so_da_chot(ma)
            bo_so_cam_ten_mien_cu(ma)      # 18/12: số cam đếm qua tên miền không còn là của điểm → bỏ trước khi dò
        except Exception:
            pass
        da, ls = _doc_du_an(ma), _lich_su_kiem(ma)
        diem = {k: d for k, d in da.get("diem", {}).items() if d.get("domain") and not _chung(d) and not d.get("lm_mat") and not d.get("da_bo")}
        if not diem:
            return khong
        with ThreadPoolExecutor(24) as ex:
            ip = dict(zip(diem, ex.map(lambda k: tra_dns(diem[k]["domain"]), diem)))
        dem = {}
        for v in ip.values():
            dem[v] = dem.get(v, 0) + 1
        viec = []
        for k, d in diem.items():
            if not ip[k] or dem[ip[k]] >= 3:      # ≥ 3 tên miền cùng một IP = tên miền chưa gắn lên cam nào (bên cấp tạo chung một chỗ)
                continue
            cong = {i + 1: (C.HTTP[i], C.RTSP[i]) for i in range(min(len(C.HTTP), max([T.so_cam_biet(d, (da.get("ho_so") or {}).get(k), T.cam_theo_so_cap(da, k))[0]] + list(_cam_chung(da, k)))))}
            for c in (ls.get(k) or {}).get("cam") or []:      # cổng thật đã biết (thợ đặt ngoài quy ước) thì dùng cổng đó
                if c.get("so") and c.get("http"):
                    n = int(c["so"])
                    cong[n] = (int(c["http"]), int(c.get("rtsp") or (cong.get(n) or (0, C.RTSP[min(n, len(C.RTSP)) - 1]))[1]))
            viec += [(k, n, h, r) for n, (h, r) in cong.items()]
        with ThreadPoolExecutor(24) as ex:
            kq = list(zip(viec, ex.map(lambda v: _do_cam(ip[v[0]], v[2], v[3]), viec)))
        if not any(r for _, r in kq) and not T.mang_dien_thoai_ok():      # rớt mạng giữa chừng: không kết luận cả dự án mất
            return khong
        co_hinh = {(k, int(c.get("so") or 0)) for k, p in ls.items() for c in p.get("cam", []) if c.get("muc") == "xanh" and c.get("live")}
        len_ = {k: [] for k in diem}
        can = set()
        for (k, n, h, r), x in kq:
            if x == "cam" or (x == "web" and (k, n) in co_hinh):
                len_[k].append(n)
            if x and (k, n) not in co_hinh:      # lên mà chưa có hình trong hệ thống → vào lấy; cam đã có hình thì thôi, không làm phiền cam
                can.add(k)
        _nho_cam_len(ma, [{"stt": k, "cam": [{"so": n, "muc": "xanh"} for n in v]} for k, v in len_.items()], lan_dau=not da.get("da_do"))
        _DO_LUC[ma] = time.time()
        if not T.doc_lich_su(GOC, ma):
            T.ghi_lich_su(GOC, ma, {"luc": time.strftime("%d/%m/%Y %H:%M"), "du_an": da.get("ten", ""), "diem": []})

        def ghi_do(ls_):
            ls_["do_ddns"] = {"luc": time.strftime("%d/%m/%Y %H:%M"), "diem": len_}
        T.sua_lich_su(GOC, ma, ghi_do)
        moi = []
        if can:
            try:
                r = T.kiem_du_an(GOC, _doc_du_an(ma), ma, C.doc_cai_dat(), lambda t: None, chi_diem=sorted(can), tu_sua=False)
                for p in r.get("diem", []):
                    k, xanh = str(p.get("stt")), [int(c.get("so") or 0) for c in p.get("cam", []) if c.get("muc") == "xanh"]
                    if not xanh:
                        continue      # vào rồi mới biết không phải cam / chưa vào được → không ghi đè kết quả cũ
                    len_[k] = sorted(set(len_.get(k, [])) | set(xanh))
                    moi.append(k)

                def them(ls_):
                    for p in r.get("diem", []):
                        if str(p.get("stt")) in moi:
                            ls_["diem"] = [x for x in ls_.get("diem", []) if str(x.get("stt")) != str(p["stt"])] + [p]
                            (ls_.get("ngoai_luot") or {}).pop(str(p["stt"]), None)
                    ghi_do(ls_)
                T.sua_lich_su(GOC, ma, them)
                _nho_cam_len(ma, [p for p in r.get("diem", []) if str(p.get("stt")) in moi])
            except Exception as e:
                C.log(f"⚠ Lấy hình cam mới lên: {str(e)[:100]}")
        return json.dumps({"mang": True, "len": sum(len(v) for v in len_.values()), "diem": len(diem), "moi": moi})


def giam_sat_ds(ma):
    """Danh sách cho màn Giám sát: chỉ điểm ĐÃ CÀI của dự án (điểm chưa cài không hiện ô đen). Chưa có gì thì ''."""
    tho = tuxa_gan_nhat(ma)
    if not tho:
        return ""
    ls = json.loads(tho)
    da = _doc_du_an(ma)
    if da.get("nguon") == "litemark":
        r = {x["stt"]: x for x in _tien_do_tung_diem(str(ma), da, _lich_su_kiem(ma))}
        co = {str(p.get("stt")) for p in ls.get("diem", [])}
        ls["diem"] = ls.get("diem", []) + [p for k, p in (ls.get("ngoai_luot") or {}).items() if k not in co and any(c.get("live") for c in p.get("cam", []))]
        ls["diem"] = [p for p in ls["diem"] if r.get(str(p.get("stt")), {}).get("thay") and not r[str(p["stt"])]["mat"]]
        gan_so_hien(ma, ls)
    bo = {k for k, d in da.get("diem", {}).items() if d.get("da_bo")}
    ls["diem"] = [p for p in ls.get("diem", []) if str(p.get("stt")) not in bo]
    so = lambda p: str(p.get("so_hien") or p.get("stt"))
    ls["diem"] = sorted(ls.get("diem", []), key=lambda p: int(so(p)) if so(p).isdigit() else 9999)
    return json.dumps(ls, ensure_ascii=False) if ls["diem"] else ""


def _nho_cam_len(ma, ds, lan_dau=False):
    """Cam trả lời khi kiểm từ xa = đã cấu hình → ghi sổ, mai mất điện vẫn tính đã cài."""
    moi = {str(p.get("stt")): [c.get("so") for c in p.get("cam", []) if c.get("muc") == "xanh" and c.get("so")] for p in ds}
    try:
        da = _doc_du_an(ma)
        dau = lambda: json.dumps([da.get("cam_ok"), da.get("cai_luc"), da.get("da_do")], sort_keys=True)
        cu = dau()
        for s, n in moi.items():
            if n and s in da.get("diem", {}):
                # thợ cài tay: lần đầu tiên thấy điểm này lên = vừa cài. Lần dò đầu của dự án thì cam nào cũng "lần đầu thấy" → không tính
                if da.get("da_do") and not lan_dau and not any(((da.get(x) or {}).get(s)) for x in ("cam_ok", "da_xong", "ho_so", "vet", "cai_luc")):
                    da.setdefault("cai_luc", {})[s] = time.time()
                _ghi_cam_ok(da, s, n, f"thấy lên {time.strftime('%d/%m')}")
        if lan_dau:
            da["da_do"] = True
        if dau() != cu:
            _ghi_du_an(ma, da)
    except (OSError, ValueError):
        pass


def tuxa_gan_nhat(ma):
    """2.17.3: trả JSON đã đọc được (file hỏng thì cất .hong, trả "") — không bao giờ đưa chuỗi hỏng sang màn Giám sát."""
    import camlink_tuxa as T
    ls = T.doc_lich_su(GOC, ma)
    if not ls:
        return ""
    gan_so_hien(ma, ls)
    try:      # 2.17.7: Giám sát ghi đúng phạm vi "đã quét X/Y điểm có tên miền"
        ls["so_diem_tm"] = sum(1 for d in _doc_du_an(ma).get("diem", {}).values() if d.get("domain") and not (d.get("chung") or {}).get("stt"))
    except Exception:
        pass
    return json.dumps(ls, ensure_ascii=False)


def tuxa_sua(ma, stt, so, viec, log):
    import camlink_tuxa as T
    log = _cb(log)
    da_ = _doc_du_an(ma)
    d = dict(da_["diem"][stt])
    d["_hs"] = (da_.get("ho_so") or {}).get(stt) or {}      # hồ sơ lúc cài: port quản trị modem, IP trong của cam
    if viec == "nhap_lai_ddns":      # lần kiểm gần nhất thấy điểm sống qua IP dự phòng → vào cam bằng IP đó
        try:
            with open(T._f_lich_su(GOC, ma), encoding="utf-8") as fh:
                pp = next((x for x in json.load(fh).get("diem", []) if str(x.get("stt")) == str(stt)), {})
            if pp.get("du_phong"):
                d["_host"] = pp["du_phong"]["ip"]
                log(f"Tên miền đang hỏng → vào cam qua IP dự phòng {d['_host']}")
        except (OSError, ValueError):
            pass
    ok, tb = T.sua(d, int(so), viec, C.doc_cai_dat(), log)
    return ["OK" if ok else "KHONG", tb]


def tuxa_excel(json_kq):
    import camlink_tuxa as T
    return T.xuat_excel(GOC, json.loads(json_kq))


def ten_sua(viec):
    import camlink_tuxa as T
    return T.TEN_SUA.get(viec, viec)


# ---------------- ĐIỂM ĐÃ BỎ / DỜI (26/12/2026, anh Huan: TT50 tt-duongso7kcn, TT42 tt-congquandoi vẫn nằm trong báo cáo) ----------------
# Chỉ ĐÁNH DẤU, không xoá: hồ sơ điểm, tên miền, kết quả kiểm cũ còn nguyên trong file → khôi phục được y nguyên.
# Điểm có dấu này ra khỏi: quét, tổng cam, lưới Giám sát, hồ sơ, Excel, danh sách tên miền, dò DDNS lúc mở app.

def _chuyen_lich_su_diem(ma, stt, an):
    import camlink_tuxa as T
    stt = str(stt)
    def _lam(ls):
        nl = ls.setdefault("ngoai_luot", {})
        if an:
            for p in [x for x in ls.get("diem", []) if str(x.get("stt")) == stt]:
                nl[stt] = p
            ls["diem"] = [x for x in ls.get("diem", []) if str(x.get("stt")) != stt]
        elif stt in nl and not any(str(x.get("stt")) == stt for x in ls.get("diem", [])):
            ls.setdefault("diem", []).append(nl.pop(stt))
    try:
        T.sua_lich_su(GOC, ma, _lam)
    except (OSError, ValueError, KeyError):
        pass


_LM_BO = None      # luồng báo LiteMark sau khi bỏ / khôi phục điểm (bài thử chờ nó xong)


def _bao_lm_sau_bo(ma):
    """Báo LiteMark ngay (luồng nền, không chặn màn hình): ghim của điểm đã bỏ hết cảnh báo; khôi phục thì trạng thái theo lần kiểm gần nhất.
    Không gửi được thì đã nằm trong hàng đợi, lượt sau gửi bù."""
    global _LM_BO
    def _lam():
        try:
            import camlink_tuxa as T
            import camlink_litemark as L
            if not L.lien_ket(ma).get("id"):
                return
            try:
                L.gui_bu_gan(ma, lambda *_: None)      # dòng "Tên miền" của ghim (xếp hàng ở _bao_lm_ten_mien)
            except Exception:
                pass
            ls = T.doc_lich_su(GOC, ma)
            if ls:
                L.goi_canh_bao(ma, dict(ls, diem=list(ls.get("diem", []))), PHIEN_BAN_LOI, lambda *_: None, _doc_du_an(ma))
        except Exception:
            pass
    _LM_BO = threading.Thread(target=_lam, daemon=True)
    _LM_BO.start()


def _bao_lm_ten_mien(ma, *cac_stt):
    """2.40.2 — sau khi người dùng đổi / gắn tên miền, bỏ / khôi phục điểm: ghim LiteMark của các điểm đó mang đúng tên miền hiện tại (trống nếu không còn),
    và cảnh báo đo theo tên miền cũ được xoá ngay. Chạy nền; không có mạng thì nằm hàng đợi, lượt sau gửi bù."""
    try:
        import camlink_litemark as L
        if not L.lien_ket(ma).get("id"):
            return
        da = _doc_du_an(ma)
        for s in cac_stt:
            if s:
                L.xep_ten_mien(ma, da, str(s))
        _bao_lm_sau_bo(ma)
    except Exception:
        pass


def bo_diem(ma, stt):
    """Người dùng xác nhận điểm này đã bỏ / dời đi. Trả câu báo (dùng số ghim)."""
    stt = str(stt)
    da = _doc_du_an(ma)
    d = da["diem"][stt]
    d["da_bo"] = {"luc": time.strftime("%d/%m/%Y %H:%M")}
    for k in da.get("kho_ddns") or []:
        if str(k.get("dung") or "") == stt or (d.get("domain") and str(k.get("domain") or "").lower() == str(d["domain"]).lower()):
            k["da_bo"] = True
    if isinstance(da.get("chon_quet"), list):
        da["chon_quet"] = [k for k in da["chon_quet"] if str(k) != stt]
    _ghi_du_an(ma, da)
    _chuyen_lich_su_diem(ma, stt, an=True)
    _bao_lm_ten_mien(ma, stt)
    return (f"Đã đưa điểm {_so_hien(d, stt)}: {d.get('ten', '')}" + (f" ({d['domain']})" if d.get("domain") else "") +
            f" ra khỏi báo cáo — bớt {int(d.get('so') or 0)} cam trong tổng. Không xoá dữ liệu: khôi phục ở mục \"Điểm đã bỏ\".")


def khoi_phuc_diem(ma, stt):
    stt = str(stt)
    da = _doc_du_an(ma)
    d = da["diem"][stt]
    d.pop("da_bo", None)
    for k in da.get("kho_ddns") or []:
        if str(k.get("dung") or "") == stt or (d.get("domain") and str(k.get("domain") or "").lower() == str(d["domain"]).lower()):
            k.pop("da_bo", None)
    _ghi_du_an(ma, da)
    _chuyen_lich_su_diem(ma, stt, an=False)
    _bao_lm_ten_mien(ma, stt)
    return f"Đã khôi phục điểm {_so_hien(d, stt)}: {d.get('ten', '')} — tính lại vào báo cáo như trước."


def ds_diem_da_bo(ma):
    da = _doc_du_an(ma)
    ra = [{"stt": k, "so_hien": str(_so_hien(d, k)), "ten": d.get("ten", ""), "domain": d.get("domain", ""), "so": int(d.get("so") or 0),
           "luc": (d["da_bo"] or {}).get("luc", "") if isinstance(d.get("da_bo"), dict) else ""} for k, d in da.get("diem", {}).items() if d.get("da_bo")]
    ra.sort(key=lambda x: int(x["so_hien"]) if x["so_hien"].isdigit() else 9999)
    return json.dumps(ra, ensure_ascii=False)


def sua_so_cam(ma, stt, n):
    da = _doc_du_an(ma)
    _ghi_chot(da["diem"][str(stt)], n, "(sửa trong app)")
    _ghi_du_an(ma, da)
    d = da["diem"][str(stt)]
    return f"Điểm {_so_hien(d, str(stt))}. {d.get('ten', '')}: đã ghi {n} cam thực tế"


# ------------------------------------------------------------------ 2.36.0 (anh Huan chốt 20/12/2026 07:23): SỬA TỪ XA NGAY TRÊN KHUNG CAM RỚT
# Bấm một lần: sửa nhanh → kiểm lại → chưa lên thì tự kiểm sâu + sửa tiếp. Trạng thái (bước, %, đếm ngược, câu hỏi, câu kết) nằm Ở ĐÂY chứ không
# ở màn hình, nên thoát màn rồi quay lại vẫn thấy. Một điểm một lượt; không chạy chồng với lượt cài.
_SUA_KHUNG, _SUA_KHOA = {}, threading.Lock()
SUA_NANG = {"dat_port_rtsp": 1, "dat_port_http": 1, "khoi_phuc_mang": 2, "nhap_lai_ddns": 2, "tra_ten_mien": 2, "them_nat": 3, "khoi_dong_cam": 6, "khoi_dong_modem": 9}
SUA_CHO = {"khoi_dong_cam": 180, "khoi_dong_modem": 240, "dat_port_rtsp": 60, "dat_port_http": 60, "them_nat": 60, "khoi_phuc_mang": 60, "nhap_lai_ddns": 90, "tra_ten_mien": 90}
SUA_CHO_HOI = 180      # giây chờ người dùng trả lời câu "khởi động lại modem?"; quá thì coi như Không


def _sua_khung_dang(ma, stt):
    t = _SUA_KHUNG.get((str(ma), str(stt)))
    return bool(t and t.get("chay"))


def sua_khung_tt(ma, stt):
    """Trạng thái lượt sửa của điểm cho màn hình: {chay, buoc, pt, han, hoi, kq, nhat_ky, http}. Chưa từng sửa → chay False, kq null."""
    t = _SUA_KHUNG.get((str(ma), str(stt))) or {}
    return json.dumps({"chay": bool(t.get("chay")), "buoc": t.get("buoc", ""), "pt": int(t.get("pt", 0)), "han": t.get("han", 0), "hoi": t.get("hoi", ""),
                       "kq": t.get("kq"), "nhat_ky": list(t.get("nhat_ky", []))[-12:], "http": int(t.get("http", 0))}, ensure_ascii=False)


def sua_khung_tra_loi(ma, stt, tra_loi):
    t = _SUA_KHUNG.get((str(ma), str(stt)))
    if t and t.get("hoi"):
        t["tra_loi"] = str(tra_loi)
        t["su_kien"].set()
    return ""


def sua_khung_xoa(ma, stt):
    """Màn hình đã nhận kết quả → dọn. Lượt đang chạy thì không dọn."""
    with _SUA_KHOA:
        if not _sua_khung_dang(ma, stt):
            _SUA_KHUNG.pop((str(ma), str(stt)), None)
    return ""


def _sua_khung_cho(ma, stt, giay):
    t = _SUA_KHUNG.get((str(ma), str(stt)))
    if t and t.get("luong"):
        t["luong"].join(giay)
        return not t["luong"].is_alive()
    return True


def sua_khung_luu_mk(ma, stt, loai, user, pw):
    """Người dùng nhập lại tài khoản CAM / MODEM cho riêng điểm này ngay tại khung (chỉ đổi đúng cặp đó, phần riêng khác của điểm giữ nguyên)."""
    if loai not in ("cam", "modem"):
        return "Không rõ tài khoản của thiết bị nào."
    da = _doc_du_an(ma)
    r = da["diem"][str(stt)].setdefault("rieng", {})
    if str(user or "").strip():
        r[loai + "_user"] = str(user).strip()
    r[loai + "_pw"] = str(pw or "")
    _ghi_du_an(ma, da)
    return ""


def sua_khung_bat_dau(ma, stt, http=0):
    """Bắt đầu sửa từ xa (http = port web của cam được bấm; 0 = cả điểm). Trả "" nếu đã chạy (ở luồng nền), hoặc "BẬN|<câu>"."""
    ma, stt, http = str(ma), str(stt), int(http or 0)
    with _SUA_KHOA:
        if _sua_khung_dang(ma, stt):
            return "BẬN|Điểm này đang được sửa từ xa — chờ lượt này xong."
        if _DANG_CAI and str(_DANG_CAI.get("stt")) == stt and str(_DANG_CAI.get("ma")) == ma:
            return "BẬN|Điểm này đang được cài — chờ cài xong rồi mới sửa từ xa."
        t = {"chay": True, "buoc": "Bắt đầu…", "pt": 5, "han": 0, "hoi": "", "kq": None, "nhat_ky": [], "http": http, "su_kien": threading.Event(), "tra_loi": ""}
        _SUA_KHUNG[(ma, stt)] = t
        t["luong"] = threading.Thread(target=_sua_khung_chay, args=(ma, stt, http, t), daemon=True)
        t["luong"].start()
    return ""


def _sua_khung_chay(ma, stt, http, t):
    import camlink_tuxa as T
    p = None
    try:
        da, cd = _doc_du_an(ma), C.doc_cai_dat()
        d = da["diem"][stt]
        ten = f"Điểm {_so_hien(d, stt)}. {d.get('ten', '')}".strip()
        kq = T.doc_lich_su(GOC, ma) or {"luc": time.strftime("%d/%m/%Y %H:%M"), "du_an": da.get("ten", ""), "diem": []}
        kq.setdefault("diem", [])

        def log(s):
            t["nhat_ky"] = (t["nhat_ky"] + [str(s)[:200]])[-30:]

        def buoc(s, pt=None, han=0):
            t["buoc"], t["han"] = s, (time.time() + han if han else 0)
            t["pt"] = min(92, pt if pt is not None else t["pt"] + 12)
            log("▶ " + s)

        diem = lambda: next((x for x in kq["diem"] if str(x.get("stt")) == stt), None)
        dich = lambda x: [c for c in (x or {}).get("cam", []) if not http or int(c.get("http") or 0) == http]
        hong = lambda x: [c for c in dich(x) if c.get("muc") != T.XANH]
        co_viec = lambda x: any(v in T.CHAY_DUOC or v in T.VIEC_MODEM for c in hong(x) for v in c.get("sua", []))

        def kiem_sau():
            buoc("Kiểm tra sâu điểm (hỏi từng cam và modem)…")
            r = T.kiem_du_an(GOC, da, ma, cd, log, chi_diem=[stt], tu_sua=False)
            moi = next((x for x in r.get("diem", []) if str(x.get("stt")) == stt), None)
            if moi:
                kq["diem"] = [x for x in kq["diem"] if str(x.get("stt")) != stt] + [moi]

        p = diem()
        if p is None or not dich(p) or not co_viec(p):      # lần quét cũ chưa có cách sửa (hoặc còn ghi cam "lên" mà cam vừa rớt) → kiểm sâu trước, không bắt người dùng bấm
            kiem_sau()
            p = diem()
        da_lam, hoi_modem = {}, {"tu_choi": False, "da_chay": False}

        def truoc(m, v):
            if v == "khoi_dong_modem":
                if hoi_modem["da_chay"]:
                    return "đã khởi động lại modem một lần cho cả điểm"
                con_len = [c for c in (diem() or {}).get("cam", []) if c.get("muc") == T.XANH]
                if con_len:      # sẽ làm rớt cả cam đang lên vài phút → hỏi một câu ngay trên khung
                    t["hoi"], t["tra_loi"], t["buoc"], t["han"] = "modem", "", "Chờ anh/chị trả lời: có khởi động lại modem không?", time.time() + SUA_CHO_HOI
                    t["su_kien"].clear()
                    t["su_kien"].wait(SUA_CHO_HOI)
                    dong_y, t["hoi"] = t["tra_loi"] == "co", ""
                    if not dong_y:
                        hoi_modem["tu_choi"] = True
                        return f"điểm còn {len(con_len)} cam đang lên, khởi động lại modem sẽ làm các cam đó rớt vài phút — chưa được đồng ý"
                hoi_modem["da_chay"] = True
            buoc(f"Cam {m['so']}: {T.TEN_SUA.get(v, v)}…", han=SUA_CHO.get(v, 60))
            return ""

        def luot(**k):
            nonlocal kq
            kq = T.sua_tat_ca(GOC, da, ma, kq, cd, log, chi_diem=[stt], chi_cam={http} if http else None, xep=SUA_NANG, tung_viec=True, truoc=truoc, **k)
            for b in kq.get("bao_cao_sua", []):
                da_lam.setdefault(b["cam"], [])
                da_lam[b["cam"]] += [x for x in b.get("da_lam", []) if x not in da_lam[b["cam"]] and not x.startswith("App không có cách")]
            return kq.get("bao_cao_sua", [])

        bc = luot(bo_viec=("khoi_dong_modem",))      # lệnh nặng nhất để cuối cùng
        p = diem()
        if hong(p) and any("khoi_dong_modem" in c.get("sua", []) for c in hong(p)):
            bc = luot(chi_viec=("khoi_dong_modem",))
            p = diem()
        con = hong(p)
        tat_ca_lam = [x for v in da_lam.values() for x in v]
        so_cam = ", ".join(str(c.get("so")) for c in dich(p)) if http else ""
        if not con and dich(p):
            cau = f"{ten}: " + (f"cam {so_cam} đã lên hình lại." if http else f"cả điểm đã lên hình lại ({len(dich(p))}/{len(dich(p))} cam).")
            t["kq"] = {"len": True, "cau": cau, "nguyen_nhan": "", "viec": [], "ai": "", "can": "", "da_lam": tat_ca_lam, "p": p}
        else:
            b0 = next((b for b in bc if b.get("ket_qua") != "HOÀN THÀNH"), {})
            c0 = con[0] if con else {}
            nn = b0.get("nguyen_nhan") or c0.get("nguyen_nhan") or (p or {}).get("tong") or "chưa xác định được"
            viec = [g for g in (b0.get("giai_phap") or c0.get("viec") or []) if not str(g).startswith("Ai xử lý")] or ["Ra điểm kiểm tra trực tiếp."]
            ai = b0.get("ai") or T.ai_xu_ly(p, c0, tat_ca_lam)
            can = "mk_modem" if any("Không vào được modem" in x for x in tat_ca_lam) else ("mk_cam" if any("Sai user/pass" in str(c.get("nhan", "")) for c in con) else "")
            cau = f"{ten}: chưa sửa được từ xa " + (f"cam {', '.join(str(c.get('so')) for c in con)}" if con else "điểm này") + f" — {nn}."
            if hoi_modem["tu_choi"]:
                cau += " Còn một cách chưa làm: khởi động lại modem (các cam đang lên sẽ rớt vài phút) — bấm Sửa từ xa lại nếu đồng ý."
            t["kq"] = {"len": False, "cau": cau, "nguyen_nhan": nn, "viec": viec[:3], "ai": ai, "can": can, "da_lam": tat_ca_lam, "p": p}
        try:
            _nho_cam_len(ma, [p])
        except Exception:
            pass
    except BaseException as e:
        t["kq"] = {"len": False, "cau": f"Lượt sửa từ xa dừng giữa chừng ({type(e).__name__}: {str(e)[:120]}). Bấm Sửa từ xa để thử lại.", "nguyen_nhan": str(e)[:160],
                   "viec": ["Kiểm tra mạng của điện thoại rồi bấm Sửa từ xa lại."], "ai": "", "can": "", "da_lam": [], "p": p}
    finally:
        t["hoi"], t["han"], t["pt"], t["chay"] = "", 0, 100, False
        t["buoc"] = "Xong" if (t.get("kq") or {}).get("len") else "Chưa sửa được"


def tuxa_sua_tat_ca(ma, json_kq, log):
    import camlink_tuxa as T
    log = _cb(log)
    kq = T.sua_tat_ca(GOC, _doc_du_an(ma), ma, json.loads(json_kq), C.doc_cai_dat(), log)
    return json.dumps(kq, ensure_ascii=False)


def tuxa_sua_diem(ma, json_kq, stt, log):
    """Sửa từ xa ĐÚNG MỘT điểm (bấm 'điểm lỗi' ở Trang chủ → vào thẳng điểm → tự sửa). Báo cáo như 'Sửa tất cả'."""
    import camlink_tuxa as T
    log = _cb(log)
    kq = T.sua_tat_ca(GOC, _doc_du_an(ma), ma, json.loads(json_kq), C.doc_cai_dat(), log, chi_diem=[str(stt)])
    return json.dumps(kq, ensure_ascii=False)


# ------------------------------------------------------------------ 2.12.20: HỒ SƠ HỆ THỐNG CAMERA HIỆN TẠI, tự động (camlink_hoso.py)
def ho_so_tao(ma):
    import camlink_hoso as H
    return H.tao(GOC, ma)


def ho_so_tu_dong(ma):
    """Lõi tự gọi sau lượt kiểm tra từ xa / sau bằng chứng lúc cài. KHÔNG BAO GIỜ ném lỗi ra ngoài (không được làm hỏng lượt kiểm).
    2.21.1: nội dung hồ sơ không đổi so với file đang có thì không vẽ lại."""
    try:
        import camlink_hoso as H
        da = _doc_du_an(ma)
        if not any(diem_da_cai(da, k, _lich_su_kiem(ma)) for k in da.get("diem", {})):
            return ""      # dự án chưa cài cam nào: chưa có gì để lập hồ sơ
        return H.lap(GOC, ma, cho=True)[0]
    except Exception:
        return ""


def ho_so_ds():
    """Mục 'Hồ sơ hệ thống camera hiện tại': mỗi dự án ĐÃ CÀI cam một dòng {ma, ten, cam, dat, chua, luc, tep, can_ve}.
    2.21.1: KHÔNG vẽ gì ở đây (trước: vẽ lại mọi dự án rồi mới hiện danh sách → chờ rất lâu). tep = file đang có ('' nếu chưa có);
    can_ve = file chưa có / đã cũ → bấm dự án đó thì ho_so_mo() mới lập, có tiến độ."""
    import camlink_hoso as H
    out = []
    for r in ds_du_an_kiem():
        ma = str(r[0])
        try:
            m = H.du_lieu(GOC, ma)
            f = H.tep(GOC, ma)
            co = os.path.exists(f)
            out.append({"ma": ma, "ten": m["du_an"], "cam": m["tong"]["cam"], "dat": m["tong"]["dat"], "chua": m["tong"]["chua"],
                        "luc": time.strftime("%H:%M %d/%m/%Y", time.localtime(os.path.getmtime(f))) if co else "", "tep": f if co else "",
                        "can_ve": H.can_ve_lai(GOC, ma, m)})
        except Exception as e:
            out.append({"ma": ma, "ten": str(r[1]), "cam": 0, "dat": 0, "chua": 0, "luc": "", "tep": "", "can_ve": True, "loi": str(e)[:120]})
    return json.dumps(out, ensure_ascii=False)


def ho_so_mo(ma):
    """Bấm một dự án trong mục Hồ sơ: file còn đúng thì trả ngay, chưa có / đã cũ thì lập (chỉ dự án này). JSON {tep, ve, ban, loi}.
    ban=True: đang có lượt lập hồ sơ khác chạy — màn hình cứ hiện tiến độ rồi gọi lại."""
    import camlink_hoso as H
    try:
        f, ve, ban = H.lap(GOC, str(ma))
        return json.dumps({"tep": f, "ve": ve, "ban": ban, "loi": ""}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"tep": "", "ve": False, "ban": False, "loi": str(e)[:160]}, ensure_ascii=False)


def ho_so_tien_do():
    import camlink_hoso as H
    return json.dumps(H.tien_do(), ensure_ascii=False)


def diem_loi_tat_ca():
    """Các ĐIỂM đang lỗi theo kết quả kiểm gần nhất đã lưu của mọi dự án (không chạm mạng) — đỏ trước, vàng sau.
    JSON [{ma, du_an, stt, ten, muc, tong, luc}]. Số phần tử khớp con số 'điểm lỗi' ở Trang chủ."""
    import camlink_tuxa as T
    out = []
    for r in ds_du_an():
        ma, ten = str(r[0]), str(r[1])
        try:
            with open(T._f_lich_su(GOC, ma), encoding="utf-8") as fh:
                kq = json.load(fh)
        except (OSError, ValueError):
            continue
        for p in _diem_loi_that(ma, _doc_du_an(ma), _lich_su_kiem(ma), kq.get("diem") or []):
            out.append({"ma": ma, "du_an": ten, "stt": str(p.get("stt")), "ten": p.get("ten", ""), "muc": p.get("muc", ""),
                        "tong": p.get("tong", ""), "luc": str(kq.get("luc", ""))})
    out.sort(key=lambda x: 0 if x["muc"] == "do" else 1)
    return json.dumps(out, ensure_ascii=False)


def ds_du_an_kiem():
    """Dự án để KIỂM TRA TỪ XA: chỉ dự án đã có ít nhất một điểm cài cam. Dự án chưa cài cam nào thì không có gì để kiểm."""
    out = []
    for r in ds_du_an():
        da = _doc_du_an(str(r[0]))
        ls = _lich_su_kiem(str(r[0]))
        if any(diem_da_cai(da, k, ls) for k in da.get("diem", {})):
            out.append(r)
    return out


def tuxa_ban_do(json_kq):
    import camlink_tuxa as T
    return T.ban_do_html(json.loads(json_kq), GOC)


def tuxa_phieu(ma, json_kq, stt):
    import camlink_tuxa as T
    kq = json.loads(json_kq)
    p = next(x for x in kq["diem"] if x["stt"] == stt)
    return T.phieu_bao_mang(kq, p, (_doc_du_an(ma).get("ho_so") or {}).get(stt))


# ------------------------------------------------------------------ cập nhật đè phần logic (không cần cài lại APK)
TEP_LOI = set(PB.TEP)      # 19/12: gói phải mang đủ MỌI tệp lõi (trước đây chỉ nhận 6 tệp → nạp lệch nửa mới nửa cũ)


def phien_ban_loi():
    return PHIEN_BAN_LOI


KENH = "noibo"      # 2.16.0: "cho" = bản phát hành trên CH Play / App Store → không tải / nạp lõi code qua mạng


def dat_kenh(k):
    global KENH
    KENH = "cho" if str(k) == "cho" else "noibo"


def nap_ho_so(du_lieu_json):
    """Nạp hồ sơ thiết bị (DỮ LIỆU — được phép cả ở bản trên chợ). Trả {nhan, bo, ly_do}."""
    import camlink_thietbi as TB
    try:
        d = json.loads(du_lieu_json)
    except ValueError as e:
        return json.dumps({"nhan": 0, "bo": 0, "ly_do": [f"không đọc được: {e}"]}, ensure_ascii=False)
    return json.dumps(TB.nap(d), ensure_ascii=False)


def _apk_code():
    try:
        return int(os.environ.get("CAMLINK_APK_CODE") or 0)
    except ValueError:
        return 0


def trang_thai_loi():
    """Một câu cho hộp Cập nhật: đang chạy lõi nào, và gói vừa bị bỏ vì sao (nếu có)."""
    s = f"Đang chạy phần logic {PHIEN_BAN_LOI}."
    try:
        with open(os.path.join(GOC, "capnhat_bo.txt"), encoding="utf-8") as fh:
            ly = fh.read().strip()
        if ly and "không cần nạp" not in ly:
            s += f"\nGói cập nhật trước đã bị bỏ: {ly}."
    except OSError:
        pass
    return s


def _cai_goi(tep, dau, pb, can_apk):
    """MỘT chỗ ghi gói lõi xuống máy (file chọn tay lẫn kênh tự động): kiểm đủ + đúng TRƯỚC, ghi ra thư mục tạm, rồi thay nguyên khối.
    Hỏng ở đâu cũng ném lỗi và không đụng gói đang có."""
    import shutil
    ly = PB.kiem_bo_tep(tep, dau, pb, can_apk, _apk_code(), PHIEN_BAN_LOI)
    if ly:
        raise RuntimeError(ly[0].upper() + ly[1:] + ".")
    th, tam = os.path.join(GOC, "capnhat"), os.path.join(GOC, "capnhat.moi")
    shutil.rmtree(tam, ignore_errors=True)
    os.makedirs(tam)
    for f, d in tep.items():
        with open(os.path.join(tam, f), "wb") as fh:
            fh.write(d)
    with open(os.path.join(tam, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump({"phien_ban": str(pb), "can_apk": int(can_apk or 0), "tep": {f: dau[f] for f in tep}}, fh, ensure_ascii=False)
    shutil.rmtree(th, ignore_errors=True)
    os.replace(tam, th)
    try:
        os.remove(os.path.join(GOC, "capnhat_bo.txt"))
    except OSError:
        pass
    return f"Đã nạp phần logic {pb} ({len(tep)} tệp, {sum(len(d) for d in tep.values()) // 1024} KB). Mở lại app để dùng."


def nap_cap_nhat_zip(duong_zip):
    """Nạp gói cập nhật: .zip HOẶC gói một tệp .camlink (JSON, không bị điện thoại tự giải nén) → áp dụng khi mở lại app."""
    import base64, zipfile
    if KENH == "cho":
        raise RuntimeError("Bản trên chợ (CH Play / App Store) chỉ cập nhật qua chợ — không nạp gói lõi.")
    with open(duong_zip, "rb") as fh:
        dau4 = fh.read(4)
    try:
        if dau4[:1] == b"{":   # gói một tệp .camlink
            with open(duong_zip, encoding="utf-8") as fh:
                goi = json.load(fh)
            if goi.get("loai") != "camlink-loi":
                raise RuntimeError("Đây không phải gói cập nhật CamLink")
            tep = {f: base64.b64decode(nd["b64"]) for f, nd in goi["tep"].items()}
            return _cai_goi(tep, {f: nd["sha256"] for f, nd in goi["tep"].items()}, goi.get("phien_ban", "0"), goi.get("can_apk", 0))
        if dau4[:2] != b"PK":
            raise RuntimeError("Tệp đã chọn không phải gói cập nhật (có thể điện thoại đã tự giải nén và bạn chọn nhầm tệp bên trong). "
                               "Hãy chọn đúng tệp CamLink-loi-x.y.z.camlink hoặc .zip còn nguyên.")
        with zipfile.ZipFile(duong_zip) as z:
            if "manifest.json" not in z.namelist():
                raise RuntimeError("Gói không có manifest.json")
            mf = json.loads(z.read("manifest.json").decode("utf-8"))
            tep = {f: z.read(f) for f in z.namelist() if f != "manifest.json"}
        return _cai_goi(tep, dict(mf.get("tep") or {}), mf.get("phien_ban", "0"), mf.get("can_apk", 0))
    except (KeyError, ValueError, TypeError, zipfile.BadZipFile) as e:
        raise RuntimeError(f"Gói hỏng, không đọc được ({type(e).__name__}).")


def kiem_cap_nhat(url_goc, phien_ban_apk_code):
    """Hỏi kênh cập nhật: có lõi mới (tải vài trăm KB) hay phải tải APK (chỉ khi lõi mới cần màn hình mới hơn bản đang cài)."""
    import requests
    if KENH == "cho":
        return json.dumps({"loi_moi": None, "apk_moi": None, "ghi_chu": "Bản trên chợ cập nhật qua CH Play / App Store, không tải lõi qua mạng."},
                          ensure_ascii=False)
    url_goc = (url_goc if url_goc and "camlink-capnhat" not in str(url_goc) else KENH_CAP_NHAT).rstrip("/")      # kênh cũ (kho camlink-capnhat) đã bỏ
    os.environ["CAMLINK_APK_CODE"] = str(int(phien_ban_apk_code or 0))
    try:
        r = requests.get(url_goc + "/phien_ban.json", timeout=15, headers={"Accept": "application/json"})
        r.raise_for_status()
        pb = r.json()
    except Exception as e:
        return json.dumps({"loi_moi": None, "apk_moi": None,
                           "ghi_chu": f"Chưa nối được kênh cập nhật ({type(e).__name__}). Đang chạy phần logic {PHIEN_BAN_LOI}. "
                                      "Nếu đã có tệp CamLink-loi-….camlink thì dùng 'Từ file'."}, ensure_ascii=False)
    kq = {"loi_moi": None, "apk_moi": None}
    apk = {"ten": pb.get("apk_ten"), "url": pb.get("apk_url"), "mb": pb.get("apk_mb"), "ly_do": pb.get("apk_ly_do", "")}
    if not pb.get("loi") or PB._so(pb["loi"]) <= PB._so(PHIEN_BAN_LOI):
        kq["ghi_chu"] = f"Đang là bản mới nhất (phần logic {PHIEN_BAN_LOI})."
        return json.dumps(kq, ensure_ascii=False)
    if int(pb.get("can_apk") or 0) > int(phien_ban_apk_code or 0):      # lõi mới gọi tới màn hình bản đang cài chưa có → không nạp
        apk["ly_do"] = apk["ly_do"] or f"Bản {pb['loi']} có thay đổi màn hình nên lần này phải tải APK."
        kq["apk_moi"] = apk
        return json.dumps(kq, ensure_ascii=False)
    try:
        tep = {}
        for f in pb["tep"]:
            if not PB.ten_hop_le(f):
                raise RuntimeError(f"Gói chứa tệp lạ: {f}.")
            tep[f] = requests.get(url_goc + "/py/" + f, timeout=30).content
        _cai_goi(tep, dict(pb["tep"]), pb["loi"], pb.get("can_apk", 0))
        kq["loi_moi"] = pb["loi"]
    except Exception as e:
        kq["ghi_chu"] = f"Chưa nạp được phần logic {pb.get('loi')}: {e} App vẫn chạy bản {PHIEN_BAN_LOI}, không đổi gì."
    return json.dumps(kq, ensure_ascii=False)


def tuxa_hanh_dong(ma, stt, so, http, id_hd, json_kq, log):
    """Hành động do lõi định nghĩa (nút sinh từ JSON) → trả kết quả điểm đã kiểm lại."""
    import camlink_tuxa as T
    log = _cb(log)
    da = _doc_du_an(ma)
    d = da["diem"][stt]
    sh = str(d.get("so_lm") or stt)      # số ghim người dùng thấy — không in số nội bộ ra nhật ký hiện trên màn hình
    if id_hd == "khong_co_cam":
        so_quet = 0
        try:
            kq = json.loads(json_kq)
            so_quet = next((p.get("so_quet", 0) for p in kq["diem"] if p["stt"] == stt), 0)
        except Exception:
            pass
        moi = max(1, so_quet or (int(d.get("so") or 1) - 1))
        d.setdefault("goc", {"so": d.get("so"), "bs": d.get("bs")})
        d["so_thuc"] = moi
        d["so"] = moi
        if int(d.get("bs") or 0) > moi:
            d["bs"] = moi
        d.setdefault("hieu_chinh", []).append({"luc": time.strftime("%d/%m/%Y %H:%M"), "cu": d["goc"]["so"], "moi": moi,
                                               "ly_do": f"Người dùng xác nhận tại chỗ: không có cam {so} (port {http})"})
        # 25/12 (anh Huan): nhớ port vừa xóa, để nếu sau này cam đó TRẢ LỜI thì phát hiện "xóa nhầm" và cho thêm lại — không mất luôn.
        dp = d.setdefault("da_xoa_port", [])
        if int(http) not in [int(x) for x in dp]:
            dp.append(int(http))
        log(f"✎ Điểm {sh}: xác nhận không có cam {so} → hồ sơ {moi} cam")
    elif id_hd == "xoa_khung":
        # 25/12 (anh Huan): cho xóa khung cam BẤT KỲ (kể cả cam đang lên, vd cam của điểm bên cạnh nhảy sang).
        # Hạ số chốt 1 + nhớ port đã xóa; cam còn trả lời thì lần kiểm sau hiện "có thể xóa nhầm" + nút Thêm lại (không mất luôn).
        cur = T.so_chot(d) or int(d.get("so") or 1)
        moi = max(1, int(cur) - 1)
        d.setdefault("goc", {"so": d.get("so"), "bs": d.get("bs")})
        d["so_thuc"] = moi
        d["so"] = moi
        if int(d.get("bs") or 0) > moi:
            d["bs"] = moi
        dp = d.setdefault("da_xoa_port", [])
        if int(http) not in [int(x) for x in dp]:
            dp.append(int(http))
        d.setdefault("hieu_chinh", []).append({"luc": time.strftime("%d/%m/%Y %H:%M"), "cu": cur, "moi": moi,
                                               "ly_do": f"Người dùng xác nhận xóa khung cam {so} (port {http})"})
        log(f"🗑 Điểm {sh}: xóa khung cam {so} (port {http}) → hồ sơ {moi} cam")
    elif id_hd == "them_lai_cam":
        # Khôi phục cam đã xóa nhầm: nâng số chốt lên 1, bỏ port khỏi danh sách đã-xóa.
        cur = T.so_chot(d) or int(d.get("so") or 1)
        moi = min(int(cur) + 1, len(C.HTTP))
        d["so_thuc"] = moi
        d["so"] = moi
        d["da_xoa_port"] = [x for x in (d.get("da_xoa_port") or []) if int(x) != int(http)]
        d.setdefault("hieu_chinh", []).append({"luc": time.strftime("%d/%m/%Y %H:%M"), "cu": cur, "moi": moi,
                                               "ly_do": f"Người dùng xác nhận thêm lại cam {so} (port {http}) — khôi phục sau khi xóa nhầm"})
        log(f"✚ Điểm {sh}: thêm lại cam {so} (port {http}) → hồ sơ {moi} cam")
    elif id_hd == "cam_co_that":
        d.setdefault("cam_that", [])
        if int(http) not in d["cam_that"]:
            d["cam_that"].append(int(http))
        log(f"✎ Điểm {sh}: xác nhận cam {so} (port {http}) có thật — từ nay báo là cam hỏng, không nghi file")
    _ghi_du_an(ma, da)
    # 25/12 19:31 (anh Huan: bấm Xóa khung → OK → màn đứng nguyên): hồ sơ đã ghi xong ở dòng trên, phần lâu là kiểm lại điểm qua mạng
    # (cam im thì chờ hết giờ) — phải nói ra từng bước để màn hình hiện, không chạy im.
    log(f"✔ Đã ghi hồ sơ điểm {sh}")
    log(f"⏳ Đang kiểm lại điểm {sh} qua mạng (cam không trả lời thì phải chờ hết giờ)…")
    kq = T.kiem_du_an(GOC, _doc_du_an(ma), ma, C.doc_cai_dat(), log, chi_diem=[stt], tu_sua=False)
    p = kq["diem"][0]
    # 25/12 19:58 (anh Huan: xóa ở điểm 42 mà khung thừa không mất): kết quả kiểm lại chỉ trả cho màn đang mở, KHÔNG ghi vào lịch sử →
    # thoát ra mở lại Giám sát là đọc bản cũ 2 khung. Ghi đúng MỘT điểm này vào lịch sử; điểm khác không đụng.
    def _thay(ls):
        if any(str(x.get("stt")) == str(p["stt"]) for x in ls.get("diem", [])):
            ls["diem"] = [p if str(x.get("stt")) == str(p["stt"]) else x for x in ls["diem"]]
        else:
            ls.setdefault("diem", []).append(p)
            (ls.get("ngoai_luot") or {}).pop(str(p["stt"]), None)
    try:
        T.sua_lich_su(GOC, ma, _thay)
    except (OSError, ValueError, KeyError):
        log(f"⚠ Chưa ghi được kết quả mới của điểm {sh} vào lịch sử — bấm Kiểm lại điểm này")
    log(f"✔ Kiểm lại xong điểm {sh}: nay {len(p.get('cam') or [])} cam")
    return json.dumps(p, ensure_ascii=False)


# ---------------- THEO DÕI ỔN ĐỊNH MỘT CAM ----------------
def theodoi_bat(ma, json_p, so, phut, ten_du_an=""):
    """Bật theo dõi cam `so` của điểm (lấy từ kết quả kiểm tra từ xa) trong `phut` phút. Trả id."""
    import camlink_theodoi as TD
    p = json.loads(json_p)
    if ten_du_an:
        p["du_an"] = ten_du_an
    return TD.bat(ma, p, int(so), float(phut), C.doc_cai_dat())


def theodoi_bat_diem(ma, json_p, phut, ten_du_an=""):
    """Theo dõi CẢ ĐIỂM (mọi cam, chung một lượt đo, chung một báo cáo). Trả mã nhóm."""
    import camlink_theodoi as TD
    p = json.loads(json_p)
    if ten_du_an:
        p["du_an"] = ten_du_an
    return TD.bat_diem(ma, p, float(phut), C.doc_cai_dat())


def theodoi_vong(loai_mang=""):
    """Gọi mỗi 10 giây từ dịch vụ chạy nền. JSON {dang:[…], xong_moi:[id], pdf_moi:[đường dẫn], bao:[tin báo ngay]}."""
    import camlink_theodoi as TD
    return json.dumps(TD.vong(loai_mang or ""), ensure_ascii=False)


def theodoi_ds():
    import camlink_theodoi as TD
    return json.dumps(TD.ds_hien(), ensure_ascii=False)


def _theodoi_bao_lm(b):
    """Theo dõi: cam rớt ≥ 5 phút / lên lại → sửa đúng cam đó trong kết quả kiểm gần nhất rồi đẩy lên ghim LiteMark
    (gửi cả ảnh chụp toàn dự án như mọi lần kiểm, nên điểm khác không bị mất cảnh báo). Chưa nối LiteMark thì thôi."""
    import camlink_tuxa as T
    import camlink_litemark as L
    ma = b.get("ma", "")
    if not ma or not L.lien_ket(ma).get("id"):
        return False
    with T._KHOA_LS:
        kq = T.doc_lich_su(GOC, ma)
        if not kq:
            return False
        r = _ap_theo_doi(kq, b)
        if not r:
            return False
        T.ghi_lich_su(GOC, ma, kq)      # lần kiểm nhanh sau sẽ quét lại đúng cam đang rớt
    return L.goi_canh_bao(ma, kq, PHIEN_BAN_LOI, lambda *_: None, _doc_du_an(ma))


def _ap_theo_doi(kq, b):
    p = next((x for x in kq.get("diem", []) if str(x.get("stt")) == str(b.get("stt"))), None)
    if not p:
        return False
    c = next((x for x in p.get("cam", []) if int(x.get("http") or 0) == int(b.get("http") or 0)), None)
    if not c:
        return False
    if b["kieu"] == "rot":
        c.update({"muc": "do", "nhan": f"Rớt từ {time.strftime('%H:%M', time.localtime(b['bd']))} (theo dõi)",
                  "nguyen_nhan": b.get("nguyen_nhan", ""), "theo_doi_rot": b["bd"]})
    elif c.get("theo_doi_rot"):
        c.update({"muc": "xanh", "nhan": "Đạt", "nguyen_nhan": f"Đã lên lại sau {round(b.get('dur', 0) / 60)} phút rớt (theo dõi)"})
        c.pop("theo_doi_rot", None)
    else:
        return False
    dat = sum(1 for x in p["cam"] if x.get("muc") == "xanh")
    p["muc"] = "xanh" if dat == len(p["cam"]) else "do"
    p["tong"] = "ĐẠT" if p["muc"] == "xanh" else f"{dat}/{len(p['cam'])} cam đạt"
    kq["dat"] = sum(1 for x in kq["diem"] for y in x.get("cam", []) if y.get("muc") == "xanh")
    return True


def theodoi_dung(tid):
    import camlink_theodoi as TD
    return TD.dung(tid)


def theodoi_ghi_live(domain, port_rtsp, luc_ngat, luc_len):
    """Màn xem trực tiếp báo ngắt/lên lại (luc_len=0 là ngắt)."""
    import camlink_theodoi as TD
    return TD.ghi_live(domain, int(port_rtsp), float(luc_ngat), float(luc_len))


def theodoi_dang_xem(host, port_rtsp, trang_thai):
    """Màn xem trực tiếp báo đang xem cam (trang_thai "len" có hình / "ngat" đang rớt) — theo dõi dùng thay cho việc hỏi cam."""
    import camlink_theodoi as TD
    TD.bao_dang_xem(host, int(port_rtsp), trang_thai)


def tuxa_luong_phu(ma, stt, http):
    """Màn giám sát: cam chưa có luồng phụ trong lịch sử → hỏi cam 1 lần, lưu lại. Trả đường dẫn ("" = cam không có luồng phụ)."""
    import camlink_tuxa as T
    kq = T.doc_lich_su(GOC, ma)
    p = next(x for x in kq["diem"] if str(x["stt"]) == str(stt))
    c = next(x for x in p["cam"] if int(x.get("http") or 0) == int(http))
    if c.get("live_phu") or c.get("live_phu_da_hoi"):
        return c.get("live_phu", "")
    cd = C.doc_cai_dat()
    try:
        url = T.luong_phu(p["domain"], int(http), int(c.get("rtsp") or 554), c.get("user") or cd.get("cam_user", "admin"), c.get("pass") or cd.get("cam_pw", ""))
    except Exception:
        return ""                       # cam bận/chậm: lần mở sau hỏi lại
    def _ghi(ls):      # ghi vào bản MỚI NHẤT trong khoá (nhiều ô Giám sát hỏi cùng lúc, mỗi ô chỉ sửa đúng cam của nó)
        for x in ls.get("diem", []):
            if str(x.get("stt")) == str(stt):
                for y in x.get("cam", []):
                    if int(y.get("http") or 0) == int(http):
                        y["live_phu"], y["live_phu_da_hoi"] = url, True
    T.sua_lich_su(GOC, ma, _ghi)
    return url


def truc_tiep_bao(ma, json_b):
    """Màn giám sát trực tiếp: cam rớt ≥ 5 phút / lên lại → ghi vào kết quả gần nhất + đẩy ghim LiteMark (như Theo dõi)."""
    b = json.loads(json_b)
    b["ma"] = ma
    return bool(_theodoi_bao_lm(b))


def theodoi_lam_lai(tid):
    import camlink_theodoi as TD
    return TD.lam_lai_pdf(tid)


def chandoan_tinh(ma, json_bang_chung, giai_doan="dang_mat"):
    """Phiếu chẩn đoán theo % khả năng lỗi cho màn hình (bằng chứng do app thu được: cả điểm mất / 1 cam / treo / từ chối / video đứt / câu trả lời hiện trường)."""
    import camlink_chandoan as CD
    return json.dumps(CD.tinh(json.loads(json_bang_chung), ma, giai_doan), ensure_ascii=False)


def chandoan_viec_sua(json_pd, json_sua_co_san):
    import camlink_chandoan as CD
    return json.dumps(CD.viec_sua(json.loads(json_pd), json.loads(json_sua_co_san)), ensure_ascii=False)


def chandoan_xac_nhan(ma, su_co, nguyen_nhan, ghi_chu=""):
    import camlink_chandoan as CD
    return CD.xac_nhan(ma, su_co, nguyen_nhan, ghi_chu)


def chandoan_ds_nguyen_nhan():
    import camlink_chandoan as CD
    return json.dumps([[k, v[0]] for k, v in CD.NGUYEN_NHAN.items()], ensure_ascii=False)


# ===================== Quản trị & Khôi phục (chưa gắn nút — sẵn để nối app) =====================
def qt_da_tao():
    import camlink_quantri as QT
    return QT.da_tao()


def qt_tao_tai_khoan(pin, thiet_bi_id, ten_may="Máy chủ"):
    import camlink_quantri as QT
    return QT.tao_tai_khoan(pin, thiet_bi_id, ten_may)


def qt_kiem_pin(pin):
    import camlink_quantri as QT
    return QT.kiem_pin(pin)


def qt_quyen(thiet_bi_id, pham_vi=""):
    import camlink_quantri as QT
    return QT.quyen(thiet_bi_id, pham_vi)


def qt_nap_tu_cai_dat(pin, ma, thiet_bi_id=""):
    import camlink_quantri as QT
    diem = _doc_du_an(ma).get("diem", {})
    ds = list(diem.values()) if isinstance(diem, dict) else diem
    return QT.nap_tu_cai_dat(pin, ma, ds, C.doc_cai_dat())


def qt_ds_diem(ma):
    diem = _doc_du_an(ma).get("diem", {})
    ds = list(diem.values()) if isinstance(diem, dict) else diem
    return json.dumps([[str(p.get("stt")), p.get("ten", "")] for p in ds], ensure_ascii=False)


def qt_cap_ma_mot_lan(pin, pham_vi, gio=24):
    import camlink_quantri as QT
    return QT.cap_ma_mot_lan(pin, pham_vi, gio)


def qt_tho_dung_ma(ma, thiet_bi_id):
    import camlink_quantri as QT
    return QT.tho_dung_ma(ma, thiet_bi_id)


def qt_thu_hoi_phien(pin, chi_so=None, thiet_bi_id=None):
    import camlink_quantri as QT
    return QT.thu_hoi_phien(pin, chi_so, thiet_bi_id)


def qt_xem_mat_khau(thiet_bi_id, ma, stt, pin=None):
    import camlink_quantri as QT
    return json.dumps(QT.xem_mat_khau(thiet_bi_id, ma, stt, pin), ensure_ascii=False)


def qt_nhat_ky(n=200):
    import camlink_quantri as QT
    return json.dumps(QT.nhat_ky(n), ensure_ascii=False)


def qt_phien_dang_song():
    import camlink_quantri as QT
    return json.dumps(QT.phien_dang_song(), ensure_ascii=False)


def _qt_dong_bo_litemark(ma, stt, cam_user, cam_pw):
    """Ghi mật khẩu mới vào đúng chỗ CamLink dùng để kiểm/đẩy LiteMark → liên kết không đứt.
    Cập nhật: (1) user/pass của điểm trong kết quả kiểm gần nhất, (2) doc_cai_dat mặc định."""
    import camlink_tuxa as T
    def _ghi(kq):
        for p in kq.get("diem", []):
            if str(p.get("stt")) == str(stt):
                for c in p.get("cam", []):
                    c["user"], c["pass"] = cam_user, cam_pw
    try:
        T.sua_lich_su(GOC, ma, _ghi)
    except (OSError, ValueError):
        pass
    cd = C.doc_cai_dat()
    cd["cam_user"], cd["cam_pw"] = cam_user, cam_pw
    C.ghi_cai_dat(cd)



def _qt_diem(ma, stt):
    diem = _doc_du_an(ma).get("diem", {})
    ds = list(diem.values()) if isinstance(diem, dict) else diem
    p = next((x for x in ds if str(x.get("stt")) == str(stt)), None)
    if not p:
        raise RuntimeError(f"Không thấy điểm {stt}")
    so = int(p.get("so") or 1)
    cong = [(i + 1, C.HTTP[i]) for i in range(min(so, len(C.HTTP)))]
    return p.get("domain", ""), cong


def qt_nhan_dien_hang(ma, stt, pin):
    """Nhận diện HÃNG/model qua ONVIF chuẩn (GetDeviceInformation) — để chọn trình cắm hãng khi cần. Đa hãng."""
    import camlink_quantri as QT
    dom, cong = _qt_diem(ma, stt)
    d = QT.xem_mat_khau("_chu_noi_bo_", ma, stt, pin) if False else None  # không dùng; đọc creds nội bộ bên dưới
    creds = QT._doc_ket(QT._lay_khoa_dl(pin=pin))["diem"].get(f"{ma}:{stt}", {})
    u, pw = creds.get("cam_user", "admin"), creds.get("cam_pw", "")
    for _so, ht in cong:
        try:
            ov = C.Onvif(dom, ht, u, pw)
            ov.co()
            return json.dumps({"ok": True, **ov.thong_tin(), "cong": ht}, ensure_ascii=False)
        except Exception:
            continue
    return json.dumps({"ok": False, "loi": "Không đọc được thông tin cam (sai mật khẩu hoặc không tới được)."}, ensure_ascii=False)


def qt_them_thiet_bi(pin, thiet_bi_id, ten_may):
    import camlink_quantri as QT
    return QT.them_thiet_bi(pin, thiet_bi_id, ten_may)


def qt_luu_mat_khau(pin, ma, stt, cam_user, cam_pw, modem_user="", modem_pw=""):
    import camlink_quantri as QT
    return QT.luu_mat_khau(pin, ma, stt, cam_user, cam_pw, modem_user, modem_pw)


def qt_xoay_mat_khau(pin, thiet_bi_id, ma, stt, mat_khau_moi, gom_modem=False):
    """Đổi mật khẩu admin TRÊN CAM bằng ONVIF chuẩn (SetUser) cho MỌI hãng, + cập nhật két + đồng bộ LiteMark.
    Không đụng tài khoản Xem. Modem đổi riêng theo model (chưa qua ONVIF)."""
    import camlink_quantri as QT
    dom, cong = _qt_diem(ma, stt)
    kq_cam = []

    def doi_tren_cam(creds_cu, loai, mk):
        if loai != "cam":
            kq_cam.append("Modem: đổi theo model modem (không qua ONVIF) — để lại.")
            return
        u, pw = creds_cu.get("cam_user", "admin"), creds_cu.get("cam_pw", "")
        for so, ht in cong:
            try:
                ov = C.Onvif(dom, ht, u, pw)
                ov.co()
                ov.doi_mat_khau(u, mk, "Administrator")
                kq_cam.append(f"Cam {so} (:{ht}): ✓ đã đổi")
            except Exception as e:
                kq_cam.append(f"Cam {so} (:{ht}): ✖ {str(e)[:60]}")

    gom = ("cam", "modem") if gom_modem else ("cam",)
    QT.xoay_mat_khau(pin, thiet_bi_id, ma, stt, mat_khau_moi, doi_tren_cam=doi_tren_cam,
                     dong_bo_litemark=lambda st, uu, pp: _qt_dong_bo_litemark(ma, st, uu, pp), gom=gom)
    return "Đổi mật khẩu admin (ONVIF, đa hãng):\n" + "\n".join(kq_cam) + \
           "\n→ Đã cập nhật két và đồng bộ sang đường kiểm/đẩy LiteMark."


def qt_tao_tai_khoan_xem(pin, thiet_bi_id, ma, stt, user, pw):
    """Tạo tài khoản CHỈ XEM cho khách bằng ONVIF chuẩn (CreateUsers, mức 'User') trên mọi cam của điểm — đa hãng."""
    if KENH == "cho":      # 2.22.2 — bản trên chợ không tạo tài khoản trên thiết bị của bên khác (anh Huan chốt 12/12/2026)
        raise PermissionError("Bản CamLink trên chợ không tạo tài khoản trên camera. Hãy tạo tài khoản xem trong trang quản trị của camera.")
    import camlink_quantri as QT
    dom, cong = _qt_diem(ma, stt)
    kq_cam = []

    def tao_tren_cam(creds, u, p):
        au, ap = creds.get("cam_user", "admin"), creds.get("cam_pw", "")
        for so, ht in cong:
            try:
                ov = C.Onvif(dom, ht, au, ap)
                ov.co()
                ov.tao_user(u, p, "User")
                kq_cam.append(f"Cam {so} (:{ht}): ✓")
            except Exception as e:
                kq_cam.append(f"Cam {so} (:{ht}): ✖ {str(e)[:60]}")

    QT.tao_tai_khoan_xem(pin, thiet_bi_id, ma, stt, user, pw, tao_tren_cam)
    return "Tạo tài khoản Xem (ONVIF mức User, chỉ xem) cho khách:\n" + "\n".join(kq_cam) + "\n→ Đã lưu vào két."


def qt_khoi_phuc_doc_ma(ma, stt, domain, http):
    """Khôi phục khi quên sạch mật khẩu — ĐA HÃNG. Bước 1: kiểm cam còn tới được (ONVIF, trước đăng nhập).
    Reset-không-mật-khẩu KHÔNG có chuẩn chung → tuỳ hãng (mã thử–mã mở, nút vật lý). App chọn trình cắm theo hãng;
    hãng chưa có trình cắm thì chỉ ra đúng đường của hãng đó. Trả JSON {ok, toi_duoc, ghi_chu}."""
    toi = False
    try:
        toi = C.Onvif(domain, int(http), "", "").co()      # co() không cần mật khẩu
    except Exception as e:
        return json.dumps({"ok": False, "loi": str(e)[:120]}, ensure_ascii=False)
    if not toi:
        return json.dumps({"ok": False, "loi": "Cam không trả lời qua mạng (kiểm tên miền/cổng/đường truyền)."}, ensure_ascii=False)
    return json.dumps({"ok": True, "toi_duoc": True,
                       "ghi_chu": "Cam còn tới được qua mạng. Khôi phục khi quên mật khẩu tuỳ HÃNG: nếu hãng này đã có "
                                  "trình cắm reset từ xa thì app chạy; chưa có thì lấy mã thử/serial gửi hãng–đại lý để lấy mã mở. "
                                  "Sau khi mở, app đặt lại admin và nạp lại cấu hình từ hồ sơ điểm."},
                      ensure_ascii=False)


def qt_doi_pin(pin_cu, pin_moi):
    import camlink_quantri as QT
    return QT.doi_pin(pin_cu, pin_moi)


# ------------------------------------------------------------------ 2.4: tổng quan cho màn hình chính đồ hoạ
def _o_cam_da_cai(ma, da, k, ls):
    """{số cam: căn cứ} — những cam của điểm ĐÃ CẤU HÌNH. Cam đã cài mà nay mất điện / mất mạng vẫn là đã cài nên chỉ cộng thêm, không trừ."""
    ra = {}
    hs = (da.get("ho_so") or {}).get(k) or {}
    xong = (da.get("da_xong") or {}).get(k)
    for c in hs.get("cam") or []:
        if c.get("ok") or (xong and c.get("ok") is not False):
            ra.setdefault(int(c.get("so") or 0), f"app cài {str(hs.get('luc') or '')[:5]}".strip())
    for b in hs.get("bao_cao") or []:
        m = re.fullmatch(r"Cam (\d+)", str(b.get("ngan") or ""))
        if m and b.get("xong"):
            ra.setdefault(int(m.group(1)), f"app cài {str(hs.get('luc') or '')[:5]}".strip())
    for so, cu in ((da.get("cam_ok") or {}).get(k) or {}).items():
        ra.setdefault(int(so), cu)
    p = ls.get(k) or {}
    for c in p.get("cam", []):
        if c.get("muc") == "xanh":
            ra.setdefault(int(c.get("so") or 0), "thấy lên khi kiểm từ xa")
    try:      # lần xem qua tên miền gần nhất của điểm (sau khi cài / Sơ đồ)
        with open(_file_so_do(ma, k), encoding="utf-8") as fh:
            sd = json.load(fh)
        if str(sd.get("domain") or "").lower() == str(da["diem"][k].get("domain") or "").lower() != "":
            for c in sd.get("cam") or []:
                if c.get("ngoai"):
                    ra.setdefault(int(c.get("so") or 0), "đã xem được qua tên miền")
    except (OSError, ValueError, KeyError):
        pass
    ra.pop(0, None)
    return ra


def _ghi_cam_ok(da, stt, cac_so, can_cu):
    """Sổ cam đã cấu hình của từng điểm: chỉ thêm. Lượt cài / lần kiểm sau có hỏng cũng không xoá."""
    so = da.setdefault("cam_ok", {}).setdefault(str(stt), {})
    for n in cac_so:
        so.setdefault(str(int(n)), can_cu)


def _tien_do_tung_diem(ma, da, ls):
    """[{stt, so_hien, ten, tong, cai, can_cu, mat, chua_ghi}] — MỘT nguồn cho số a/b ở Trang chủ và danh sách từng điểm."""
    ra = []
    lm = da.get("nguon") == "litemark"
    for k, d in da.get("diem", {}).items():
        ch = _chung(d)
        o = _o_cam_da_cai(ma, da, str(ch["stt"]) if ch else k, ls)
        cua_ghim_khac = {int(n) for n in _cam_chung(da, k)}
        if ch:      # ghim dùng chung modem: cam của nó mang số riêng trên modem điểm kia
            if not lm or "lm_hien" not in d:
                continue      # dự án theo file: đã tính gộp ở điểm đặt modem
            o = {n: v for n, v in o.items() if n in {int(x) for x in ch.get("cam") or []}}
        if lm and "lm_hien" in d:
            import camlink_tuxa as T_
            tong = int((T_.so_chot(d) if T_.nguoi_chot_so(d) else d["lm_hien"]) or 0)      # người dùng chốt tay số cam trong app thì theo người dùng (một nguồn: so_chot)
            if not ch:
                o = {n: v for n, v in o.items() if n not in cua_ghim_khac}
        else:
            tong = max([int(d.get("so") or 0)] + list(cua_ghim_khac))
        cai, can_cu = len(o), " · ".join(dict.fromkeys(o.values()))
        if not cai and not o and (da.get("da_xong") or {}).get(k) and not ((da.get("ho_so") or {}).get(k) or {}).get("cam"):
            cai, can_cu = tong, "đánh dấu đã cài"
        vet = ((da.get("vet") or {}).get(k) or {}).get("mac") or []
        la_mac = sum(1 for m in vet if re.fullmatch(r"([0-9A-F]{2}[:-]){5}[0-9A-F]{2}", str(m).upper()))      # một cam có thể bị ghi cả serial lẫn MAC → không cộng hai loại
        if not ch and max(la_mac, len(vet) - la_mac) > cai:
            cai, can_cu = max(la_mac, len(vet) - la_mac), (can_cu + " · " if can_cu else "") + "từng thấy cam trả lời"
        tay = (da.get("cai_tay") or {}).get(k)
        if tay is not None:
            cai, can_cu = int(tay), "sửa tay"
        mat = bool((lm and d.get("lm_mat")) or d.get("da_bo"))      # 26/12: điểm người dùng đánh dấu "đã bỏ / dời" cũng không thuộc hệ thống hiện tại
        ra.append({"stt": k, "so_hien": _so_hien(d, k), "ten": d.get("ten", ""), "tong": tong, "cai": cai if mat else min(tong, cai), "thay": cai, "can_cu": can_cu, "mat": mat, "chua_ghi": not tong and not mat})
    return ra


def chi_tiet_tien_do(ma):
    """Danh sách từng điểm cho người dùng soát số a/b. Điểm chưa đủ lên trước, điểm không còn trên LiteMark xuống cuối."""
    ds = _tien_do_tung_diem(str(ma), _doc_du_an(str(ma)), _lich_su_kiem(str(ma)))
    ds.sort(key=lambda r: (r["mat"], int(r["so_hien"]) if str(r["so_hien"]).isdigit() else 9999))
    return json.dumps(ds, ensure_ascii=False)


def dat_da_cai(ma, stt, n):
    """Người dùng sửa tay số cam đã cài của một điểm (cam thợ cài tay mà app chưa từng thấy)."""
    da = _doc_du_an(str(ma))
    da.setdefault("cai_tay", {})[str(stt)] = max(0, int(n))
    _ghi_du_an(str(ma), da)
    return True


def _lan_do(ma):
    """Kết quả dò DDNS gần nhất ({} nếu lần kiểm từ xa đầy đủ mới hơn: lượt kiểm ghi file mới, không mang theo phần này)."""
    import camlink_tuxa as T
    try:
        with open(T._f_lich_su(GOC, str(ma)), encoding="utf-8") as fh:
            return json.load(fh).get("do_ddns") or {}
    except (OSError, ValueError):
        return {}


def _diem_loi_that(ma, da, ls, diem):
    """Điểm lỗi = ĐÃ CÀI mà lần kiểm gần nhất không đạt. Điểm chưa cài thì chưa phải lỗi; điểm không còn trên LiteMark không tính."""
    if da.get("nguon") != "litemark":
        return [p for p in diem if p.get("muc") != "xanh"]
    ds = _tien_do_tung_diem(ma, da, ls)
    do = _lan_do(ma)
    if do:      # có lần dò DDNS sau lần kiểm → theo hiện trạng lúc dò
        ra = []
        for r in ds:
            if r["stt"] in do["diem"] and r["cai"] and not r["mat"]:
                n = min(r["cai"], len(do["diem"][r["stt"]]))
                if n < r["cai"]:
                    ra.append({"stt": r["stt"], "ten": r["ten"], "muc": "vang" if n else "do", "tong": f"{n}/{r['cai']} cam đang lên"})
        return ra
    co = {r["stt"] for r in ds if r["thay"] and not r["mat"]}
    return [p for p in diem if p.get("muc") != "xanh" and str(p.get("stt")) in co]


def doi_chieu_kiem(ma, diem_kq):
    """18/12 (anh Huan: Trang chủ 81/88, Kiểm tra 74/93): số ở màn Kiểm tra từ xa tính theo ĐÚNG nguồn của Trang chủ (_tien_do_tung_diem).
    Trả {tong_kh, dat_kh, lech: [điểm app thấy số cam khác kế hoạch], chua_ghi: [điểm chưa ghi số cam mà có cam], diem_mat}; {} nếu không đọc được."""
    try:
        ma = str(ma)
        da = _doc_du_an(ma)
        if not da.get("diem"):
            return {}
        ds = _tien_do_tung_diem(ma, da, _lich_su_kiem(ma))
    except Exception:
        return {}
    kh = {r["stt"]: dict(r) for r in ds if not r["mat"]}
    gop = {k: r["tong"] for k, r in kh.items()}
    for k, r in kh.items():      # ghim dùng chung modem: cam của nó nằm trong kết quả kiểm của điểm đặt modem
        ch = _chung(da["diem"].get(k) or {})
        if ch and str(ch.get("stt")) in gop:
            gop[str(ch["stt"])] += r["tong"]
            gop[k] = None
    ra = {"tong_kh": sum(r["tong"] for r in kh.values()), "dat_kh": 0, "lech": [], "chua_ghi": [], "diem_mat": 0}
    for p in diem_kq or []:
        k = str(p.get("stt"))
        n, xanh = len(p.get("cam") or []), sum(1 for c in p.get("cam") or [] if c.get("muc") == "xanh")
        if k not in kh:
            ra["diem_mat"] += 1 if (da["diem"].get(k) or {}).get("lm_mat") else 0
            continue
        if gop[k] is None:
            continue
        ra["dat_kh"] += min(xanh, gop[k])
        dong = {"stt": k, "so_hien": kh[k]["so_hien"], "ten": kh[k]["ten"], "app": n, "kh": gop[k], "len": xanh}
        if not gop[k] and n:
            ra["chua_ghi"].append(dong)
        elif n != gop[k]:
            ra["lech"].append(dong)
    return ra


def doi_chieu_json(ma, json_diem):
    """Màn Kiểm tra từ xa gọi sau khi sửa số cam / kiểm lại một điểm: dòng tổng tính lại từ đúng nguồn của Trang chủ."""
    try:
        return json.dumps(doi_chieu_kiem(ma, json.loads(json_diem)), ensure_ascii=False)
    except Exception:
        return "{}"


def tien_do_du_an(ma):
    """2.33.1 (anh Huan 16/12) — tiến độ của ĐÚNG MỘT dự án: a = cam đã cấu hình / b = tổng cam theo hồ sơ LiteMark (hoặc file). Chỉ đọc máy, không chạm mạng."""
    ma = str(ma)
    da, ls = _doc_du_an(ma), _lich_su_kiem(ma)
    ds = [r for r in _tien_do_tung_diem(ma, da, ls) if not r["mat"]]
    tong, xong = sum(r["tong"] for r in ds), sum(r["cai"] for r in ds)
    import camlink_tuxa as T
    try:
        with open(T._f_lich_su(GOC, ma), encoding="utf-8") as fh:
            gan = json.load(fh).get("diem") or []
    except (OSError, ValueError):
        gan = []
    do = _lan_do(ma)
    return json.dumps({"ma": ma, "ten": da.get("ten", ""), "tong": tong, "da_cai": xong, "vua_do": bool(do), "pt": xong * 100 // tong if tong else 0, "diem": len(ds),
                       "chua_ghi_so": sum(1 for r in ds if r["chua_ghi"]), "diem_mat": sum(1 for d in da.get("diem", {}).values() if d.get("lm_mat")),
                       "dang_len": sum(min(len(do["diem"].get(r["stt"], [])), r["cai"]) for r in ds) if do else sum(1 for k, p in ls.items() if k in da.get("diem", {}) for c in p.get("cam", []) if c.get("muc") == "xanh"),
                       "diem_loi": len(_diem_loi_that(ma, da, ls, gan)), "luc": do.get("luc") or (ls.get("_luc") or {}).get("luc", "")}, ensure_ascii=False)


def _f_du_an_chinh():
    return os.path.join(GOC, "du_an_chinh.txt")


def chon_du_an(ma):
    """Dự án hiện ở Trang chủ: người dùng bấm chọn, hoặc tự đổi theo dự án vừa cài."""
    with open(_f_du_an_chinh(), "w", encoding="utf-8") as fh:
        fh.write(str(ma))


def trang_chu():
    """Thẻ Trang chủ: tiến độ một dự án — đang cài → đã chọn / vừa cài → vừa kiểm gần nhất → dự án đầu. Kèm danh sách để đổi."""
    tq = json.loads(tong_quan())
    ds = [{"ma": x["ma"], "ten": x["ten"]} for x in tq["ds"]]
    co = {x["ma"] for x in ds}
    try:
        with open(_f_du_an_chinh(), encoding="utf-8") as fh:
            chon = fh.read().strip()
    except OSError:
        chon = ""
    ma = next((m for m in (_DANG_CAI.get("ma"), chon, tq.get("gan_nhat_ma")) if m in co), ds[0]["ma"] if ds else "")
    ra = json.loads(tien_do_du_an(ma)) if ma else {"ma": "", "tong": 0}
    ra["vua_cai"] = None      # điểm cài gần nhất trong 3 ngày → một chạm là xem lại hình
    if ma:
        da = _doc_du_an(ma)
        t, k = max(((_cai_luc(da, k), k) for k, d in da.get("diem", {}).items() if not d.get("lm_mat")), default=(0, ""))
        if t > time.time() - 3 * 86400:
            ra["vua_cai"] = {"stt": k, "so": _so_hien(da["diem"][k], k), "ten": da["diem"][k].get("ten", ""), "luc": time.strftime("%H:%M %d/%m", time.localtime(t))}
    ra.update(so_du_an=len(ds), ds=ds, theo_doi=tq.get("theo_doi", 0))
    return json.dumps(ra, ensure_ascii=False)


def tong_quan():
    """Số liệu cho thẻ trạng thái ở trang chủ đồ hoạ — CHỈ đọc kết quả kiểm gần nhất đã lưu, không chạm mạng."""
    import camlink_tuxa as T
    out = {"du_an": 0, "tong_cam": 0, "dat": 0, "diem_loi": 0, "gan_nhat": "", "gan_nhat_ma": "", "theo_doi": 0, "ds": []}
    moi = 0
    for r in ds_du_an():
        ma, ten = str(r[0]), str(r[1])
        out["du_an"] += 1
        d = {"ma": ma, "ten": ten, "co_kq": False, "tong_cam": 0, "dat": 0, "diem_loi": 0, "luc": ""}
        f = T._f_lich_su(GOC, ma)
        try:
            with open(f, encoding="utf-8") as fh:
                kq = json.load(fh)
            ds = kq.get("diem") or []
            if ds:
                d["co_kq"] = True
                d["tong_cam"] = sum(len(p.get("cam") or []) for p in ds)
                d["dat"] = sum(1 for p in ds for c in (p.get("cam") or []) if c.get("muc") == "xanh")
                d["diem_loi"] = sum(1 for p in ds if p.get("muc") != "xanh")
                d["luc"] = str(kq.get("luc", ""))
                out["tong_cam"] += d["tong_cam"]
                out["dat"] += d["dat"]
                out["diem_loi"] += d["diem_loi"]
                t = os.path.getmtime(f)
                if t > moi:
                    moi, out["gan_nhat"], out["gan_nhat_ma"] = t, f"{ten} · {d['luc']}", ma
        except (OSError, ValueError):
            pass
        out["ds"].append(d)
    try:
        import camlink_theodoi as TD
        out["theo_doi"] = sum(1 for x in TD.ds_hien() if x.get("trang_thai") == "dang")
    except Exception:
        pass
    return json.dumps(out, ensure_ascii=False)


# ------------------------------------------------------------------ 2.4.1: điểm chưa có tên miền DDNS
def ten_mien_diem(ma, stt):
    """Tên miền DDNS của điểm ('' nếu chưa có) — app hỏi trước khi cài để không cài mù."""
    return str(_doc_du_an(ma)["diem"][str(stt)].get("domain") or "")


def dat_ten_mien_tay(ma, stt, domain, u="", p=""):
    """Nhập tay tên miền tại cột (chưa có file của bên cấp). Trả '' nếu xong, hoặc câu báo lỗi để hiện cho thợ."""
    dom = str(domain or "").strip().lower()
    dom = re.sub(r"^[a-z]+://", "", dom).split("/")[0].split(":")[0]
    if not re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", dom):
        return "Tên miền không hợp lệ — ví dụ đúng: tencongtrinh-01.ddns.net"
    da = _doc_du_an(ma)
    for k, d in da["diem"].items():
        if k != str(stt) and str(d.get("domain") or "").lower() == dom:
            return f"Tên miền này đã gán cho điểm {k}. {d.get('ten', '')} — mỗi điểm một tên miền."
    x = da["diem"][str(stt)]
    u, p = str(u or "").strip(), str(p or "").strip()
    kho = da.setdefault("kho_ddns", [])
    k = next((k for k in kho if str(k.get("domain") or "").lower() == dom), None)
    if k is None:      # 2.32.2: LƯU vào danh sách của dự án trước, cài hỏng hay đổi điểm thì lần sau chọn lại, không phải nhập lại
        k = {"no": str(len(kho) + 1), "ten": dom.split(".")[0].replace("-", " "), "domain": dom, "u": u, "p": p, "so": 0, "bs": 0, "map": "", "toa_do": None, "nguon": f"nhập tay {time.strftime('%d/%m %H:%M')}"}
        kho.append(k)
    if u:
        k["u"], k["p"] = u, p
    else:
        u, p = k.get("u", ""), k.get("p", "")
    k["dung"] = str(stt)
    x.update(domain=dom, u=u, p=p, dom_nguon=f"nhập tay tại cột {time.strftime('%d/%m %H:%M')}")
    _ghi_du_an(ma, da)
    _bao_lm_ten_mien(ma, stt)
    return ""


def tach_tin_nhan_ddns(van_ban):
    """Tách tin nhắn bên cấp gửi (Zalo…) thành các bộ [tên miền, user, pass, vị trí]. Mỗi bộ: 1 dòng tên miền, 2 dòng kế là user và pass
    (hoặc cùng một dòng, cách nhau bằng khoảng trắng / dấu phẩy). Dòng toạ độ (10.123456, 107.123456) hoặc link Google Maps nằm
    trong bộ nào thì là vị trí của tên miền đó. Bỏ qua tên người gửi, giờ gửi. vị trí = "" | "lat,lng" | link."""
    mau_toa_do = r"(-?\d{1,2}\.\d{3,})\s*[,; ]\s*(-?\d{2,3}\.\d{3,})"
    mau_link = r"https?://\S*(?:goo\.gl|google\.[a-z.]+/maps|maps\.app|maps\.google)\S*"
    la_mien = lambda t: re.fullmatch(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+", t) and re.search(r"\.[a-z]{2,}$", t)
    sach = lambda x: re.sub(r"^[a-z]+://", "", x.lower()).split("/")[0]
    bo = []
    for dong in str(van_ban or "").replace("\r", "\n").split("\n"):
        dong = dong.strip()
        if not dong:
            continue
        vi_tri = ""
        m = re.search(mau_link, dong)
        if m:
            vi_tri, dong = m.group(0), dong.replace(m.group(0), " ").strip()
        else:
            m = re.search(mau_toa_do, dong)
            if m:
                vi_tri, dong = f"{m.group(1)},{m.group(2)}", dong.replace(m.group(0), " ").strip()
        if vi_tri and bo and not bo[-1][3]:
            bo[-1][3] = vi_tri
        if not dong:
            continue
        cac = [x for x in re.split(r"[\s,;|]+", dong) if x]
        co_mien = any(la_mien(sach(x)) for x in cac)
        if not co_mien and (len(cac) > 1 or re.fullmatch(r"\d{1,2}[:h]\d{2}", dong)):
            continue      # dòng có khoảng trắng mà không có tên miền = tên người gửi / lời nhắn; dòng giờ gửi
        for x in cac:
            if la_mien(sach(x)):
                bo.append([sach(x), "", "", ""])
            elif bo and not bo[-1][1]:
                bo[-1][1] = x
            elif bo and not bo[-1][2]:
                bo[-1][2] = x
    return bo


def dan_ten_mien(ma, van_ban):
    """Dán tin nhắn tên miền (không có file) → đưa vào KHO tên miền của dự án, giữ nguyên các dòng kho đã có.
    Dòng có toạ độ thì tự ghép với ghim của điểm (chỉ khi chắc: ≤ 50 m). Trả JSON báo cáo."""
    import camlink_litemark as L
    bo = tach_tin_nhan_ddns(van_ban)
    if not bo:
        return json.dumps({"them": 0, "trung": 0, "loi": "Không thấy tên miền nào trong nội dung dán (ví dụ đúng: ten-diem.ddns.net, dòng dưới là user, dòng dưới nữa là pass)."}, ensure_ascii=False)
    da = _doc_du_an(ma)
    kho = da.setdefault("kho_ddns", [])
    da_co = {str(k.get("domain") or "").lower(): k for k in kho}
    gan = {str(d.get("domain") or "").lower(): s for s, d in da["diem"].items() if d.get("domain")}
    them, trung, thieu, co_td = [], 0, [], 0
    for dom, u, p, vi_tri in bo:
        td = None
        m = re.fullmatch(r"(-?\d+\.\d+),(-?\d+\.\d+)", vi_tri or "")
        if m:
            td = [float(m.group(1)), float(m.group(2))]
        elif vi_tri.startswith("http"):
            try:
                td = C.toa_do_tu_link(vi_tri)
            except Exception:
                td = None
        if dom in da_co:      # đã có trong kho: chỉ bổ sung phần trước đó trống
            k = da_co[dom]
            if u and not k.get("u"):
                k["u"] = u
            if p and not k.get("p"):
                k["p"] = p
            if td and not k.get("toa_do"):
                k["toa_do"], k["map"] = td, vi_tri
            trung += 1
            continue
        dong = {"no": str(len(kho) + 1), "ten": dom.split(".")[0].replace("-", " "), "domain": dom, "u": u, "p": p, "so": 0, "bs": 0,
                "map": vi_tri, "toa_do": td, "dung": gan.get(dom, ""), "nguon": f"dán tin nhắn {time.strftime('%d/%m %H:%M')}"}
        kho.append(dong)
        da_co[dom] = dong
        them.append(dom)
        co_td += 1 if td else 0
        if not (u and p):
            thieu.append(dom)
    i_moi = -1
    if len({b[0] for b in bo}) == 1:      # dán đúng một tên miền → màn hình gán luôn cho điểm đang đứng
        i_moi = next((i for i, k in enumerate(kho) if str(k.get("domain") or "").lower() == bo[0][0] and not gan.get(bo[0][0])), -1)
    tu_gan = 0
    if any(k.get("toa_do") for k in kho) and da.get("toa_do"):
        truoc = sum(1 for d in da["diem"].values() if d.get("domain"))
        da, _ = L.ghep_ddns(da, kho, lambda *_: None)
        tu_gan = sum(1 for d in da["diem"].values() if d.get("domain")) - truoc
    _ghi_du_an(ma, da)
    return json.dumps({"them": len(them), "trung": trung, "i_moi": i_moi, "ds": them, "thieu_pass": thieu, "co_toa_do": co_td, "tu_gan": tu_gan, "loi": ""}, ensure_ascii=False)


def thong_tin_ten_mien(ma, stt):
    """Tên miền của điểm + nguồn gốc (để người dùng XÁC NHẬN trước khi cài) + số tên miền còn trống trong kho."""
    da = _doc_du_an(ma)
    d = da["diem"][str(stt)]
    con = sum(1 for k in da.get("kho_ddns", []) if not k.get("dung"))
    return json.dumps({"domain": d.get("domain", ""), "nguon": d.get("dom_nguon", ""), "con_trong": con}, ensure_ascii=False)


def ten_mien_lech(ma, stt):
    """Sau lượt cài: cam đang dùng tên miền khác tên miền app lưu cho điểm? Trả JSON {"cam", "app"} hoặc ''."""
    k = getattr(C, "TM_LECH", {})
    if str(k.get("stt")) != str(stt):
        return ""
    return json.dumps({"cam": k.get("cam", ""), "app": k.get("app", "")}, ensure_ascii=False)


def _luc_so(chu):
    """(tháng, ngày, giờ, phút) đọc từ chuỗi có 'dd/mm' và 'HH:MM' — đủ để so trước / sau trong một đợt thi công."""
    n, g = re.search(r"(\d{1,2})/(\d{1,2})", str(chu)), re.search(r"(\d{1,2}):(\d{2})", str(chu))
    return (int(n.group(2)), int(n.group(1)), int(g.group(1)), int(g.group(2))) if n and g else None


def _bo_so_cam_cu(da, stt):
    """18/12 (ghim 23 TT08): số cam app TỰ NÂNG nhờ quét qua một tên miền KHÔNG CÒN là của điểm thì không còn căn cứ → bỏ.
    Giữ: số người dùng chốt tay · số theo LiteMark / file · cam có căn cứ đo TẠI CHỖ (MAC lúc cài, sổ cấp IP, 'app cài'). Trả số cam mới, None nếu không sửa. Chưa ghi file."""
    x = da["diem"][stt]
    if x.get("so_tay") or any(str(h.get("ly_do", "")).startswith("Người dùng xác nhận") for h in x.get("hieu_chinh") or []):
        return None
    dom = str(x.get("domain") or "").lower()
    ng = str(x.get("dom_nguon") or "")
    t_doi = _luc_so(ng) if ng.startswith(("lấy theo tên miền đang có trên cam", "cam đang chạy tên miền này")) else None
    cu = []
    for h in x.get("hieu_chinh") or []:
        if not str(h.get("ly_do", "")).startswith("Quét thấy thêm cam thật") or h.get("bo"):
            continue
        t_h = _luc_so(h.get("luc", ""))
        if (h.get("domain") and str(h["domain"]).lower() != dom) or (not h.get("domain") and t_doi and t_h and t_h <= t_doi):
            cu.append(h)
    if not cu:
        return None
    for h in cu:
        h["bo"] = True
    hs = (da.get("ho_so") or {}).get(stt) or {}
    ok = (da.get("cam_ok") or {}).get(stt) or {}
    tai_cho = max([0] + [int(c.get("so") or 0) for c in hs.get("cam") or [] if c.get("mac")]
                  + [int(n) for n, cc in ok.items() if str(cc).startswith("app cài")]
                  + [int(r.get("so") or 0) + 1 for r in ((da.get("cap_ip") or {}).get(stt) or {}).values()])
    ke_hoach = int(x.get("lm_hien") or 0) if "lm_hien" in x else int((x.get("goc") or {}).get("so") or 0)
    moi = max(1, ke_hoach, tai_cho)
    hien = int(x.get("so") or 0)
    if moi >= hien:
        return None
    x["so"] = moi
    if x.get("so_thuc"):
        x["so_thuc"] = moi
    x.setdefault("hieu_chinh", []).append({"luc": time.strftime("%d/%m/%Y %H:%M"), "cu": hien, "moi": moi,
                                            "ly_do": "bỏ số cam đếm qua tên miền cũ (tên miền đó không còn là của điểm này)"})
    for n in [n for n, cc in ok.items() if int(n) > moi and not str(cc).startswith("app cài")]:
        ok.pop(n)
    return moi


def _cat_lich_su(ma, sua):
    """sua = {số điểm: số cam mới}: cắt ô cam dư của các điểm đó trong lịch sử kiểm (Giám sát, Kiểm tra đang hiện theo lịch sử)."""
    import camlink_tuxa as T

    def _cat(ls):
        for p in ls.get("diem", []):
            m = sua.get(str(p.get("stt")))
            if m and len(p.get("cam", [])) > m:
                p["cam"] = [c for c in p["cam"] if int(c.get("so") or 0) <= m]
                p["so"] = m
                if not str(p.get("tong", "")).isupper() or p.get("tong") == "ĐẠT":
                    hong = [c for c in p["cam"] if c.get("muc") != "xanh"]
                    p["muc"] = "do" if any(c.get("muc") == "do" for c in p["cam"]) else ("vang" if hong else "xanh")
                    p["tong"] = "ĐẠT" if not hong else f"{len(p['cam']) - len(hong)}/{len(p['cam'])} cam đạt"
    try:
        T.sua_lich_su(GOC, ma, _cat)
    except Exception:
        pass


def bo_so_cam_ten_mien_cu(ma, chi=None):
    """Soát cả dự án (hoặc một điểm): bỏ số cam app tự nâng qua tên miền cũ, cắt ô cam dư trong lịch sử kiểm. Trả danh sách điểm đã sửa."""
    import camlink_tuxa as T
    da = _doc_du_an(ma)
    sua = {}
    for stt in ([str(chi)] if chi else list(da.get("diem", {}))):
        try:
            m = _bo_so_cam_cu(da, stt) if stt in da.get("diem", {}) else None
        except Exception:
            m = None
        if m:
            sua[stt] = m
    if not sua:
        return []
    _ghi_du_an(ma, da)

    _cat_lich_su(ma, sua)
    return sorted(sua)


def _nhan_tm_cam(da, stt, dom, ly_do):
    """Đặt tên miền ĐANG CÓ TRÊN CAM làm tên miền của điểm (không đổi gì trên cam), trả tên cũ về kho. Trả '' nếu xong, hoặc câu báo lỗi. Chưa ghi file."""
    dom = str(dom or "").strip().lower()
    for s2, d2 in da["diem"].items():
        if s2 != str(stt) and str(d2.get("domain") or "").lower() == dom:
            return f"Tên miền {dom} đang gán cho điểm {s2}. {d2.get('ten', '')} trong app — hai điểm không thể chung một tên miền. Kiểm tra lại điểm {s2}."
    x = da["diem"][str(stt)]
    cu = str(x.get("domain") or "").lower()
    u = p = ""
    for dong in da.get("kho_ddns", []):
        dm = str(dong.get("domain") or "").lower()
        if dm == cu and str(dong.get("dung")) == str(stt):
            dong["dung"] = ""                     # trả tên miền cũ về kho cho điểm khác dùng
        if dm == dom:
            dong["dung"] = str(stt)               # tên miền trên cam: đánh dấu đã dùng → loại khỏi các điểm khác
            u, p = dong.get("u", ""), dong.get("p", "")
    for h in x.get("hieu_chinh") or []:      # số cam đếm qua tên miền cũ: ghi rõ tên miền lúc đếm để soát được
        if str(h.get("ly_do", "")).startswith("Quét thấy thêm cam thật") and not h.get("domain") and cu:
            h["domain"] = cu
    x.update(domain=dom, u=u, p=p, dom_nguon=f"{ly_do} {time.strftime('%d/%m %H:%M')}" + (f" (trước lưu {cu})" if cu and cu != dom else ""))
    if cu and cu != dom:
        _bo_so_cam_cu(da, str(stt))
    return ""


def _xep_gan_nguoc(ma, da, stt):
    """Xếp hàng ghi tên miền + MAC của điểm về ghim LiteMark (gửi khi có mạng). Tên miền của điểm còn lệch với cam thì KHÔNG xếp."""
    import camlink_litemark as L
    if not L.lien_ket(ma).get("id") or stt not in da.get("ho_so", {}):
        return
    cho = L._doc(f"gan_{ma}.json", {})
    x = da["diem"].get(str(stt), {})
    hs = da["ho_so"][stt]
    cho[str(x.get("lm_stt") or stt)] = {"domain": x.get("domain", ""), "mac": [c.get("mac", "") for c in hs.get("cam", []) if c.get("mac")],
                                        "ip": hs.get("wan", ""), "so_cam_thuc": len(hs.get("cam", [])),
                                        "luc": time.strftime("%Y-%m-%dT%H:%M:%S%z")[:-2] + ":" + time.strftime("%z")[-2:], "nguon": "camlink"}
    L._ghi(f"gan_{ma}.json", cho)


def nhan_ten_mien_cam(ma, stt):
    """Người dùng chọn: lấy tên miền ĐANG CÓ TRÊN CAM làm tên miền của điểm (cam không bị đổi gì). Trả '' nếu xong, hoặc câu báo lỗi."""
    k = getattr(C, "TM_LECH", {})
    if str(k.get("stt")) != str(stt) or not k.get("cam"):
        return "Không còn thông tin tên miền trên cam — cài lại điểm này để app đọc lại."
    da = _doc_du_an(ma)
    so_tr = int(da["diem"][str(stt)].get("so") or 0)
    loi = _nhan_tm_cam(da, stt, k["cam"], "lấy theo tên miền đang có trên cam")
    if loi:
        return loi
    _ghi_du_an(ma, da)
    if int(da["diem"][str(stt)].get("so") or 0) < so_tr:
        _cat_lich_su(ma, {str(stt): int(da["diem"][str(stt)]["so"])})
    C.TM_LECH = {}
    try:      # 18/12: ghim LiteMark phải mang tên miền vừa chốt (trước đây giữ tên cũ đã ghi lúc cài)
        import camlink_litemark as L
        _xep_gan_nguoc(ma, da, str(stt))
        threading.Thread(target=lambda: L.gui_bu_gan(ma, lambda *a: None), daemon=True).start()
    except Exception:
        pass
    return ""


def dat_ghi_de_ddns():
    """Người dùng chọn: ghi tên miền của điểm LÊN CAM (đè tên miền cam đang dùng) — áp dụng cho đúng lượt cài kế tiếp."""
    C.GHI_DE_DDNS = True


def bao_mat_modem():
    """Màn hình canh modem: mất kết nối quá 2 phút → các vòng chờ trong lõi dừng sớm."""
    C.DUNG_VI_MAT_MODEM = True


# ------------------------------------------------------------------ 2.12: "ĐÃ CÀI" tính theo SỰ THẬT, không chỉ theo lần cài bằng app này
def _lich_su_kiem(ma):
    import camlink_tuxa as T
    try:
        with open(T._f_lich_su(GOC, ma), encoding="utf-8") as fh:
            kq = json.load(fh)
        out = {str(k): p for k, p in (kq.get("ngoai_luot") or {}).items()}      # 2.17.2: điểm không quét lần gần nhất
        out.update({str(p.get("stt")): p for p in kq.get("diem", [])})
        out["_luc"] = {"luc": str(kq.get("luc", "")), "cam": []}      # giờ của lần kiểm (khoá riêng, không trùng số điểm)
        return out
    except (OSError, ValueError):
        return {}


_GO_TD = {"i": 0, "n": 0, "chay": False, "cam": ""}      # tiến độ gỡ tài khoản chỉ xem (màn Quản trị hỏi qua go_tien_do)


def go_tien_do():
    """Tiến độ nút gỡ, cho màn hình hiện %: {i: đã xong, n: tổng, phan_tram, chay: đang chạy, cam: cam đang xử lý}."""
    d = dict(_GO_TD)
    d["phan_tram"] = int(d["i"] * 100 / d["n"]) if d["n"] else 0
    return json.dumps(d, ensure_ascii=False)


def _diem_cam_cua_du_an(ma):
    """[(tên hiển thị, tên miền, cổng web, user, pass)] mỗi cam một lần — để gỡ tài khoản / thao tác hàng loạt."""
    import camlink_hoso as H
    m = H.du_lieu(GOC, ma)
    ra, da = [], set()
    for p in m.get("diem", []):
        for c in p.get("cam", []):
            g = re.match(r"https?://([^:/]+):(\d+)", c.get("link") or "")
            if not g:
                continue
            dom, http = g.group(1), int(g.group(2))
            if (dom, http) in da:
                continue
            da.add((dom, http))
            ra.append((f"{p.get('ten') or ('Điểm ' + str(p.get('stt')))} · cổng {http}", dom, http, c.get("user") or "admin", c.get("pass") or ""))
    return ra


def go_tai_khoan_xem(ma, log=None):
    """GỠ tài khoản chỉ xem 'xemhoso' (bản 2.14.2/2.14.3 lỡ tạo) khỏi mọi cam của một dự án.
    Dùng tài khoản admin khách cấp vào từng cam, xoá nếu có, rồi ĐỌC LẠI từ cam để xác nhận. Cam không vào được thì báo để xoá tay.
    Cập nhật _GO_TD để màn hình hiện %. → {"xong", "khong_co", "loi"[], "tom_tat"}."""
    import camlink_xem as XEM
    if _GO_TD["chay"]:
        return {"xong": 0, "khong_co": 0, "loi": [], "tom_tat": "Đang gỡ, vui lòng đợi lượt hiện tại xong."}
    ds = _diem_cam_cua_du_an(ma)
    _GO_TD.update(i=0, n=len(ds), chay=True, cam="")
    xong, khong, loi = 0, 0, []
    try:
        for ten_d, dom, http, u, p in ds:
            _GO_TD["cam"] = ten_d
            ov = C.Onvif(dom, http, u, p)
            if not ov.co():
                loi.append(f"{ten_d}: không vào được cam (có thể cam tắt hoặc đã đổi mật khẩu) — xoá tay nếu cần")
            else:
                ok, ghi = XEM.go(ov, dom, http)
                if ok and ghi == "":
                    xong += 1
                    if log:
                        log(f"   Đã gỡ tài khoản chỉ xem trên {ten_d}")
                elif ok:
                    khong += 1
                else:
                    loi.append(f"{ten_d}: {ghi}")
            _GO_TD["i"] += 1
    finally:
        _GO_TD["chay"] = False
    tom = f"Đã gỡ tài khoản chỉ xem trên {xong} cam."
    if khong:
        tom += f" {khong} cam vốn không có."
    if loi:
        tom += f" {len(loi)} cam chưa xử lý được (xem chi tiết)."
    else:
        tom += " Không còn tài khoản 'xemhoso' nào trên các cam vào được."
    return {"xong": xong, "khong_co": khong, "loi": loi, "tom_tat": tom}


def diem_da_cai(da, stt, ls=None):
    """Điểm coi là ĐÃ CÀI khi: app cài đạt (da_xong) · hoặc có hồ sơ lúc cài · hoặc từng thấy cam của điểm (dấu vết MAC) ·
    hoặc lần kiểm tra từ xa gần nhất có cam của điểm đang lên. Trả câu mô tả ('' nếu chưa cài)."""
    stt = str(stt)
    c = _chung((da.get("diem") or {}).get(stt))
    if c:      # ghim dùng chung modem: đã cài khi điểm đặt modem đã cài VÀ thật sự thấy cam mang số của ghim này trên modem đó
        a = str(c["stt"])
        if a == stt or not diem_da_cai(da, a, ls) or _so_cam_that(da, a, ls) < max([int(n) for n in c.get("cam") or [1]]):
            return ""
        return f"đã cài (cam số {', '.join(str(n) for n in c.get('cam') or [])} trên modem điểm {a})"
    x = (da.get("da_xong") or {}).get(stt)
    if x:
        return f"đã cài lúc {x}"
    if ((da.get("ho_so") or {}).get(stt) or {}).get("cam"):
        return "đã cài (có hồ sơ lúc cài)"
    p = (ls or {}).get(stt) or {}
    if any(c.get("muc") == "xanh" for c in p.get("cam", [])):
        return f"đang chạy (kiểm tra từ xa {p.get('luc', '')[:8].strip()})".replace(" ()", "")
    if ((da.get("vet") or {}).get(stt) or {}).get("mac"):
        return "đã cài (từng thấy cam của điểm khi kiểm tra từ xa)"
    return ""


# ------------------------------------------------------------------ 2.4.2: trang "Dự án & cấu hình" — cho thấy file đã nạp đủ gì
def tom_tat_du_an():
    """Mỗi dự án: số điểm, bao nhiêu điểm có toạ độ (để GPS tự dò), có tên miền, có user/pass DDNS kèm. Không trả mật khẩu."""
    out = []
    for r in ds_du_an():
        da = _doc_du_an(str(r[0]))
        diem = da.get("diem", {})
        td = da.get("toa_do", {})
        ls = _lich_su_kiem(str(r[0]))
        da_cai = sum(1 for k in diem if diem_da_cai(da, k, ls))
        modem = [k for k in diem if not _chung(diem[k])]      # ghim có modem riêng; ghim dùng chung modem điểm khác không tính
        out.append({"ma": str(r[0]), "ten": da.get("ten", ""), "diem": len(diem),
                    "hoan_thanh": bool(diem) and da_cai == len(diem),
                    "cam_kiem": sum(len(ls[k].get("cam", [])) for k in diem if k in ls),
                    "cam_len": sum(1 for k in diem if k in ls for c in ls[k].get("cam", []) if c.get("muc") == "xanh"),
                    "luc_kiem": (ls.get("_luc") or {}).get("luc", ""),
                    "tu_litemark": "kho_ddns" in da,
                    "modem": len(modem),
                    # nút "Ghim dùng chung modem…" chỉ hiện khi ĐỦ ĐIỀU KIỆN: dự án đã có modem (điểm có tên miền) VÀ có ghim trống để gắn hoặc ghim đang gắn để gỡ.
                    # Dự án chưa có modem nào (Tân Triều chưa cài) hay đã đủ tên miền (Phú Lý) thì không hiện — tránh gây rối.
                    "chon_chung": any(diem[k].get("domain") for k in modem) and (len(modem) != len(diem) or any(
                        not diem[k].get("domain") and not _cam_chung(da, k) for k in modem)),
                    "cam": sum(max([int(diem[k].get("so") or 0)] + list(_cam_chung(da, k))) for k in modem),
                    "toa_do": sum(1 for k in diem if td.get(k)),
                    "ten_mien": sum(1 for k in modem if diem[k].get("domain")),
                    "tk_ddns": sum(1 for k in modem if diem[k].get("domain") and diem[k].get("u") and diem[k].get("p")),
                    "da_xong": da_cai,
                    "rieng": sum(1 for v in diem.values() if v.get("rieng")),
                    "litemark": bool(da.get("kho_ddns") is not None and "kho_ddns" in da)})
    cd = C.doc_cai_dat()
    return json.dumps({"du_an": out, "cam_user": cd.get("cam_user", "admin"), "co_cam_pw": bool(cd.get("cam_pw")),
                       "wifi_ten": cd.get("wifi_ten", ""),
                       "modem_user": cd.get("modem_user", "admin"),
                       "modem_mac_dinh": cd.get("modem_user", "admin") == "admin" and cd.get("modem_pw", "admin") == "admin"}, ensure_ascii=False)


def thong_tin_cai(ma, stt):
    """Dòng tóm tắt cho bảng xác nhận trước khi cài: tài khoản nào sẽ dùng, lấy từ đâu. Không trả mật khẩu."""
    d = _doc_du_an(ma)["diem"][str(stt)]
    cd = C.doc_cai_dat()
    mac_dinh = cd.get("modem_user", "admin") == "admin" and cd.get("modem_pw", "admin") == "admin"
    return json.dumps({"domain": d.get("domain", ""), "u_ddns": d.get("u", ""), "co_p_ddns": bool(d.get("p")),
                       "cam_user": cd.get("cam_user", "admin"), "modem_user": cd.get("modem_user", "admin"), "modem_mac_dinh": mac_dinh,
                       "so": int(d.get("so") or 0)}, ensure_ascii=False)


# ------------------------------------------------------------------ 2.12.19: GHIM · MODEM · CAM
# Sự thật ngoài công trình: một modem (một tên miền) gánh 1..6 cam; cam có thể nằm ở ghim KHÁC ghim đặt modem
# (Tà Lài mở rộng: 1 modem, 2 cam, 2 ghim cách ~100 m). Ghim không có modem riêng ghi: chung = {"stt": <điểm đặt modem>, "cam": [số cam]}.
# App KHÔNG tự đoán: chỉ ghi khi người dùng xác nhận (dat_chung). Thiết kế: docs/superpowers/specs/2026-11-26-ghim-modem-cam-design.md
def _chung(d):
    c = (d or {}).get("chung")
    return c if isinstance(c, dict) and c.get("stt") else None


def _cam_chung(da, a):
    import camlink_tuxa as T
    return T.cam_chung(da, a)


def _so_cam_that(da, stt, ls=None):
    """Số cam THẬT SỰ thấy trên modem của điểm: lúc cài tại chỗ (hồ sơ) hoặc đang lên ở lần kiểm tra từ xa gần nhất."""
    n = len(((da.get("ho_so") or {}).get(str(stt)) or {}).get("cam") or [])
    return max(n, sum(1 for c in ((ls or {}).get(str(stt)) or {}).get("cam", []) if c.get("muc") == "xanh"))


def _so_cam_ke_hoach(d):
    """Số cam theo file / ghim khảo sát (giá trị gốc trước khi app hiệu chỉnh); 0 coi là 1."""
    g = d.get("goc") or {}
    return max(1, int((g.get("so") if "so" in g else d.get("so")) or 0))


def goi_y_chung(ma):
    """GỢI Ý (không ghi): điểm A thấy nhiều cam hơn kế hoạch VÀ có ghim B chưa có tên miền, chưa cài → hỏi người dùng
    "ghim B dùng chung modem điểm A, cam số n?". Trả JSON [{a, ten_a, b, ten_b, cam, m}] (m: mét giữa hai ghim, -1 nếu thiếu toạ độ)."""
    try:
        da = _doc_du_an(ma)
    except (OSError, ValueError):
        return "[]"
    diem, td, ls = da.get("diem", {}), da.get("toa_do", {}), _lich_su_kiem(ma)
    trong = [k for k, d in diem.items() if not d.get("domain") and not _chung(d) and not d.get("chung_khong")
             and not diem_da_cai(da, k, ls) and not _cam_chung(da, k)]
    out = []
    for a, d in sorted(diem.items(), key=lambda x: int(x[0]) if x[0].isdigit() else 0):
        if _chung(d) or not d.get("domain") or not trong:
            continue
        da_gan = _cam_chung(da, a)
        du = [n for n in range(_so_cam_ke_hoach(d) + 1, _so_cam_that(da, a, ls) + 1) if n not in da_gan]
        for n in du:
            if not trong:
                break
            def xa(b):
                return C.khoang_cach(td[a], td[b]) if td.get(a) and td.get(b) else 10 ** 9
            b = min(trong, key=xa)
            m = int(xa(b)) if xa(b) < 10 ** 9 else -1
            if m > 1000:      # hai ghim cách nhau quá 1 km thì không thể chung một modem → không hỏi
                continue
            trong.remove(b)
            out.append({"a": a, "ten_a": d.get("ten", ""), "b": b, "ten_b": diem[b].get("ten", ""), "cam": n, "m": m})
    return json.dumps(out, ensure_ascii=False)


def dat_chung(ma, b, a, cam):
    """Người dùng xác nhận: ghim `b` không có modem riêng, cam của nó là cam số `cam` trên modem điểm `a`. '' nếu ghi được, câu lỗi nếu không."""
    da = _doc_du_an(ma)
    diem, a, b = da.get("diem", {}), str(a), str(b)
    try:
        cam = int(cam)
    except (TypeError, ValueError):
        return "Số cam không hợp lệ."
    if a not in diem or b not in diem:
        return "Không tìm thấy điểm."
    if a == b:
        return "Một ghim không thể dùng chung modem với chính nó."
    if _chung(diem[a]):
        return f"Điểm {a} cũng đang dùng chung modem của điểm khác — chọn điểm đặt modem."
    if _cam_chung(da, b):
        return f"Điểm {b} đang là điểm đặt modem cho ghim khác."
    if diem[b].get("domain"):
        return f"Điểm {b} đã có tên miền riêng ({diem[b]['domain']}) — tức là có modem riêng."
    if not 1 <= cam <= len(C.HTTP):
        return f"Số cam phải từ 1 đến {len(C.HTTP)}."
    if _cam_chung(da, a).get(cam) not in (None, b):
        return f"Cam số {cam} của điểm {a} đã gắn cho ghim khác."
    diem[b]["chung"] = {"stt": a, "cam": [cam]}
    diem[b].pop("chung_khong", None)
    if int(diem[a].get("so") or 0) < cam:      # điểm đặt modem phải mang đủ số cam để lượt kiểm tra từ xa quét cả cam của ghim này
        diem[a].setdefault("goc", {"so": diem[a].get("so"), "bs": diem[a].get("bs")})
        diem[a].setdefault("hieu_chinh", []).append({"luc": time.strftime("%d/%m/%Y %H:%M"), "ly_do": f"ghim {b} dùng chung modem (cam số {cam})",
                                                    "cu": int(diem[a].get("so") or 0), "moi": cam})
        diem[a]["so"] = cam
        if diem[a].get("so_thuc"):
            diem[a]["so_thuc"] = max(int(diem[a]["so_thuc"]), cam)
    _ghi_du_an(ma, da)
    _gan_ghim_lich_su(ma, da)
    return ""


def bo_chung(ma, b):
    da = _doc_du_an(ma)
    da["diem"][str(b)].pop("chung", None)
    _ghi_du_an(ma, da)
    _gan_ghim_lich_su(ma, da)
    return ""


def _gan_ghim_lich_su(ma, da):
    """Gắn / gỡ tên ghim cho cam ngay trong kết quả kiểm tra đang lưu → Giám sát, Kiểm tra từ xa đổi liền, không chờ lượt kiểm sau."""
    import camlink_tuxa as T
    try:
        T.sua_lich_su(GOC, ma, lambda kq: (T.gan_ghim(da, kq.get("diem", [])), None)[1])
    except (OSError, ValueError):
        pass


def ds_chon_chung(ma):
    """Cho hộp CHỌN TAY 'ghim dùng chung modem': b = ghim chưa có tên miền (chưa gắn); a = điểm đặt modem kèm số cam kế tiếp;
    go = ghim đang gắn chung (để gỡ khi bấm nhầm). JSON."""
    da = _doc_du_an(ma)
    diem, ls = da.get("diem", {}), _lich_su_kiem(ma)
    thu_tu = sorted(diem, key=lambda x: int(x) if x.isdigit() else 0)
    b = [{"stt": k, "ten": diem[k].get("ten", "")} for k in thu_tu
         if not diem[k].get("domain") and not _chung(diem[k]) and not _cam_chung(da, k)]
    a = []
    for k in thu_tu:
        if _chung(diem[k]) or not diem[k].get("domain"):
            continue
        da_co = max([int(diem[k].get("so") or 0), _so_cam_that(da, k, ls), 1] + list(_cam_chung(da, k)))
        tiep = next((n for n in range(2, len(C.HTTP) + 1) if n > _so_cam_ke_hoach(diem[k]) and n not in _cam_chung(da, k)
                     and (n <= da_co or n == da_co + 1)), da_co + 1)
        a.append({"stt": k, "ten": diem[k].get("ten", ""), "cam": tiep})
    go = [{"stt": k, "ten": diem[k].get("ten", ""), "a": str(_chung(diem[k])["stt"])} for k in thu_tu if _chung(diem[k])]
    return json.dumps({"a": a, "b": b, "go": go}, ensure_ascii=False)


def tu_choi_chung(ma, b):
    """Người dùng bấm 'Không phải' → không hỏi lại cho ghim này."""
    da = _doc_du_an(ma)
    da["diem"][str(b)]["chung_khong"] = True
    _ghi_du_an(ma, da)
    return ""


def chung_cua(ma, stt):
    """Bấm tay 'Cài điểm này' ở một ghim dùng chung modem → câu nói rõ phải cài ở đâu ('' nếu là điểm thường)."""
    da = _doc_du_an(ma)
    c = _chung(da.get("diem", {}).get(str(stt)))
    if not c:
        return ""
    a = str(c["stt"])
    return (f"Ghim này không có modem riêng: nó dùng chung modem với điểm {a}. {da['diem'].get(a, {}).get('ten', '')} "
            f"(cam số {', '.join(str(n) for n in c.get('cam') or [])}).\n\nCài tại điểm {a} — app cài luôn cam của ghim này.")


def gan_ghim_cam(da, kq):
    import camlink_tuxa as T
    T.gan_ghim(da, kq.get("diem", []))
    return kq


# ------------------------------------------------------------------ 2.5: TỰ CÀI khi điện thoại vào WiFi modem của điểm
TU_DONG_MET = 150      # GPS phải cách điểm trong file không quá chừng này mới tự cài


def tu_dong_xet(lat, lng):
    """Điện thoại vừa vào một WiFi: có điểm nào ĐỦ CHẮC để tự cài không bấm nút không?
    Chỉ 'ok' khi: gần đúng 1 điểm (≤150 m, không có điểm khác sát bên), điểm có tên miền, chưa cài xong, đã có pass cam.
    Trả JSON {ok, ma, stt, ten, m, ly_do}. Không chắc thì ok=False kèm lý do — app đứng yên, thợ bấm tay."""
    r = {"ok": False, "ma": "", "stt": "", "ten": "", "m": -1, "ly_do": ""}
    if not _cac_du_an():
        r["ly_do"] = "chưa có file cấu hình dự án"
        return json.dumps(r, ensure_ascii=False)
    if "cam_pw" not in C.doc_cai_dat():
        r["ly_do"] = "chưa nhập user/pass cam"
        return json.dumps(r, ensure_ascii=False)
    g = diem_gan(lat, lng)
    if not g:
        r["ly_do"] = "file dự án không có toạ độ điểm"
        return json.dumps(r, ensure_ascii=False)
    ma, stt, _, ten, m, sat = g
    da = _doc_du_an(ma)
    r.update(ma=ma, stt=stt, ten=f"{stt}. {ten}", m=int(m))
    c = _chung(da["diem"][stt])
    if c and m <= TU_DONG_MET:      # ghim này không có modem riêng → không cài riêng, không đòi tên miền
        a = str(c["stt"])
        r["ly_do"] = (f"điểm này dùng chung modem với điểm {a}. {da['diem'].get(a, {}).get('ten', '')} "
                      f"(cam số {', '.join(str(n) for n in c.get('cam') or [])}) — cài tại điểm {a}")
    elif m > TU_DONG_MET:
        r["ly_do"] = f"điểm gần nhất cách {int(m)} m (quá {TU_DONG_MET} m)"
    elif sat:
        r["ly_do"] = "có điểm khác ở sát bên — cần người chọn đúng điểm"
    elif not da["diem"][stt].get("domain") and _ung_vien_gps(da, stt, lat, lng)["tu_lay"] < 0:      # 2.15.1: thử tự lấy theo GPS trước
        uv = _ung_vien_gps(da, stt, lat, lng)
        r["ly_do"] = "điểm chưa có tên miền DDNS" + (f" — có {len(uv['ds'])} tên miền trong {BAN_KINH_TM} m, bấm cài để chọn" if uv["ds"] else "")
    elif not da["diem"][stt].get("domain"):
        import camlink_litemark as L
        uv = _ung_vien_gps(da, stt, lat, lng)
        k = da["kho_ddns"][uv["tu_lay"]]
        dom = L.gan_ten_mien(da, stt, uv["tu_lay"], ly_do=f"tự chọn theo GPS (cách {uv['ds'][0]['kc']} m)")
        _ghi_du_an(ma, da)
        r.update(ok=True, tu_chon=dom, tu_chon_kc=uv["ds"][0]["kc"], tu_chon_ten=k.get("ten", ""))
    elif diem_da_cai(da, stt, _lich_su_kiem(ma)) and not _con_do(da, stt, _lich_su_kiem(ma)):      # đã cài theo sự thật (kể cả điểm cài từ trước / bằng máy khác) → KHÔNG tự cài lại
        mo_ta = diem_da_cai(da, stt, _lich_su_kiem(ma))
        r["ly_do"] = f"điểm {mo_ta}"
        r["da_cai"] = da.get("da_xong", {}).get(stt) or mo_ta      # app báo "đã cài" rồi tự mở hình, không cài lại
    else:
        r["ok"] = True
    return json.dumps(r, ensure_ascii=False)


# ------------------------------------------------------------------ 2.6: WiFi modem dùng chung — app tự vào WiFi tại điểm
def lay_wifi():
    """[tên WiFi (kết thúc bằng * = mỗi modem khác phần đuôi), mật khẩu] — nhập một lần cho cả hệ thống."""
    cd = C.doc_cai_dat()
    return [cd.get("wifi_ten", ""), cd.get("wifi_mk", "")]


def luu_wifi(ten, mk):
    ten, mk = str(ten or "").strip(), str(mk or "")
    if ten and mk and len(mk) < 8:
        return "Mật khẩu WiFi phải từ 8 ký tự (để trống nếu WiFi không đặt mật khẩu)."
    if ten.rstrip("*") == "" and ten:
        return "Nhập ít nhất phần đầu của tên WiFi trước dấu *."
    cd = C.doc_cai_dat()
    cd.update(wifi_ten=ten, wifi_mk=mk)
    C.ghi_cai_dat(cd)
    return ""


def wifi_khop(ssid, ten=None):
    """Tên WiFi điện thoại đang vào có phải WiFi modem (mặc định, hoặc tên truyền vào) không."""
    ten = C.doc_cai_dat().get("wifi_ten", "") if ten is None else str(ten)
    ssid = str(ssid or "").strip('"')
    if not ten or not ssid:
        return False
    return ssid.startswith(ten[:-1]) if ten.endswith("*") else ssid == ten


# ------------------------------------------------------------------ 2.7: user/pass RIÊNG theo điểm — ưu tiên hơn mặc định, không đổi mặc định
def lay_tat_ca_mac_dinh():
    """6 ô mặc định cả hệ thống: user cam, pass cam, user modem, pass modem, tên WiFi, mật khẩu WiFi."""
    return lay_cai_dat() + lay_wifi()


def luu_tat_ca_mac_dinh(cu, cp, mu, mp, wt, wm):
    loi = luu_wifi(wt, wm)
    if loi:
        return loi
    luu_cai_dat(cu, cp, mu, mp)
    return ""


def lay_rieng(ma, stt):
    """Giá trị ĐANG DÙNG cho điểm (riêng nếu có, không thì mặc định), cùng thứ tự 6 ô, + ô thứ 7 = '1' nếu điểm có nhập riêng."""
    d = _doc_du_an(ma)["diem"][str(stt)]
    cd = C.cd_diem(d, C.doc_cai_dat())
    return [cd.get("cam_user", "admin"), cd.get("cam_pw", ""), cd.get("modem_user", "admin"), cd.get("modem_pw", "admin"),
            cd.get("wifi_ten", ""), cd.get("wifi_mk", ""), "1" if d.get("rieng") else ""]


def luu_rieng(ma, stt, cu, cp, mu, mp, wt, wm):
    """Lưu user/pass người dùng nhập cho RIÊNG điểm này. Ô nào trùng mặc định thì không lưu (điểm tiếp tục theo mặc định).
    Mặc định của cả hệ thống KHÔNG bị đổi. Trả '' nếu xong, hoặc câu báo lỗi."""
    wt, wm = str(wt or "").strip(), str(wm or "")
    if wt and wm and len(wm) < 8:
        return "Mật khẩu WiFi phải từ 8 ký tự (để trống nếu WiFi không đặt mật khẩu)."
    da = _doc_du_an(ma)
    d = da["diem"][str(stt)]
    cd = C.doc_cai_dat()
    mac = {"cam_user": cd.get("cam_user", "admin"), "cam_pw": cd.get("cam_pw", ""), "modem_user": cd.get("modem_user", "admin"),
           "modem_pw": cd.get("modem_pw", "admin"), "wifi_ten": cd.get("wifi_ten", ""), "wifi_mk": cd.get("wifi_mk", "")}
    moi = {"cam_user": str(cu or "").strip(), "cam_pw": str(cp or ""), "modem_user": str(mu or "").strip(), "modem_pw": str(mp or ""),
           "wifi_ten": wt, "wifi_mk": wm}
    rieng = {k: v for k, v in moi.items() if v != "" and v != mac[k]}
    if rieng:
        d["rieng"] = rieng
    else:
        d.pop("rieng", None)
    _ghi_du_an(ma, da)
    return ""


def xoa_rieng(ma, stt):
    da = _doc_du_an(ma)
    da["diem"][str(stt)].pop("rieng", None)
    _ghi_du_an(ma, da)
    return ""


# ------------------------------------------------------------------ 2.10: màn rada của Kiểm tra từ xa
def tuxa_rada(ma):
    """Dựng trang rada (bản đồ toàn tuyến, màu theo lần kiểm trước). Trả đường dẫn file HTML."""
    import camlink_tuxa as T
    ls = {}
    try:
        with open(T._f_lich_su(GOC, ma), encoding="utf-8") as fh:
            ls = json.load(fh)
    except (OSError, ValueError):
        pass
    return T.rada_html(_doc_du_an(ma), ma, ls, GOC)


# ------------------------------------------------------------------ 2.11: chẩn đoán theo % ngay trong thẻ điểm lỗi của Kiểm tra từ xa
def chandoan_diem(ma, json_p):
    """Kết quả quét một điểm → phiếu chẩn đoán theo % (gộp bằng chứng của các cam lỗi). Điểm không lỗi trả '{}'."""
    import camlink_chandoan as CD
    b = CD.tu_ket_qua_diem(json.loads(json_p))
    gop = []
    for ds in b.values():
        for x in ds:
            if x not in gop:
                gop.append(x)
    if not b:
        return "{}"
    pd = CD.tinh(gop, ma, "dang_mat")
    pd["mot_dong"] = CD.dong_mot_dong(pd)
    return json.dumps(pd, ensure_ascii=False)


# ================= 2.25.0: CAM AI — nút "Chuyển sang cam AI" + luật per-cam (anh Huan chốt 14/12/2026) =================
# Model on-device cắm sau; lớp này quản cấu hình luật + lưu-là-áp-dụng. Lưu trong file dự án: da["cam_ai"]["<stt>:<cam>"].
def ai_view():
    import camlink_ai as A
    return A.danh_sach_view()


def ai_thu_vien():
    import camlink_ai as A
    return A.thu_vien()


def ai_preset(view):
    import camlink_ai as A
    return A.preset_theo_view(view)


def _ai_khoa(stt, cam):
    return f"{stt}:{cam}"


_AI_DONGCO = {}   # (ma,stt,cam) -> (chu_ky_luat, DongCo) — giữ state giữa các khung


def ai_xu_ly_khung(ma, stt, cam, ds, luc):
    """Một khung từ model → cảnh báo (list). Giữ động cơ per-cam để đo dai dẳng/chống lặp.
    ds: list {id, doi_tuong, x, y, w, h, do_tin} (đã qua ai_tu_model). Cam chưa bật AI → []."""
    import camlink_ai as A
    luat = ai_doc(ma, stt, cam)
    k = (str(ma), str(stt), int(cam))
    if not luat:
        _AI_DONGCO.pop(k, None)
        return []
    chu_ky = json.dumps(luat.get("luat", []), ensure_ascii=False, sort_keys=True)
    cu = _AI_DONGCO.get(k)
    if not cu or cu[0] != chu_ky:
        _AI_DONGCO[k] = (chu_ky, A.DongCo(luat))
    dc = _AI_DONGCO[k][1]
    cbs = dc.nhan({"luc": luc, "ds": ds})
    for cb in cbs:
        ai_ghi_canh_bao(ma, stt, cam, cb)
    return cbs


def ai_xu_ly_khung_json(ma, stt, cam, ds_json, luc):
    return json.dumps(ai_xu_ly_khung(ma, stt, cam, json.loads(ds_json) if ds_json else [], float(luc)), ensure_ascii=False)


def ai_khung_tu_model(ma, stt, cam, bbox, rong, cao, luc):
    """Một lời gọi cho Kotlin: kết quả model (bbox) → ds → xử lý khung → cảnh báo."""
    import camlink_ai as A
    return ai_xu_ly_khung(ma, stt, cam, A.tu_model(bbox, rong, cao), luc)


def ai_khung_tu_model_json(ma, stt, cam, bbox_json, rong, cao, luc):
    return json.dumps(ai_khung_tu_model(ma, stt, cam, json.loads(bbox_json) if bbox_json else [],
                                        float(rong), float(cao), float(luc)), ensure_ascii=False)


_AI_VUA_BAO = {}  # (ma,stt,cam,loại) -> lúc báo gần nhất
_AI_BAM = {}      # (ma,stt,cam) -> BamVet
_AI_LUAT = {}     # (ma,stt,cam) -> (mtime file dự án, luật) — vòng AI chạy ~2 khung/giây, không đọc lại cả file dự án mỗi khung


def _ai_luat_nhanh(ma, stt, cam):
    k = (str(ma), str(stt), int(cam))
    try:
        m = os.stat(os.path.join(_thu_muc_du_an(), ma + ".json")).st_mtime_ns
    except OSError:
        return None
    cu = _AI_LUAT.get(k)
    if cu and cu[0] == m:
        return cu[1]
    try:
        luat = (_doc_du_an(ma).get("cam_ai") or {}).get(_ai_khoa(stt, cam))
    except (OSError, ValueError):      # đúng lúc luồng khác đang ghi file → dùng luật vừa có, khung sau đọc lại
        return cu[1] if cu else None
    _AI_LUAT[k] = (m, luat)
    return luat


def ai_khung_ve(ma, stt, cam, bbox, rong, cao, luc, o=None):
    """2.29.0 — một khung từ model → bám từng đối tượng → động cơ luật → cảnh báo + dữ liệu để vẽ lên video."""
    import camlink_ai as A
    import camlink_viec as V
    k = (str(ma), str(stt), int(cam))
    luat = _ai_luat_nhanh(ma, stt, cam)
    if not luat:
        _AI_DONGCO.pop(k, None)
        _AI_BAM.pop(k, None)
        return {"bat": False, "canh_bao": [], "ds": [], "vung": None, "vach": None, "muc": "xanh", "cau": "Cam AI đang tắt"}
    if "viec" in luat:      # 2.30.0: cài theo VIỆC; cam cài kiểu cũ giữ nguyên động cơ cũ tới khi người dùng lưu lại
        return _ai_khung_viec(k, luat, bbox, rong, cao, luc, o)
    chu_ky = json.dumps(luat.get("luat", []), ensure_ascii=False, sort_keys=True)
    cu = _AI_DONGCO.get(k)
    if not cu or cu[0] != chu_ky:
        _AI_DONGCO[k] = cu = (chu_ky, A.DongCo(luat))
    ds = _AI_BAM.setdefault(k, A.BamVet()).nhan(V.gop(A.tu_model(bbox, rong, cao, o), _AI_BAM[k].vet if k in _AI_BAM else (), luc), luc)      # 2.30.0: bỏ hộp trùng giữa hai mảnh, người ngồi xe máy = xe
    cbs = []
    for cb in cu[1].nhan({"luc": luc, "ds": [d for d in ds if not d["ngo"]]}):      # nhiều người / xe cùng phạm một luật gần như cùng lúc → MỘT tin (ảnh kèm đã thấy đủ)
        moc = _AI_VUA_BAO.get(k + (cb["loai"],))
        if moc is None or not 0 <= luc - moc < 10:
            _AI_VUA_BAO[k + (cb["loai"],)] = luc
            ai_ghi_canh_bao(ma, stt, cam, cb)
            cbs.append(cb)
    return dict(A.mo_ta_khung(luat, cu[1], ds, luc), canh_bao=cbs)


def _ai_khung_viec(k, luat, bbox, rong, cao, luc, o):
    import camlink_viec as V
    chu_ky = json.dumps(luat, ensure_ascii=False, sort_keys=True)
    cu = _AI_DONGCO.get(k)
    if not cu or cu[0] != chu_ky:
        _AI_DONGCO[k] = cu = (chu_ky, V.CanhViec(luat))
    kq = cu[1].khung(bbox, rong, cao, luc, o)
    cbs = []
    import camlink_aiserver
    for cb in kq["canh_bao"] if not camlink_aiserver.tren_server(*k) else []:
        moc = _AI_VUA_BAO.get(k + (cb["loai"],))
        if moc is None or not 0 <= luc - moc < 10:
            _AI_VUA_BAO[k + (cb["loai"],)] = luc
            ai_ghi_canh_bao(k[0], k[1], k[2], cb)
            cbs.append(cb)
    return dict(kq, canh_bao=cbs)


def ai_khung_ve_json(ma, stt, cam, bbox_json, rong, cao, luc, o_json=""):
    """rong, cao = cỡ ảnh đưa vào model; o_json = ô đã cắt (ai_o_quet_json), rỗng = cả khung."""
    return json.dumps(ai_khung_ve(ma, stt, cam, json.loads(bbox_json) if bbox_json else [], float(rong), float(cao), float(luc),
                                  json.loads(o_json) if o_json else None), ensure_ascii=False)


def ai_viec_json():
    """Danh mục việc cho màn cài đặt + việc tick sẵn theo từng kiểu cam."""
    import camlink_ai as A
    import camlink_viec as V
    return json.dumps({"viec": V.danh_muc(), "mac_dinh": V.MAC_DINH, "view": [{"ma": k, "ten": t} for k, t in A.VIEW]}, ensure_ascii=False)


def ai_tao_viec_json(view, viec_json, lan_json="", vung_json="", vach_json="", gio=""):
    """Gom lựa chọn trên màn thành cấu hình cam + danh sách thứ còn thiếu (rỗng = lưu được)."""
    import camlink_viec as V
    d = lambda s: json.loads(s) if s else None
    ch = V.tao(view, d(viec_json), d(lan_json), d(vung_json), d(vach_json), gio)
    return json.dumps({"ok": True, "ch": ch, "thieu": V.loi_cau_hinh(ch)}, ensure_ascii=False)


def ai_manh_json(rong, cao, o_json=""):
    import camlink_viec as V
    return json.dumps(V.manh(float(rong), float(cao), json.loads(o_json) if o_json else None))


def ai_o_quet_json(ma, stt, cam):
    import camlink_ai as A
    return json.dumps(A.o_quet(_ai_luat_nhanh(ma, stt, cam)))


def ai_doc(ma, stt, cam):
    """Luật AI của một cam (None nếu chưa bật)."""
    try:
        da = _doc_du_an(ma)
    except (OSError, ValueError):
        return None
    return (da.get("cam_ai") or {}).get(_ai_khoa(stt, cam))


def ai_luu(ma, stt, cam, luat_cam):
    """Lưu = áp dụng ngay. luat_cam None = về cam thường; việc + làn đã cài được cất lại để chuyển sang AI lần sau dùng tiếp (2.31.1)."""
    da = _doc_du_an(ma)
    m = da.setdefault("cam_ai", {})
    k = _ai_khoa(stt, cam)
    if luat_cam is None:
        cu = m.pop(k, None)
        if cu:
            da.setdefault("cam_ai_cat", {})[k] = cu
    else:
        m[k] = luat_cam
    _ghi_du_an(ma, da)
    return True


def ai_da_cat(ma, stt, cam):
    """Cài đặt AI lần trước của một cam đang để cam thường. None = chưa từng cài, hoặc còn thiếu thứ để chạy."""
    import camlink_viec as V
    cu = (_doc_du_an(ma).get("cam_ai_cat") or {}).get(_ai_khoa(stt, cam))
    return cu if cu and cu.get("viec") and not V.loi_cau_hinh(cu) else None


_AI_LOG_TOI_DA = 200   # giữ tối đa 200 cảnh báo gần nhất mỗi dự án


_AI_KHOA_LOG = threading.Lock()


def _ai_f_log(ma):
    """Nhật ký cảnh báo nằm file RIÊNG (2.29.0): vòng AI ghi liên tục thì không được đụng file dự án (dữ liệu công trình thật)."""
    d = os.path.join(GOC, "canhbao_ai")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, str(ma) + ".json")


def _ai_log_het(ma):
    try:
        with open(_ai_f_log(ma), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        pass
    try:
        return list(_doc_du_an(ma).get("canh_bao_log") or [])     # nhật ký bản ≤ 2.28.1 còn nằm trong file dự án: chỉ đọc, không xoá
    except (OSError, ValueError):
        return []


def _ai_log_ghi(ma, log):
    f = _ai_f_log(ma)
    with open(f + ".tam", "w", encoding="utf-8") as fh:
        json.dump(log, fh, ensure_ascii=False)
    os.replace(f + ".tam", f)


def ai_ghi_canh_bao(ma, stt, cam, cb, anh=""):
    """Ghi 1 cảnh báo vào nhật ký (mới nhất lên đầu, cắt bớt cái cũ kèm ảnh của nó)."""
    with _AI_KHOA_LOG:
        log = _ai_log_het(ma)
        log.insert(0, {"stt": str(stt), "cam": int(cam), "loai": cb.get("loai"), "ten": cb.get("ten"),
                       "doi_tuong": cb.get("doi_tuong"), "luc": cb.get("luc"), "noi_dung": cb.get("noi_dung", ""), "anh": anh})
        for x in log[_AI_LOG_TOI_DA:]:
            if x.get("anh"):
                try:
                    os.remove(x["anh"])
                except OSError:
                    pass
        _ai_log_ghi(ma, log[:_AI_LOG_TOI_DA])
    return True


def ai_gan_anh(ma, stt, cam, luc, anh):
    """Gắn ảnh khung hình vào (các) cảnh báo vừa ghi lúc đó của cam đó."""
    with _AI_KHOA_LOG:
        log = _ai_log_het(ma)
        for x in log:
            if x.get("stt") == str(stt) and x.get("cam") == int(cam) and x.get("luc") == float(luc):
                x["anh"] = anh
        _ai_log_ghi(ma, log)
    return True


def ai_log_doc(ma, gioi_han=50):
    """Danh sách cảnh báo gần nhất của dự án (mới nhất trước)."""
    return _ai_log_het(ma)[:gioi_han]


def ai_log_doc_json(ma, gioi_han=50):
    return json.dumps(ai_log_doc(ma, int(gioi_han)), ensure_ascii=False)


def ai_bat_nhieu(ma, ds_cam, view):
    """Chọn nhiều cam -> bật AI theo preset của view. ds_cam = [(stt, cam), ...]."""
    import camlink_ai as A
    da = _doc_du_an(ma)
    m = da.setdefault("cam_ai", {})
    for stt, cam in ds_cam:
        m[_ai_khoa(stt, cam)] = A.preset_theo_view(view)
    _ghi_du_an(ma, da)
    return len(ds_cam)


def ai_ds_bat(ma):
    """Các cam đã bật AI của dự án: {"<stt>:<cam>": view}."""
    try:
        da = _doc_du_an(ma)
    except (OSError, ValueError):
        return {}
    return {k: (v or {}).get("view", "") for k, v in (da.get("cam_ai") or {}).items()}


# ---- Cam AI: kênh cảnh báo (Zalo/SMS/app) per-dự án ----
def ai_kenh_thu_vien():
    import camlink_ai as A
    return A.kenh_thu_vien()


def ai_kenh_doc(ma):
    import camlink_ai as A
    try:
        da = _doc_du_an(ma)
    except (OSError, ValueError):
        return A.kenh_mac_dinh()
    return (da.get("canh_bao") or {}).get("kenh") or A.kenh_mac_dinh()


def ai_kenh_luu(ma, kenh):
    da = _doc_du_an(ma)
    da.setdefault("canh_bao", {})["kenh"] = kenh
    _ghi_du_an(ma, da)
    return True


def ai_dinh_tuyen(ma, cb):
    """Các kênh đang bật sẽ nhận một cảnh báo (gửi thật ở server). cb chỉ để sau lọc theo loại nếu cần."""
    return [k for k in ai_kenh_doc(ma) if k.get("bat", True)]


# ---- Cam AI: cổng JSON cho màn hình Kotlin gọi gọn (2.26.0) ----
def ai_view_json():
    import camlink_ai as A
    return json.dumps(A.danh_sach_view(), ensure_ascii=False)


def ai_tao_luat(view, vung_json="", vach_json="", tuy_chon_json=""):
    """Tạo luật cho một cam từ view + vùng/vạch + tuỳ chọn (đối tượng, giờ, độ nhạy) → JSON luat_cam."""
    import camlink_ai as A
    lc = A.tao_luat(view,
                    json.loads(vung_json) if vung_json else None,
                    json.loads(vach_json) if vach_json else None,
                    json.loads(tuy_chon_json) if tuy_chon_json else None)
    return json.dumps(lc, ensure_ascii=False)


def ai_doc_json(ma, stt, cam):
    return json.dumps(ai_doc(ma, stt, cam), ensure_ascii=False)


def ai_luu_json(ma, stt, cam, luat_json):
    ai_luu(ma, stt, cam, json.loads(luat_json) if luat_json else None)
    return True


def ai_kenh_thu_vien_json():
    import camlink_ai as A
    return json.dumps(A.kenh_thu_vien(), ensure_ascii=False)


def ai_kenh_doc_json(ma):
    return json.dumps(ai_kenh_doc(ma), ensure_ascii=False)


def ai_kenh_luu_json(ma, kenh_json):
    ai_kenh_luu(ma, json.loads(kenh_json))
    return True
