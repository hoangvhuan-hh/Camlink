# -*- coding: utf-8 -*-
"""CÀI TỪ XA KHI CÓ IP WAN — giai đoạn 1 (2.20.0, anh Huan giao 11/12/2026). File riêng: không đụng quy trình cài tại chỗ (loại A).

Từ ngoài chỉ vào được thứ modem của điểm đã mở cổng ra. Nên việc đầu tiên là DÒ CỬA (chỉ đọc):
  · có cổng tới CAM  → khai báo cam (nếu cam mới) + nhập tên miền của điểm lên cam qua chính cổng đó.
                        KHÔNG đổi IP / cổng của cam: luật mở port trên modem đang trỏ vào IP/cổng hiện tại, đổi là tự cắt đường của mình.
  · chỉ có trang MODEM → giai đoạn 1 chưa cài qua cửa modem (cần đọc được danh sách máy trong mạng của từng đời modem — chờ mẫu thật);
                        báo đúng tình trạng, KHÔNG đăng nhập modem mò.
  · không có cửa     → nói thật: cần người tại chỗ một lần.
Tên miền vừa nhập thì chờ về đúng IP WAN (tối đa 5 phút) rồi mới kết luận; chỉ ghi đạt khi đo được web cam + hình từ ngoài.

Cam Uniview: đã chạy trên cam giả của bộ thử. Cam Oryza / ISAPI / Dahua và mọi modem thật: viết theo lệnh sẵn có của app,
CHƯA thử trên thiết bị thật qua đường từ xa."""
import socket, time
from concurrent.futures import ThreadPoolExecutor

import camlink_dt as C
import camlink_oryza
import camlink_tuxa as T

CONG_WEB = (8080, 8081, 8082, 8083, 8084, 8088, 80, 81, 88, 8000, 8899)
CONG_RTSP = (554, 5541, 5542, 5543, 5544, 8554, 10554)
CONG_MODEM = (80, 443, 8080, 8443, 8888, 8081)
DUONG_HINH = ("/media/video2", "/Streaming/Channels/102", "/cam/realmonitor?channel=1&subtype=1", "/")
TEN_NT = {"oryza": "Oryza", "unv": "Uniview", "isapi": "Hikvision (ISAPI)", "dahua": "Dahua"}


def _la_ip(s):
    try:
        socket.inet_aton(s)
        return s.count(".") == 3
    except OSError:
        return False


def phan_giai(ten):
    """Tên miền → IP hiện tại ('' nếu chưa phân giải được). IP thì trả nguyên."""
    if _la_ip(ten):
        return ten
    try:
        return socket.gethostbyname(ten)
    except OSError:
        return ""


def _la_modem(host, port):
    """Nhận ra trang quản trị modem — CHỈ ĐỌC trang đăng nhập, không đăng nhập. Trả tên kiểu hoặc ''."""
    import camlink_modem as M
    import requests
    for https in ((True, False) if port in (443, 8443) else (False, True)):
        for ten, lop in (("vnpt_ax3000", M.VnptLuci), ("owrt", M.Owrt)):
            try:
                if lop(host, "", "", port, 5, https).nhan_ra():
                    return ten
            except Exception:
                pass
    try:
        r = requests.get(f"http://{host}:{port}/scvrtsrv.html", timeout=5)
        if r.status_code == 401 and "basic" in r.headers.get("WWW-Authenticate", "").lower():
            return "bcm"
    except Exception:
        pass
    return ""


def do_cua(host, log=print):
    """Dò các cửa đang mở ở địa chỉ WAN của điểm — CHỈ ĐỌC, không đăng nhập đâu cả.
    Trả {"cam": [{"port", "nt"}], "modem": [{"port", "kieu"}], "rtsp": [cổng], "khac": [cổng web mở nhưng không nhận ra]}."""
    cong = sorted(set(CONG_WEB) | set(CONG_RTSP) | set(CONG_MODEM))
    with ThreadPoolExecutor(max_workers=8) as ex:
        mo = [p for p, kq in zip(cong, ex.map(lambda p: T.cham(host, p, 3), cong)) if kq == "mo"]
    kq = {"cam": [], "modem": [], "rtsp": [p for p in mo if p in CONG_RTSP], "khac": []}
    for p in [p for p in mo if p not in CONG_RTSP]:
        nt = C.nen_tang(host, p) if p in CONG_WEB else "khac"
        if nt != "khac":
            kq["cam"].append({"port": p, "nt": nt})
            continue
        kieu = _la_modem(host, p) if p in CONG_MODEM else ""
        if kieu:
            kq["modem"].append({"port": p, "kieu": kieu})
        else:
            kq["khac"].append(p)
    if kq["cam"]:
        log("   thấy cam: " + ", ".join(f"cổng {c['port']} ({TEN_NT.get(c['nt'], c['nt'])})" for c in kq["cam"])
            + (f" · cổng xem hình: {', '.join(map(str, kq['rtsp']))}" if kq["rtsp"] else " · CHƯA thấy cổng xem hình (RTSP) mở ra ngoài"))
    if kq["modem"]:
        log("   thấy trang quản trị modem: " + ", ".join(f"cổng {m['port']}" for m in kq["modem"]))
    if not (kq["cam"] or kq["modem"]):
        log("   không thấy cửa nào tới cam hay modem" + (f" (cổng mở nhưng không nhận ra: {', '.join(map(str, kq['khac']))})" if kq["khac"] else ""))
    return kq


def _dang_nhap_cam(host, port, nt, user, pw, log):
    """Vào cam (cam mới thì khai báo lần đầu bằng user/pass cam của hệ thống). Trả (ok, user dùng được, câu báo)."""
    if nt == "oryza":
        if camlink_oryza.da_khai_bao(host, port) is False:
            ok, u, tb = camlink_oryza.khai_bao_lan_dau(host, port, user, pw)
            return bool(ok), (u or user), ("cam mới — " + str(tb))
        ov = C.Onvif(host, port, user, pw)      # như cài tại chỗ: kiểm user/pass bằng ONVIF, đúng MỘT lần (sai nhiều lần cam khoá)
        try:
            if ov.co():
                ov.thong_tin()
            else:
                camlink_oryza.doc_ddns_cam(host, port, user, pw)
            return True, user, "user/pass cam đã lưu vào được"
        except Exception as e:
            return False, user, f"cam từ chối user/pass cam đã lưu ({str(e)[:60]})"
    if nt == "unv":
        import camlink_unv
        tt, u, tb = camlink_unv.khai_bao_lan_dau(host, port, user, pw, log)
        return tt in ("san", "moi"), (u or user), tb
    try:      # ISAPI / Dahua: thử một lệnh đọc có xác thực
        import requests
        from requests.auth import HTTPDigestAuth
        duong = "/ISAPI/System/deviceInfo" if nt == "isapi" else "/cgi-bin/magicBox.cgi?action=getDeviceType"
        r = requests.get(f"http://{host}:{port}{duong}", auth=HTTPDigestAuth(user, pw), timeout=8)
        return r.status_code == 200, user, ("user/pass cam đã lưu vào được" if r.status_code == 200 else f"cam trả mã {r.status_code}")
    except Exception as e:
        return False, user, str(e)[:80]


def _dat_ddns(host, port, nt, user, pw, dom, du, dp):
    if nt == "unv":
        import camlink_unv
        return str(camlink_unv.dat_ddns(host, port, user, pw, dom, du, dp))
    if nt == "oryza":
        return str(camlink_oryza.dat_ddns(host, port, user, pw, dom, du, dp))
    ok, tb = T.nhap_ddns_qua(host, port, user, pw, dom, du, dp)
    if not ok:
        raise RuntimeError(tb)
    return str(tb)


def _hinh_len(host, cong_rtsp, user, pw):
    for p in cong_rtsp:
        for d in DUONG_HINH:
            try:
                if T.rtsp_describe(host, p, d, user, pw)[0] == 200:
                    return p
            except Exception:
                pass
    return 0


def cai(PHU_LY, stt, host, cam_user, cam_pw, log=print, _phan_giai=None, _ngu=time.sleep, cho_dns=300):
    """Cài phần CAM của điểm `stt` qua địa chỉ WAN `host` (IP WAN, hoặc tên miền đang trỏ về điểm). Lỗi bước nào dừng bước đó.
    Trả {"dat", "dung": ""|"khong_cua"|"chi_modem"|"sai_pass_cam"|"sai_diem"|"ten_mien_khac"|"ddns"|"dns", "cau", "cua", "cam": [...], "dns"}."""
    pg = _phan_giai or phan_giai
    d = PHU_LY[str(stt)]
    dom = str(d.get("domain") or "").strip().lower()
    ten = f"điểm {d.get('so_lm') or stt}: {d.get('ten', '')}"
    kq = {"dat": False, "dung": "", "cau": "", "cua": {}, "cam": [], "dns": None, "host": host}

    def dung(loai, cau, **them):
        kq.update(dung=loai, cau=cau, **them)
        log(f"✖ DỪNG · {cau}")
        return kq

    log(f"=== Cài từ xa {ten} — {dom or '(chưa có tên miền)'} — qua {host} ===")
    ip_wan = host if _la_ip(host) else pg(host)
    if not ip_wan:
        return dung("khong_cua", f"Không phân giải được địa chỉ {host} — nhập IP WAN của điểm (xem trên trang modem hoặc hỏi người tại điểm).")
    log("-- Bước 1/4 · Dò cửa từ ngoài (chỉ đọc)")
    cua = kq["cua"] = do_cua(ip_wan, log)
    if not cua["cam"]:
        if cua["modem"]:
            return dung("chi_modem", f"Ở {host} chỉ thấy trang quản trị modem (cổng {cua['modem'][0]['port']}), chưa có cổng nào mở tới cam. "
                        "Bản này chưa cài cam qua cửa modem từ xa — app KHÔNG đăng nhập modem mò. "
                        "Nhờ người tại chỗ nối WiFi modem và bấm 'Cài điểm này' một lần, hoặc mở sẵn một cổng tới trang web của cam rồi chạy lại.")
        return dung("khong_cua", f"Từ ngoài không vào được thiết bị nào ở {host}: modem của điểm chưa mở cổng nào tới cam hay trang quản trị "
                    "(hoặc nhà mạng cấp IP dùng chung). Cài lần đầu cần một người tại chỗ nối WiFi modem và bấm 'Cài điểm này' một lần.")
    so = int(d.get("so") or 1)
    if len(cua["cam"]) < so:
        log(f"   ⚠ Điểm này {so} cam, từ ngoài mới thấy {len(cua['cam'])} cam — cài phần thấy được, cam còn lại cần mở cổng trên modem.")
    log("✔ Bước 1/4 · Dò cửa: có cổng tới cam")

    log("-- Bước 2/4 · Đăng nhập cam")
    vao = []
    for c in cua["cam"][:max(so, 1)]:
        ok, u, tb = _dang_nhap_cam(ip_wan, c["port"], c["nt"], cam_user, cam_pw, log)
        log(f"   {'✔' if ok else '✖'} Cam cổng {c['port']} ({TEN_NT.get(c['nt'], c['nt'])}): {tb}")
        if not ok:
            return dung("sai_pass_cam", f"Cam ở cổng {c['port']} không nhận user/pass cam đã lưu ({tb}). Nhập đúng user và mật khẩu cam của điểm này rồi chạy lại — app chưa đổi gì trên cam.")
        vao.append(dict(c, user=u))
    log(f"✔ Bước 2/4 · Đăng nhập cam: vào được {len(vao)} cam")

    log("-- Bước 3/4 · Nhập tên miền của điểm lên cam (giữ nguyên IP và cổng của cam)")
    c0 = vao[0]
    tm_cam = C.ten_mien_tren_cam(c0["nt"], ip_wan, c0["port"], c0["user"], cam_pw)
    khac = next((o for o, d2 in PHU_LY.items() if str(o) != str(stt) and tm_cam and str(d2.get("domain") or "").strip().lower() == tm_cam), None)
    if khac is not None and tm_cam != dom:
        d2 = PHU_LY[khac]
        return dung("sai_diem", f"Cam ở {host} đang mang tên miền {tm_cam} của điểm {d2.get('so_lm') or khac}: {d2.get('ten', '')}, "
                    f"còn bạn đang cài {ten}. App CHƯA đổi gì trên cam. Kiểm lại IP WAN hoặc chọn đúng điểm.",
                    dung_diem=str(khac), dung_ten=str(d2.get("ten", "")))
    if not dom:
        return dung("ddns", f"{ten} chưa có tên miền trong dự án → nạp tên miền cho điểm rồi chạy lại. App chưa đổi gì trên cam.")
    if tm_cam == dom:
        log(f"   ✔ Cam đã mang đúng tên miền {dom} — giữ nguyên")
    elif tm_cam:
        return dung("ten_mien_khac", f"Cam đang dùng tên miền {tm_cam}, khác {dom} của điểm — app CHƯA ghi đè. "
                    "Nếu đúng là cam của điểm này thì đổi tên miền của điểm trong dự án cho khớp, hoặc xoá tên miền cũ trên cam rồi chạy lại.")
    else:
        try:
            tb = _dat_ddns(ip_wan, c0["port"], c0["nt"], c0["user"], cam_pw, dom, d.get("u", ""), d.get("p", ""))
        except Exception as e:
            return dung("ddns", f"Cam không nhận tên miền {dom}: {str(e)[:120]}")
        doc = C.ten_mien_tren_cam(c0["nt"], ip_wan, c0["port"], c0["user"], cam_pw)
        if c0["nt"] in ("unv", "oryza") and doc != dom:      # hai hãng app đọc lại được: đọc lại không khớp thì chưa tính là xong
            return dung("ddns", f"Đã gửi tên miền {dom} lên cam nhưng đọc lại cam đang ghi «{doc or 'trống'}» → chưa tính là xong.")
        log(f"   ✔ Đã nhập tên miền {dom} lên cam cổng {c0['port']}" + (" (đọc lại từ cam: khớp)" if doc == dom else f" — {tb[:80]}"))
    log("✔ Bước 3/4 · Tên miền: xong")

    log("-- Bước 4/4 · Kiểm từ ngoài")
    dang = pg(dom)
    so_lan = max(1, cho_dns // 8)
    for i in range(so_lan):      # tên miền vừa nhập cần thời gian mới về đúng IP — không kết luận sớm
        if dang == ip_wan:
            break
        if i % 4 == 0:
            log(f"   tên miền {dom} đang trỏ {dang or 'chưa có'} — chờ về {ip_wan} (còn khoảng {(so_lan - i) * 8} giây)")
        _ngu(8)
        dang = pg(dom)
    kq["dns"] = dang == ip_wan
    for c in vao:
        web = T.cham(ip_wan, c["port"], 4) == "mo"
        hinh = _hinh_len(ip_wan, cua["rtsp"], c["user"], cam_pw) if cua["rtsp"] else 0
        kq["cam"].append({"port": c["port"], "nt": c["nt"], "web": web, "hinh": hinh})
        log(f"   {'✔' if web and hinh else '⚠'} Cam cổng {c['port']}: web {'vào được' if web else 'KHÔNG vào được'} · "
            + (f"hình lên ở cổng {hinh}" if hinh else ("hình CHƯA lên (cổng xem hình mở nhưng cam chưa trả hình)" if cua["rtsp"] else "CHƯA có cổng xem hình mở ra ngoài")))
    if not kq["dns"]:
        return dung("dns", f"Tên miền {dom} đang trỏ {dang or 'chưa có'}, chưa về {ip_wan} sau {cho_dns} giây → chưa tính là xong. "
                    "Cam đã nhận tên miền; chờ thêm vài phút rồi bấm Kiểm tra từ xa điểm này. Nếu vẫn sai: user/mật khẩu DDNS của điểm sai hoặc tên miền đang nằm trên thiết bị khác.")
    thieu = [c for c in kq["cam"] if not (c["web"] and c["hinh"])]
    if thieu:
        return dung("hinh", f"Tên miền đã về đúng {ip_wan} nhưng {len(thieu)} cam chưa xem được hình từ ngoài "
                    + ("(modem chưa mở cổng xem hình RTSP ra ngoài)." if not cua["rtsp"] else "(cổng xem hình mở nhưng cam chưa trả hình).")
                    + " Phần tên miền đã xong; phần hình cần mở cổng trên modem.")
    kq["dat"] = True
    kq["cau"] = f"{ten}: tên miền {dom} đã về {ip_wan}, {len(kq['cam'])} cam vào được web và xem được hình từ ngoài."
    log(f"✔ Bước 4/4 · ĐẠT — {kq['cau']}")
    return kq
