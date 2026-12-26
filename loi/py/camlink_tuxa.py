"""Kiểm tra từ xa cả dự án theo 5 tầng + sửa từ xa.
Tầng: 1 tên miền · 2 IP trỏ về · 3 đường truyền điểm · 4 port từng cam · 5 hình ảnh.
Chỉ ĐỌC, trừ khi người dùng bấm nút Sửa."""
import errno, ipaddress, json, os, re, socket, time
import threading
from concurrent.futures import ThreadPoolExecutor
import camlink_dt as C
import camlink_oryza

PORT_QUET = ([80, 81, 82, 85, 88, 443, 4431, 4433, 7547, 8888, 9000, 10080] + list(range(8000, 8011)) + list(range(8080, 8110)))  # cổng web cam/modem hay dùng
RTSP_CHUNG = [554, 5541, 5542, 5543]

XANH, VANG, DO = "xanh", "vang", "do"


TEN_CHAM = {"mo": "MỞ (có thiết bị trả lời)", "tu_choi": "BỊ TỪ CHỐI (modem trả lời nhưng không có gì ở port này)",
            "im_lang": "KHÔNG TRẢ LỜI"}


def cham_tg(host, port, cho=4):
    t0 = time.time()
    r = cham(host, port, cho)
    return r, int((time.time() - t0) * 1000)


_GIOI_HAN = threading.BoundedSemaphore(24)   # tối đa 24 kết nối TCP cùng lúc trên toàn app (4G/NAT nhà mạng rớt SYN khi dồn quá nhiều)
MOC_MANG = [("1.1.1.1", 443), ("8.8.8.8", 443), ("1.0.0.1", 443)]


def cham(host, port, cho=4):
    """'mo' | 'tu_choi' (máy có trả lời nhưng không có gì ở port) | 'im_lang' (không trả lời)."""
    with _GIOI_HAN:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(cho)
        try:
            s.connect((host, port))
            return "mo"
        except ConnectionRefusedError:
            return "tu_choi"
        except OSError as e:
            return "tu_choi" if getattr(e, "errno", None) in (errno.ECONNREFUSED,) else "im_lang"
        finally:
            s.close()


def _la_tu_choi_mk(e):
    """Chỉ coi là SAI user/pass khi cam trả lời rõ là từ chối đăng nhập (401/400 kèm NotAuthorized…), không phải hết giờ/đứt kết nối."""
    t = str(e or "")
    return t.startswith("ONVIF 4") or any(k in t.lower() for k in ("notauthorized", "not authorized", "unauthorized", "authority failure", "authentication"))


def luong_phu(dom, http, rtsp, cu, cp):
    """Lấy đường dẫn LUỒNG PHỤ của một cam (2 lệnh ONVIF nhỏ, ~5 KB) — dùng cho màn giám sát khi lịch sử chưa có."""
    ov = C.Onvif(dom, http, cu, cp)
    ov.co()
    um = ov.url_media()
    ds = ov.ds_profile(um)
    return ov.luong_video(um, ds[1], rtsp) if len(ds) > 1 else ""


def mang_dien_thoai_ok(cho=4):
    """Điện thoại có ra được Internet không (đo trên chính đường mạng app đang dùng)."""
    if os.environ.get("CAMLINK_THU_NOI_BO"):
        return True
    return any(cham(h, pt, cho) == "mo" for h, pt in MOC_MANG)


def _ip_noi_bo(ip):
    if os.environ.get("CAMLINK_THU_NOI_BO"):
        return False
    a = ipaddress.ip_address(ip)
    return a.is_private or a in ipaddress.ip_network("100.64.0.0/10")


def _ket(cam, muc, nguyen_nhan, viec, sua=None, nhan=""):
    cam.update(muc=muc, nguyen_nhan=nguyen_nhan, viec=viec, sua=sua or [], nhan=nhan)
    return cam


# ------------------------------------------------------------------ 2.8: ĐƯỜNG DỰ PHÒNG BẰNG IP khi tên miền hỏng
# Tên miền chỉ là nhãn; IP nhà mạng đổi được. Khi tên miền không dẫn tới điểm, thử các IP công cộng GẦN NHẤT từng thấy điểm còn sống
# (theo dõi → lịch sử các lần kiểm → IP lúc cài). CHỈ tin khi cam ở IP đó có MAC trùng cam của chính điểm này —
# vì IP cũ có thể đã cấp cho điểm khác cùng dự án (cùng port, cùng mật khẩu).
HONG_TEN_MIEN = ("TÊN MIỀN KHÔNG HOẠT ĐỘNG", "TÊN MIỀN TRỎ IP NỘI BỘ", "MẤT ĐIỆN / MẤT MẠNG CẢ ĐIỂM", "KHÔNG CAM NÀO TRẢ LỜI (IP còn sống)")
_DP = {}      # stt → {"mac": {MAC cam của điểm}, "ip": [IP từng thấy, mới nhất trước]} — nạp ở đầu mỗi lần kiểm dự án


def gom_du_phong(da):
    out = {}
    vet, hs = da.get("vet", {}), da.get("ho_so", {})
    td = {}
    try:
        import camlink_theodoi as TD
        for m in TD.ds():
            if m.get("domain") and (m.get("ip_cuoi_len") or m.get("ip_dau")):
                td.setdefault(str(m["domain"]).lower(), m.get("ip_cuoi_len") or m.get("ip_dau"))
    except Exception:
        pass
    for stt, d in da.get("diem", {}).items():
        v, h = vet.get(str(stt), {}), hs.get(str(stt), {})
        mac = {str(x).upper() for x in v.get("mac", []) if x} | {str(c.get("mac", "")).upper() for c in h.get("cam", []) if c.get("mac")}
        ip = []
        for x in [td.get(str(d.get("domain") or "").lower())] + [i.get("ip") for i in reversed(v.get("ip", []))] + [h.get("wan")]:
            if x and x not in ip and not _ip_noi_bo(x):
                ip.append(x)
        out[str(stt)] = {"mac": mac, "ip": ip[:4], "web_modem": int(h.get("web_modem") or 0)}
    return out


def nhap_ddns_qua(host, http, cu, cp, dom, u, p):
    """Nhập lại DDNS lên cam, đi vào cam qua `host` (tên miền, hoặc IP dự phòng khi tên miền hỏng). Trả (ok, thông báo)."""
    try:
        if camlink_oryza.la_oryza(host, http):
            return True, camlink_oryza.dat_ddns(host, http, cu, cp, dom, u, p)
        nt = C.nen_tang(host, http)
        if nt == "isapi":
            C.ddns_isapi(host, http, cu, cp, dom, u, p)
            return True, "DDNS đã nhập lại"
        if nt == "dahua":
            C.ddns_dahua(host, http, cu, cp, dom, u, p)
            return True, "DDNS đã nhập lại"
        return False, "hãng cam này chưa có lệnh nhập DDNS từ xa (cần thu mẫu thiết bị)"
    except Exception as e:
        return False, f"nhập DDNS lỗi: {str(e)[:100]}"


def _thu_ip_du_phong(kq, d, cd):
    dp = _DP.get(str(kq["stt"])) or {}
    if kq.get("tong") not in HONG_TEN_MIEN or not dp.get("mac"):
        return kq
    cd = C.cd_diem(d, cd)
    cu, cp = cd.get("cam_user", "admin"), cd.get("cam_pw", "")
    dom = d["domain"]
    cams = kq["cam"]
    for ip in [x for x in dp.get("ip", []) if x != kq.get("ip")]:
        cong = [c["http"] for c in cams]
        with ThreadPoolExecutor(8) as ex:
            ket = dict(zip(cong, ex.map(lambda x: cham_tg(ip, x), cong)))
        dung = []
        for c in cams:
            if ket[c["http"]][0] != "mo":
                continue
            mac = ser = ""
            try:
                ov = C.Onvif(ip, c["http"], cu, cp)
                if ov.co():
                    mac = ov.token_mang()[1] or ""
                    try:
                        ser = ov.thong_tin().get("serial", "") or ""
                    except Exception:
                        pass
            except Exception:
                pass
            khop = next((x for x in (mac, ser) if x and x.upper() in dp["mac"]), "")      # hồ sơ lưu MAC hoặc số serial
            if khop:
                dung.append((c, khop))
        if not dung:
            continue
        dau = min(c["http"] for c, _ in dung)
        for c, mac in dung:
            c.update(web=f"http://{ip}:{c['http']}", live=f"rtsp://{cu}:{cp}@{ip}:{c['rtsp']}/", qua_ip=ip)
            _ket(c, VANG, f"Cam vẫn chạy ở IP {ip} (đã đối chiếu MAC/serial {mac}) nhưng tên miền {dom} không dẫn tới điểm → IOC không xem được",
                 [f"Tạm xem cam qua http://{ip}:{c['http']} (IP nhà mạng có thể đổi tiếp).",
                  "Bấm Sửa từ xa: app vào cam qua IP này và nhập lại DDNS để tên miền chạy lại."],
                 ["nhap_lai_ddns"] if c["http"] == dau else [], "Tên miền hỏng — cam còn sống qua IP")
        kq["du_phong"] = {"ip": ip, "http": dau, "cam": [c["http"] for c, _ in dung], "ip_ten_mien": kq.get("ip", "")}
        if dp.get("web_modem") and cham_tg(ip, dp["web_modem"])[0] == "mo":
            kq["web_modem"] = C.link_modem(ip, dp["web_modem"])
        kq["muc"] = DO if any(c["muc"] == DO for c in cams) else VANG
        kq["tong"] = f"TÊN MIỀN HỎNG — {len(dung)}/{len(cams)} cam còn sống qua IP dự phòng"
        kq["viec"] = [f"Điểm vẫn chạy ở IP {ip} (MAC cam trùng hồ sơ điểm). Tên miền {dom} "
                      + (f"đang trỏ {kq['ip']}" if kq.get("ip") else "không phân giải được") + " → DDNS không cập nhật.",
                      "Bấm Sửa từ xa (hoặc kiểm tra có tự sửa): app vào cam qua IP dự phòng và nhập lại DDNS.",
                      "IP nhà mạng có thể đổi tiếp — xử lý sớm khi IP này còn đúng."]
        return _xong(kq)
    return kq


def kiem_diem(stt, d, cd, anh_dir, ma, ho_so=None):
    d = {k: v for k, v in d.items() if k != "_host"}
    kq = _kiem_diem_goc(stt, d, cd, anh_dir, ma, ho_so)
    try:
        return _thu_ip_du_phong(kq, d, cd)
    except Exception:
        return kq


_CAP_DU = {}      # {điểm: số cam theo sổ cấp IP} của dự án đang kiểm — sổ này lưu ngay lúc cấp nên còn đúng cả khi lượt cài bị tắt giữa chừng


def nguoi_chot_so(d):
    """Người dùng đã tự chốt số cam của điểm (khác với số app tự đếm lúc cài)."""
    return bool(d.get("so_tay")) or any(str(h.get("ly_do", "")).startswith("Người dùng xác nhận") for h in d.get("hieu_chinh") or [])


def so_diem(p):
    """Số điểm ĐƯA RA CHO NGƯỜI DÙNG: số ghim LiteMark (so_hien); dự án theo file thì là số trong file. 19/12: báo cáo ghi số nội bộ
    trong khi màn app và LiteMark ghi số ghim → anh Huan tra "điểm 3" ra hai điểm khác nhau, tưởng app đổ sai tên miền."""
    return str(p.get("so_hien") or p.get("so_lm") or p.get("stt") or "")


def xep_so(ds, khoa=so_diem):
    """Xếp theo số điểm người dùng thấy (số trước, chữ sau)."""
    def k(x):
        v = khoa(x)
        return (0, int(v), "") if str(v).isdigit() else (1, 0, str(v))
    return sorted(ds, key=k)


def so_chot(d):
    """Số cam NGƯỜI DÙNG đã chốt cho điểm (None nếu chưa chốt). 18/12 TT36: nhập 2 rồi lượt cài tự nâng lên 3 → lần chốt gần nhất của người dùng
    thắng mọi số app tự đếm sau đó. Một nguồn cho Trang chủ, Kiểm tra từ xa, Giám sát."""
    if not nguoi_chot_so(d):
        return None
    for h in reversed(d.get("hieu_chinh") or []):
        if str(h.get("ly_do", "")).startswith("Người dùng xác nhận"):
            try:
                return max(1, int(h.get("moi")))
            except (TypeError, ValueError):
                break
    return max(1, int(d.get("so_thuc") or d.get("so") or 0))


def cam_theo_so_cap(da, k):
    """Số cam cao nhất app từng cấp IP ở điểm này (cam 1 → 1, cam 2 → 2…)."""
    return max([int(r.get("so") or 0) + 1 for r in ((da.get("cap_ip") or {}).get(str(k)) or {}).values()] or [0])


def so_cam_biet(d, ho_so=None, cap=0):
    """17/12 điểm 42: hồ sơ lượt cài dở ghi 1 cam từng ĐÈ số 2 của LiteMark → app báo 1/1 đạt. Số app tự đếm chỉ được nâng lên, không được hạ xuống;
    chỉ người dùng chốt tay mới hạ được. Trả (số cam, nguồn)."""
    if nguoi_chot_so(d):
        return min(so_chot(d), len(C.HTTP)), "số cam thực tế đã sửa trong app"
    cam = (ho_so or {}).get("cam") or []
    ds = [(int(d.get("so") or 0), "số cam theo file khảo sát (Camera + Camera BS)"), (int(d.get("so_thuc") or 0), "số cam đếm thực tế lúc cài"),
          (max([len(cam)] + [int(c.get("so") or 0) for c in cam]), "số cam tìm thấy lúc cài"), (int(cap or 0), "số cam app đã cấp IP lúc cài")]
    n, nguon = max(ds, key=lambda x: x[0])
    return min(max(1, n), len(C.HTTP)), nguon


def _kiem_diem_goc(stt, d, cd, anh_dir, ma, ho_so=None):
    dom = d["domain"]
    cd = C.cd_diem(d, cd)      # user/pass nhập riêng cho điểm được ưu tiên
    cu, cp = cd.get("cam_user", "admin"), cd.get("cam_pw", "")
    so_file = max(int(d.get("so") or 0), 1)
    so, nguon_so = so_cam_biet(d, ho_so, _CAP_DU.get(str(stt), 0))
    luc = time.strftime("%H:%M:%S %d/%m/%Y")
    kq = {"stt": stt, "so_hien": str(d.get("so_lm") or stt), "ten": d["ten"], "domain": dom, "noip_user": d.get("u", ""), "noip_pass": d.get("p", ""),
          "ip": "", "tong": "", "muc": XANH, "viec": [], "web_modem": "", "cam": [], "luc": luc,
          "so": so, "so_file": so_file, "nguon_so": nguon_so}
    cams = [{"so": i + 1, "http": C.HTTP[i], "rtsp": C.RTSP[i], "web": f"http://{dom}:{C.HTTP[i]}",
             "live": f"rtsp://{cu}:{cp}@{dom}:{C.RTSP[i]}/", "user": cu, "pass": cp, "anh": "", "hang": "", "model": "",
             "t_http": "", "t_rtsp": "", "ms_http": 0, "ms_rtsp": 0, "onvif": "", "bang_chung": []} for i in range(so)]
    kq["cam"] = cams

    def ca_diem(muc, tong, nguyen, viec, sua=None):
        kq.update(muc=muc, tong=tong, viec=viec)
        for c in cams:
            _ket(c, muc, nguyen, viec, sua, nhan=tong)
        return _xong(kq)

    # Tầng 1 — tên miền
    try:
        ip = socket.gethostbyname(dom)
    except OSError:
        return ca_diem(DO, "TÊN MIỀN KHÔNG HOẠT ĐỘNG", f"{dom} không phân giải được",
                       ["Đăng nhập noip.com bằng tài khoản No-IP của điểm (bấm cam để xem user/pass) → kiểm tra tên miền còn không, bấm Confirm gia hạn (gói miễn phí hết hạn sau 30 ngày nếu không xác nhận).",
                        "Nếu tên miền còn: kiểm tra điện thoại có Internet rồi kiểm tra lại."])
    kq["ip"] = ip
    # Tầng 2 — IP trỏ về
    if _ip_noi_bo(ip):
        return ca_diem(DO, "TÊN MIỀN TRỎ IP NỘI BỘ", f"{dom} → {ip} (IP nội bộ, Internet không vào được)",
                       ["DDNS trên cam 1 đang gửi sai IP: ra điểm chạy lại CamLink để nhập lại DDNS.",
                        "Nếu IP dạng 100.64–100.127.x.x: nhà mạng đang cấp IP nội bộ (CGNAT) → gọi VNPT 18001166 xin IP public cho đường truyền.",
                        "Nhà mạng không cấp IP public: lắp router có VPN dự phòng tại điểm (khoảng 0,5–1,5 triệu) để vẫn xem và sửa từ xa được."])

    # Tầng 3 — QUÉT chính tên miền: tìm mọi cam thật đang gắn sau tên miền (không tin số cam trong file)
    rtsp_du_kien = [c["rtsp"] for c in cams]
    cong = sorted(set(PORT_QUET) | {c["http"] for c in cams} | set(rtsp_du_kien))
    if os.environ.get("CAMLINK_QUET_CU"):
        with ThreadPoolExecutor(16) as ex:
            ket = dict(zip(cong, ex.map(lambda x: cham_tg(dom, x), cong)))
    else:
        # 2.17.1: chạm TRƯỚC các cổng chắc có (cam, video, quản trị modem) với thời gian chờ đủ; cả loạt đều im lặng thì điểm gần như chắc
        # mất điện / mất mạng → các cổng còn lại chỉ chờ ngắn (cổng mở trên 4G trả lời dưới 1 giây), không giữ van kết nối 4 giây/cổng
        _wm = int((ho_so or {}).get("web_modem") or 0)
        uu = [x for x in cong if x in {c["http"] for c in cams} | set(rtsp_du_kien) | {80, 443, 8080, _wm}]
        con = [x for x in cong if x not in uu]
        with ThreadPoolExecutor(16) as ex:
            ket = dict(zip(uu, ex.map(lambda x: cham_tg(dom, x), uu)))
            cho_con = 1.0 if all(r[0] == "im_lang" for r in ket.values()) else 4
            ket.update(zip(con, ex.map(lambda x: cham_tg(dom, x, cho_con), con)))
    mo = [x for x in cong if ket[x][0] == "mo" and x not in rtsp_du_kien and x not in RTSP_CHUNG]
    def _la_cam(x):
        return C.Onvif(dom, x, cu, cp).co() or camlink_oryza.la_oryza(dom, x, 4)
    with ThreadPoolExecutor(min(8, len(mo) or 1)) as _ex:      # phân loại cam/web SONG SONG (trước đây co() từng port nối tiếp)
        la = dict(zip(mo, _ex.map(_la_cam, mo)))
    cam_port = [x for x in mo if la[x]]
    https_cam = set((ho_so or {}).get("https") or []) | ({443, 4431} if 4431 in mo else set())      # 2.32.1: 443, 4431… là trang HTTPS của cam, không phải trang modem
    web_khac = [x for x in mo if not la[x] and x not in https_cam]
    if web_khac:
        x = web_khac[0]
        kq["web_modem"] = C.link_modem(dom, x)
    wm = int((ho_so or {}).get("web_modem") or 0)      # port quản trị modem app đã mở lúc cài
    if not wm and C.PORT_GW in web_khac:      # 2.32.1: điểm cài tay, thợ tự thêm luật GW 4433 → app dùng luôn cửa này
        wm = kq["cua_modem"] = C.PORT_GW
    if wm and wm in web_khac:
        kq["web_modem"] = C.link_modem(dom, wm)
    kq["quet"] = {"cam_port": cam_port, "web_khac": web_khac, "so_quet": len(cam_port)}
    kq["so_quet"] = len(cam_port)
    song = any(r[0] != "im_lang" for r in ket.values())
    if not song:
        viec = ["Gọi người tại điểm kiểm tra đèn nguồn tủ điện và modem.",
                "Modem sáng đèn LOS đỏ → gọi VNPT 18001166 báo đứt cáp quang.",
                "Chỉ cử thợ ra khi 2 bước trên không xử lý được."]
        if ho_so and ho_so.get("wan") and ho_so["wan"] != ip:
            viec.insert(0, f"Lưu ý: tên miền đang trỏ {ip}, lúc cài là {ho_so['wan']} → có thể cam 1 mất nguồn nên DDNS không cập nhật IP mới.")
        for c in cams:
            c["t_http"], c["ms_http"] = ket[c["http"]]
            c["t_rtsp"], c["ms_rtsp"] = ket[c["rtsp"]]
        return ca_diem(DO, "MẤT ĐIỆN / MẤT MẠNG CẢ ĐIỂM",
                       f"quét {len(cong)} port trên {dom}: modem và mọi cam đều không trả lời", viec)

    if cam_port == [] and all(ket[c["http"]][0] == "im_lang" for c in cams):
        viec = ["(a) Cả cam/switch tại điểm mất nguồn hoặc đứt dây sau modem → nhờ người tại điểm kiểm tra tủ nguồn.",
                f"(b) Tên miền đang trỏ IP CŨ {ip}: cam 1 (giữ DDNS) mất nguồn nên không cập nhật, IP này đã cấp cho thuê bao khác → đối chiếu với nhà mạng xem đường truyền điểm còn online không.",
                "Nhà mạng xác nhận đường truyền mất → là (b): xử lý điện/cáp tại điểm; khi lên lại tên miền tự đúng."]
        for c in cams:
            c["t_http"], c["ms_http"] = ket[c["http"]]
            c["t_rtsp"], c["ms_rtsp"] = ket[c["rtsp"]]
        if ho_so and ho_so.get("wan") and ho_so["wan"] != ip:
            viec.insert(0, f"Lúc cài IP WAN là {ho_so['wan']}, nay tên miền trỏ {ip} → nghiêng về (b).")
        kq["quet"]["ip_song"] = [x for x in cong if ket[x][0] != "im_lang"]
        cua_song = bool(wm) and ket.get(wm, ("",))[0] == "mo"      # cửa vào modem còn thông → app soát và mở lại luật trên modem được
        if cua_song:
            viec.insert(0, "Cửa vào modem từ xa còn thông → bấm Sửa từ xa: app vào modem soát và mở lại các luật mở port của cam (modem mất / sai cấu hình là sửa được ngay).")
        return ca_diem(DO, "KHÔNG CAM NÀO TRẢ LỜI (IP còn sống)",
                       f"IP {ip} có trả lời ở port {', '.join(map(str, kq['quet']['ip_song']))} nhưng mọi port cam đều im lặng", viec, ["them_nat"] if cua_song else None)

    # cam phát hiện thêm ở port không có trong cấu hình
    du_kien = {c["http"] for c in cams}
    # 2.33.5 (điểm 42 TT12): điểm ghi 1 cam, 8080 im mà 8081 có cam → 8081 là cổng của CAM 2, không phải "cam 1 đổi cổng".
    # Giữ đúng số cam theo cổng và nói rõ cam nào chưa thông; người dùng đã tự chốt số cam thì theo người dùng
    chot = nguoi_chot_so(d)
    luu = {int(c.get("so") or 0) for c in (ho_so or {}).get("cam") or []}
    len_so = [C.HTTP.index(x) + 1 for x in cam_port if x in C.HTTP]
    if luu and len_so and not chot:      # 17/12: lượt cài dở chưa lưu cam này → là "chưa cài / chưa mở cổng xong", không phải cam từng chạy rồi hỏng
        for c in cams:
            if c["so"] not in luu and c["http"] not in cam_port:
                c["chua_thong"] = len_so[0]
    if len(cam_port) <= so and not chot:
        for x in cam_port:
            n = C.HTTP.index(x) + 1 if x in C.HTTP else 0
            if x in du_kien or n <= so:
                continue
            cams.append({"so": n, "http": x, "rtsp": C.RTSP[n - 1], "web": f"http://{dom}:{x}", "live": f"rtsp://{cu}:{cp}@{dom}:{C.RTSP[n - 1]}/",
                         "user": cu, "pass": cp, "anh": "", "hang": "", "model": "", "t_http": "", "t_rtsp": "",
                         "ms_http": 0, "ms_rtsp": 0, "onvif": "", "bang_chung": []})
            du_kien.add(x)
            for c in cams:
                if c["so"] < n and c["http"] not in cam_port:
                    c["chua_thong"] = n
    for x in cam_port:
        if x not in du_kien:
            cams.append({"so": len(cams) + 1, "http": x, "rtsp": 0, "web": f"http://{dom}:{x}", "live": "",
                         "user": cu, "pass": cp, "anh": "", "hang": "", "model": "", "t_http": "", "t_rtsp": "",
                         "ms_http": 0, "ms_rtsp": 0, "onvif": "", "bang_chung": [], "them": True})
    ghi_quet = (f"Quét {dom}: thấy {len(cam_port)} cam (port {', '.join(map(str, cam_port)) or 'không có'})"
                f"; cấu hình {so} cam ({nguon_so})")

    # Tầng 4–5 — từng cam, chạy SONG SONG (mỗi cam ~8–10 lượt hỏi cam nối nhau; nối tiếp từng cam là chỗ chậm nhất của quét)
    def _mot_cam(c):
        c["t_http"], c["ms_http"] = ket.get(c["http"], cham_tg(dom, c["http"]))
        if c["http"] not in cam_port:
            c["khong_thay"] = True   # vị trí file ghi có cam nhưng quét tên miền không thấy
            if c.get("chua_thong"):
                m = C.HTTP[c["chua_thong"] - 1]
                cua = [x for x in (wm, C.PORT_GW, C.PORT_WEB_MODEM) if x and x in web_khac]
                _ket(c, VANG, f"Cổng {m} đang có cam {c['chua_thong']}, còn cổng {c['http']} của cam {c['so']} " +
                     ("bị modem từ chối: modem chưa có luật mở cổng này" if c["t_http"] == "tu_choi" else "không trả lời: modem chưa mở cổng này hoặc cam chưa cài xong"),
                     [f"Trang modem đang mở ở cổng {cua[0]}: " + ("bấm Sửa từ xa, app vào modem thêm luật cho cam này. Không được thì " if wm and wm in web_khac else "") + f"vào Cài từ xa, nhập {dom}, bấm Làm lượt hỗ trợ riêng, bấm Mở thêm cam qua modem rồi chọn cam còn thiếu." if cua else
                      "Từ ngoài không thấy trang modem nên chưa sửa từ xa được: đứng tại điểm bấm Cài điểm này, app giữ cam đã chạy và làm cam còn thiếu."],
                     ["them_nat"] if wm and wm in web_khac else [], f"Cổng {c['http']} chưa thông")
                c["t_rtsp"], c["ms_rtsp"] = ket.get(c["rtsp"], ("im_lang", 0))
                return
            goi_y = [f"Thực tế quét {dom} thấy {len(cam_port)} cam, file ghi {so_file} cam."]
            if c["t_http"] == "tu_choi":
                _ket(c, VANG, f"Modem có mạng nhưng từ chối port {c['http']} → chưa có luật mở port (NAT) cho cam {c['so']}, hoặc không có cam {c['so']}",
                     goi_y + [f"Bấm Sửa từ xa để thêm luật NAT {c['http']}/{c['rtsp']} → 192.168.1.{C.IP_TU + c['so'] - 1} (cần vào được web modem).",
                              "Không vào được web modem: ra điểm chạy lại CamLink."], ["them_nat"], "Không thấy cam / thiếu NAT")
            elif c["t_http"] == "im_lang":
                tung = (ho_so or {}).get("cam") and any(str(x.get("so")) == str(c["so"]) for x in ho_so["cam"])
                c["tung_thay"] = bool(tung)   # sẽ bổ sung từ lịch sử kiểm ở kiem_du_an
                _ket(c, DO, f"IP của điểm còn trả lời nhưng port {c['http']} (cam {c['so']}) KHÔNG trả lời → cam mất nguồn/lỏng dây/đổi IP, "
                            f"HOẶC modem chưa mở port này (modem VNPT không báo từ chối nên từ ngoài không phân biệt được)",
                     goi_y + ([f"Bấm Sửa từ xa: app vào modem soát luật mở port {c['http']}/{c['rtsp']} — mất thì mở lại; luật đúng thì là cam {c['so']} mất nguồn / lỏng dây."] if wm else [])
                     + [f"Gọi người tại điểm kiểm tra đèn nguồn cam {c['so']} và dây mạng/PoE.",
                        "Nếu cam vẫn sáng: kiểm tra luật mở port trên modem, hoặc cam bị reset IP → ra điểm chạy lại CamLink."]
                     + ([] if wm else ["Có web modem: bấm Sửa từ xa để khởi động lại modem."]), ["them_nat"] if wm else ["khoi_dong_modem"], "Cam không trả lời")
            else:
                _ket(c, VANG, f"Port {c['http']} mở nhưng không phải cam trả lời (ONVIF tắt hoặc cam treo)",
                     [f"Mở web {c['web']} xem có vào được không.", "Bấm Sửa từ xa để khởi động lại modem; còn lỗi thì ra điểm khởi động lại cam."],
                     ["khoi_dong_modem"], "Port mở nhưng cam không trả lời")
            if c["rtsp"]:
                c["t_rtsp"], c["ms_rtsp"] = ket.get(c["rtsp"], ("im_lang", 0))
            return
        ov = C.Onvif(dom, c["http"], cu, cp)
        c["onvif"] = "trả lời (chưa đăng nhập)"
        tt, loi_dn = None, None
        for _lan in range(2):      # cam bận (đang phát video) hay trả lời chậm/lệch giờ → thử lại 1 lần trước khi kết luận
            try:
                ov.co()            # lấy giờ cam để mã hoá mật khẩu đúng; lần đầu hỏng giờ thì lần 2 lấy lại
                tt = ov.thong_tin()
                break
            except Exception as e:
                loi_dn = e
                time.sleep(2)
        if tt is None and not _la_tu_choi_mk(loi_dn):
            c["onvif"] = f"trả lời chậm/lỗi ({str(loi_dn)[:60]})"
            _ket(c, VANG, "Cam có mạng nhưng trả lời chậm (bận hoặc mạng yếu) — CHƯA kết luận sai user/pass",
                 ["Mở xem trực tiếp: có hình là cam vẫn tốt.", "Kiểm tra lại sau vài phút."], nhan="Cam trả lời chậm")
            return
        try:
            if tt is None:
                raise loi_dn
            c["hang"], c["model"], c["serial"] = tt.get("hang", ""), tt.get("model", ""), tt.get("serial", "")
            try:
                c["mac"] = ov.token_mang()[1]
            except Exception:
                c["mac"] = ""
            c["onvif"] = "đăng nhập được"
            doc_cau_hinh(c, ov, dom, d, cu, cp, ho_so, c["http"] == min(cam_port))
        except Exception:
            c["onvif"] = "trả lời nhưng TỪ CHỐI user/pass"
            _ket(c, VANG, "Cam có mạng nhưng user/pass cam lưu trong app SAI",
                 ["Sửa user/pass cam ở nút \"User / pass cam và modem\" rồi kiểm tra lại.",
                  "Nếu pass đúng mà vẫn báo: có người đã đổi pass cam → hỏi đơn vị quản lý."], nhan="Sai user/pass cam")
            return
        try:
            um = ov.url_media()
            tk = ov.profile_dau(um)
            jpg = ov.anh_chup(um, tk)
            f = os.path.join(anh_dir, f"tuxa_{ma}_{stt}_p{c['http']}.jpg")
            with open(f, "wb") as fh:
                fh.write(jpg)
            c["anh"] = f
            c["anh_url"] = getattr(ov, "anh_url", "")
        except Exception as e:
            _ket(c, VANG, f"Cam trả lời nhưng không ra hình ({str(e)[:60]}) → cam treo",
                 ["Bấm Sửa từ xa để khởi động lại cam, chờ 2 phút rồi kiểm tra lại."], ["khoi_dong_cam"], "Cam treo")
            return
        # cổng video THẬT của cam (đọc từ cam), không đoán theo quy ước
        rtsp_cam = 0
        try:
            rtsp_cam = ov.doc_port().get("RTSP") or 0
        except Exception:
            pass
        if not c["rtsp"]:
            c["rtsp"] = rtsp_cam or 554
        try:
            c["live"] = ov.luong_video(um, tk, c["rtsp"])
        except Exception:
            c["live"] = f"rtsp://{cu}:{cp}@{dom}:{c['rtsp']}/"
        # luồng PHỤ cho điện thoại xem (nhẹ hơn 6–8 lần, không tranh băng thông với IOC); không có thì xem luồng chính
        c["live_phu"] = ""
        if len(getattr(ov, "profiles", [])) > 1:
            try:
                c["live_phu"] = ov.luong_video(um, ov.profiles[1], c["rtsp"])
            except Exception:
                pass
        c["t_rtsp"], c["ms_rtsp"] = ket[c["rtsp"]] if c["rtsp"] in ket else cham_tg(dom, c["rtsp"])
        if c["t_rtsp"] == "mo" and c.get("live"):
            try:
                duong = re.sub(r"^rtsp://[^/]*", "", c["live"]) or "/"
                c["rtsp_ma"], c["codec"], c["rtsp_ghi"] = rtsp_describe(dom, c["rtsp"], duong, cu, cp)
            except Exception:
                pass
        if c["t_rtsp"] != "mo":
            if rtsp_cam and rtsp_cam != c["rtsp"]:
                _ket(c, VANG, f"Có hình nhưng cam đang dùng RTSP {rtsp_cam} thay vì {c['rtsp']} → IOC không xem được video",
                     [f"Bấm Sửa từ xa để đặt lại RTSP {c['rtsp']} cho cam."], ["dat_port_rtsp"], "Cam đổi port RTSP")
            else:
                _ket(c, VANG, f"Có hình nhưng port RTSP {c['rtsp']} chưa mở trên modem → IOC không xem được video",
                     [f"Bấm Sửa từ xa để thêm luật NAT {c['rtsp']} (cần vào được web modem)."], ["them_nat"], "Thiếu NAT RTSP")
            return
        if c.get("them"):
            if int(c["http"]) in [int(x) for x in (d.get("da_xoa_port") or [])]:      # 25/12 (anh Huan): cam ở port TỪNG bị xóa nay trả lời → xóa nhầm, cho thêm lại, không mất luôn
                _ket(c, VANG, f"Cam ở port {c['http']} ĐANG TRẢ LỜI nhưng trước đó đã đánh dấu 'không có cam này' — có thể XÓA NHẦM.",
                     ["Nếu đúng là cam của điểm này: bấm '✚ Thêm lại cam này' để khôi phục số cam.",
                      "Nếu không phải cam của điểm: để nguyên, cam này không tính vào điểm."], [], "Có thể xóa nhầm — thêm lại được")
                c["hanh_dong"] = [{"id": "them_lai_cam", "ten": "✚ Thêm lại cam này (khôi phục)"}]
                return
            mac_hs = {x.get("mac", "").upper() for x in (ho_so or {}).get("cam", []) if x.get("mac")}
            cua_minh = bool(c.get("mac")) and c["mac"].upper() in mac_hs
            _ket(c, VANG, f"CAM LẠ: đang dùng tên miền {dom} ở port {c['http']} nhưng KHÔNG có trong hồ sơ điểm này"
                 + (f" ({c['hang']} {c['model']}, MAC {c.get('mac', '')})" if c.get("model") else "")
                 + (" — MAC trùng cam mình đã lắp (có thể bị đổi port)" if cua_minh else " — thiết bị không do mình lắp"),
                 ["Hệ thống có thêm thiết bị mà hồ sơ không có: hoặc đơn vị khác nâng cấp/lắp thêm không báo, hoặc có người biết pass modem/cam đã thêm hoặc can thiệp.",
                  "Xác minh với đơn vị quản lý điểm: ai lắp, khi nào. Nếu không ai nhận → đổi pass modem và pass cam cả điểm.",
                  "Nếu là cam hợp lệ: bổ sung vào file khảo sát để lần sau không báo lạ."], [], "CAM LẠ (ngoài hồ sơ)")
            return
        if c.get("loi_cau_hinh"):
            _ket(c, VANG, "Cam đang chạy (có hình) nhưng cấu hình trong cam chưa đúng: " + c["loi_cau_hinh"][0],
                 ["Cam đang chạy nên app KHÔNG tự sửa, chỉ báo cáo."] + c["loi_cau_hinh"] +
                 ["Muốn sửa: bấm nút Sửa từ xa bên dưới hoặc ra điểm chạy lại CamLink."],
                 (["nhap_lai_ddns"] if c.get("ddns_sai") else []) + (["khoi_phuc_mang"] if c.get("mang_sai") else []),
                 "Cấu hình trong cam chưa đúng")
            return
        _ket(c, XANH, "Xem được từ ngoài: có ảnh chụp qua tên miền, port web + video mở, cấu hình trong cam đúng", [], nhan="Đạt")
    # Cùng điểm: số cam quét được = số theo file, có vị trí "không thấy" và có "cam lạ" → cam ĐỔI PORT,
    # không phải cam lạ, cũng không phải cam mất
    _sl = 1 if os.environ.get("CAMLINK_TUAN_TU") else min(8, len(cams) or 1)      # CAMLINK_TUAN_TU=1: ép nối tiếp để bộ đo so sánh baseline
    with ThreadPoolExecutor(_sl) as ex:
        list(ex.map(_mot_cam, cams))
    cams.sort(key=lambda x: x["so"])
    thieu = [c for c in cams if c.get("khong_thay") and not c.get("chua_thong")]
    la = [c for c in cams if c.get("them")]
    if thieu and la and len(cam_port) == so:
        for ct, cl in zip(thieu, la):
            cl.pop("them", None)
            cl["doi_port"], cl["so"] = ct["http"], ct["so"]
            cl["nhan"] = "Đạt (cam đang ở port khác cấu hình)"
            if cl.get("anh"):
                cl["muc"] = XANH
            cl["nguyen_nhan"] = (f"Cam {ct['so']} đang chạy ở port {cl['http']} thay vì {ct['http']} như cấu hình "
                                 f"(đổi port hoặc file ghi sai) — vẫn xem được; IOC phải dùng đúng port {cl['http']}")
            cl["viec"] = [f"Xác nhận IOC đang dùng port {cl['http']} cho cam này; nếu IOC dùng {ct['http']}: bấm Sửa từ xa để đặt lại."]
            cl["sua"] = ["dat_port_http"]
            cams.remove(ct)
        cams.sort(key=lambda x: x["so"])
    hong = [c for c in cams if c["muc"] != XANH]
    kq["muc"] = DO if any(c["muc"] == DO for c in cams) else (VANG if hong else XANH)
    kq["tong"] = "ĐẠT" if not hong else f"{len(cams) - len(hong)}/{len(cams)} cam đạt"
    kq["ghi_quet"] = ghi_quet
    return _xong(kq)


def doc_cau_hinh(c, ov, dom, d, cu, cp, ho_so, cam_dau):
    """CHỈ ĐỌC cấu hình trong cam: gateway, DNS, giờ, và DDNS trên cam đầu tiên. Không ghi gì."""
    loi = []
    ch = {}
    gw, dns = ov.doc_gw_dns()
    ch["gateway"], ch["dns"] = gw or "(trống)", dns or "(trống)"
    gw_dung = (ho_so or {}).get("gw") or ""
    if not gw:
        loi.append("Gateway trong cam đang TRỐNG → cam không ra được Internet.")
        c["mang_sai"] = True
    elif gw_dung and gw != gw_dung:
        loi.append(f"Gateway trong cam là {gw}, lúc cài là {gw_dung}.")
        c["mang_sai"] = True
    if not dns:
        loi.append("DNS trong cam đang TRỐNG → cam không cập nhật được No-IP, tên miền sẽ trỏ IP cũ.")
        c["mang_sai"] = True
    c["gw_dung"] = gw_dung or gw
    lech = getattr(ov, "lech", None)
    if lech is not None:
        phut = int(abs(lech.total_seconds()) // 60)
        ch["gio_lech_phut"] = phut
        if phut >= 30:   # lệch vài phút: chỉ ghi vào bằng chứng, không tính là lỗi
            loi.append(f"Giờ của cam lệch {phut} phút → ảnh và dữ liệu lưu sai giờ.")
    if cam_dau:
        try:
            if camlink_oryza.la_oryza(dom, c["http"], 4):
                dd = camlink_oryza.doc_ddns_cam(dom, c["http"], cu, cp)
                ch["ddns"] = dd
                if not dd["bat"]:
                    loi.append("DDNS trong cam 1 đang TẮT → tên miền không tự cập nhật IP mới.")
                    c["ddns_sai"] = True
                elif dd["ten_mien"].lower() != dom.lower():
                    loi.append(f"DDNS trong cam 1 đang gửi IP cho tên miền {dd['ten_mien']}, KHÔNG phải {dom} → tên miền bị đổi/nhầm điểm.")
                    c["ddns_sai"] = True
                elif d.get("u") and dd["tai_khoan"] and dd["tai_khoan"] != d["u"]:
                    loi.append(f"DDNS trong cam 1 dùng tài khoản No-IP {dd['tai_khoan']}, file ghi {d['u']}.")
                    c["ddns_sai"] = True
            else:
                ch["ddns"] = "chưa đọc được DDNS với hãng cam này"
        except Exception as e:
            ch["ddns"] = f"không đọc được ({str(e)[:60]})"
    c["cau_hinh"] = ch
    c["loi_cau_hinh"] = loi


def rtsp_describe(host, port, path, user, pw, cho=6):
    """DESCRIBE RTSP (Basic/Digest) → (mã, codec, ghi chú). Chỉ đọc — bằng chứng luồng video thật."""
    import base64, hashlib
    url = f"rtsp://{host}:{port}{path or '/'}"

    def goi(hd):
        sk = socket.create_connection((host, port), cho)
        sk.settimeout(cho)
        try:
            sk.sendall((f"DESCRIBE {url} RTSP/1.0\r\nCSeq: 2\r\nAccept: application/sdp\r\n{hd}\r\n").encode())
            d = b""
            while b"\r\n\r\n" not in d:
                x = sk.recv(4096)
                if not x:
                    break
                d += x
            hdr, _, body = d.partition(b"\r\n\r\n")
            n = re.search(rb"Content-Length:\s*(\d+)", hdr, re.I)
            while n and len(body) < int(n.group(1)):
                x = sk.recv(4096)
                if not x:
                    break
                body += x
            return hdr.decode(errors="ignore"), body.decode(errors="ignore")
        finally:
            sk.close()
    try:
        h, b = goi("")
        m = re.match(r"RTSP/1\.\d (\d+)", h)
        ma = int(m.group(1)) if m else 0
        if ma == 401:
            if "Digest" in h:
                f = dict(re.findall(r'(\w+)="([^"]*)"', h.split("Digest", 1)[1]))
                ha1 = hashlib.md5(f"{user}:{f.get('realm', '')}:{pw}".encode()).hexdigest()
                ha2 = hashlib.md5(f"DESCRIBE:{url}".encode()).hexdigest()
                rs = hashlib.md5(f"{ha1}:{f.get('nonce', '')}:{ha2}".encode()).hexdigest()
                au = (f'Authorization: Digest username="{user}", realm="{f.get("realm", "")}", nonce="{f.get("nonce", "")}", '
                      f'uri="{url}", response="{rs}"\r\n')
            else:
                au = "Authorization: Basic " + base64.b64encode(f"{user}:{pw}".encode()).decode() + "\r\n"
            h, b = goi(au)
            m = re.match(r"RTSP/1\.\d (\d+)", h)
            ma = int(m.group(1)) if m else 0
        codec = ", ".join(sorted(set(re.findall(r"a=rtpmap:\d+ ([\w-]+)", b)))) or "?"
        ctl = re.findall(r"a=control:rtsp://([^/\s:]+)", b) + re.findall(r"Content-Base:\s*rtsp://([^/\s:]+)", h)
        noi_bo = [x for x in ctl if x in ("127.0.0.1", "localhost") or x.startswith(("192.168.", "10."))]
        if ma == 200:
            return ma, codec, (f"Luồng video RTSP: DESCRIBE 200, codec {codec}"
                               + (f" — cam quảng bá địa chỉ nội bộ {noi_bo[0]} trong luồng, app tự chuyển hướng khi xem live" if noi_bo else ""))
        if ma == 401:
            return ma, codec, "Luồng video RTSP: 401 — cam từ chối user/pass cho video"
        if ma == 404:
            return ma, codec, "Luồng video RTSP: 404 — đường dẫn luồng không đúng"
        return ma, codec, f"Luồng video RTSP trả mã {ma}"
    except Exception as e:
        return 0, "?", f"Luồng video RTSP: không kết nối được ({str(e)[:50]})"


def _xong(kq):
    """Ghi bằng chứng cho từng cam: vào được hay không vào được đều có dữ kiện cụ thể."""
    for c in kq["cam"]:
        b = [f"Kiểm lúc {kq['luc']} qua Internet",
             f"Tên miền {kq['domain']} → " + (kq["ip"] or "KHÔNG PHÂN GIẢI ĐƯỢC")]
        if c.get("t_http"):
            b.append(f"Port web {c['http']}: {TEN_CHAM.get(c['t_http'], c['t_http'])} — {c['ms_http']} ms")
        if c.get("t_rtsp"):
            b.append(f"Port video RTSP {c['rtsp']}: {TEN_CHAM.get(c['t_rtsp'], c['t_rtsp'])} — {c['ms_rtsp']} ms")
        if c.get("onvif"):
            b.append(f"ONVIF: {c['onvif']}" + (f" — {c['hang']} {c['model']}".rstrip() if c.get("model") else ""))
        ch = c.get("cau_hinh")
        if ch:
            dd = ch.get("ddns")
            txt = f"Cấu hình trong cam: gateway {ch.get('gateway')}, DNS {ch.get('dns')}"
            if "gio_lech_phut" in ch:
                txt += f", giờ lệch {ch['gio_lech_phut']} phút"
            if isinstance(dd, dict):
                txt += f", DDNS {'BẬT' if dd['bat'] else 'TẮT'} {dd['nha_cung_cap']} → {dd['ten_mien']} (tài khoản {dd['tai_khoan']})"
            elif dd:
                txt += f", DDNS: {dd}"
            b.append(txt)
        for x in c.get("da_sua", []):
            b.append("ĐÃ TỰ SỬA: " + x)
        if c.get("rtsp_ghi"):
            b.append(c["rtsp_ghi"] + (" — H.265: một số điện thoại không phát được trong app, IOC/VLC vẫn xem bình thường"
                                      if "H265" in c.get("codec", "").upper() else ""))
        if c.get("anh") and os.path.exists(c["anh"]):
            b.append(f"ẢNH CHỤP qua {kq['domain']}:{c['http']} — {os.path.getsize(c['anh']) // 1024} KB")
        elif c["muc"] != XANH:
            b.append("KHÔNG lấy được ảnh")
        if kq.get("quet"):
            q = kq["quet"]
            b.insert(2, f"Quét tên miền: thấy {q['so_quet']} cam ở port {', '.join(map(str, q['cam_port'])) or '—'}")
        c["bang_chung"] = b
    if kq.get("so") != kq.get("so_file"):
        kq["ghi_so"] = f"File khảo sát ghi {kq['so_file']} cam, đang kiểm {kq['so']} cam ({kq['nguon_so']})"
    else:
        kq["ghi_so"] = f"Kiểm {kq['so']} cam ({kq['nguon_so']})"
    if kq.get("ghi_quet"):
        kq["ghi_so"] = kq["ghi_quet"]
    return kq


# ------------------------------------------------------------------ cả dự án
def cam_chung(da, a):
    """{số cam trên modem điểm `a`: stt của ghim mang cam đó} — ghim dùng chung modem (người dùng đã xác nhận)."""
    out = {}
    for k, d in ((da or {}).get("diem") or {}).items():
        c = d.get("chung") or {}
        if str(c.get("stt") or "") == str(a):
            for n in c.get("cam") or []:
                out[int(n)] = k
    return out


def gan_ghim(da, ds_diem):
    """Cam nằm ở ghim KHÁC ghim đặt modem thì mang `ghim` + `ten_ghim` của ghim đó (Giám sát, Kiểm tra từ xa, LiteMark hiện đúng vị trí)."""
    diem = (da or {}).get("diem") or {}
    for p in ds_diem or []:
        mp = cam_chung(da, p.get("stt"))
        for c in p.get("cam") or []:
            g = mp.get(int(c.get("so") or 0))
            if g:
                c["ghim"], c["ten_ghim"] = g, diem.get(g, {}).get("ten", "")
            else:
                c.pop("ghim", None)
                c.pop("ten_ghim", None)
    return ds_diem


def _f_lich_su(goc, ma):
    return os.path.join(goc, "ketqua", f"tuxa_{ma}.json")


# 2.17.3 — lịch sử kiểm chỉ ghi qua đây: khoá chung + ghi file tạm rồi thay nguyên khối (os.replace).
# 07/12 file Tân Triều bị hai luồng ghi chồng (Giám sát hỏi luồng phụ nhiều cam cùng lúc, mỗi luồng ghi đè cả file 180 KB) → JSON hỏng → app văng.
_KHOA_LS = threading.RLock()


def _cat_hong(f):
    try:
        os.replace(f, f + "." + time.strftime("%Y%m%d_%H%M%S") + ".hong")
    except OSError:
        pass


def doc_lich_su(goc, ma):
    """Đọc lịch sử kiểm; file hỏng thì cất sang .hong (giữ để tra) và trả {} — app chạy tiếp, lượt kiểm sau ghi lại."""
    f = _f_lich_su(goc, ma)
    with _KHOA_LS:
        try:
            with open(f, encoding="utf-8") as fh:
                ls = json.load(fh)
            return ls if isinstance(ls, dict) else {}
        except FileNotFoundError:
            return {}
        except (ValueError, OSError, UnicodeDecodeError):
            _cat_hong(f)
            return {}


def ghi_lich_su(goc, ma, obj):
    f = _f_lich_su(goc, ma)
    with _KHOA_LS:
        tam = f + ".tam"
        with open(tam, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False)
            fh.flush()
            try:
                os.fsync(fh.fileno())
            except OSError:
                pass
        os.replace(tam, f)


def mang_theo_diem_cu(cu, moi):
    """Bản để GHI thay cả file lịch sử: `moi` + kết quả cũ của mọi điểm KHÔNG có trong `moi` (cất ở ngoai_luot).
    Hình / kết quả đã có của một điểm chỉ được thay bằng kết quả mới của chính điểm đó, không bao giờ mất vì lượt này không đụng tới nó."""
    co = {str(p.get("stt")) for p in moi.get("diem", [])}
    giu = {str(k): v for k, v in ((cu or {}).get("ngoai_luot") or {}).items()}
    giu.update({str(p.get("stt")): p for p in (cu or {}).get("diem", [])})
    giu.update({str(k): v for k, v in (moi.get("ngoai_luot") or {}).items()})
    return dict(moi, ngoai_luot={k: v for k, v in giu.items() if k not in co})


def sua_lich_su(goc, ma, fn):
    """Đọc – sửa – ghi trong cùng một khoá (không mất cập nhật khi nhiều luồng cùng sửa). fn(ls) sửa tại chỗ; trả False để không ghi."""
    with _KHOA_LS:
        ls = doc_lich_su(goc, ma)
        if not ls:
            return ls
        if fn(ls) is False:
            return ls
        ghi_lich_su(goc, ma, ls)
        return ls


TU_SUA_DUOC = ("khoi_dong_cam", "dat_port_rtsp")
CHO_DDNS = 45      # giây chờ tên miền cập nhật sau khi nhập lại DDNS qua IP dự phòng


def tu_sua_diem(p, d, cd, anh_dir, ma, ho_so, log):
    """Chỉ đụng tới cam ĐANG CÓ VẤN ĐỀ: chạy sửa lỗi; sửa xong vào kiểm tra lại cấu hình,
    mất/sai cấu hình thì khôi phục. Cam đang chạy tốt: không đụng tới."""
    if p.get("du_phong"):      # tên miền hỏng nhưng cam còn sống qua IP → vào bằng IP, nhập lại DDNS (tên miền đằng nào cũng đang hỏng)
        ip, http = p["du_phong"]["ip"], p["du_phong"]["http"]
        cdd = C.cd_diem(d, cd)
        log(f"   🔧 Điểm {so_diem(p)}: tên miền hỏng → vào cam qua IP dự phòng {ip}:{http}, nhập lại DDNS …")
        ok, tb = nhap_ddns_qua(ip, http, cdd.get("cam_user", "admin"), cdd.get("cam_pw", ""), d["domain"], d.get("u", ""), d.get("p", ""))
        if ok:
            time.sleep(CHO_DDNS)
        moi = kiem_diem(p["stt"], d, cd, anh_dir, ma, ho_so)
        ghi = f"Nhập lại DDNS qua IP dự phòng {ip} → {'XONG' if ok else 'CHƯA ĐƯỢC'}: {tb}"
        for c in moi["cam"]:
            if c["http"] == http:
                c["da_sua"] = [ghi]
        if moi.get("du_phong"):
            moi["viec"] = [("App đã nhập lại DDNS qua IP dự phòng; tên miền cần 1–5 phút mới cập nhật — kiểm tra lại sau ít phút." if ok
                            else f"App đã thử nhập lại DDNS qua IP dự phòng nhưng chưa được: {tb}")] + moi.get("viec", [])
        log(f"   → Điểm {so_diem(p)}: {ghi}; sau đó: {moi['tong']}")
        return _xong(moi)
    nhat_ky = {}
    can = [c for c in p["cam"] if c["muc"] != XANH and any(v in TU_SUA_DUOC for v in c.get("sua", []))]
    if not can:
        return p
    for c in can:
        for v in [v for v in c["sua"] if v in TU_SUA_DUOC]:
            log(f"   🔧 Điểm {so_diem(p)} cam {c['so']}: {TEN_SUA[v]} …")
            ok, tb = sua(d, c["so"], v, cd, log)
            nhat_ky.setdefault(c["http"], []).append(f"{TEN_SUA[v]} → {'XONG' if ok else 'CHƯA ĐƯỢC'}: {tb}")
    moi = kiem_diem(p["stt"], d, cd, anh_dir, ma, ho_so)
    cu, cp = C.cd_diem(d, cd).get("cam_user", "admin"), C.cd_diem(d, cd).get("cam_pw", "")
    sua_cau_hinh = False
    for c in moi["cam"]:
        if c["http"] not in nhat_ky or not c.get("cau_hinh"):
            continue
        ov = C.Onvif(moi["domain"], c["http"], cu, cp)
        ch = c["cau_hinh"]
        try:
            gw_dung = (ho_so or {}).get("gw") or (ch["gateway"] if ch["gateway"] != "(trống)" else "")
            if gw_dung and (ch["gateway"] != gw_dung or ch["dns"] == "(trống)"):
                ov.dat_gw_dns(gw_dung)
                nhat_ky[c["http"]].append(f"Khôi phục gateway {gw_dung} + DNS 8.8.8.8")
                sua_cau_hinh = True
            if c.get("ddns_sai"):
                kq = camlink_oryza.dat_ddns(moi["domain"], c["http"], cu, cp, moi["domain"], d.get("u", ""), d.get("p", ""))
                nhat_ky[c["http"]].append("Khôi phục DDNS: " + kq)
                sua_cau_hinh = True
        except Exception as e:
            nhat_ky[c["http"]].append(f"Khôi phục cấu hình lỗi: {str(e)[:80]}")
    if sua_cau_hinh:
        moi = kiem_diem(p["stt"], d, cd, anh_dir, ma, ho_so)
    for c in moi["cam"]:
        if c["http"] in nhat_ky:
            c["da_sua"] = nhat_ky[c["http"]]
            if c["muc"] != XANH:
                c["viec"] = [f"App đã tự thử: {'; '.join(nhat_ky[c['http']])} — vẫn chưa được."] + c.get("viec", [])
    log(f"   → Điểm {so_diem(p)} sau khi tự sửa: {moi['tong']}")
    return _xong(moi)


def _gui_ct(log, p):
    """2.17.1: điểm xong là gửi ngay chi tiết để màn rada bấm vào xem được (không bắt chờ hết lượt quét)."""
    try:
        log("RADA_CT " + str(p["stt"]) + "|" + json.dumps(p, ensure_ascii=False, default=str).replace("\n", " "))
    except Exception:
        pass


CHUA_GAN = "TÊN MIỀN CHƯA GẮN LÊN CAM"


def _mac_goc(da):
    """{MAC: điểm} theo MAC ĐO TẠI CHỖ lúc cài (hồ sơ điểm). MAC nằm trong hồ sơ của hai điểm thì bỏ — không đủ căn cứ."""
    ra = {}
    for k, h in (da.get("ho_so") or {}).items():
        for c in (h or {}).get("cam") or []:
            m = str(c.get("mac") or "").upper()
            if m:
                ra.setdefault(m, set()).add(str(k))
    return {m: next(iter(ds)) for m, ds in ra.items() if len(ds) == 1}


def gianh_ten_mien(da, kqs):
    """18/12 điểm 42 / 43: một cam ở modem điểm A khai nhầm tên miền của điểm B → tên miền B lúc về modem B, lúc về modem A,
    app đi theo tên miền nên điểm B lúc ra cam của nó, lúc ra cam của A. Căn cứ DUY NHẤT: MAC đo tại chỗ lúc cài — không có thì không kết luận."""
    goc = _mac_goc(da)
    if not goc:
        return
    diem = da["diem"]
    for p in kqs:
        thay = [str(c.get("mac") or "").upper() for c in p["cam"] if c.get("mac")]
        chu = {goc.get(m) for m in thay}
        if not thay or len(chu) != 1 or None in chu or str(p["stt"]) in chu:
            continue
        q = next(iter(chu))
        if q not in diem:
            continue
        dq, dp = diem[q], diem.get(str(p["stt"])) or {}
        tm_q, tm_p = str(dq.get("domain") or "").lower(), str(p.get("domain") or dp.get("domain") or "").lower()
        cung_ghim = any(dq.get(k) and str(dq.get(k)) == str(dp.get(k)) for k in ("lm_stt", "so_lm", "lm_id"))
        if dq.get("lm_mat") or not tm_q or tm_q == tm_p or cung_ghim:
            continue
        # 19/12 TT25 / TT43 (dữ liệu thật): giành tên miền nghĩa là HAI tên miền đang về CÙNG một modem. Tên miền điểm kia về IP khác
        # (hoặc chưa biết về đâu) thì MAC nằm nhầm hồ sơ (lượt cài ghi vào nhầm điểm), không phải cam khai nhầm → không kết luận, không giấu hình.
        ip_q = next((str(x.get("ip") or "") for x in kqs if str(x.get("stt")) == str(q)), "")
        if not ip_q or not p.get("ip") or ip_q != str(p.get("ip")):
            continue      # 18/12 TT25 (dữ liệu thật): MAC nằm ở bản ghi cũ của CHÍNH ghim này → không phải điểm khác giành
        ten_q = f"{diem[q].get('so_lm') or q}"
        p["gianh"] = {"stt": q, "ip": p.get("ip", ""), "mac": thay}
        p["muc"], p["tong"] = DO, f"TÊN MIỀN ĐANG BỊ ĐIỂM {ten_q} GIÀNH"
        nguyen = (f"{p['domain']} đang trỏ về modem của điểm {ten_q}. {diem[q].get('ten', '')} (IP {p.get('ip', '')}): cam đang trả lời mang MAC {', '.join(thay)} "
                  f"— MAC app đã đo tại chỗ lúc cài điểm {ten_q}. Một cam ở điểm {ten_q} đang khai nhầm tên miền của điểm này, nên tên miền nhảy qua lại giữa hai modem.")
        viec = [f"Bấm Sửa từ xa: app vào cam đang khai nhầm ở điểm {ten_q}, ghi lại đúng tên miền {diem[q].get('domain') or '(chưa có)'} của điểm đó rồi đọc lại.",
                "Sau khi sửa, tên miền của điểm này tự về lại modem của nó khi cam của nó báo IP lên No-IP lần kế (thường dưới 30 phút)."]
        p["viec"], p["canh_bao"] = viec, []
        for c in p["cam"]:      # hình đang thấy là cam của điểm khác → không hiện dưới tên điểm này
            c.update(muc=DO, nhan=p["tong"], nguyen_nhan=nguyen, viec=viec, sua=["tra_ten_mien"], anh="", canh_bao=[], khong_thay=False, cam_diem_khac=q)


def tra_ten_mien(da, p, cd, log=print):
    """Sửa từ xa cho điểm bị giành tên miền: vào modem đang giữ tên miền (của điểm q), tìm cam khai tên miền của p, ghi lại tên miền của q, đọc lại. Trả (ok, câu báo)."""
    g = p.get("gianh") or {}
    q, host = g.get("stt"), g.get("ip")
    dq = da["diem"].get(q) or {}
    ten_q = f"{dq.get('so_lm') or q}"
    if not (q and host and dq.get("domain")):
        return False, f"điểm {ten_q} chưa có tên miền trong app nên chưa biết ghi tên nào lên cam — ra điểm bấm Cài điểm này"
    if not (dq.get("u") and dq.get("p")):
        return False, f"điểm {ten_q} chưa có tài khoản No-IP của tên miền {dq['domain']} trong app — nhập tài khoản rồi bấm Sửa từ xa lại"
    cdq = C.cd_diem(dq, cd)
    cu, cp = cdq.get("cam_user", "admin"), cdq.get("cam_pw", "")
    da_sua, loi = [], []
    for port in C.HTTP:
        if not C.mo(host, port, 3):
            continue
        try:
            tm = str(C.ten_mien_tren_cam(C.nen_tang(host, port), host, port, cu, cp) or "").lower()
        except Exception as e:
            loi.append(f"cổng {port}: không đọc được DDNS ({str(e)[:60]})")
            continue
        if tm != str(p["domain"]).lower():
            continue
        log(f"   cam cổng {port} ở modem điểm {ten_q} đang khai {tm} → ghi lại {dq['domain']}")
        ok, tb = nhap_ddns_qua(host, port, cu, cp, dq["domain"], dq["u"], dq["p"])
        try:
            lai = str(C.ten_mien_tren_cam(C.nen_tang(host, port), host, port, cu, cp) or "").lower()
        except Exception:
            lai = ""
        if ok and lai == str(dq["domain"]).lower():
            da_sua.append(port)
        else:
            loi.append(f"cổng {port}: {tb}; đọc lại thấy {lai or 'không đọc được'}")
    if da_sua and not loi:
        return True, (f"cam cổng {', '.join(map(str, da_sua))} ở điểm {ten_q} khai nhầm {p['domain']} → đã ghi lại {dq['domain']}, đọc lại đúng. "
                      f"Tên miền {p['domain']} tự về lại modem của điểm này khi cam của nó báo IP lần kế (thường dưới 30 phút) — chưa về thì bấm Kiểm tra lại sau.")
    if loi:
        return False, "; ".join(loi)
    return False, (f"không cam nào ở modem điểm {ten_q} (IP {host}) còn khai {p['domain']} — có thể đã sửa rồi, tên miền đang chờ cam của điểm này báo IP; "
                   "30 phút nữa chưa về thì ra điểm kiểm tra DDNS trên cam 1")


def soi_ten_mien(da, kqs, tra=None):
    """16/12 điểm 43 TT13: điểm im lặng mà tên miền vẫn ở IP lúc bên cấp tạo (≥ 3 tên miền dự án chung một IP) = chưa cam nào giữ tên miền đó, KHÔNG phải mất điện."""
    diem = da["diem"]
    im = [p for p in kqs if p.get("tong") == "MẤT ĐIỆN / MẤT MẠNG CẢ ĐIỂM" and p.get("ip")]
    if not im:
        return
    def ip_cua(d):
        try:
            return (tra or socket.gethostbyname)(d)
        except OSError:
            return ""
    ten = sorted({d["domain"] for d in diem.values() if d.get("domain")})
    with ThreadPoolExecutor(24) as ex:
        ips = list(ex.map(ip_cua, ten))
    for p in im:
        if ips.count(p["ip"]) < 3:
            continue
        nguyen = f"{p['domain']} vẫn ở IP lúc bên cấp tạo ({p['ip']}, {ips.count(p['ip'])} tên miền của dự án cùng ở đây) → chưa cam nào cập nhật tên miền này, app không biết IP thật của điểm"
        viec = [f"Khai tên miền {p['domain']} (kèm tài khoản No-IP của điểm) lên cam 1 của điểm này: đứng tại điểm bấm Cài điểm này."]
        p["tong"], p["viec"], p["canh_bao"] = CHUA_GAN, viec, []
        for c in p["cam"]:
            c["nhan"], c["nguyen_nhan"], c["viec"], c["sua"] = CHUA_GAN, nguyen, viec, []


def kiem_du_an(goc, da, ma, cd, log=print, chi_diem=None, tu_sua=True, nhanh=False, bo_qua=None):
    anh_dir = os.path.join(goc, "ketqua")
    os.makedirs(anh_dir, exist_ok=True)
    diem = da["diem"]
    ds = [k for k in diem if not chi_diem or k in chi_diem]
    if not chi_diem:      # 26/12: điểm người dùng đánh dấu đã bỏ / dời — không quét, không báo "không lên" (kiểm riêng đúng điểm đó thì vẫn cho)
        ds = [k for k in ds if not diem[k].get("da_bo")]
    chung = [k for k in ds if (diem[k].get("chung") or {}).get("stt")]      # ghim không có modem riêng: cam của nó nằm trên modem điểm khác → không quét riêng
    ds = [k for k in ds if k not in chung]
    chua_cai = [k for k in ds if not diem[k].get("domain")]   # dự án tạo từ LiteMark: điểm chưa cài thì chưa có tên miền
    if chua_cai:
        log(f"⏭ {len(chua_cai)} điểm chưa có tên miền (chưa cài) — bỏ qua khi kiểm: {', '.join(chua_cai[:15])}{'…' if len(chua_cai) > 15 else ''}")
        ds = [k for k in ds if k not in chua_cai]
    if bo_qua:
        khong_chon = [k for k in ds if k in set(bo_qua)]
        if khong_chon:
            log(f"⏭ {len(khong_chon)} điểm không chọn quét lần này: {', '.join(khong_chon[:15])}{'…' if len(khong_chon) > 15 else ''}")
            ds = [k for k in ds if k not in khong_chon]
    ho_so = da.get("ho_so", {})
    _DP.clear()
    _DP.update(gom_du_phong(da))
    _CAP_DU.clear()
    _CAP_DU.update({str(k): cam_theo_so_cap(da, k) for k in diem})
    toa_do = da.get("toa_do", {})
    # chế độ NHANH: điểm lần trước toàn ĐẠT → lấy lại từ lịch sử, phát live để xác minh; chỉ quét lại điểm có sự cố
    ls_truoc = doc_lich_su(goc, ma)
    tai_su_dung = {}
    if nhanh and not chi_diem and ls_truoc.get("diem") and not ls_truoc.get("khong_tin_cay"):
        for p in ls_truoc["diem"]:
            # chỉ chép lại kết quả ĐO THẬT dưới 30 phút (trước đây chép nối mãi → điểm đạt có thể xanh hàng giờ dù cam đã rớt)
            if (p["cam"] and all(c["muc"] == XANH for c in p["cam"]) and p["stt"] in diem and p["domain"] == diem[p["stt"]]["domain"]
                    and time.time() - float(p.get("do_luc") or 0) < 1800
                    and len(p["cam"]) >= max(1, int(diem[p["stt"]].get("so") or 0))):   # số cam của điểm tăng lên → phải quét lại cho đủ ô
                tai_su_dung[p["stt"]] = p
    quet_ds = [k for k in ds if k not in tai_su_dung]
    if tai_su_dung:
        log(f"KIỂM TRA NHANH — {da['ten']}: {len(tai_su_dung)} điểm lần trước ({ls_truoc.get('luc', '')}) toàn ĐẠT → lấy lại, phát live để xác minh; "
            f"quét lại {len(quet_ds)} điểm có sự cố")
    else:
        log(f"KIỂM TRA TỪ XA — {da['ten']}: {len(ds)} điểm (chỉ đọc, qua Internet)")
    t0 = time.time()
    xong_dem = [0]
    khoa_dem = threading.Lock()

    def tien_do(pct, chu):
        log(f"TIEN_DO {int(pct)}|{chu}")

    tien_do(2, "Đo mạng điện thoại…")
    mang_truoc = mang_dien_thoai_ok()
    if not mang_truoc:
        log("✖ Điện thoại KHÔNG ra được Internet trên đường mạng đang dùng (1.1.1.1 / 8.8.8.8 không trả lời) → không kiểm, tránh báo rớt sai.")
        return {"du_an": da["ten"], "ma": ma, "luc": time.strftime("%d/%m/%Y %H:%M"), "giay": 0, "khong_tin_cay": "Điện thoại không có Internet lúc kiểm",
                "tong_cam": 0, "dat": 0, "tong_file": sum(int(diem[k].get("so") or 0) for k in ds), "tong_quet": 0, "khong_thay": 0, "file_du": 0,
                "chua_xac_nhan": 0, "khong_len": 0, "tung_thay": [], "hieu_chinh": [], "tong_hc": 0, "cam_la": [], "so_cam_la": 0, "da_sua": 0,
                "sua_xong": 0, "rot": 0, "nhom_loi": {"ĐIỆN THOẠI KHÔNG CÓ INTERNET": len(ds)}, "ho_so": ho_so, "diem": []}

    for k in tai_su_dung:      # màn rada: điểm lấy lại từ lịch sử giữ màu cũ
        log(f"RADA_KQ {k}|{tai_su_dung[k].get('muc', 'xanh')}")
        _gui_ct(log, tai_su_dung[k])

    def mot(k):
        log(f"RADA_BD {k}")
        try:
            r = kiem_diem(k, diem[k], cd, anh_dir, ma, ho_so.get(k))
        except Exception as e:
            r = {"stt": k, "so_hien": str(diem[k].get("so_lm") or k), "ten": diem[k]["ten"], "domain": diem[k]["domain"], "muc": DO, "tong": f"LỖI KIỂM TRA: {e}",
                 "viec": ["Kiểm tra lại."], "cam": [], "ip": "", "web_modem": "", "noip_user": "", "noip_pass": ""}
        r["do_luc"] = time.time()          # giờ ĐO THẬT của điểm này (lần chép lại sau giữ nguyên giờ này)
        td = toa_do.get(k)
        if td:
            r["lat"], r["lng"] = td[0], td[1]
            r["map"] = f"https://maps.google.com/?q={td[0]:.6f},{td[1]:.6f}"
        r["map_goc"] = diem[k].get("map", "")
        bieu = {"xanh": "🟢", "vang": "🟡", "do": "🔴"}[r["muc"]]
        log(f" {bieu} {k}. {r['ten']} — {r['tong']}")
        log(f"RADA_KQ {k}|{r['muc']}")
        _gui_ct(log, r)
        with khoa_dem:
            xong_dem[0] += 1
            n = xong_dem[0]
        tien_do(5 + 70 * n / max(len(quet_ds), 1), f"Lượt 1: xong {n}/{len(quet_ds)} điểm cần quét" + (f" (+{len(tai_su_dung)} điểm lấy từ lịch sử)" if tai_su_dung else ""))
        return r

    _sd = 4 if os.environ.get("CAMLINK_TUAN_TU") else min(10 if os.environ.get("CAMLINK_QUET_CU") else 64, len(quet_ds) or 1)   # 2.17.1: cả dự án cùng lúc, van _GIOI_HAN giữ 4G
    with ThreadPoolExecutor(_sd) as ex:
        kq_quet = dict(zip(quet_ds, ex.map(mot, quet_ds)))
    kqs = []
    for k in ds:
        if k in kq_quet:
            kqs.append(kq_quet[k])
        else:
            p = dict(tai_su_dung[k])
            p["tu_lich_su"] = time.strftime("%d/%m/%Y %H:%M", time.localtime(float(p.get("do_luc") or 0)))
            for c in p["cam"]:
                c["tu_lich_su"] = p["tu_lich_su"]
            kqs.append(p)
    mang_sau = mang_dien_thoai_ok()
    # ---- LƯỢT 2 (2.17.1: song song, van _GIOI_HAN giữ mạng): mọi cam/điểm im lặng ở lượt 1 đo lại 2 lần × 6 giây rồi mới kết luận
    nghi_ngo = [i for i, p in enumerate(kqs) if any(c["muc"] != XANH and c.get("t_http") != "mo" for c in p["cam"]) or not p["cam"]]
    if nghi_ngo:
        log(f"↻ Lượt 2: đo lại song song {len(nghi_ngo)} điểm có cam im lặng (tránh kết luận rớt do mạng điện thoại chập chờn)")
    if nghi_ngo:      # 2.17.2: hiện bảng NGAY sau lượt 1 (cam lên có hình), lượt 2 cập nhật dần từng thẻ
        try:
            log("LUOT1_XONG " + json.dumps(_gan_doi_chieu({"du_an": da["ten"], "ma": ma, "luc": time.strftime("%d/%m/%Y %H:%M"), "giay": round(time.time() - t0),
                                           "dang_luot2": len(nghi_ngo), "tong_cam": sum(len(p["cam"]) for p in kqs),
                                           "dat": sum(1 for p in kqs for c in p["cam"] if c["muc"] == XANH),
                                           "diem": sorted(kqs, key=lambda p: (int(p["stt"]) if str(p["stt"]).isdigit() else 0))}, ma, kqs),
                                          ensure_ascii=False, default=str).replace("\n", " "))
        except Exception:
            pass
    lat_lai = 0
    khoa_ll = threading.Lock()
    dem_ll = [0]

    def lam_lai(i):
        nonlocal lat_lai
        p = kqs[i]
        with khoa_ll:
            dem_ll[0] += 1
            tien_do(76 + 12 * (dem_ll[0] - 1) / max(len(nghi_ngo), 1), f"Lượt 2: đo lại điểm {so_diem(p)} ({dem_ll[0]}/{len(nghi_ngo)})")
        log(f"RADA_BD {p['stt']}")
        dom = p["domain"]
        ports = [c["http"] for c in p["cam"] if c["muc"] != XANH] or [C.HTTP[0]]
        thay_mo = False
        for lan in range(2):
            if any(cham(dom, x, 6) == "mo" for x in ports):
                thay_mo = True
                break
            time.sleep(2)
        if thay_mo:
            try:
                moi = kiem_diem(p["stt"], diem[p["stt"]], cd, anh_dir, ma, ho_so.get(p["stt"]))
                moi["lat"], moi["lng"], moi["map"], moi["map_goc"] = p.get("lat"), p.get("lng"), p.get("map", ""), p.get("map_goc", "")
                if sum(1 for c in moi["cam"] if c["muc"] == XANH) > sum(1 for c in p["cam"] if c["muc"] == XANH):
                    with khoa_ll:
                        lat_lai += 1
                    log(f"   ↻ điểm {so_diem(p)}: lượt 1 báo {p['tong']} nhưng đo lại được → {moi['tong']} (lượt 1 rớt do mạng điện thoại)")
                kqs[i] = moi
                log(f"RADA_KQ {moi['stt']}|{moi['muc']}")
                _gui_ct(log, moi)
            except Exception:
                pass

    # 2.17.1: lượt 2 song song (mỗi điểm chỉ chạm vài cổng, van _GIOI_HAN vẫn giữ 4G); CAMLINK_QUET_CU=1 → nối tiếp như cũ
    with ThreadPoolExecutor(1 if os.environ.get("CAMLINK_QUET_CU") else max(1, min(32, len(nghi_ngo)))) as ex:
        list(ex.map(lam_lai, nghi_ngo))
    khong_tin_cay = ""
    if not mang_sau or (lat_lai >= 2):
        khong_tin_cay = ("Mạng điện thoại chập chờn trong lúc kiểm" + (" (mất Internet lúc kết thúc)" if not mang_sau else f" ({lat_lai} điểm lượt 1 báo rớt sai)")
                         + " → kết quả rớt ở lượt này chỉ tin khi đo lại vẫn rớt; nên kiểm lại sau vài phút.")
        log("⚠ " + khong_tin_cay)
    tien_do(89, "Đối chiếu chéo, tự sửa cam có vấn đề…")
    if tu_sua:
        sua_n = [p for p in kqs if p.get("du_phong") or any(c["muc"] != XANH and any(v in TU_SUA_DUOC for v in c.get("sua", [])) for c in p["cam"])]
        if sua_n:
            log(f"TỰ SỬA {sum(1 for p in sua_n for c in p['cam'] if c['muc'] != XANH)} cam có vấn đề (cam đang chạy tốt không đụng tới):")
        for i, p in enumerate(kqs):
            if p in sua_n:
                try:
                    kqs[i] = tu_sua_diem(p, diem[p["stt"]], cd, anh_dir, ma, ho_so.get(p["stt"]), log)
                except Exception as e:
                    log(f"   ✖ Tự sửa điểm {so_diem(p)} lỗi: {e}")
    gan_ghim(da, kqs)
    # so với lần trước
    f = _f_lich_su(goc, ma)
    truoc = doc_lich_su(goc, ma)
    tr_cam = {(p["stt"], c["so"]): c.get("muc") for p in truoc.get("diem", []) for c in p.get("cam", [])}
    # ---- cam từng ĐẠT lần trước mà nay im lặng → đo lại một lần (6 giây) trước khi kết luận
    tr_muc = {(p["domain"], c["http"]): c.get("muc") for p in truoc.get("diem", []) for c in p.get("cam", [])}
    for i, p in enumerate(kqs):
        nghi = [c for c in p["cam"] if c.get("t_http") == "im_lang" and tr_muc.get((p["domain"], c["http"])) == XANH]
        if nghi and any(cham(p["domain"], c["http"], 6) == "mo" for c in nghi):
            log(f"   ↻ điểm {so_diem(p)}: cam từng đạt nay im lặng nhưng đo lại thấy mở → kiểm lại điểm")
            try:
                kqs[i] = kiem_diem(p["stt"], diem[p["stt"]], cd, anh_dir, ma, ho_so.get(p["stt"]))
                kqs[i]["lat"], kqs[i]["lng"], kqs[i]["map"], kqs[i]["map_goc"] = p.get("lat"), p.get("lng"), p.get("map", ""), p.get("map_goc", "")
            except Exception:
                pass
    # ---- đối chiếu chéo: phát hiện tên miền bị đổi / gộp / trỏ nhầm điểm
    tr_fp = {(p["domain"], c["http"]): (c.get("serial") or c.get("mac")) for p in truoc.get("diem", []) for c in p.get("cam", []) if not p.get("gianh")}
    mac_cua = _mac_goc(da)
    tr_so = {p["domain"]: (p.get("quet") or {}).get("so_quet") for p in truoc.get("diem", [])}
    gianh_ten_mien(da, kqs)      # đã có căn cứ MAC lúc cài → nói thẳng tên lỗi, không để lẫn vào các cảnh báo "có thể" bên dưới
    vet = {}
    for p in kqs:
        for c in p["cam"]:
            k = c.get("serial") or c.get("mac")
            if k and not p.get("gianh"):
                vet.setdefault(k, []).append(f"điểm {so_diem(p)} ({p['domain']}:{c['http']})")
    theo_ip = {}
    for p in kqs:
        if p.get("ip") and not p.get("gianh"):
            theo_ip.setdefault(p["ip"], []).append(f"điểm {so_diem(p)} ({p['domain']})")
    for p in kqs:
        if p.get("gianh"):
            continue
        p["canh_bao"] = []
        if len(theo_ip.get(p.get("ip"), [])) > 1:
            p["canh_bao"].append(f"Nhiều tên miền cùng trỏ về IP {p['ip']}: " + ", ".join(theo_ip[p["ip"]]) + " → kiểm tra có bị đổi/gộp tên miền giữa các điểm không.")
        so_cu, so_moi = tr_so.get(p["domain"]), (p.get("quet") or {}).get("so_quet")
        if so_cu and so_moi is not None and so_moi < so_cu:
            p["canh_bao"].append(f"Lần kiểm trước quét thấy {so_cu} cam trên {p['domain']}, nay chỉ {so_moi} cam.")
        mac_hs = {x.get("mac", "").upper() for x in (ho_so.get(p["stt"]) or {}).get("cam", []) if x.get("mac")}
        so_hs = {int(x.get("so") or 0) for x in (ho_so.get(p["stt"]) or {}).get("cam", []) if x.get("mac")}
        for c in p["cam"]:
            k = c.get("serial") or c.get("mac")
            cb = []
            if k and len(vet.get(k, [])) > 1:
                cb.append("Cùng một cam xuất hiện ở " + ", ".join(vet[k]) + " → tên miền đang trỏ trùng.")
            k_cu = tr_fp.get((p["domain"], c["http"]))
            if k and k_cu and k != k_cu and mac_cua.get(str(c.get("mac") or "").upper()) != str(p["stt"]):      # MAC đo lúc cài là của chính điểm này thì không nghi
                cb.append(f"Cam ở {p['domain']}:{c['http']} KHÁC lần kiểm trước (mã {k_cu} → {k}) → tên miền có thể đã bị đổi sang điểm khác.")
            if mac_hs and c.get("mac") and c["mac"].upper() not in mac_hs and c["so"] in so_hs:      # cam mà lượt cài dở chưa lưu thì không có MAC để so
                cb.append(f"MAC {c['mac']} không có trong hồ sơ lúc cài điểm {so_diem(p)} → cam này không phải cam đã cài ở điểm này.")
            if cb:
                c["canh_bao"] = cb
                c.setdefault("viec", [])
                c["viec"] = cb + c["viec"]
                # 25/12 (anh Huan): CAM CÓ HÌNH LÊN = ĐẠT dù DDNS nào. Lệch đối chiếu (MAC / khác lần kiểm) chỉ là CẢNH BÁO
                # "DDNS này có thể chưa đúng điểm" để người đọc hình dung thực tế, KHÔNG hạ xuống CHƯA ĐẠT.
                # (Giành tên miền chứng minh được đã xử lý trước, điểm gianh bị bỏ qua ở đầu vòng — không rơi vào đây.)
                if c["muc"] == XANH:
                    c["ghi_canh_bao"] = "⚠ DDNS này có thể chưa trỏ đúng điểm (cam vẫn xem được) — nên kiểm/cập nhật lại tên miền."
        hong = [c for c in p["cam"] if c["muc"] != XANH]
        if p["cam"] and not (p["muc"] == DO and p["tong"].isupper()):
            p["muc"] = DO if any(c["muc"] == DO for c in p["cam"]) else (VANG if hong else XANH)
            p["tong"] = "ĐẠT" if not hong else f"{len(p['cam']) - len(hong)}/{len(p['cam'])} cam đạt"
    soi_ten_mien(da, kqs)
    for p in kqs:
        for c in p["cam"]:
            cu_m = tr_cam.get((p["stt"], c["so"]))
            c["vua_rot"] = cu_m == XANH and c["muc"] != XANH and not khong_tin_cay
            c["vua_len"] = cu_m is not None and cu_m != XANH and c["muc"] == XANH
    tung_thay = set(tuple(x) for x in truoc.get("tung_thay", []))
    for stt_x, d_x in diem.items():   # vị trí người dùng xác nhận "cam có thật" = coi như đã từng thấy
        for port in d_x.get("cam_that", []):
            tung_thay.add((d_x["domain"], int(port)))
    for p in kqs:
        for c in p["cam"]:
            if c.get("anh") or c.get("onvif", "").startswith("đăng nhập") or c.get("t_http") == "mo":
                tung_thay.add((p["domain"], c["http"]))
    for p in kqs:
        for c in p["cam"]:
            if c.get("khong_thay"):
                da_thay = (p["domain"], c["http"]) in tung_thay or c.get("tung_thay")
                c["tung_thay"] = bool(da_thay)
                if not da_thay:
                    c["hanh_dong"] = [{"id": "khong_co_cam", "ten": "Thực tế KHÔNG có cam này (file ghi dư)"},
                                      {"id": "cam_co_that", "ten": "Cam có thật, đang hỏng"}]
                    if c.get("chua_thong"):
                        continue
                    c["nhan"] = "Không trả lời (chưa xác minh tại chỗ)"
                    c["nguyen_nhan"] = (f"File ghi cam {c['so']} ở port {c['http']} nhưng port không trả lời và chưa lần kiểm nào thấy cam này → "
                                        f"coi là CAM KHÔNG LÊN cho tới khi xác minh tại chỗ (cũng có thể file ghi dư/ghi nhầm điểm)")
                    c["viec"] = [f"Xác minh tại điểm có cam {c['so']} thật không. Có → kiểm nguồn + luật mở port {c['http']}. Không → sửa file khảo sát."] + c.get("viec", [])[1:]
    # ---- đối chiếu toàn dự án: cam lạ ở điểm này có phải là cam file ghi nhầm sang điểm khác?
    thieu_ds = [(p, c) for p in kqs for c in p["cam"] if c.get("khong_thay") and not c.get("tung_thay") and not c.get("chua_thong")]
    la_ds = [(p, c) for p in kqs for c in p["cam"] if c.get("them")]
    if thieu_ds and la_ds:
        for pl, cl in la_ds:
            la_bs = bool(re.search(r"ITS|ANPR|LPR|BS", (cl.get("model") or "") + (cl.get("hang") or ""), re.I))
            # ưu tiên khớp ĐÚNG loại: cam lạ là biển số → chỉ ghép với điểm file có ghi cam BS; chỉ khi không có mới nới lỏng
            ung = [(pt, ct) for pt, ct in thieu_ds if (int(diem[pt["stt"]].get("bs") or 0) > 0) == la_bs]
            if not ung and not cl.get("model"):
                ung = list(thieu_ds)
            if len(ung) > 1 and la_bs:   # nhiều điểm có BS thiếu: chọn điểm mà vị trí thiếu chính là slot BS (số cuối) và các cam còn lại đều lên
                chat = [(pt, ct) for pt, ct in ung if ct["so"] == len(pt["cam"]) and all(x["muc"] == XANH for x in pt["cam"] if x is not ct)]
                if len(chat) == 1:
                    ung = chat
            if ung:
                ten = ", ".join(f"điểm {pt['stt']} (cam {ct['so']}, port {ct['http']})" for pt, ct in ung)
                loai = "cam biển số (model " + cl.get("model", "") + ")" if la_bs else "cam thường"
                pl.setdefault("canh_bao", []).append(
                    f"Cam port {cl['http']} là {loai}, đã bổ sung vào hồ sơ điểm {pl['stt']}; file gốc ghi loại này ở {ten} mà ở đó không thấy → "
                    f"file khảo sát ghi nhầm điểm. " + ("Đã tự hiệu chỉnh." if len(ung) == 1 else "Chờ xác định 1 trong các vị trí đó (tự chốt khi một cam lên lại)."))
                cl["viec"] = [f"Khả năng cao đây là cam file ghi nhầm sang {ten} → đối chiếu thực địa, sửa file khảo sát."] + cl.get("viec", [])
                for pt, ct in ung:
                    them = f" (chỉ 1 trong {len(ung)} vị trí: {ten})" if len(ung) > 1 else ""
                    ct["viec"] = [f"Có thể cam này thực tế nằm ở điểm {pl['stt']} (port {cl['http']}, {loai}) — file ghi nhầm điểm{them}."] + ct.get("viec", [])
                    ct["co_the_nham"] = True
                cl["bu_duoc"] = 1
    cu_la = {(x["domain"], x["http"]): x for x in truoc.get("cam_la", [])}
    ds_la = []
    for p in kqs:
        for c in p["cam"]:
            if c.get("them"):
                k = (p["domain"], c["http"])
                ds_la.append({"stt": p["stt"], "ten": p["ten"], "domain": p["domain"], "http": c["http"], "web": c["web"],
                              "hang": c.get("hang", ""), "model": c.get("model", ""), "mac": c.get("mac", ""),
                              "serial": c.get("serial", ""), "anh": c.get("anh", ""),
                              "lan_dau": cu_la[k]["lan_dau"] if k in cu_la else time.strftime("%d/%m/%Y %H:%M"),
                              "moi": k not in cu_la})
                c["cam_la_moi"] = k not in cu_la
    # ---- TỰ HIỆU CHỈNH hồ sơ theo thực tế quét (ghi lại thay đổi để xuất file khảo sát đã hiệu chỉnh)
    hieu_chinh = []
    for p in kqs:
        q = p.get("quet") or {}
        # 25/12 (anh Huan): cam ở port người dùng ĐÃ XÓA thì KHÔNG tự bổ sung lại — giữ cờ "có thể xóa nhầm" để người dùng tự bấm Thêm lại.
        da_xoa = [int(x) for x in (diem[p["stt"]].get("da_xoa_port") or [])]
        la_o_day = [c for c in p["cam"] if c.get("them") and int(c["http"]) not in da_xoa]
        if la_o_day and q.get("so_quet", 0) > int(diem[p["stt"]].get("so") or 0):
            so_moi = q["so_quet"]
            bs_them = sum(1 for c in la_o_day if re.search(r"ITS|ANPR|LPR", (c.get("model") or ""), re.I))
            hieu_chinh.append({"stt": p["stt"], "ten": p["ten"], "truong": "so_cam", "cu": int(diem[p["stt"]].get("so") or 0), "moi": so_moi,
                               "bs_cu": int(diem[p["stt"]].get("bs") or 0), "bs_moi": int(diem[p["stt"]].get("bs") or 0) + bs_them,
                               "ly_do": "Quét thấy thêm cam thật tại tên miền này: " + "; ".join(
                                   f"port {c['http']} {c.get('hang', '')} {c.get('model', '')} MAC {c.get('mac', '')}".strip() for c in la_o_day)})
            for c in la_o_day:   # áp dụng ngay: là cam của điểm này, ghi chú nguồn gốc
                c["them"] = False
                c["bo_sung"] = True
                if c.get("anh"):
                    c["muc"], c["nhan"] = XANH, "Đạt (bổ sung theo thực tế)"
                    c["nguyen_nhan"] = f"Cam thật tại tên miền này, file khảo sát chưa ghi — đã tự bổ sung vào hồ sơ điểm {so_diem(p)}"
                    c["viec"] = []
            p["so"] = so_moi
            hong = [c for c in p["cam"] if c["muc"] != XANH]
            p["muc"] = DO if any(c["muc"] == DO for c in p["cam"]) else (VANG if hong else XANH)
            p["tong"] = "ĐẠT" if not hong else f"{len(p['cam']) - len(hong)}/{len(p['cam'])} cam đạt"
    # vị trí thiếu có đúng MỘT ứng viên bị cam lạ bù → file ghi nhầm điểm, tự giảm số cam điểm đó
    ung_vien = [(p, c) for p in kqs for c in p["cam"] if c.get("co_the_nham")]
    so_la_bu = sum(1 for p in kqs for c in p["cam"] if c.get("bu_duoc"))
    so_bo = 0
    if ung_vien and len(ung_vien) == so_la_bu:
        so_bo = len(ung_vien)
        for p, c in ung_vien:
            hieu_chinh.append({"stt": p["stt"], "ten": p["ten"], "truong": "so_cam", "cu": int(diem[p["stt"]].get("so") or 0),
                               "moi": int(diem[p["stt"]].get("so") or 0) - 1, "bs_cu": int(diem[p["stt"]].get("bs") or 0),
                               "bs_moi": max(0, int(diem[p["stt"]].get("bs") or 0) - 1),
                               "ly_do": f"Cam {c['so']} (port {c['http']}) file ghi ở đây nhưng cam loại này thực tế đang chạy ở điểm khác (xem dòng điểm đó)"})
            # CHỐT THEO THỰC TẾ: bỏ hẳn ô cam dư khỏi điểm, điểm chỉ còn đúng số cam quét thấy
            p["cam"] = [x for x in p["cam"] if x is not c]
            p["so"] = len(p["cam"])
            p.setdefault("canh_bao", []).append(
                f"Đã bỏ cam {c['so']} (port {c['http']}) khỏi hồ sơ điểm này: file ghi dư, cam loại này thực tế đang chạy ở điểm khác. "
                f"Điểm còn {p['so']} cam theo đúng thực tế quét.")
            hong = [x for x in p["cam"] if x["muc"] != XANH]
            p["muc"] = DO if any(x["muc"] == DO for x in p["cam"]) else (VANG if hong else XANH)
            p["tong"] = "ĐẠT" if not hong else f"{len(p['cam']) - len(hong)}/{len(p['cam'])} cam đạt"
    elif ung_vien:
        for p, c in ung_vien:
            c["cho_xac_dinh"] = True
    ds_la = [x for x in ds_la if any(c.get("them") and c["http"] == x["http"] for p in kqs if p["domain"] == x["domain"] for c in p["cam"])]
    tong_cam = sum(len(p["cam"]) for p in kqs)
    dat = sum(1 for p in kqs for c in p["cam"] if c["muc"] == XANH)
    tong_file = sum(int(diem[p["stt"]].get("so") or 0) for p in kqs)
    tong_hc = tong_file + sum(h["moi"] - h["cu"] for h in hieu_chinh)
    tong_quet = sum(p.get("so_quet", 0) for p in kqs)
    khong_thay = sum(1 for p in kqs for c in p["cam"] if c.get("khong_thay"))
    # tách: "cam KHÔNG LÊN" (có cam, không xem được) ≠ "file ghi dư" (quét đủ cam nhưng file ghi nhiều hơn)
    chua_xac_nhan = sum(1 for p in kqs for c in p["cam"] if c.get("khong_thay") and not c.get("tung_thay"))
    # số vị trí thiếu được cam lạ "bù" tối đa = số cam lạ có ứng viên; phần còn lại vẫn là cam không lên
    so_bu = min(sum(1 for p in kqs for c in p["cam"] if c.get("bu_duoc")),
                sum(1 for p in kqs for c in p["cam"] if c.get("co_the_nham")))
    file_du = so_bu + so_bo
    khong_len = sum(1 for p in kqs for c in p["cam"] if c["muc"] != XANH and not c.get("anh")) - so_bu
    dem = {}
    for p in kqs:
        if p["muc"] == DO and not any(c["muc"] == XANH for c in p["cam"]) and p["tong"].isupper():
            dem[p["tong"]] = dem.get(p["tong"], 0) + 1   # lỗi cả điểm: đếm theo điểm
        else:
            for c in p["cam"]:
                if c["muc"] != XANH:
                    dem[c["nhan"]] = dem.get(c["nhan"], 0) + 1
    out = {"du_an": da["ten"], "ma": ma, "luc": time.strftime("%d/%m/%Y %H:%M"), "giay": round(time.time() - t0), "khong_tin_cay": khong_tin_cay,
           "che_do": "nhanh" if tai_su_dung else "day_du", "so_tai_su_dung": len(tai_su_dung), "so_quet_lai": len(quet_ds),
           "tong_cam": tong_cam, "dat": dat, "tong_file": tong_file, "tong_quet": tong_quet, "khong_thay": khong_thay, "file_du": file_du, "chua_xac_nhan": chua_xac_nhan, "khong_len": khong_len,
           "tung_thay": sorted(list(x) for x in tung_thay), "hieu_chinh": hieu_chinh, "tong_hc": tong_hc, "cam_la": ds_la, "so_cam_la": len(ds_la), "da_sua": sum(1 for p in kqs for c in p["cam"] if c.get("da_sua")),
           "sua_xong": sum(1 for p in kqs for c in p["cam"] if c.get("da_sua") and c["muc"] == XANH), "rot": sum(1 for p in kqs for c in p["cam"] if c.get("vua_rot")),
           "nhom_loi": dem, "ho_so": ho_so, "diem": sorted(kqs, key=lambda p: (int(p["stt"]) if str(p["stt"]).isdigit() else 0))}
    if not chi_diem and not khong_tin_cay:   # lượt kiểm không tin cậy thì KHÔNG ghi đè lịch sử
        # 2.17.2: điểm không quét lượt này giữ lại kết quả cũ ở khoá riêng. 25/12: trước đây chỉ giữ khi có danh sách "không chọn quét" —
        # lượt quét không có danh sách đó làm rơi hình đã cài của điểm không quét (điểm 43 không có tên miền). Nay LUÔN mang theo.
        ghi_lich_su(goc, ma, mang_theo_diem_cu(ls_truoc, out))
    if ds_la:
        log(f"⚠ CAM LẠ: theo file {tong_file} cam + {len(ds_la)} cam lạ scan thấy ở "
            + "; ".join(f"điểm {x['stt']} ({x['domain']}:{x['http']}{', MỚI' if x['moi'] else ''})" for x in ds_la))
    so_cua = {str(p["stt"]): so_diem(p) for p in out["diem"]}
    for x in list(out.get("hieu_chinh") or []) + list(out.get("cam_la") or []):      # mục nào hiện ra màn hình cũng mang số điểm theo LiteMark
        if isinstance(x, dict) and "stt" in x:
            x["so_hien"] = so_cua.get(str(x["stt"]), str(x["stt"]))
    _gan_doi_chieu(out, ma, out["diem"])
    for p in out["diem"]:      # chi tiết cuối cùng (sau đối chiếu chéo / tự sửa) đè lên bản gửi giữa chừng
        _gui_ct(log, p)
    tien_do(100, f"Xong: {dat}/{tong_cam} cam đạt · {out['giay']} giây")
    log(f"→ File ghi {tong_file} cam · quét thực tế thấy {tong_quet} cam · {dat} cam đạt · {out['rot']} cam vừa rớt so với lần trước · {out['giay']} giây")
    return out


def xuat_excel(goc, ket_qua):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Kiem tra tu xa"
    ws.append([f"KIỂM TRA TỪ XA — {ket_qua['du_an']} — {ket_qua['luc']} — {ket_qua['dat']}/{ket_qua['tong_cam']} cam đạt"])
    ws["A1"].font = Font(bold=True, size=13)
    tieu = ["No", "Tên điểm", "Domain", "Cam", "Trạng thái", "Ảnh chụp (bằng chứng)", "Bằng chứng kết nối", "Nguyên nhân",
            "Việc tiếp theo", "Link web", "Link xem trực tiếp", "User cam", "Pass cam", "User No-IP", "Pass No-IP",
            "Web modem", "Vừa rớt", "Số cam"]
    ws.append(tieu)
    for c in ws[2]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0F5D8C")
    mau = {"xanh": "D9F2E3", "vang": "FFF1C7", "do": "FBD9D5"}
    chu = {"xanh": "ĐẠT", "vang": "LỖI CẤU HÌNH", "do": "LỖI PHẦN CỨNG / MẠNG"}
    try:
        from openpyxl.drawing.image import Image as XImg
        from PIL import Image as PImg
    except Exception:
        XImg = None
    for p in xep_so(ket_qua["diem"]):
        for c in p["cam"]:
            ws.append([so_diem(p), p["ten"], p["domain"], c["so"], chu[c["muc"]], "" if c.get("anh") else "KHÔNG CÓ ẢNH",
                       "\n".join(c.get("bang_chung", [])), c.get("nguyen_nhan", ""),
                       "\n".join(f"{i + 1}) {v}" for i, v in enumerate(c.get("viec", []))), c["web"], c["live"],
                       c["user"], c["pass"], p.get("noip_user", ""), p.get("noip_pass", ""), p.get("web_modem", ""),
                       "CÓ" if c.get("vua_rot") else "", "\n".join([p.get("ghi_so", "")] + p.get("canh_bao", []))])
            dong = ws.max_row
            for cell in ws[dong]:
                cell.fill = PatternFill("solid", fgColor=mau[c["muc"]])
                cell.alignment = Alignment(wrap_text=True, vertical="top")
            ws.row_dimensions[dong].height = 125
            ws.cell(dong, 10).hyperlink = c["web"]
            ws.cell(dong, 10).font = Font(color="0B57D0", underline="single")
            if p.get("web_modem"):
                ws.cell(dong, 16).hyperlink = p["web_modem"]
                ws.cell(dong, 16).font = Font(color="0B57D0", underline="single")
            a = c.get("anh")
            if XImg and a and os.path.exists(a):
                try:
                    nho = a[:-4] + "_nho.png"
                    im = PImg.open(a)
                    im.thumbnail((210, 160))
                    im.save(nho)
                    ws.add_image(XImg(nho), f"F{dong}")
                except Exception:
                    ws.cell(dong, 6, "có ảnh (không nhúng được)")
    for col, w in zip("ABCDEFGHIJKLMNOPQR", [5, 24, 26, 5, 13, 31, 52, 40, 56, 28, 38, 10, 12, 12, 14, 24, 8, 30]):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A3"
    # ---- Tổng hợp: số cam theo file vs thực tế quét
    th = wb.create_sheet("Tong hop", 0)
    th.append([f"TỔNG HỢP — {ket_qua['du_an']} — {ket_qua['luc']}"])
    th["A1"].font = Font(bold=True, size=13)
    th.append([f"File ghi {ket_qua.get('tong_file', '')} cam · quét thực tế thấy {ket_qua.get('tong_quet', '')} cam · "
               f"{ket_qua['dat']} cam đạt (có ảnh) · {ket_qua.get('khong_thay', 0)} vị trí file ghi nhưng không thấy cam"])
    th.append(["No", "Tên điểm", "Domain", "Cam theo file", "Cam quét thực tế", "Port cam thấy", "Cam đạt", "Kết luận", "Cảnh báo", "Toạ độ", "Dẫn đường (bấm)", "IP hiện tại", "IP lúc lắp"])
    for c in th[3]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="0F5D8C")
    for p in xep_so(ket_qua["diem"]):
        q = p.get("quet") or {}
        th.append([so_diem(p), p["ten"], p["domain"], p.get("so_file", ""), q.get("so_quet", "—"),
                   ", ".join(map(str, q.get("cam_port", []))), sum(1 for c in p["cam"] if c["muc"] == XANH),
                   p["tong"], "\n".join(p.get("canh_bao", [])),
                   (f"{p['lat']:.6f}, {p['lng']:.6f}" if p.get("lat") else "chưa có"), p.get("map", ""), p.get("ip", ""),
                   ((ket_qua.get("ho_so") or {}).get(p["stt"]) or {}).get("wan", "")])
        if p.get("map"):
            th.cell(th.max_row, 11).hyperlink = p["map"]
            th.cell(th.max_row, 11).font = Font(color="0B57D0", underline="single")
        for cell in th[th.max_row]:
            cell.fill = PatternFill("solid", fgColor=mau[p["muc"]])
            cell.alignment = Alignment(wrap_text=True, vertical="top")
        if p.get("so_file") != q.get("so_quet"):
            th.cell(th.max_row, 5).font = Font(bold=True, color="B42318")
    for col, w in zip("ABCDEFGHIJKLM", [5, 30, 30, 12, 14, 18, 9, 22, 50, 22, 40, 16, 16]):
        th.column_dimensions[col].width = w
    # ---- Cam lạ
    if ket_qua.get("cam_la"):
        cl = wb.create_sheet("Cam la", 1)
        cl.append([f"CAM LẠ — theo file {ket_qua.get('tong_file', '')} cam + {len(ket_qua['cam_la'])} cam lạ scan thấy — có thể nâng cấp không báo hoặc bị can thiệp"])
        cl["A1"].font = Font(bold=True, size=13, color="B42318")
        cl.append(["Điểm", "Tên điểm", "Domain", "Port", "Link web", "Hãng/Model", "MAC", "Serial", "Thấy lần đầu", "Mới phát hiện"])
        for c in cl[2]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="7A1FA2")
        for x in ket_qua["cam_la"]:
            cl.append([x["stt"], x["ten"], x["domain"], x["http"], x["web"], f"{x['hang']} {x['model']}".strip(), x["mac"], x["serial"], x["lan_dau"], "MỚI" if x["moi"] else ""])
            cl.cell(cl.max_row, 5).hyperlink = x["web"]
        for col, w in zip("ABCDEFGHIJ", [6, 28, 30, 6, 34, 22, 20, 22, 18, 12]):
            cl.column_dimensions[col].width = w
    # ---- Báo cáo sửa tất cả
    if ket_qua.get("bao_cao_sua"):
        bs = wb.create_sheet("Bao cao sua", 1)
        xong = sum(1 for b in ket_qua["bao_cao_sua"] if b["ket_qua"] == "HOÀN THÀNH")
        bs.append([f"BÁO CÁO SỬA TẤT CẢ — {ket_qua.get('luc_sua', '')} — {xong}/{len(ket_qua['bao_cao_sua'])} vấn đề hoàn thành"])
        bs["A1"].font = Font(bold=True, size=13)
        bs.append(["Điểm", "Cam", "Vấn đề", "App đã làm", "Kết quả", "Nguyên nhân (nếu chưa)", "Giải pháp đề xuất"])
        for c in bs[2]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="0F5D8C")
        for b in ket_qua["bao_cao_sua"]:
            bs.append([b["diem"], b["cam"], b["van_de"], "\n".join(b["da_lam"]), b["ket_qua"], b.get("nguyen_nhan", ""),
                       "\n".join(f"{i + 1}) {g}" for i, g in enumerate(b.get("giai_phap", [])))])
            for cell in bs[bs.max_row]:
                cell.fill = PatternFill("solid", fgColor="D9F2E3" if b["ket_qua"] == "HOÀN THÀNH" else "FBD9D5")
                cell.alignment = Alignment(wrap_text=True, vertical="top")
        for col, w in zip("ABCDEFG", [28, 18, 26, 50, 13, 45, 60]):
            bs.column_dimensions[col].width = w
    f = os.path.join(goc, "ketqua", f"KiemTraTuXa_{ket_qua['ma']}_{time.strftime('%Y%m%d_%H%M')}.xlsx")
    wb.save(f)
    return f


# ------------------------------------------------------------------ sửa từ xa
TEN_SUA = {"dat_port_http": "Đặt lại port web/video đúng cấu hình", "khoi_phuc_mang": "Khôi phục gateway + DNS trong cam", "khoi_dong_cam": "Khởi động lại cam", "dat_port_rtsp": "Đặt lại port RTSP cho cam",
           "them_nat": "Soát / mở lại port trên modem", "khoi_dong_modem": "Khởi động lại modem",
           "nhap_lai_ddns": "Nhập lại DDNS trên cam 1", "tra_ten_mien": "Ghi lại đúng tên miền trên cam khai nhầm"}


def sua(d, so, viec, cd, log=print, gw_dung=""):
    """Trả (ok, thông báo). Modem: cần lệnh theo model modem (chờ mẫu VNPT)."""
    dom = d["domain"]
    cd = C.cd_diem(d, cd)
    i = int(so) - 1
    http, rtsp = C.HTTP[i], C.RTSP[i]
    ov = C.Onvif(dom, http, cd.get("cam_user", "admin"), cd.get("cam_pw", ""))
    try:
        if viec == "khoi_dong_cam":
            ov.co()
            ov.khoi_dong()
            log(f"Đã gửi lệnh khởi động lại cam {so} qua {dom}:{http}. Chờ khoảng 2 phút …")
            if C.cho_len(dom, http, 180):
                return True, f"Cam {so} đã lên lại sau khởi động — bấm Kiểm tra lại để xem hình."
            return False, f"Cam {so} chưa lên lại sau 3 phút → ra điểm kiểm tra nguồn cam."
        if viec == "dat_port_http":
            for pth in [http] + list(range(8080, 8100)) + [80, 81, 82, 85, 88, 8000, 8001, 8002]:
                o2 = C.Onvif(dom, pth, cd.get("cam_user", "admin"), cd.get("cam_pw", ""))
                if C.mo(dom, pth, 2) and o2.co():
                    o2.dat_port(http, rtsp)
                    break
            else:
                return False, "Không tìm thấy cam để đặt lại port."
            for _ in range(20):
                if C.mo(dom, http, 3):
                    return True, f"Cam đã về port web {http} / video {rtsp}."
                time.sleep(3)
            return False, f"Đã gửi lệnh nhưng port {http} chưa mở từ ngoài → modem thiếu luật NAT {http}."
        if viec == "dat_port_rtsp":
            ov.co()
            ov.dat_port(http, rtsp)
            log(f"Đã đặt HTTP {http} / RTSP {rtsp} cho cam {so}. Chờ cam áp dụng …")
            for _ in range(20):
                if C.mo(dom, rtsp, 3):
                    return True, f"RTSP {rtsp} của cam {so} đã mở."
                time.sleep(3)
            return False, f"Đã đặt lại nhưng RTSP {rtsp} vẫn chưa mở từ ngoài → modem thiếu luật NAT {rtsp}."
        if viec == "khoi_phuc_mang":
            gw, dns = ov.doc_gw_dns()
            gw = gw or gw_dung
            if not gw:
                return False, "Không biết gateway đúng của điểm (cam trống gateway, chưa có hồ sơ lúc cài) → ra điểm chạy lại CamLink."
            ov.dat_gw_dns(gw)
            gw2, dns2 = ov.doc_gw_dns()
            return bool(gw2 and dns2), f"Gateway {gw2 or '(trống)'}, DNS {dns2 or '(trống)'} sau khi đặt lại."
        if viec == "nhap_lai_ddns":
            host = d.get("_host") or dom      # tên miền hỏng thì đi vào cam bằng IP dự phòng
            return nhap_ddns_qua(host, http, cd.get("cam_user", "admin"), cd.get("cam_pw", ""), dom, d.get("u", ""), d.get("p", ""))
        if viec in VIEC_MODEM:
            return sua_modem(d, so, viec, cd, http, rtsp)
        return False, f"Không có thao tác {viec}"
    except Exception as e:
        return False, f"{TEN_SUA.get(viec, viec)} lỗi: {str(e)[:120]}"


VIEC_MODEM = ("them_nat", "khoi_dong_modem")
CHUA_CO_CUA = ("Điểm này chưa có cửa vào modem từ xa (cài tay, hoặc lúc cài modem không cho mở) → chưa sửa modem từ xa được. "
               "Lần tới ghé điểm, chạy CamLink một lượt để app mở cửa này.")


def co_cua(ho_so):
    return int((ho_so or {}).get("web_modem") or 0)


def sua_modem(d, so, viec, cd, http, rtsp):
    """2.13.0 — sửa TRÊN MODEM từ xa, qua cửa đã mở lúc cài (tên miền:port → trang quản trị modem). Trả (xong, thông báo).
    them_nat = SOÁT luật mở port của cam này: thiếu → thêm lại; trỏ sai → báo đúng luật sai; đúng cả → cam không còn trên mạng (cần người tại điểm).
    Đăng nhập đúng MỘT lần, xong luôn đăng xuất."""
    import camlink_modem
    hs = d.get("_hs") or {}
    wm = co_cua(hs)
    if not wm:
        return False, CHUA_CO_CUA
    kieu = hs.get("modem_kieu") or ""
    if viec == "khoi_dong_modem" and kieu and not hasattr({"vnpt_ax3000": camlink_modem.VnptLuci, "owrt": camlink_modem.Owrt, "bcm": camlink_modem.Bcm}.get(kieu), "khoi_dong"):
        return False, "App chưa có lệnh khởi động lại cho loại modem này (cần mẫu trang modem — lần tới ở điểm bấm 'Thu mẫu thiết bị' gửi Claude). Chưa gửi lệnh nào tới modem."
    m, ly = camlink_modem.vao_tu_xa(d.get("_host") or d["domain"], wm, cd.get("modem_user", "admin"), cd.get("modem_pw", ""), kieu)
    if m is None:
        return False, f"Không vào được modem qua cửa từ xa (port {wm}): {ly}"
    try:
        if viec == "khoi_dong_modem":
            if not hasattr(m, "khoi_dong"):
                return False, "App chưa có lệnh khởi động lại cho loại modem này (cần mẫu trang modem). Chưa gửi lệnh khởi động lại."
            return m.khoi_dong()
        ip_cam = next((x.get("ip") for x in hs.get("cam", []) if int(x.get("so") or 0) == int(so)), "") or \
            next((x.get("ip") for x in hs.get("luat", []) if int(x.get("port") or 0) in (rtsp, http)), "")
        co = m.luat()
        if not ip_cam:      # 17/12: hồ sơ chưa lưu cam này → chỉ dùng IP quy ước khi CHÍNH modem thấy có máy ở đó, không thêm luật mò
            may = [x["ip"] for x in camlink_modem.ds_may(m)]
            dau = next((str(x).rsplit(".", 1)[0] for q, x in co if int(q) in C.HTTP + C.RTSP), "") or (may[0].rsplit(".", 1)[0] if may else "")
            uoc = f"{dau}.{C.IP_TU + int(so) - 1}"
            if not may:
                return False, (f"Vào được modem nhưng modem không cho đọc danh sách máy, hồ sơ lại chưa lưu IP của cam {so} → app không thêm luật mò. "
                               f"Vào Cài từ xa, nhập {d['domain']}, bấm Mở thêm cam qua modem rồi chọn IP của cam.")
            if uoc not in may:
                return False, (f"Modem không thấy cam {so} ở {uoc}. Các máy đang nối modem: {', '.join(may[:8])}. Cam {so} chưa nhận IP này hoặc đang mất nguồn → "
                               f"vào Cài từ xa, nhập {d['domain']}, bấm Mở thêm cam qua modem rồi chọn đúng IP cam.")
            ip_cam = uoc
        dung, them, sai, hong = [], [], [], []
        for ten, p in ((f"cam{so}", http), (f"cam{so}_rtsp", rtsp)):
            if (int(p), ip_cam) in co:
                dung.append(p)
                continue
            khac = [x for q, x in co if int(q) == int(p)]
            if khac:
                sai.append(f"port {p} đang trỏ về {khac[0]} (cần {ip_cam})")
                continue
            ok, tb = m.them_nat(ten, p, ip_cam)
            (them if ok else hong).append(p if ok else tb)
        if sai:
            return False, ("Luật mở port trên modem SAI: " + "; ".join(sai) + " → app chưa có lệnh xoá luật của modem này nên không ghi đè; "
                           "xoá luật sai trên trang modem (hoặc ra điểm chạy lại CamLink)." + (f" Đã thêm lại port {', '.join(map(str, them))}." if them else ""))
        if hong:
            return False, "Modem không nhận luật mở port: " + "; ".join(hong)
        if them:
            return True, f"đã mở lại port {', '.join(map(str, them))} → {ip_cam} trên modem" + (f" (port {', '.join(map(str, dung))} vẫn đúng)" if dung else "")
        return False, (f"Luật mở port trên modem ĐÚNG ({http}, {rtsp} → {ip_cam}) → cam {so} không còn trả lời trong mạng của điểm: "
                       "cam mất nguồn / lỏng dây / cam bị đổi IP → cần người tại điểm kiểm tra nguồn và dây cam.")
    finally:
        camlink_modem.dong(m)


def ai_xu_ly(p, c, da_lam=None):
    """Lỗi này thuộc ai: nhà mạng / điện lực · sửa từ xa được · cần người tại điểm · người giữ tài khoản."""
    tong, nhan, chu = str((p or {}).get("tong", "")), str((c or {}).get("nhan", "")), " ".join(da_lam or [])
    if "MẤT ĐIỆN / MẤT MẠNG" in tong or "IP NỘI BỘ" in tong:
        return "Nhà mạng / điện lực"
    if "TÊN MIỀN KHÔNG HOẠT ĐỘNG" in tong or "Sai user/pass" in nhan or "Không vào được modem" in chu:
        return "Người giữ tài khoản (No-IP / mật khẩu cam, modem)"
    if "cần người tại điểm" in chu or "chưa có cửa vào modem" in chu or "ra điểm" in chu:
        return "Cần người tại điểm"
    if any(v in CHAY_DUOC or v in VIEC_MODEM for v in (c or {}).get("sua", [])):
        return "Sửa từ xa được (bấm Sửa từ xa lần nữa)"
    return "Cần người tại điểm"


# ------------------------------------------------------------------ SỬA TẤT CẢ (người dùng bấm)
CHAY_DUOC = ("khoi_dong_cam", "dat_port_rtsp", "dat_port_http", "khoi_phuc_mang", "nhap_lai_ddns", "tra_ten_mien")


def _gan_doi_chieu(kq, ma, diem_kq):
    """Gắn vào kết quả kiểm các số tính theo đúng nguồn của Trang chủ (tổng cam kế hoạch, cam lên trong kế hoạch, điểm lệch số cam)."""
    try:
        import camlink_core as K
        dc = K.doi_chieu_kiem(ma, diem_kq)
        for k in ("tong_kh", "dat_kh", "lech", "chua_ghi", "diem_mat"):
            kq.pop(k, None)
        kq.update(dc)
    except Exception:
        pass
    return kq


def _bo_dong_bam(viec):
    return [v for v in viec if not v.startswith("Bấm Sửa") and "bấm nút Sửa" not in v and not v.startswith("App đã tự thử")]


def _tinh_lai(kq, diem):
    ds = kq["diem"]
    kq["tong_cam"] = sum(len(p["cam"]) for p in ds)
    kq["dat"] = sum(1 for p in ds for c in p["cam"] if c["muc"] == XANH)
    kq["tong_quet"] = sum(p.get("so_quet", 0) for p in ds)
    kq["khong_thay"] = sum(1 for p in ds for c in p["cam"] if c.get("khong_thay"))
    kq["so_cam_la"] = sum(1 for p in ds for c in p["cam"] if c.get("them"))
    dem = {}
    for p in ds:
        if p["muc"] == DO and not any(c["muc"] == XANH for c in p["cam"]) and p["tong"].isupper():
            dem[p["tong"]] = dem.get(p["tong"], 0) + 1
        else:
            for c in p["cam"]:
                if c["muc"] != XANH:
                    dem[c.get("nhan", "")] = dem.get(c.get("nhan", ""), 0) + 1
    kq["nhom_loi"] = dem
    _gan_doi_chieu(kq, kq.get("ma", ""), ds)
    return kq


def sua_tat_ca(goc, da, ma, kq, cd, log=print, chi_diem=None, chi_cam=None, bo_viec=(), chi_viec=None, xep=None, tung_viec=False, truoc=None):
    """Gom MỌI vấn đề trong kết quả kiểm tra → chạy hết các cách sửa app làm được → kiểm tra lại →
    báo cáo từng vấn đề: HOÀN THÀNH, hoặc CHƯA kèm nguyên nhân + giải pháp.
    20/12 (sửa ngay trên khung cam rớt, anh Huan chốt) — các tham số thêm, mặc định = cách chạy cũ:
    chi_cam = chỉ các cam có port web này · bo_viec / chi_viec = bỏ / chỉ chạy các lệnh này · xep = {lệnh: độ nặng} chạy nhẹ trước ·
    tung_viec = mỗi cam một lệnh rồi kiểm lại (lệnh nhẹ đã ăn thì thôi lệnh nặng) · truoc(m, v) → câu lý do nếu KHÔNG được chạy lệnh v."""
    diem = da["diem"]
    hs_all = dict(da.get("ho_so") or {})
    for p in kq["diem"]:      # cửa modem thợ thêm tay, app thấy lúc kiểm tra
        if p.get("cua_modem") and not co_cua(hs_all.get(p["stt"])):
            hs_all[p["stt"]] = dict(hs_all.get(p["stt"]) or {}, web_modem=p["cua_modem"])
    duoc = lambda stt, v: (v in CHAY_DUOC or v in VIEC_MODEM) and v not in bo_viec and (chi_viec is None or v in chi_viec)      # việc trên modem: điểm chưa có cửa thì sua() tự nói rõ, không đăng nhập mò
    thu_tu = lambda ds: sorted(ds, key=lambda v: xep.get(v, 5)) if xep else ds
    muc_sua, dong_diem = [], set()
    for p in kq["diem"]:
        if chi_diem and p["stt"] not in chi_diem:      # sửa đúng (các) điểm được chỉ định; điểm khác không đụng tới
            continue
        ca_diem = p["muc"] == DO and p["tong"].isupper() and not any(c["muc"] == XANH for c in p["cam"])
        cams = [c for c in p["cam"] if c["muc"] != XANH and (not chi_cam or c["http"] in chi_cam)]
        if ca_diem and cams and not any("them_nat" in c.get("sua", []) for c in cams):      # soát modem thì phải làm cho TỪNG cam
            cams = cams[:1]
        for c in cams:
            chay = thu_tu([v for v in c.get("sua", []) if duoc(p["stt"], v)])
            muc_sua.append({"stt": p["stt"], "ten": p["ten"], "domain": p["domain"], "so": c["so"], "http": c["http"],
                            "ca_diem": ca_diem, "van_de": p["tong"] if ca_diem else c.get("nhan", ""),
                            "nguyen_nhan_truoc": c.get("nguyen_nhan", ""), "chay": chay, "da_lam": [],
                            "gw_dung": c.get("gw_dung", ""),
                            "trung": any("Cùng một cam" in x for x in c.get("canh_bao", []))})
    log((f"SỬA ĐIỂM {', '.join(chi_diem)}" if chi_diem else "SỬA TẤT CẢ") + f": {len(muc_sua)} vấn đề")
    for vong in range(8 if tung_viec else 3):   # sửa → kiểm lại → còn việc sửa được (vd mất cấu hình sau khởi động) thì làm tiếp
        dong_diem = set()
        for m in muc_sua:
            for v in m["chay"]:
                if v in m.setdefault("da_chay", []):
                    continue
                if tung_viec and m.get("vua_chay") == vong:
                    break      # mỗi cam một lệnh mỗi vòng: kiểm lại xong mới quyết có cần lệnh nặng hơn không
                m["da_chay"].append(v)
                ly_do = truoc(m, v) if truoc else ""
                if ly_do:
                    m["da_lam"].append(f"{TEN_SUA[v]}: chưa làm — {ly_do}")
                    continue
                if v == "nhap_lai_ddns" and m.get("trung"):
                    m["da_lam"].append("Không nhập lại DDNS: cam này đang xuất hiện ở nhiều tên miền, phải xác định cam thuộc điểm nào trước (tránh ghi đè DDNS của điểm khác).")
                    continue
                if v in VIEC_MODEM and not co_cua(hs_all.get(m["stt"])):      # điểm chưa có cửa modem: nói thật, không đăng nhập mò, không quét lại vô ích
                    m["da_lam"].append(f"{TEN_SUA[v]}: chưa được — {CHUA_CO_CUA}")
                    continue
                m["vua_chay"] = vong
                log(f"🔧 Điểm {m['stt']} cam {m['so']}: {TEN_SUA[v]} …")
                if v == "tra_ten_mien":
                    ok, tb = tra_ten_mien(da, next(x for x in kq["diem"] if x["stt"] == m["stt"]), cd, log)
                    m["da_lam"].append(f"{TEN_SUA[v]}: {'xong' if ok else 'chưa được'} — {tb}")
                    dong_diem.add(m["stt"])
                    continue
                ok, tb = sua(dict(diem[m["stt"]], _hs=hs_all.get(m["stt"]) or {}), m["so"], v, cd, log, m.get("gw_dung", ""))
                m["da_lam"].append(f"{TEN_SUA[v]}: {'xong' if ok else 'chưa được'} — {tb}")
                if v in VIEC_MODEM and not ok:
                    m["tb_modem"] = tb      # điều app vừa thấy TRÊN MODEM là nguyên nhân sát nhất
                dong_diem.add(m["stt"])
        if not dong_diem:
            break
        log("Kiểm tra lại các điểm vừa sửa …")
        moi = kiem_du_an(goc, da, ma, cd, log, chi_diem=sorted(dong_diem), tu_sua=False)
        theo = {p["stt"]: p for p in moi["diem"]}
        kq["diem"] = [theo.get(p["stt"], p) for p in kq["diem"]]
        theo = {p["stt"]: p for p in kq["diem"]}
        for m in muc_sua:   # việc sửa mới lộ ra sau vòng trước
            c = next((x for x in theo[m["stt"]]["cam"] if x["http"] == m["http"]), None)
            if c and c["muc"] != XANH:
                m["chay"] = thu_tu([v for v in c.get("sua", []) if duoc(m["stt"], v)])
                m["gw_dung"] = c.get("gw_dung", "")
            elif tung_viec:
                m["chay"] = []      # cam đã lên: không chạy nốt lệnh nặng còn lại
    theo = {p["stt"]: p for p in kq["diem"]}
    bao_cao = []
    for m in muc_sua:
        p = theo[m["stt"]]
        c = next((x for x in p["cam"] if x["http"] == m["http"]), None)
        xong = c is not None and c["muc"] == XANH and bool(m.get("da_chay"))
        dong = {"diem": f"{m['stt']}. {m['ten']}", "cam": "cả điểm" if m["ca_diem"] else f"cam {m['so']} (port {m['http']})",
                "van_de": m["van_de"], "da_lam": m["da_lam"] or ["App không có cách sửa từ xa cho lỗi này"],
                "ket_qua": "HOÀN THÀNH" if xong else "CHƯA"}
        if not xong:
            dong["nguyen_nhan"] = (c or {}).get("nguyen_nhan") or m["nguyen_nhan_truoc"]
            gp = _bo_dong_bam((c or {}).get("viec") or (p.get("viec") or []))
            if any(v in VIEC_MODEM for v in (c or {}).get("sua", [])) and not co_cua(hs_all.get(m["stt"])):
                dau = [g for g in gp if g.startswith("Thực tế quét")]
                gp = dau + [CHUA_CO_CUA] + [g for g in gp if g not in dau and "web modem" not in g]
            if m.get("tb_modem"):
                dong["nguyen_nhan"] = m["tb_modem"]
            dong["ai"] = ai_xu_ly(p, c, m["da_lam"])
            gp = [f"Ai xử lý: {dong['ai']}"] + gp
            dong["giai_phap"] = gp or ["Ra điểm kiểm tra trực tiếp."]
        bao_cao.append(dong)
    kq["bao_cao_sua"] = bao_cao
    kq["luc_sua"] = time.strftime("%d/%m/%Y %H:%M")
    _tinh_lai(kq, diem)
    xong = sum(1 for b in bao_cao if b["ket_qua"] == "HOÀN THÀNH")
    log(f"→ Sửa tất cả: {xong}/{len(bao_cao)} vấn đề HOÀN THÀNH")
    try:
        with _KHOA_LS:      # bảng kq do màn hình gửi về chỉ có điểm đang hiện → mang theo kết quả cũ của điểm khác, không ghi đè mất
            ghi_lich_su(goc, ma, mang_theo_diem_cu(doc_lich_su(goc, ma), kq))
    except OSError:
        pass
    return kq


# ------------------------------------------------------------------ BẢN ĐỒ + PHIẾU BÁO MẠNG
MAU_MAP = {"xanh": "#1D7A46", "vang": "#C88A00", "do": "#B42318"}


def phieu_bao_mang(kq, p, ho_so=None):
    """Phiếu gửi bên nhà mạng/người không nắm địa bàn: vị trí dẫn đường được + dữ liệu để tra đường truyền."""
    hs = ho_so or {}
    cam_hong = [c for c in p["cam"] if c["muc"] != XANH]
    dong = [f"PHIẾU BÁO SỰ CỐ ĐIỂM CAMERA — {kq['du_an']}",
            f"Điểm {so_diem(p)}: {p['ten']}",
            f"Vị trí (bấm để dẫn đường): {p.get('map') or p.get('map_goc') or 'chưa có toạ độ'}",
            (f"Toạ độ: {p['lat']:.6f}, {p['lng']:.6f}" if p.get("lat") else "Toạ độ: chưa có"),
            f"Tên miền: {p['domain']} → IP hiện tại: {p.get('ip') or 'không phân giải'}",
            f"IP WAN lúc lắp đặt: {hs.get('wan') or 'chưa ghi'}" + (f" ({hs.get('luc')})" if hs.get("luc") else ""),
            f"Hiện tượng: {p['tong']}",
            f"Phát hiện lúc: {p.get('luc') or kq['luc']}"]
    if p.get("canh_bao"):
        dong += ["Cảnh báo: " + " | ".join(p["canh_bao"])]
    for c in cam_hong:
        dong.append(f"  - Cam {c['so']} (port {c['http']}): {c.get('nguyen_nhan', '')}")
    viec = (p.get("viec") or (cam_hong[0].get("viec") if cam_hong else [])) or []
    if viec:
        dong.append("Đề nghị kiểm tra: " + " ".join(f"({i + 1}) {v}" for i, v in enumerate(viec[:3])))
    dong.append("Khi tới điểm: gọi lại số trên phiếu, chụp đèn modem (PON/LOS/LAN) gửi về.")
    return "\n".join(dong)


LEAFLET = os.environ.get("CAMLINK_LEAFLET", "file:///android_asset/")   # thư viện bản đồ đóng gói sẵn trong app


def ban_do_html(kq, goc):
    """Bản đồ các điểm (Leaflet/OpenStreetMap) tô màu theo tình trạng — mở offline-first trong WebView, tải tile khi có mạng."""
    import html as H
    ds = []
    for p in kq["diem"]:
        if not p.get("lat"):
            continue
        hong = [c for c in p["cam"] if c["muc"] != XANH]
        nd = f"<b>Điểm {so_diem(p)}. {H.escape(p['ten'])}</b><br>{H.escape(p['tong'])}<br>{H.escape(p['domain'])}"
        for c in hong[:3]:
            nd += f"<br>• Cam {c['so']}: {H.escape(c.get('nhan', ''))}"
        nd += f"<br><a href='{p['map']}'>Dẫn đường</a> · <a href='camlink://phieu/{p['stt']}'>Phiếu báo mạng</a>"
        ds.append({"lat": p["lat"], "lng": p["lng"], "mau": MAU_MAP[p["muc"]], "stt": p["stt"], "nd": nd, "muc": p["muc"]})
    thieu = [p["stt"] for p in kq["diem"] if not p.get("lat")]
    data = json.dumps(ds, ensure_ascii=False)
    page = f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="stylesheet" href="{LEAFLET}leaflet.css"><script src="{LEAFLET}leaflet.js"></script>
<style>html,body,#m{{height:100%;margin:0}}.l{{position:absolute;top:8px;left:50px;z-index:1000;background:#fff;padding:6px 10px;border-radius:8px;font:13px sans-serif;box-shadow:0 1px 4px #0004}}
.n{{color:#fff;font:bold 12px sans-serif;text-align:center;line-height:26px}}</style></head><body><div id="m"></div>
<div class="l"><b>{H.escape(kq['du_an'])}</b> · {kq['luc']}<br>🟢 đạt · 🟡 lỗi cấu hình · 🔴 mất điện/mạng{'<br>Chưa có toạ độ: điểm ' + ', '.join(thieu) if thieu else ''}</div>
<script>var D={data};var m=L.map('m');L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png',{{maxZoom:19,attribution:'© OpenStreetMap'}}).addTo(m);
m.on('tileerror',function(){{document.querySelector('.l').insertAdjacentHTML('beforeend','<br><span style=color:#B42318>Không tải được nền bản đồ (không có mạng) — vẫn hiện vị trí tương đối các điểm</span>')}});var g=L.featureGroup();D.forEach(function(d){{var ic=L.divIcon({{className:'',html:'<div class="n" style="background:'+d.mau+';width:26px;height:26px;border-radius:13px;border:2px solid #fff;box-shadow:0 0 4px #0008">'+d.stt+'</div>',iconSize:[26,26],iconAnchor:[13,13]}});
L.marker([d.lat,d.lng],{{icon:ic,zIndexOffset:d.muc=='do'?1000:(d.muc=='vang'?500:0)}}).bindPopup(d.nd).addTo(g)}});g.addTo(m);
if(D.length)m.fitBounds(g.getBounds().pad(0.2));else m.setView([16,107],6);</script></body></html>"""
    f = os.path.join(goc, "ketqua", f"BanDo_{kq['ma']}.html")
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(page)
    return f


def xuat_khao_sat_hieu_chinh(goc, da, kq):
    """File khảo sát ĐÃ HIỆU CHỈNH theo thực tế: giữ cột gốc + cột thực tế + lý do, để thay cho file cũ."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Khao sat hieu chinh"
    ws.append([f"FILE KHẢO SÁT HIỆU CHỈNH THEO THỰC TẾ — {da['ten']} — kiểm {kq['luc']}"]); ws["A1"].font = Font(bold=True, size=13)
    ws.append(["No", "Tên điểm", "Domain", "Camera (file)", "Camera BS (file)", "Tổng (file)", "Cam thực tế quét", "Cam BS thực tế",
               "Trạng thái hôm nay", "Lý do hiệu chỉnh", "Toạ độ"])
    for c in ws[2]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="0F5D8C")
    hc = {}
    for h in kq.get("hieu_chinh", []):
        hc.setdefault(h["stt"], []).append(h)
    theo = {p["stt"]: p for p in kq["diem"]}
    for stt, d in xep_so(da["diem"].items(), lambda x: so_diem(dict(x[1], stt=x[0]))):
        if d.get("da_bo"):
            continue      # điểm đã bỏ / dời: không thuộc hệ thống hiện tại
        p = theo.get(stt, {})
        so_f, bs_f = int(d.get("so") or 0), int(d.get("bs") or 0)
        hs = hc.get(stt, [])
        so_t = hs[-1]["moi"] if hs else (p.get("quet") or {}).get("so_quet", so_f)
        bs_t = hs[-1]["bs_moi"] if hs else bs_f
        ws.append([so_diem(dict(d, stt=stt)), d["ten"], d["domain"], so_f - bs_f, bs_f, so_f, so_t, bs_t, p.get("tong", ""),
                   "\n".join(h["ly_do"] for h in hs), (f"{p['lat']:.6f}, {p['lng']:.6f}" if p.get("lat") else "")])
        if hs:
            for cell in ws[ws.max_row]:
                cell.fill = PatternFill("solid", fgColor="FFF1C7"); cell.alignment = Alignment(wrap_text=True, vertical="top")
    for col, w in zip("ABCDEFGHIJK", [5, 30, 30, 12, 14, 10, 14, 13, 18, 60, 22]):
        ws.column_dimensions[col].width = w
    f = os.path.join(goc, "ketqua", f"KhaoSat_HieuChinh_{kq['ma']}_{time.strftime('%Y%m%d_%H%M')}.xlsx")
    wb.save(f)
    return f


# ------------------------------------------------------------------ 2.10: MÀN RADA — bản đồ toàn tuyến, quét tới đâu đổi màu tới đó
def rada_html(da, ma, ls, goc):
    """Trang rada cho màn Kiểm tra từ xa: mọi điểm của dự án theo toạ độ, màu theo lần kiểm trước; app gọi JS rada.bd/kq/tt để cập nhật lúc quét.
    Không có mạng / không có toạ độ vẫn chạy: điểm xếp trên vòng rada."""
    import html as H
    truoc = {str(p.get("stt")): p.get("muc", "") for p in (ls or {}).get("diem", [])}
    td = da.get("toa_do", {})
    ds = []
    for k, d in sorted(da.get("diem", {}).items(), key=lambda x: int(x[0]) if str(x[0]).isdigit() else 0):
        if not d.get("domain"):
            continue
        t = td.get(k)
        ds.append({"stt": str(k), "so": str(d.get("so_lm") or k), "ten": d.get("ten", ""), "lat": t[0] if t else None, "lng": t[1] if t else None, "muc": truoc.get(str(k)) or "chua"})
    data = json.dumps(ds, ensure_ascii=False)
    ten = H.escape(da.get("ten", ""))
    page = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<link rel="stylesheet" href="__LF__leaflet.css"><script src="__LF__leaflet.js"></script>
<style>
html,body{height:100%;margin:0;background:#06121b;overflow:hidden;font-family:sans-serif;-webkit-user-select:none}
#m{position:absolute;inset:0;background:#06121b}
.leaflet-tile-pane{filter:invert(1) hue-rotate(185deg) brightness(.75) contrast(1.15) saturate(.45)}
.leaflet-container{background:#06121b}.leaflet-control-attribution{background:#06121bcc!important;color:#5f8090!important;font-size:8px}.leaflet-control-attribution a{color:#5f8090!important}
.leaflet-control-zoom a{background:#0b2230!important;color:#7fe3c8!important;border-color:#16394b!important}
#luoi{position:absolute;inset:0;pointer-events:none;background:
 radial-gradient(circle at 50% 50%,transparent 0 18%,#45d1aa22 18.2% 18.6%,transparent 18.8% 36%,#45d1aa1c 36.2% 36.6%,transparent 36.8% 54%,#45d1aa16 54.2% 54.6%,transparent 54.8%),
 linear-gradient(#45d1aa14,#45d1aa14) 50% 0/1px 100% no-repeat,linear-gradient(#45d1aa14,#45d1aa14) 0 50%/100% 1px no-repeat}
#tia{position:absolute;left:50%;top:50%;width:220vmax;height:220vmax;margin:-110vmax 0 0 -110vmax;pointer-events:none;border-radius:50%;opacity:0;transition:opacity .6s;
 background:conic-gradient(from 0deg,transparent 0deg,transparent 300deg,#45d1aa05 310deg,#45d1aa55 359deg,#b8fff0aa 360deg);animation:xoay 3.2s linear infinite}
body.quet #tia{opacity:1}
@keyframes xoay{to{transform:rotate(360deg)}}
.d{width:26px;height:26px;border-radius:50%;color:#04121a;font:bold 12px sans-serif;text-align:center;line-height:26px;position:relative;border:2px solid #06121b;box-sizing:border-box}
.d.xanh{background:#45d1aa;box-shadow:0 0 10px #45d1aa}.d.vang{background:#f0b429;box-shadow:0 0 10px #f0b429}
.d.do{background:#ff5a5a;box-shadow:0 0 12px #ff5a5a;color:#fff}.d.chua{background:#5f7a8a;box-shadow:0 0 6px #5f7a8a}
.d.mo{opacity:.3;box-shadow:none!important;filter:saturate(.4)}
.d.loe{animation:loe .7s ease-out}
@keyframes loe{0%{transform:scale(.6);opacity:.3}45%{transform:scale(1.7);box-shadow:0 0 26px 10px #b8fff0}100%{transform:scale(1)}}
.d.dang::after{content:"";position:absolute;left:50%;top:50%;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;border:2px solid #b8fff0;animation:song 1s ease-out infinite}
@keyframes song{from{transform:scale(1);opacity:.9}to{transform:scale(3.2);opacity:0}}
body:not(.quet) .d.do{animation:nhay 1.1s ease-in-out infinite}
@keyframes nhay{50%{box-shadow:0 0 22px 6px #ff5a5a;transform:scale(1.15)}}
#hud{position:absolute;left:8px;top:8px;z-index:1000;color:#b8fff0;background:#06121bd9;border:1px solid #16394b;border-radius:10px;padding:7px 10px;max-width:72%}
#hud .t{font:bold 13px sans-serif;color:#e9fbf6;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#hud .s{font:11px monospace;color:#7fe3c8;margin-top:2px;letter-spacing:.3px}
#hud .n{font:bold 20px sans-serif;margin-top:3px}#hud .n b{color:#45d1aa}#hud .n i{font-style:normal;color:#ff7a7a;font-size:13px;margin-left:8px}
#tt{position:absolute;right:8px;top:8px;z-index:1000;font:bold 22px monospace;color:#45d1aa;background:#06121bd9;border:1px solid #16394b;border-radius:10px;padding:6px 9px}
#thieu{position:absolute;left:0;right:0;bottom:0;z-index:1000;padding:6px 8px;background:linear-gradient(transparent,#06121bf0 40%);white-space:nowrap;overflow-x:auto;display:none}
#thieu span{font:10px sans-serif;color:#7f9aa8;margin-right:6px}#thieu .d{display:inline-block;margin-right:6px;vertical-align:middle}
#gia{position:absolute;inset:0;display:none}#gia .d{position:absolute;margin:-13px 0 0 -13px}
</style></head><body>
<div id="m"></div><div id="gia"></div><div id="luoi"></div><div id="tia"></div>
<div id="hud"><div class="t">__TEN__</div><div class="s" id="hs">SẴN SÀNG</div><div class="n" id="hn"></div></div><div id="tt"></div>
<div id="thieu"><span>Chưa có toạ độ:</span></div>
<script>
var D=__DATA__,nut={},coTD=D.filter(function(d){return d.lat!=null}),khong=D.filter(function(d){return d.lat==null});
function tao(d){var e=document.createElement('div');e.className='d '+(d.muc||'chua');e.textContent=d.so||d.stt;e.title=d.ten;
 e.onclick=function(ev){ev.stopPropagation();location.href='camlink://diem/'+encodeURIComponent(d.stt)};nut[d.stt]=e;return e}
var m=null;
try{ if(window.L&&coTD.length){ m=L.map('m',{zoomControl:true,attributionControl:true});
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© OpenStreetMap'}).addTo(m);
  var g=L.featureGroup();
  coTD.forEach(function(d){var ic=L.divIcon({className:'',html:'',iconSize:[26,26],iconAnchor:[13,13]});var mk=L.marker([d.lat,d.lng],{icon:ic}).addTo(g);
    mk.on('add',function(){var el=mk.getElement();if(el&&!el.firstChild)el.appendChild(nut[d.stt]||tao(d))});tao(d);});
  g.addTo(m); g.eachLayer(function(mk){var el=mk.getElement();if(el&&!el.firstChild){var ll=mk.getLatLng();var d=coTD.filter(function(x){return x.lat==ll.lat&&x.lng==ll.lng})[0];if(d)el.appendChild(nut[d.stt])}});
  m.fitBounds(g.getBounds().pad(0.25)); if(coTD.length==1)m.setZoom(15);
 } }catch(e){m=null}
var xep = m ? khong : D;
if(!m){ var gia=document.getElementById('gia'); gia.style.display='block'; document.getElementById('m').style.display='none';
  xep.forEach(function(d,i){var n=xep.length,v=i%2?0.34:0.2,r=(n<7?0.27:v)*Math.min(innerWidth,innerHeight)*1.25,a=2*Math.PI*i/n-Math.PI/2;
    var e=tao(d);e.style.left=(innerWidth/2+r*Math.cos(a))+'px';e.style.top=(innerHeight/2+r*Math.sin(a)*0.8)+'px';gia.appendChild(e)}); }
else if(khong.length){ var th=document.getElementById('thieu'); th.style.display='block'; khong.forEach(function(d){th.appendChild(tao(d))}) }
function dem(){var x=0,l=0,n=0,q=0;for(var k in nut){n++;var e=nut[k];if(e.classList.contains('mo'))continue;q++;
  if(e.classList.contains('xanh'))x++;else if(e.classList.contains('do')||e.classList.contains('vang'))l++}
 document.getElementById('hn').innerHTML=(q<n?'đã quét <b>'+q+'</b>/'+n:'<b>'+x+'</b>/'+n+' điểm đạt')+(l?'<i>'+l+' điểm lỗi</i>':'')}
window.addEventListener('resize',function(){ if(m){m.invalidateSize();try{m.fitBounds(g.getBounds().pad(0.25));if(coTD.length==1)m.setZoom(15)}catch(e){}}
 else{var n=xep.length;xep.forEach(function(d,i){var v=i%2?0.34:0.2,r=(n<7?0.27:v)*Math.min(innerWidth,innerHeight)*1.25,a=2*Math.PI*i/n-Math.PI/2,e=nut[d.stt];
   e.style.left=(innerWidth/2+r*Math.cos(a))+'px';e.style.top=(innerHeight/2+r*Math.sin(a)*0.8)+'px'})} });
window.rada={
 batDau:function(){for(var k in nut){nut[k].className='d chua mo'}document.body.classList.add('quet');document.getElementById('hs').textContent='ĐANG QUÉT…';dem()},
 bd:function(s){var e=nut[s];if(e)e.classList.add('dang');document.body.classList.add('quet')},
 kq:function(s,muc){var e=nut[s];if(!e)return;e.className='d loe '+(muc||'chua');dem()},
 tatCa:function(o){for(var s in o)if(nut[s])nut[s].className='d '+(o[s]||'chua');dem()},
 tt:function(pct,chu){document.body.classList.add('quet');document.getElementById('tt').textContent=pct+'%';document.getElementById('hs').textContent='ĐANG QUÉT · '+chu},
 xong:function(chu){document.body.classList.remove('quet');for(var k in nut)nut[k].classList.remove('dang');document.getElementById('tt').textContent='';document.getElementById('hs').textContent=chu||'ĐÃ QUÉT XONG';dem()},
 chon:function(s){var e=nut[s];if(e){e.classList.add('dang');setTimeout(function(){e.classList.remove('dang')},2500)}}
};
dem();
</script></body></html>""".replace("__LF__", LEAFLET).replace("__TEN__", ten).replace("__DATA__", data)
    f = os.path.join(goc, "ketqua", f"Rada_{ma}.html")
    os.makedirs(os.path.dirname(f), exist_ok=True)
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(page)
    return f
