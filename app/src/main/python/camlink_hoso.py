"""HỒ SƠ HỆ THỐNG CAMERA HIỆN TẠI — tự động, có bằng chứng (2.12.20; đổi tên 2.12.21 theo anh Huan: hợp mọi thời điểm, không chỉ lúc nghiệm thu).

Ghép những thứ app ĐÃ CÓ thành một file PDF: ảnh từng cam chụp qua tên miền (như chủ đầu tư / IOC nhìn từ ngoài), giờ chụp,
toạ độ ghim, tên miền + port, kết quả ĐẠT / CHƯA ĐẠT kèm lý do.
2.12.22 (anh Huan 26/11 23:17): mỗi cam có QR = link http kèm user/mật khẩu CAM để quét là vào xem, và in link + user + mật khẩu ra chữ.
Lý do: đây là giai đoạn cài đặt, file chia trong nhóm cài đặt; bên quản lý tiếp quản rồi tự đổi mật khẩu. Bỏ QR LiteMark (người không dùng LiteMark không xem được).
KHÔNG in mật khẩu modem, user/mật khẩu DDNS, đường RTSP; link luôn là http (https qua DDNS thất thường).
2.13.1 (anh Huan 27/11 16:39): QR mở TRANG XEM TRỰC TIẾP của cam (không mở link ảnh chụp — một tấm ảnh không chứng minh cam đang chạy);
ảnh chụp trong báo cáo vẫn giữ.
2.14.0 (anh Huan chốt 27/11 18:11): trang web của cam KHÔNG tự đăng nhập bằng tài khoản trong link (cam Oryza bắt gõ) → QR mở TRANG XEM của CamLink
(web/xem.html trên GitHub Pages): máy có CamLink thì vào thẳng hình live (link video có sẵn tài khoản); chưa có thì trang gợi ý dùng CamLink miễn phí,
hoặc tự nhập. Mã cam nằm sau dấu # của link nên không gửi lên máy chủ. Cạnh QR in link trang cam + user + mật khẩu cho người không cài app.
2.14.2 → 2.14.3 (27/11): QR mở ẢNH CAM CHỤP NGAY LÚC QUÉT (đường ảnh của cam qua tên miền, http) — không cần app; hồ sơ dồn lại cho ngắn (ảnh + QR nhỏ, các điểm nối liền).
2.14.4 (anh Huan chốt 27/11 23:01): app KHÔNG tạo tài khoản nào trên cam nữa (VINA LITE là thầu phụ, tự thêm tài khoản khi chưa được phép = backdoor).
QR và chữ in dùng ĐÚNG tài khoản admin khách đã cấp — họ cấp cho mình, hồ sơ chỉ nhắc lại; file chỉ chia trong nhóm công ty. Khách đổi mật khẩu là QR tự hết tác dụng, không còn gì nằm lại trên cam.
web/xem.html vẫn nằm đó cho mã QR của hồ sơ 2.14.0 / 2.14.1 đã phát (đã bỏ nút tải app).
2.14.3 (anh Huan 27/11 21:48): dồn file cho NGẮN — các điểm nối liền nhau (không còn mỗi ghim một trang), ảnh 44 mm, QR 27 mm, bỏ bảng cam lặp lại
(kết quả, giờ chụp, port ghi ngay trên hàng của cam). Phú Lý 23 cam: 12 → 5 trang; 100 cam: 51 → 19 trang. Nội dung không bớt.
Lõi tự gọi sau mỗi lượt kiểm tra từ xa và sau khi cài xong một điểm — người dùng không phải bấm tạo.

du_lieu() là hàm thuần (kiểm được bằng bài thử); ve_pdf() chỉ vẽ đúng những gì du_lieu() trả.
Thiết kế: docs/superpowers/specs/2026-11-26-ho-so-nghiem-thu-design.md
"""
import os
import json
import time
import base64
import re
from urllib.parse import quote, unquote


import threading
import hashlib

TIEU_DE = "HỒ SƠ HỆ THỐNG CAMERA HIỆN TẠI"
# 2.21.1 (anh Huan chốt 11/12 23:21 — mở mục Hồ sơ "rất lâu", tưởng app không chạy):
#  · ảnh cam thu còn RONG_ANH px trước khi đưa vào PDF (ô in 44 mm → vẫn trên 340 điểm/inch); ảnh gốc trên máy và đường ảnh trong QR giữ nguyên
#  · chỉ vẽ lại khi NỘI DUNG hồ sơ đổi (dấu nội dung nằm trong file .ban), không theo giờ ghi của file nguồn
#  · một lúc chỉ một lượt vẽ, có tiến độ cho màn hình hỏi; mỗi lượt ghi giờ từng bước vào ketqua/camlink_hoso_gio.txt
RONG_ANH = 640
_KHOA_VE = threading.Lock()
_TD = {"chay": False, "ma": "", "i": 0, "n": 0, "buoc": ""}


def tien_do():
    """Tiến độ lượt lập hồ sơ đang chạy, cho màn hình hiện %: {chay, ma, i, n, phan_tram, buoc}."""
    d = dict(_TD)
    d["phan_tram"] = min(99 if d["chay"] else 100, int(d["i"] * 100 / d["n"])) if d["n"] else 0
    return d


def _thu_muc_nho(duong):
    """Chỗ để ảnh đã thu nhỏ: cạnh thư mục ketqua/, KHÔNG nằm trong ketqua/ (không lẫn vào file gửi kết quả)."""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(duong))), "anh_nho")


def _anh_nho(f, thu_muc, rong):
    """Bản thu nhỏ (cạnh dài ≤ rong) của ảnh f, làm một lần rồi dùng lại tới khi ảnh gốc đổi. Lỗi gì cũng trả ảnh gốc."""
    try:
        g = os.path.join(thu_muc, hashlib.md5(f.encode("utf-8")).hexdigest()[:16] + f"_{rong}.jpg")
        if os.path.exists(g) and os.path.getmtime(g) >= os.path.getmtime(f):
            return g      # (không đổi giờ file: giờ của ảnh nhỏ phải ≥ giờ ảnh gốc mới còn dùng được)
        from PIL import Image as _PILImage
        im = _PILImage.open(f)
        if max(im.size) <= rong:
            return f
        ti = rong / float(max(im.size))
        im.draft("RGB", (max(1, int(im.size[0] * ti)), max(1, int(im.size[1] * ti))))      # ảnh JPEG: giải nén thẳng ở cỡ 1/2, 1/4, 1/8 → nhanh gấp nhiều lần mở cỡ gốc
        im = im.convert("RGB")
        im.thumbnail((rong, rong))
        os.makedirs(thu_muc, exist_ok=True)
        tam = g + f".{threading.get_ident()}.tam"
        im.save(tam, "JPEG", quality=78)
        os.replace(tam, g)
        return g
    except Exception:
        return f


def dau_noi_dung(m):
    """Dấu của NỘI DUNG hồ sơ (bỏ giờ lập): hai lần dấu giống nhau = vẽ ra hai file giống nhau → khỏi vẽ lại. Tính cả ảnh (giờ ghi + cỡ)."""
    d = {k: v for k, v in m.items() if k != "lap_luc"}
    anh = []
    for p in m.get("diem") or []:
        for c in p.get("cam") or []:
            f = c.get("anh") or ""
            try:
                anh.append((f, int(os.path.getmtime(f)), os.path.getsize(f)) if f else ("",))
            except OSError:
                anh.append((f, 0, 0))
    return hashlib.sha1((json.dumps(d, ensure_ascii=False, sort_keys=True, default=str) + json.dumps(anh)).encode("utf-8")).hexdigest()


def _ghi_gio(duong, dong):
    """Thêm một dòng giờ đo vào ketqua/camlink_hoso_gio.txt (giữ 50 dòng mới nhất) — để biết trên máy thật mỗi bước mất bao lâu."""
    try:
        f = os.path.join(os.path.dirname(os.path.abspath(duong)), "camlink_hoso_gio.txt")
        cu = []
        if os.path.exists(f):
            with open(f, encoding="utf-8") as fh:
                cu = fh.read().splitlines()[-49:]
        with open(f, "w", encoding="utf-8") as fh:
            fh.write("\n".join(cu + [dong]) + "\n")
    except Exception:
        pass
THUC_HIEN = "Báo cáo được thực hiện bằng app CamLink"      # anh Huan 27/11: hồ sơ gửi đi đâu cũng mang tên app
TEN_APP, MAU_APP = "CamLink", "#175CD3"      # tên app in ĐẬM, màu riêng, to hơn — không để chìm trong dòng chữ xám


def _chi_duong(td):
    """Link chỉ đường Google Maps tới toạ độ ghim (bấm trong PDF hoặc copy dán đều mở chỉ đường). '' nếu ghim chưa có toạ độ.
    Bên nhận hồ sơ không dùng LiteMark vẫn tìm được đường tới điểm."""
    try:
        return f"https://www.google.com/maps/dir/?api=1&destination={float(td[0]):.6f},{float(td[1]):.6f}"
    except (TypeError, ValueError, IndexError):
        return ""


def _so(x):
    return int(x) if str(x).isdigit() else 0


def _gio_tep(f):
    try:
        return time.strftime("%H:%M %d/%m/%Y", time.localtime(os.path.getmtime(f)))
    except OSError:
        return ""


TRANG_XEM = "https://hoangvhuan-hh.github.io/Camlink/xem.html"      # trang tĩnh; nguồn ở web/xem.html, CI đưa lên nhánh gh-pages


def ma_xem(du_an, ten, live, cong_web, may="", user="", pw=""):
    """Mã của MỘT cam để gắn sau dấu # của TRANG_XEM: base64url(JSON gọn) — trang web và app (XemLiveActivity) cùng giải được.
    l = link video có sẵn tài khoản (đúng link app đang phát ở tab Giám sát); wp = cổng trang web của cam.
    Giữ mã NGẮN để QR dễ quét: tên miền, user, mật khẩu cho lối 'không cài app, tự nhập' được TÁCH TỪ l (xem tach_link_video).
    Hễ tách ra KHÔNG đúng user / mật khẩu thật (cam chưa có link video, mật khẩu có dấu % …) thì ghi thẳng h, u, p — trang không bao giờ hiện sai."""
    d = {"v": 1, "da": du_an, "t": ten, "l": live, "wp": int(cong_web or 0)}
    u, p, h = tach_link_video(live)
    if user and (u, p) != (user, pw):
        d.update(u=user, p=pw)
    if may and h != may:
        d["h"] = may
    return base64.urlsafe_b64encode(json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).decode("ascii").rstrip("=")


def tach_link_video(l):
    """rtsp://user:pass@tên-miền:cổng/đường → (user, pass, tên miền). Mật khẩu có thể chứa @ và : nên: user = tới dấu ':' ĐẦU TIÊN,
    mật khẩu = tới dấu '@' CUỐI CÙNG trước dấu '/' đầu tiên; rồi ĐỔI NGƯỢC %xx (link app lấy từ cam đã đổi @ thành %40 —
    lỗi 27/11: trang hiện mật khẩu 'Aa…%40'). web/xem.html dùng đúng quy tắc này."""
    m = re.match(r"^rtsp://(?:([^/]*)@)?([^@/:]+)", l or "")
    if not m:
        return "", "", ""
    tk = m.group(1) or ""
    u, _, p = tk.partition(":")
    return unquote(u), unquote(p), m.group(2)


def giai_ma_xem(ma):
    """Giải mã cam và điền đủ các thứ trang xem hiện ra: w (link trang cam), u, p."""
    d = json.loads(base64.urlsafe_b64decode(ma + "=" * (-len(ma) % 4)).decode("utf-8"))
    u, p, h = tach_link_video(d.get("l", ""))
    d["u"], d["p"], h = d.get("u") or u, d.get("p") or p, d.pop("h", "") or h
    d["w"] = f"http://{h}:{d.pop('wp')}/" if h and d.get("wp") else ""
    d.pop("wp", None)
    return d


def _qr_png(data, qz=4, vien=4):
    """Dựng mã QR ra ảnh PNG (nhanh hơn ~4 lần so với vẽ vector của reportlab khi hồ sơ có cả trăm cam). Trả bytes PNG."""
    import io
    from reportlab.graphics.barcode.qr import QrCodeWidget
    from PIL import Image as _PILImage
    w = QrCodeWidget(data, barLevel="L"); w.qr.make()
    n = w.qr.getModuleCount(); side = n + 2 * vien
    im = _PILImage.new("1", (side, side), 1); px = im.load()
    for r in range(n):
        hang = w.qr.modules[r]
        for col in range(n):
            if hang[col]:
                px[col + vien, r + vien] = 0
    im = im.resize((side * qz, side * qz), _PILImage.NEAREST)
    buf = io.BytesIO(); im.save(buf, "PNG"); return buf.getvalue()


def _dung_qr_song_song(ds_ma, thu_muc=""):
    """Dựng trước mọi mã QR (mỗi mã một lần) — chạy song song để vẽ hồ sơ nhiều cam nhanh. Trả {chuỗi: bytes PNG}.
    2.21.1: có thu_muc thì mã đã dựng được giữ lại (tên file = dấu của chuỗi) — lần vẽ sau chỉ dựng mã MỚI; dựng mã là bước tốn máy nhất khi ảnh đã nhỏ."""
    from concurrent.futures import ThreadPoolExecutor
    ma = sorted({x for x in ds_ma if x})
    if not ma:
        return {}

    def _mot(x):
        g = os.path.join(thu_muc, "qr_" + hashlib.sha1(x.encode("utf-8")).hexdigest()[:20] + ".png") if thu_muc else ""
        if g:
            try:
                with open(g, "rb") as fh:
                    b = fh.read()
                if b[:4] == b"\x89PNG":
                    os.utime(g)
                    return b
            except OSError:
                pass
        b = _qr_png(x)
        if g:
            try:
                os.makedirs(thu_muc, exist_ok=True)
                tam = g + f".{threading.get_ident()}.tam"
                with open(tam, "wb") as fh:
                    fh.write(b)
                os.replace(tam, g)
            except OSError:
                pass
        return b
    with ThreadPoolExecutor(min(8, len(ma))) as ex:
        return dict(zip(ma, ex.map(_mot, ma)))


def _don_tam(thu_muc, ngay=30):
    """Bỏ ảnh nhỏ / mã QR dựng sẵn đã quá `ngay` ngày không dùng tới (cam đã gỡ, mật khẩu đã đổi) — chỉ trong thư mục tạm của hồ sơ."""
    try:
        for f in os.listdir(thu_muc):
            g = os.path.join(thu_muc, f)
            if time.time() - os.path.getmtime(g) > ngay * 86400:
                os.remove(g)
    except OSError:
        pass


def link_anh(anh_url, user, pw):
    """Link nằm trong QR: đường ảnh của cam (qua tên miền) kèm tài khoản → quét là cam chụp và trả ảnh NGAY LÚC ĐÓ. Luôn http."""
    m = re.match(r"^https?://(?:[^@/]*@)?(.+)$", anh_url or "")
    if not m:
        return ""
    return f"http://{quote(str(user), safe='')}:{quote(str(pw), safe='')}@{m.group(1)}" if user else f"http://{m.group(1)}"


def _link_cam(dom, http):
    """Link trang web của cam để in ra chữ (http, theo tên miền + port, không kèm tài khoản)."""
    return f"http://{dom}:{http}/" if dom and http else ""


def du_lieu(goc, ma):
    """Nội dung hồ sơ của một dự án: {du_an, lap_luc, kiem_luc, tong{dinh_vi, modem, cam, dat, chua}, diem[...]}.
    Mỗi GHIM một mục; cam nằm ở ghim khác ghim đặt modem thì hiện ở mục của ghim nó."""
    import camlink_core as K
    import camlink_tuxa as T
    import camlink_dt as C
    da = K._doc_du_an(ma)
    diem, td = da.get("diem", {}), da.get("toa_do", {})
    try:
        with open(T._f_lich_su(goc, ma), encoding="utf-8") as fh:
            kq = json.load(fh)
    except (OSError, ValueError):
        kq = {}
    ls = {str(p.get("stt")): p for p in kq.get("diem") or []}

    def cam_cua_modem(a):
        """Mọi cam trên modem của điểm a, theo bằng chứng mới nhất: lượt kiểm tra từ xa → bằng chứng lúc cài → chưa có gì."""
        out = {}
        p = ls.get(a)
        if p:
            for c in p.get("cam") or []:
                dat_ = c.get("muc") == "xanh"
                f = c.get("anh") or ""
                f = f if f and os.path.exists(f) else ""
                out[_so(c.get("so"))] = {"so": _so(c.get("so")), "http": c.get("http"), "rtsp": c.get("rtsp"), "dat": dat_,
                                         "ly_do": "" if dat_ else (c.get("nguyen_nhan") or c.get("nhan") or p.get("tong") or "chưa xem được"),
                                         "canh_bao": c.get("ghi_canh_bao") or "",      # 25/12: cam có hình = ĐẠT nhưng ghi cảnh báo "DDNS có thể chưa đúng điểm"
                                         "anh": f, "gio": (_gio_tep(f) if f else "") or str(kq.get("luc", "")),
                                         "_tk": (c.get("user") or "", c.get("pass") or ""), "_anh_url": c.get("anh_url") or ""}
        else:
            try:
                with open(K._file_so_do(ma, a), encoding="utf-8") as fh:
                    sd = json.load(fh)
            except (OSError, ValueError):
                sd = {}
            for c in sd.get("cam") or []:
                f = c.get("anh") or ""
                f = f if f and os.path.exists(f) else ""
                dat_ = bool(c.get("ngoai"))
                out[_so(c.get("so"))] = {"so": _so(c.get("so")), "http": c.get("http"), "rtsp": c.get("rtsp"), "dat": dat_,
                                         "ly_do": "" if dat_ else (c.get("loi_ngoai") or "chưa xem được qua tên miền"),
                                         "anh": f, "gio": str(sd.get("luc", "")), "_anh_url": c.get("anh_url") or ""}
        can = max([_so(diem[a].get("so"))] + list(T.cam_chung(da, a)) + [0])      # số cam phải có trên modem này
        for n in range(1, can + 1):
            if n not in out:
                out[n] = {"so": n, "http": C_HTTP(n), "rtsp": C_RTSP(n), "dat": False,
                          "ly_do": "chưa cài" if not K.diem_da_cai(da, a, K._lich_su_kiem(ma)) else "chưa có lượt kiểm tra nào thấy cam này",
                          "anh": "", "gio": ""}
        cd = C.cd_diem(diem[a], C.doc_cai_dat())          # user/pass cam của điểm này (riêng của điểm nếu có, không thì của hệ thống)
        dom = diem[a].get("domain", "")
        for c in out.values():
            u, p = c.pop("_tk", ("", ""))
            # 2.14.4: app KHÔNG tạo tài khoản nào trên cam — QR và chữ in dùng ĐÚNG tài khoản admin khách đã cấp (họ cấp cho mình, hồ sơ chỉ nhắc lại)
            c["user"], c["pass"] = u or cd.get("cam_user", "admin"), p or cd.get("cam_pw", "")
            c["link"] = _link_cam(dom, c.get("http"))
        return out

    # 19/12 (anh Huan: hồ sơ ghi 96 cam, Trang chủ ít hơn): dự án LiteMark lấy số cam từng điểm từ ĐÚNG nguồn của Trang chủ / Kiểm tra từ xa
    lm = da.get("nguon") == "litemark"
    kh = {r["stt"]: r for r in K._tien_do_tung_diem(str(ma), da, K._lich_su_kiem(str(ma)))} if lm else {}
    ds = []
    for k in sorted(diem, key=_so):
        d = diem[k]
        if (lm and d.get("lm_mat")) or d.get("da_bo"):
            continue      # điểm không còn trên LiteMark / người dùng đánh dấu đã bỏ: không thuộc hệ thống hiện tại
        c = K._chung(d)
        a = str(c["stt"]) if c else k
        tat_ca = cam_cua_modem(a) if a in diem else {}
        cua_ghim_khac = T.cam_chung(da, a)
        if c:
            cams = [tat_ca[n] for n in sorted(tat_ca) if cua_ghim_khac.get(n) == k]
            ghi = f"Dùng chung modem với điểm {a}. {diem.get(a, {}).get('ten', '')}"
        else:
            cams = [tat_ca[n] for n in sorted(tat_ca) if n not in cua_ghim_khac]
            ghi = ""
        dom = diem.get(a, {}).get("domain", "")
        if lm and "lm_hien" in d and k in kh:
            can_k = int(kh[k]["tong"])
            if len(cams) > can_k:      # app từng thấy nhiều hơn số đã chốt: giữ cam đang lên trước, phần dư chỉ nêu ở dòng "số cam lệch"
                cams = sorted(sorted(cams, key=lambda x: (not x["dat"], x["so"]))[:can_k], key=lambda x: x["so"])
            n = 0
            while not c and len(cams) < can_k and n < 16:      # LiteMark ghi nhiều hơn app đang ghi: vẫn đủ dòng cam, ghi rõ chưa có
                n += 1
                if n not in tat_ca:
                    cd = C.cd_diem(d, C.doc_cai_dat())
                    tat_ca[n] = {"so": n, "http": C_HTTP(n), "rtsp": C_RTSP(n), "dat": False, "anh": "", "gio": "", "_anh_url": "", "link": _link_cam(dom, C_HTTP(n)),
                                 "user": cd.get("cam_user", "admin"), "pass": cd.get("cam_pw", ""),
                                 "ly_do": "chưa cài" if not K.diem_da_cai(da, a, K._lich_su_kiem(ma)) else "chưa có lượt kiểm tra nào thấy cam này"}
                    cams.append(tat_ca[n])
        cams = [dict(x) for x in cams]      # bản riêng của ghim này (cam ở ghim dùng chung modem mang tên ghim của nó)
        for x in cams:
            # QR = đường ảnh của cam kèm tài khoản admin → quét là ra ảnh cam chụp ngay lúc đó; cam chưa từng cho đường ảnh thì QR mở trang cam
            x["qr"] = link_anh(x.pop("_anh_url", ""), x["user"], x["pass"])
            x["qr_anh"] = bool(x["qr"])
            x["qr"] = x["qr"] or x["link"]
        ds.append({"stt": k, "so_hien": T.so_diem(dict(d, stt=k)), "ten": d.get("ten", ""), "toa_do": td.get(k) or [], "chi_duong": _chi_duong(td.get(k) or []), "domain": dom, "ghi_chu": ghi, "cam": cams})
    co = {p["stt"] for p in ds}
    modem = [k for k in diem if k in co and not K._chung(diem[k])]
    dc = (K.doi_chieu_kiem(str(ma), kq.get("diem") or []) or {}) if lm else {}
    ds = T.xep_so(ds)      # 19/12: xếp và ghi số điểm theo LiteMark, như màn app
    tat = [c for p in ds for c in p["cam"]]
    return {"tieu_de": TIEU_DE, "thuc_hien": THUC_HIEN, "ma": ma, "du_an": da.get("ten", ""), "lap_luc": time.strftime("%H:%M %d/%m/%Y"), "kiem_luc": str(kq.get("luc", "")),
            "tong": {"dinh_vi": len(ds), "modem": len(modem), "cam": len(tat), "dat": sum(1 for c in tat if c["dat"]),
                     "chua": sum(1 for c in tat if not c["dat"]),
                     "lech": [x for x in dc.get("lech") or [] if x["app"] > x["kh"]], "chua_ghi": dc.get("chua_ghi") or [],
                     "diem_mat": sum(1 for x in diem.values() if lm and x.get("lm_mat"))},
            "diem": ds}


def C_HTTP(n):
    import camlink_dt as C
    return C.HTTP[n - 1] if 1 <= n <= len(C.HTTP) else None


def C_RTSP(n):
    import camlink_dt as C
    return C.RTSP[n - 1] if 1 <= n <= len(C.RTSP) else None


def _xml(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;")


def tep(goc, ma):
    return os.path.join(goc, "ketqua", f"HoSo_HeThongCamera_{ma}.pdf")


def ve_pdf(m, duong, rong_anh=RONG_ANH):
    """Vẽ đúng những gì du_lieu() trả: 1 trang tổng + các điểm nối liền. rong_anh=0: nhúng ảnh gốc như bản ≤ 2.21.0 (chỉ để đo so sánh)."""
    t_dau = time.time()
    dau_nd = dau_noi_dung(m)
    import camlink_theodoi as TD
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.units import mm
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, CondPageBreak, HRFlowable, KeepTogether
    from reportlab.graphics.shapes import Drawing
    from reportlab.graphics.barcode.qr import QrCodeWidget
    thuong, dam = TD._font()
    XANH, DO, MO, VIEN = colors.HexColor("#067647"), colors.HexColor("#B42318"), colors.HexColor("#5B6776"), colors.HexColor("#C9D1DA")
    st = lambda co, f=thuong, mau=colors.black, giua=0: ParagraphStyle("x", fontName=f, fontSize=co, leading=co * 1.35, textColor=mau, alignment=giua)
    P = lambda s, co=10, f=thuong, mau=colors.black, giua=0: Paragraph(str(s).replace("&", "&amp;").replace("<", "&lt;"), st(co, f, mau, giua))
    khung = lambda cot_dam=True: TableStyle([("GRID", (0, 0), (-1, -1), 0.5, VIEN), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF1F4")),
                                            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)])
    t, e = m["tong"], []
    R_ANH, R_QR = 44 * mm, 27 * mm
    # ---------------- trang tổng
    e += [P(m.get("tieu_de") or TIEU_DE, 16, dam, giua=1), Spacer(1, 2 * mm), P(m["du_an"], 13, dam, giua=1), Spacer(1, 1.5 * mm),
          Paragraph(m["thuc_hien"].replace(TEN_APP, f'<font name="{dam}" color="{MAU_APP}" size="13.5">{TEN_APP}</font>'),
                    ParagraphStyle("app", fontName=thuong, fontSize=10.5, leading=17, textColor=colors.HexColor("#1F2933"), alignment=1)), Spacer(1, 3 * mm),
          P(f"Lập lúc {m['lap_luc']}" + (f"   ·   Lượt kiểm tra gần nhất: {m['kiem_luc']}" if m["kiem_luc"] else ""), 9.5, mau=MO, giua=1), Spacer(1, 5 * mm)]
    du = t["chua"] == 0 and t["cam"] > 0
    e += [P(f"{t['dinh_vi']} định vị   ·   {t['cam']} cam   ·   {t['modem']} modem", 12, dam, giua=1), Spacer(1, 1.5 * mm),
          P(f"ĐẠT {t['dat']}/{t['cam']} cam" + ("" if du else f"   ·   CHƯA ĐẠT {t['chua']} cam"), 13, dam, XANH if du else DO, giua=1), Spacer(1, 2 * mm),
          *([P("Số cam lệch (không cộng vào tổng): " + " · ".join(
                [f"{x['so_hien']}. {x['ten']}: app thấy {x['app']} cam, số đã chốt {x['kh']}" for x in t.get("lech") or []] +
                [f"{x['so_hien']}. {x['ten']}: chưa ghi số cam, app thấy {x['app']} cam" for x in t.get("chua_ghi") or []]), 9, mau=MO, giua=1), Spacer(1, 1 * mm)]
            if t.get("lech") or t.get("chua_ghi") else []),
          P("Ảnh trong hồ sơ được chụp qua tên miền của từng điểm, từ ngoài mạng (4G) — đúng như đơn vị sử dụng nhìn từ xa.", 9, mau=MO, giua=1), Spacer(1, 1 * mm),
          P("Quét mã QR cạnh từng cam để xem ảnh cam chụp ngay lúc quét — không cần cài app. Mỗi điểm có link chỉ đường Google Maps.", 9, mau=MO, giua=1), Spacer(1, 5 * mm)]
    dong = [[P(x, 9, dam) for x in ("STT", "Vị trí", "Tên miền", "Cam", "Kết quả")]]
    for p in m["diem"]:
        n, ok = len(p["cam"]), sum(1 for c in p["cam"] if c["dat"])
        dong.append([P(p["so_hien"], 9), P(p["ten"] + (f" ({p['ghi_chu'].lower()})" if p["ghi_chu"] else ""), 9), P(p["domain"] or "—", 9), P(n, 9),
                     P(f"ĐẠT {ok}/{n}" if n and ok == n else (f"CHƯA ĐẠT {n - ok}/{n}" if n else "chưa có cam"), 9, dam, XANH if n and ok == n else DO)])
    b = Table(dong, colWidths=[12 * mm, 58 * mm, 56 * mm, 16 * mm, 36 * mm], repeatRows=1)
    b.setStyle(khung())
    e += [b, Spacer(1, 10 * mm)]
    ky = Table([[P("BÊN GIAO (đơn vị thi công)", 10, dam, giua=1), P("BÊN NHẬN", 10, dam, giua=1)],
                [P("(ký, ghi rõ họ tên)", 8.5, mau=MO, giua=1), P("(ký, ghi rõ họ tên)", 8.5, mau=MO, giua=1)]], colWidths=[89 * mm, 89 * mm])
    e.append(ky)
    # ---------------- các điểm nối liền nhau (2.14.3 — anh Huan 27/11 21:48: dồn file cho ngắn, ảnh và QR nhỏ lại, đủ mà không thiếu)
    # Mỗi điểm: 1 dòng tên + kết quả, 1 dòng toạ độ / chỉ đường / tên miền; mỗi cam MỘT hàng: ảnh | QR | kết quả, giờ chụp, port, tài khoản, link.
    e += [Spacer(1, 20 * mm), HRFlowable(width="100%", thickness=0.8, color=VIEN, spaceAfter=3 * mm)]      # chừa chỗ ký rồi nối luôn các điểm, không ngắt trang
    fd = lambda s_, mau: f'<font name="{dam}" color="{mau}">{s_}</font>'
    import io as _io
    from concurrent.futures import ThreadPoolExecutor
    ds_anh = sorted({c["anh"] for p in m["diem"] for c in p["cam"] if c.get("anh")})
    _TD.update(i=0, n=max(1, len(ds_anh) + 1 + 2 * len(m["diem"])), buoc="thu nhỏ ảnh", ma=m.get("ma", ""))
    nho = {}
    tm = _thu_muc_nho(duong) if rong_anh else ""
    if rong_anh and ds_anh:
        def _mot(f):
            g = _anh_nho(f, tm, rong_anh); _TD["i"] += 1; return g
        with ThreadPoolExecutor(min(4, len(ds_anh))) as ex:
            nho = dict(zip(ds_anh, ex.map(_mot, ds_anh)))
    else:
        _TD["i"] += len(ds_anh)
    t_anh = time.time()
    _TD["buoc"] = "dựng mã QR"
    qr_png = _dung_qr_song_song([c.get("qr") for p in m["diem"] for c in p["cam"]], tm)
    if tm:
        _don_tam(tm)
    _TD["i"] += 1
    t_qr = time.time()
    _TD["buoc"] = "dựng trang"
    for p in m["diem"]:
        n, ok = len(p["cam"]), sum(1 for c in p["cam"] if c["dat"])
        kq_d = f"ĐẠT {ok}/{n} cam" if n and ok == n else (f"CHƯA ĐẠT {n - ok}/{n} cam" if n else "Chưa có cam")
        dau = [Paragraph(f'<font name="{dam}" size="11.5">Điểm {_xml(p["so_hien"])}. {_xml(p["ten"])}</font>   ' + fd(kq_d, "#067647" if n and ok == n else "#B42318"), st(10))]
        tt = []
        if p["toa_do"]:
            tt.append(f"Toạ độ: {p['toa_do'][0]:.6f}, {p['toa_do'][1]:.6f}")
        if p["chi_duong"]:      # bấm được trong PDF; in cả link ra chữ để copy
            tt.append(f'<a href="{_xml(p["chi_duong"])}" color="#175CD3"><u>Chỉ đường (Google Maps)</u></a>')
        if p["domain"]:
            tt.append(f"Tên miền: {_xml(p['domain'])}")
        if p["ghi_chu"]:
            tt.append(_xml(p["ghi_chu"]))
        if tt:
            dau.append(Paragraph("   ·   ".join(tt), st(8.5)))
        if p["chi_duong"]:
            dau.append(Paragraph(f'<a href="{_xml(p["chi_duong"])}" color="#175CD3">{_xml(p["chi_duong"])}</a>', st(7.5)))
        hang = []
        for c in p["cam"]:
            o_anh = ""
            if c["anh"]:
                try:
                    im = Image(nho.get(c["anh"]) or c["anh"])
                    ti = im.imageHeight / float(im.imageWidth or 1)
                    im.drawWidth, im.drawHeight = R_ANH, min(R_ANH * ti, 26 * mm)
                    o_anh = im
                except Exception:
                    o_anh = P("không đọc được ảnh", 8, mau=DO)
            o_qr = ""
            if c.get("qr") and qr_png.get(c["qr"]):
                o_qr = Image(_io.BytesIO(qr_png[c["qr"]]), width=R_QR, height=R_QR)      # QR dựng sẵn thành PNG → nhúng nhanh
            chu = [Paragraph(f'<font name="{dam}">Cam {c["so"]}</font>   ' + fd("ĐẠT" if c["dat"] else "CHƯA ĐẠT", "#067647" if c["dat"] else "#B42318")
                             + (f'   ·   chụp {_xml(c["gio"])}' if c["dat"] and c["gio"] else ""), st(9))]
            if not c["dat"] and c["ly_do"]:
                chu.append(P(c["ly_do"], 8, mau=DO))
            if c["dat"] and c.get("canh_bao"):      # 25/12: cam vẫn ĐẠT (có hình) nhưng DDNS có thể chưa đúng điểm — báo để người đọc không hoang mang
                chu.append(P(_xml(c["canh_bao"]), 8, mau=colors.HexColor("#B54708")))
            chu.append(P("   ·   ".join(x for x in (f"Port web {c['http']}" if c["http"] else "", f"Port video {c['rtsp']}" if c["rtsp"] else "", f"Trang cam: {c['link']}" if c.get("link") else "") if x), 8, mau=MO))
            if c.get("qr"):
                chu += [P("Quét mã: xem ảnh cam chụp ngay lúc quét" if c.get("qr_anh") else "Quét mã: mở trang cam, tự nhập tài khoản", 8.5, dam, colors.HexColor("#1F2933"))]
                if c["user"]:
                    chu.append(Paragraph(f"User: {_xml(c['user'])}   ·   Mật khẩu: {_xml(c['pass'])}" + ('   <font color="#5B6776" size="7.5">(nhập nếu máy hỏi)</font>' if c.get("qr_anh") else ""), st(8.5)))
            hang.append([o_anh, o_qr, chu])
        bang = Table(hang, colWidths=[R_ANH + 3 * mm, R_QR + 3 * mm, 178 * mm - R_ANH - R_QR - 6 * mm],
                     style=TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -2), 0.4, VIEN), ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                       ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)])) if hang else None
        # tên điểm không bao giờ nằm trơ trọi cuối trang: giữ liền với hàng cam đầu tiên
        ke = HRFlowable(width="100%", thickness=0.8, color=VIEN, spaceBefore=1.5 * mm, spaceAfter=2.5 * mm)
        if len(hang) <= 4:      # điểm ít cam: giữ nguyên khối trên một trang (cam không bị tách khỏi tên điểm của nó)
            e.append(KeepTogether(dau + [Spacer(1, 1 * mm)] + ([bang] if bang else []) + [ke]))
        else:                   # điểm nhiều cam: cho phép sang trang, nhưng tên điểm không nằm trơ trọi cuối trang
            e += [CondPageBreak(42 * mm)] + dau + [Spacer(1, 1 * mm), bang, ke]
        _TD["i"] += 1
    os.makedirs(os.path.dirname(duong), exist_ok=True)
    tam = duong + ".tam"
    def chan(cv, doc):      # chân mọi trang: tên app + số trang
        cv.saveState()
        cv.setFont(thuong, 8)
        cv.setFillColor(MO)
        dau = m["thuc_hien"].replace(TEN_APP, "")
        cv.drawString(16 * mm, 8 * mm, dau)
        cv.setFont(dam, 9.5)
        cv.setFillColor(colors.HexColor(MAU_APP))
        cv.drawString(16 * mm + cv.stringWidth(dau, thuong, 8), 8 * mm, TEN_APP)
        cv.setFont(thuong, 8)
        cv.setFillColor(MO)
        cv.drawRightString(A4[0] - 16 * mm, 8 * mm, f"Trang {doc.page}")
        cv.restoreState()

    class _Tai(SimpleDocTemplate):      # mỗi điểm kết bằng một đường kẻ → qua đường kẻ là xong một điểm
        def afterFlowable(self, fl):
            if isinstance(fl, HRFlowable):
                _TD["i"] = min(_TD["n"], _TD["i"] + 1)
    _Tai(tam, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=16 * mm, bottomMargin=14 * mm,
                      title=f"Hồ sơ hệ thống camera hiện tại — {m['du_an']}", author="CamLink").build(e, onFirstPage=chan, onLaterPages=chan)
    os.replace(tam, duong)
    try:      # dấu phiên bản app đã vẽ file này → cập nhật app xong, lần mở kế tiếp biết phải vẽ lại
        import camlink_phien_ban as PB
        with open(duong + ".ban", "w", encoding="utf-8") as fh:
            fh.write(PB.PHIEN_BAN + "\n" + dau_nd)
        t_xong = time.time()
        n_cam = sum(len(p["cam"]) for p in m["diem"])
        _ghi_gio(duong, f"{time.strftime('%d/%m %H:%M:%S')} · {m.get('ma', '')} · {len(m['diem'])} điểm · {n_cam} cam ({len(ds_anh)} ảnh) · ảnh {t_anh - t_dau:.1f}s · "
                        f"QR {t_qr - t_anh:.1f}s · dựng trang {t_xong - t_qr:.1f}s · tổng {t_xong - t_dau:.1f}s · {os.path.getsize(duong) / 1e6:.1f} MB · bản {PB.PHIEN_BAN}")
    except Exception:
        pass
    return duong


def can_ve_lai(goc, ma, m=None):
    """File hồ sơ đang có còn ĐÚNG không? Phải vẽ lại khi: chưa có file · file do bản app khác vẽ (vừa cập nhật app) ·
    NỘI DUNG hồ sơ khác lần vẽ trước (2.21.1: so dấu nội dung, không so giờ ghi file — file dự án bị ghi lại mỗi 10 phút dù không đổi gì). Không chạm mạng."""
    import camlink_phien_ban as PB
    f = tep(goc, ma)
    if not os.path.exists(f):
        return True
    try:
        with open(f + ".ban", encoding="utf-8") as fh:
            dong = fh.read().split()
    except OSError:
        return True
    if len(dong) < 2 or dong[0] != PB.PHIEN_BAN:
        return True
    return dong[1] != dau_noi_dung(m if m is not None else du_lieu(goc, ma))


def lap(goc, ma, cho=False):
    """Bảo đảm file hồ sơ của dự án là bản HIỆN TẠI; chỉ vẽ khi cần. Trả (đường file, có_vẽ, bận).
    Một lúc chỉ một lượt vẽ: đang có lượt khác thì cho=False trả bận ngay (màn hình cứ hiện tiến độ), cho=True thì chờ tới lượt."""
    if not _KHOA_VE.acquire(blocking=cho):
        return "", False, True
    try:
        m = du_lieu(goc, ma)
        f = tep(goc, ma)
        if not can_ve_lai(goc, ma, m):
            return f, False, False
        _TD.update(chay=True, ma=ma, i=0, n=1, buoc="đọc dữ liệu")
        try:
            return ve_pdf(m, f), True, False
        finally:
            _TD.update(chay=False)
    finally:
        _KHOA_VE.release()


def tao(goc, ma):
    return ve_pdf(du_lieu(goc, ma), tep(goc, ma))
