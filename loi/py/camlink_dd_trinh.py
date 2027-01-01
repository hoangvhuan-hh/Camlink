# CamLink — trình nói chuyện với thiết bị THẬT cho dự án một địa điểm (bộ điều phối: camlink_diadiem.cai).
# Dùng lại các hàm đã chạy thực chiến ở loại A (modem, ONVIF, DDNS, Oryza/UNV khai báo lần đầu) — không sửa chúng.
# ⚠ Chưa thử trên thiết bị thật: thêm kênh / đổi IP đầu ghi (ISAPI theo tài liệu), kiểm kênh đầu ghi qua RTSP. Hik/Dahua chưa kích hoạt: chưa hỗ trợ.
import re, time, socket
import requests
import camlink_dt as C, camlink_modem as M, camlink_tuxa as T, camlink_daughi as DG, camlink_oryza, camlink_unv


class TrinhThat:
    def __init__(self, gw, hang_dau_ghi="hik", cho_dns=300):
        self.gw, self.hang_dg, self.cho_dns = gw, hang_dau_ghi, cho_dns
        self.host_ngoai = ""
        self.noi_bo = False          # 30/12: điểm không modem / không Internet (bộ điều phối bật) → không hỏi IP ngoài, không chờ tên miền
        self.cho_kenh = 40           # giây chờ kênh vừa thêm nối xong trên đầu ghi

    # ---- bước 1, 2
    def wifi_ok(self, gw):
        return C.mo(gw, 80, 1.5) or C.mo(gw, 443, 1.5)

    def modem_vao(self, gw, user, pw, log):
        mdm = None
        try:
            mdm = M.chuan_bi(gw, user, pw, log, C.pass_modem_yeu, [], C.cho_khoa)
        except Exception as e:
            log(f"   · Trang quản trị modem: {str(e)[:80]}")
        igd = None
        try:
            igd = C.upnp_tim()
        except Exception:
            pass
        if mdm is None and not igd:
            k = dict(M.KET)
            cau = {"sai": "Sai user hoặc mật khẩu modem", "khoa": "Modem đang khoá đăng nhập (nhập sai nhiều lần) — chờ 3 phút rồi nhập lại",
                   "noi_khac": "Trang modem đang mở ở máy khác — đăng xuất ở máy đó"}.get(k.get("loai"), k.get("cau") or "App chưa vào được modem này")
            return None, cau
        return {"mdm": mdm, "igd": igd}, ""

    # ---- cam
    def cam_trang_thai(self, ip, port, user, ds_pw):
        if not C.mo(ip, port, 1.5):
            return "khong_thay", None
        try:
            if camlink_oryza.la_oryza(ip, port) and camlink_oryza.da_khai_bao(ip, port) is False:
                return "chua_kich_hoat", None
        except Exception:
            pass
        try:
            r = requests.get(f"http://{ip}:{port}/SDK/activateStatus", timeout=4)
            if r.status_code == 200 and re.search(r"<Activated>\s*false", r.text, re.I):
                return "chua_kich_hoat", None
        except requests.RequestException:
            pass
        for pw in ds_pw:
            ov = C.Onvif(ip, port, user, pw)
            try:
                if ov.co():
                    ov.thong_tin()
                    return "ok", pw
            except Exception:
                continue
            try:
                h = DG.doc(ip, port, user, pw, self.gw.rsplit(".", 1)[0])
                if h and h.get("trang_thai") == "ok":
                    return "ok", pw
            except Exception:
                pass
        return "sai_mk", None

    def cam_kich_hoat(self, ip, port, pw, hang):
        try:
            if camlink_oryza.la_oryza(ip, port):
                return bool(camlink_oryza.khai_bao_lan_dau(ip, port, "admin", pw)[0])
        except Exception:
            pass
        try:
            tt = camlink_unv.khai_bao_lan_dau(ip, port, "admin", pw)[0]
            if tt in ("san", "moi"):
                return True
        except Exception:
            pass
        return False        # Hik / Dahua chưa kích hoạt: chưa hỗ trợ (chờ mẫu thật) → cam sang danh sách "chưa kích hoạt"

    def cam_dat_ip(self, ip, port, user, pw, ip_moi):
        ov = C.Onvif(ip, port, user, pw)
        if ov.co():
            token, _ = ov.token_mang()
            ov.dat_ip(token, ip_moi)
        else:
            DG.dat_ip_isapi(ip, port, user, pw, ip_moi, self.gw)
        if not C.cho_len(ip_moi, port, 90):
            return False
        if self.noi_bo:      # mạng không có modem: không có cổng mạng / DNS nào để khai
            return True
        try:
            C.Onvif(ip_moi, port, user, pw).dat_gw_dns(self.gw)
        except Exception:
            pass
        return True

    # ---- đầu ghi
    def dg_dat_ip(self, d, user, pw, ip_moi):
        port = int(d.get("http") or 80)
        DG.dat_ip_isapi(d["ip"], port, user, pw, ip_moi, self.gw)
        return C.cho_len(ip_moi, port, 120)

    def dg_them_kenh(self, d_ip, d_port, user, pw, kenh, cam_ip, cam_user, cam_pw, hang):
        return DG.them_kenh(d_ip, d_port, user, pw, kenh, cam_ip, cam_user, cam_pw, hang)

    def dat_ddns(self, loai, ip, port, user, pw, hang, dom, du, dp):
        try:
            if camlink_oryza.la_oryza(ip, port):
                camlink_oryza.dat_ddns(ip, port, user, pw, dom, du, dp); return True
        except Exception:
            pass
        if hang == "dahua":
            C.ddns_dahua(ip, port, user, pw, dom, du, dp)
        elif hang == "unv":
            camlink_unv.dat_ddns(ip, port, user, pw, dom, du, dp)
        else:
            C.ddns_isapi(ip, port, user, pw, dom, du, dp)
        return True

    # ---- modem
    def modem_mo(self, m, luat, log):
        mo = 0
        for l in luat:
            ok = False
            if m.get("igd"):
                try:
                    ma, t = C.upnp_goi(m["igd"], "AddPortMapping", {"NewRemoteHost": "", "NewExternalPort": l["ngoai"], "NewProtocol": "TCP",
                                       "NewInternalPort": l["trong_cong"], "NewInternalClient": l["trong_ip"], "NewEnabled": 1,
                                       "NewPortMappingDescription": l["ten"], "NewLeaseDuration": 0})
                    ok = ma == 200 or "718" in t or "Conflict" in t
                except Exception:
                    ok = False
            if not ok and m.get("mdm") is not None:
                try:
                    ok, tb = m["mdm"].them_nat(l["ten"], l["ngoai"], l["trong_ip"], l["trong_cong"])
                    if not ok:
                        log(f"   ✖ {tb}")
                except Exception as e:
                    log(f"   ✖ cổng {l['ngoai']}: {str(e)[:80]}")
            mo += 1 if ok else 0
        log(f"   {'✔' if mo == len(luat) else '⚠'} Mở {mo}/{len(luat)} cổng trên modem")
        return mo

    # ---- kiểm từ ngoài (quy tắc 11: tên miền vừa đặt thì chờ về đúng IP, tối đa 5 phút)
    def _host(self, dom, log=None):
        if self.noi_bo:
            return dom
        if self.host_ngoai:
            return self.host_ngoai
        ngoai = C.hoi_ip_ngoai()
        if dom:
            het = time.time() + self.cho_dns
            while time.time() < het:
                try:
                    if not ngoai or socket.gethostbyname(dom) == ngoai:
                        self.host_ngoai = dom
                        return dom
                except OSError:
                    pass
                if log:
                    log(f"   chờ tên miền {dom} về đúng IP điểm … còn {int(het - time.time())} giây")
                time.sleep(10)
            if log:
                log(f"   ⚠ Tên miền {dom} chưa về IP điểm sau {self.cho_dns} giây → kiểm bằng IP {ngoai}")
        self.host_ngoai = ngoai or dom
        return self.host_ngoai

    def kiem_ngoai(self, dom, luat, log):
        h = self._host(dom, log)
        kq = {}
        for l in luat:
            ok = False
            for _ in range(4):          # dịch vụ vừa đổi cổng / đổi IP lên chậm: thử lại 4 lần cách 5 giây
                if T.cham(h, l["ngoai"], 4) == "mo":
                    ok = True
                    break
                time.sleep(5)
            kq[l["ngoai"]] = ok
        return kq

    def kenh_len(self, dom, rtsp_ngoai, kenh, user, pw):
        h = self._host(dom)
        duong = [f"/Streaming/Channels/{int(kenh)}02", f"/cam/realmonitor?channel={int(kenh)}&subtype=1"]
        if self.hang_dg == "dahua":
            duong.reverse()
        return any(T.rtsp_describe(h, rtsp_ngoai, d, user, pw)[0] == 200 for d in duong[:1]) or T.rtsp_describe(h, rtsp_ngoai, duong[1], user, pw)[0] == 200

    def kenh_len_noi_bo(self, dg_ip, dg_http, dg_rtsp, kenh, user, pw):
        """30/12 — xác nhận kênh CÓ HÌNH ngay trên đầu ghi trong mạng nội bộ: đầu ghi báo kênh đang nối (đọc lại từ đầu ghi) VÀ luồng hình của kênh mở được.
        Kênh vừa thêm cần vài giây để nối → hỏi lại tới `cho_kenh` giây. Đầu ghi không trả trạng thái kênh thì chỉ dựa vào luồng hình.
        ⚠ Chưa thử trên đầu ghi thật."""
        kenh = int(kenh)
        duong = [f"/Streaming/Channels/{kenh}02", f"/cam/realmonitor?channel={kenh}&subtype=1"]
        if DG._la_dahua(dg_ip, dg_http):
            duong.reverse()
        het = time.time() + self.cho_kenh
        while True:
            st = DG.kenh_noi(dg_ip, dg_http, user, pw)
            if not st or st.get(kenh) is True:
                if any(T.rtsp_describe(dg_ip, dg_rtsp, d, user, pw)[0] == 200 for d in duong):
                    return True
                if not st:
                    return False
            if time.time() >= het:
                return False
            time.sleep(5)

    def cam_len(self, dom, rtsp_ngoai, user, pw):
        h = self._host(dom)
        return any(T.rtsp_describe(h, rtsp_ngoai, d, user, pw)[0] == 200 for d in ("/Streaming/Channels/102", "/cam/realmonitor?channel=1&subtype=1", "/"))

    def quet_moi(self, da_biet, user, pw):
        import camlink_diadiem as D
        tb = D.quet_mang(user, pw, lambda s: None, gw=self.gw, noi_bo=self.noi_bo)
        return [c for c in tb["cam"] if c["ip"] not in da_biet]
