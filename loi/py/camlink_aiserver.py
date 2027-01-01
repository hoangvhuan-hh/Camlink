"""Phía app của server canh cam 24/7 (2.30.0): nhớ server, chuyển cam lên / xuống, kéo cảnh báo về máy."""
import json
import os
import re
import time

import camlink_core as K
import camlink_bienso as B
import camlink_server as S
import camlink_viec as V


def _f():
    return os.path.join(K.GOC, "ai_server.json")


def _doc():
    try:
        with open(_f(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _ghi(d):
    with open(_f() + ".tam", "w", encoding="utf-8", opener=lambda p, c: os.open(p, c, 0o600)) as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(_f() + ".tam", _f())


def _ra(f):
    """Mọi lệnh màn hình gọi đều trả {"ok", ...} hoặc {"ok": false, "loi": câu tiếng Việt}."""
    def g(*a):
        try:
            return json.dumps(dict({"ok": True}, **(f(*a) or {})), ensure_ascii=False)
        except S.LoiServer as e:
            return json.dumps({"ok": False, "loi": str(e)}, ensure_ascii=False)
        except (OSError, ValueError, KeyError) as e:
            return json.dumps({"ok": False, "loi": f"Lỗi trong app: {type(e).__name__} {e}"}, ensure_ascii=False)
    return g


def _ma():
    m = _doc().get("ma")
    if not m:
        raise S.LoiServer("Chưa nối server canh cam.")
    return m


def _id(ma, stt, cam):
    return f"{ma}|{stt}|{int(cam)}"


def _nho_tren(them=(), bot=(), thay=False):
    d = _doc()
    moi = sorted(((set() if thay else set(d.get("tren") or [])) | set(them)) - set(bot))
    if moi != d.get("tren"):
        d["tren"] = moi
        _ghi(d)


_TREN = [None, frozenset()]


def tren_server(ma, stt, cam):
    """Cam này đang do server canh → điện thoại chỉ khoanh lên hình, không báo trùng. Server mất liên lạc thì điện thoại báo thay."""
    try:
        m = os.stat(_f()).st_mtime_ns
    except OSError:
        return False
    if _TREN[0] != m:
        d = _doc()
        _TREN[:] = [m, frozenset(d.get("tren") or []) if d.get("ma") and d.get("hong", 0) < 2 else frozenset()]
    return _id(ma, stt, cam) in _TREN[1]


def lenh_cai():
    """Đoạn lệnh dán vào lúc tạo máy (ô cloud-init) hoặc chạy trên máy Ubuntu có sẵn. Khoá tạo một lần rồi giữ."""
    d = _doc()
    if not d.get("khoa"):
        d["khoa"] = S.tao_khoa()
        _ghi(d)
    return ("#!/bin/bash\nexport CAMLINK_KHOA=" + d["khoa"] + "\n"
            "curl -fsSL https://raw.githubusercontent.com/hoangvhuan-hh/camlink/main/maychu_cam/caidat.sh | bash\n")


def _noi(t):
    t, d = str(t).strip(), _doc()
    if not t.startswith(S.DAU):
        if not re.fullmatch(r"[A-Za-z0-9.\-]+", t) or not d.get("khoa"):
            raise S.LoiServer("Địa chỉ không đúng. Nhập dạng 12.34.56.78, hoặc dán mã nối bắt đầu bằng CAMLINK1.")
        t = S.ma_noi(t, S.CONG, d["khoa"])
    q = S.goi(t, "GET", "/suc")
    d.update(ma=t, khoa=S.doc_ma(t)[2], hong=0, keo_tu=d.get("keo_tu") or time.time() - 3600)
    _ghi(d)
    return {"suc": q}


def _trang_thai():
    d = _doc()
    if not d.get("ma"):
        return {"noi": False, "cam": {}, "loi": ""}
    o = {"noi": True, "ma": d["ma"], "ip": S.doc_ma(d["ma"])[0], "cam": {}, "loi": "", "suc": None}
    try:
        o["suc"] = S.goi(d["ma"], "GET", "/suc", cho=10)
        o["cam"] = {c["ma"]: c for c in S.goi(d["ma"], "GET", "/cam", cho=10)["ds"]}
        _nho_tren(them=set(o["cam"]), thay=True)
    except S.LoiServer as e:
        o["loi"] = str(e)
    return o


def _goi_cam(ma, x, luat):
    return {"ma": _id(ma, x["stt"], x["cam"]), "ten": x.get("ten") or f"Cam {x['cam']}", "diem": x.get("diem") or f"Điểm {x['stt']}", "rtsp": x.get("url") or "", "ban_do": x.get("ban_do") or "", "luat": luat}


def _bat_du_an(ma, ds_json, view, cho_phep):
    """Chuyển các cam đã tick sang cam AI. Server không nhận thì không đổi gì cả."""
    ds, moi, thieu_lan = json.loads(ds_json), {}, 0
    if not ds:
        raise S.LoiServer("Chưa chọn cam nào.")
    for x in ds:
        cu = K.ai_doc(ma, x["stt"], x["cam"]) or K.ai_da_cat(ma, x["stt"], x["cam"])
        if not (cu and cu.get("viec") and not V.loi_cau_hinh(cu)):      # chưa cài / cài kiểu cũ → việc mặc định chạy được ngay
            vung = ((cu or {}).get("chon") or {}).get("vung")
            cu = V.tao(view, [{"loai": l} for l in V.MAC_DINH.get(view, V.MAC_DINH["duong"]) if not V.mau(l).get("can_lan")], [], vung)
        thieu_lan += cu.get("view") == "duong" and not cu.get("lan")
        moi[(x["stt"], x["cam"])] = cu
    q = None
    if _doc().get("ma"):
        q = S.goi(_ma(), "POST", "/cam", {"cho_phep": bool(cho_phep), "cam": [_goi_cam(ma, x, moi[(x["stt"], x["cam"])]) for x in ds]}, cho=60)
        _nho_tren(them={_id(ma, a, b) for a, b in moi})
    da = K._doc_du_an(ma)
    da.setdefault("cam_ai", {}).update({K._ai_khoa(a, b): l for (a, b), l in moi.items()})
    K._ghi_du_an(ma, da)
    cau = f"Server đang canh {q['dang']}/{q['chua']} cam, suốt ngày đêm." if q else f"Đã bật AI cho {len(ds)} cam, nhưng chỉ canh khi đang mở xem trên điện thoại. Muốn canh 24/7 thì nối server."
    if thieu_lan:
        cau += f" {thieu_lan} cam chưa vẽ làn nên chưa bắt được xe ngược chiều và người đi bộ: mở từng cam để vẽ làn."
    return {"cau": cau}


def _day_lai(ma, stt, cam, url, ten, diem, ban_do):
    """Vừa sửa cài đặt một cam đang ở trên server → đổi theo trên server."""
    S.goi(_ma(), "POST", "/cam", {"cho_phep": True, "cam": [_goi_cam(ma, {"stt": stt, "cam": cam, "url": url, "ten": ten, "diem": diem, "ban_do": ban_do}, K.ai_doc(ma, stt, cam))]})


def _tat(ma, ds_json):
    ids = [_id(ma, x["stt"], x["cam"]) for x in json.loads(ds_json)]
    q = S.goi(_ma(), "POST", "/cam/tat", {"ma": ids})
    _nho_tren(bot=set(ids))
    return q


def _tat_du_an(ma, ds_json):
    """Về cam thường (một hay nhiều cam): rút khỏi server trước, rút được rồi mới đổi trên máy. Việc, làn đã cài được cất lại."""
    ds, d = json.loads(ds_json), _doc()
    if d.get("ma"):
        try:
            _tat(ma, ds_json)
        except S.LoiServer:
            if {_id(ma, x["stt"], x["cam"]) for x in ds} & set(d.get("tren") or []):
                raise      # server có thể vẫn đang canh cam này: không được nói là đã về cam thường
    for x in ds:
        K.ai_luu(ma, x["stt"], x["cam"], None)


def _ve_ai(ma, stt, cam):
    """Chuyển cam sang AI bằng cài đặt lần trước. co = False: chưa từng cài → app mở màn cài đặt."""
    cu = K.ai_doc(ma, stt, cam) or K.ai_da_cat(ma, stt, cam)
    if cu and cu.get("viec"):
        K.ai_luu(ma, stt, cam, cu)
        return {"co": True, "server": co_server()}
    return {"co": False}


def _tele(token):
    return S.goi(_ma(), "POST", "/tele", {"token": str(token).strip()})


def _tele_thu():
    return S.goi(_ma(), "POST", "/tele/thu")


def _bo():
    d = _doc()
    _ghi({"khoa": d["khoa"]} if d.get("khoa") else {})


def _keo():
    """Kéo cảnh báo mới từ server về nhật ký máy này. Dùng cho màn Cảnh báo và lượt kiểm 15 phút/lần khi app đóng."""
    d = _doc()
    if not d.get("ma"):
        return {"moi": []}
    try:
        ds = S.goi(d["ma"], "GET", f"/canhbao?tu={d.get('keo_tu', 0)!r}")["ds"]
    except S.LoiServer as e:
        d["hong"] = d.get("hong", 0) + 1
        _ghi(d)
        return {"moi": [], "loi": str(e), "bao_mat": "Server canh cam không trả lời. Các cam AI hiện không canh được." if d["hong"] == 2 else ""}
    lai = d.get("hong", 0) >= 2
    moi, t = [], os.path.join(K.GOC, "canhbao_ai", "anh")
    os.makedirs(t, exist_ok=True)
    for x in reversed(ds):
        p = x["ma"].rsplit("|", 2)
        anh = ""
        if len(p) != 3 or not re.fullmatch(r"[\w.\-]+", p[0]) or not re.fullmatch(r"[\w.\-]+", x["anh"]):
            continue
        try:
            anh = os.path.join(t, x["anh"])
            with open(anh, "wb") as f:
                f.write(S.goi(d["ma"], "GET", "/anh/" + x["anh"], tho=True))
        except S.LoiServer:
            anh = ""
        K.ai_ghi_canh_bao(p[0], p[1], int(p[2]), x, anh)
        moi.append(dict(x, du_an=p[0], stt=p[1], so=int(p[2])))
    d["hong"] = 0
    if ds:
        d["keo_tu"] = max(x["luc"] for x in ds)
    _ghi(d)
    return {"moi": moi, "bao_lai": "Server canh cam đã chạy lại." if lai else ""}


# ---- biển số đang theo dõi (2.42.0) ----
def _gio(t):
    return time.strftime("%H:%M:%S %d/%m", time.localtime(t))


def _goi_bien(*a):
    try:
        return S.goi(*a)
    except S.LoiServer as e:
        if "404" in str(e):
            raise S.LoiServer("Server đang chạy bản cũ, chưa có đọc biển số. Chép lại lệnh cài ở màn Server canh cam, chạy lại trên server rồi thử lại.") from None
        raise


def _bien_ra(q):
    for x in q["ds"]:
        if x.get("lan_cuoi"):
            x["lan_cuoi"]["gio"] = _gio(x["lan_cuoi"]["luc"])
    return {"noi": True, "ds": q["ds"], "co_may_doc": q.get("co_may_doc", False)}


def _bien():
    d = _doc()
    return _bien_ra(_goi_bien(d["ma"], "GET", "/bien")) if d.get("ma") else {"noi": False}


def _bien_doi(them=None, bot=""):
    d = _doc()
    if not d.get("ma"):
        return {"ok": False, "loi": "Chưa nối server canh cam."}
    ds = [{"bien": x["bien"], "ghi_chu": x.get("ghi_chu", "")} for x in _goi_bien(d["ma"], "GET", "/bien")["ds"] if x["bien"] != B.chuan(bot)]
    return _bien_ra(_goi_bien(d["ma"], "POST", "/bien", {"ds": ds + ([them] if them else [])}))


def _bien_them(bien, ghi_chu):
    loi = B.loi_bien(bien)
    return {"ok": False, "loi": loi} if loi else _bien_doi(them={"bien": B.chuan(bien), "ghi_chu": str(ghi_chu or "").strip()[:100]})


def _bien_xoa(bien):
    return _bien_doi(bot=bien)


def _bien_lo_trinh(bien):
    d = _doc()
    if not d.get("ma"):
        return {"ok": False, "loi": "Chưa nối server canh cam."}
    ds = _goi_bien(d["ma"], "GET", "/bien/lotrinh?b=" + B.chuan(bien))["ds"]
    for x in ds:
        x["gio"] = _gio(x["luc"])
        x["chu"] = f"{x['gio']} · {x['diem']} · {x['cam']}" + ("" if x["loai"] == "bien_trung" else f" · gần giống (cam đọc {B.hien(x.get('doc'))}), cần xem ảnh")
    return {"hien": B.hien(bien), "ds": ds}


bien_json, bien_them_json, bien_xoa_json, bien_lo_trinh_json = _ra(_bien), _ra(_bien_them), _ra(_bien_xoa), _ra(_bien_lo_trinh)


def co_server():
    return bool(_doc().get("ma"))


noi_json, trang_thai_json, bat_du_an_json, day_lai_json, tat_json, tat_du_an_json, ve_ai_json = _ra(_noi), _ra(_trang_thai), _ra(_bat_du_an), _ra(_day_lai), _ra(_tat), _ra(_tat_du_an), _ra(_ve_ai)
tele_json, tele_thu_json, bo_json, keo_json = _ra(_tele), _ra(_tele_thu), _ra(_bo), _ra(_keo)
