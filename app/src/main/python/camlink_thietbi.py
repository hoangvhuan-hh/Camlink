"""KHO HỒ SƠ THIẾT BỊ (2.16.0 — anh Huan 06/12/2026: "quy trình vẫn vậy, chỉ khác đời modem"; app bán toàn cầu, không viết tay từng hãng).

Mỗi đời thiết bị là MỘT MỤC DỮ LIỆU: cách nhận ra (chữ trên trang / tem), mật khẩu in trên tem, và TRÌNH điều khiển dùng chung
(bộ trình nằm sẵn trong app: vnpt_luci, owrt, bcm). Thêm đời mới = thêm dữ liệu — không thêm code.

Hồ sơ tải về / AI sinh ra CHỈ được là dữ liệu: khoá lạ, kiểu lạ, trình không có trong app → bỏ cả mục.
(Google Play cấm app tải code thực thi từ ngoài Play; Apple 2.5.2 cấm tải/chạy code làm đổi tính năng — dữ liệu thì được.)
"""
import json
import os

TRINH = {"vnpt_luci", "owrt", "bcm", "thao_tac"}       # bộ trình có sẵn trong app; "thao_tac" = chạy hồ sơ thao tác (GĐ2, camlink_dotrang)
KHOA = {"ma", "ten", "dong", "may", "trinh", "khop", "mat_khau_tem", "nguon", "phan_mem", "chung", "phien_ban", "ghi_chu",
        "dang_nhap", "them_nat", "doc_nat", "dang_xuat", "kiem_dang_nhap"}
_KHOA_BUOC = {"lam", "duong", "du_lieu", "an_tu", "cookie_b64"}      # cookie_b64 (2.35.0, iGate GW040-HS): {tên cookie: chuỗi mẫu} — vẫn chỉ là dữ liệu


def _buoc_ok(b):
    """Một bước của hồ sơ thao tác: chỉ get/post tới đường dẫn trong modem, các ô điền là chữ — không có code."""
    if not isinstance(b, dict) or set(b) - _KHOA_BUOC or b.get("lam") not in ("get", "post"):
        return False
    if not isinstance(b.get("duong"), str) or not b["duong"].startswith("/") or ("an_tu" in b and not (isinstance(b["an_tu"], str) and b["an_tu"].startswith("/"))):
        return False
    d = b.get("du_lieu", {})
    ck = b.get("cookie_b64", {})
    if not (isinstance(ck, dict) and all(isinstance(k, str) and k.isidentifier() and len(k) <= 32 and isinstance(v, str) and len(v) < 200 for k, v in ck.items())):
        return False
    return isinstance(d, dict) and all(isinstance(k, str) and isinstance(v, str) and len(v) < 200 for k, v in d.items())

_DONG_VNPT = "VNPT AX3000 / iGate"
CO_SAN = {"phien_ban": 2, "modem": [
    # Trình vnpt_luci — giao diện login.js / login.cmd (mẫu thật AX3000 Tà Lài 25/11). Tem 2 đời iGate Tân Triều (05/12) in admin/admin.
    {"ma": "vnpt_luci_chung", "ten": _DONG_VNPT, "dong": _DONG_VNPT, "trinh": "vnpt_luci", "khop": [], "chung": True,
     "mat_khau_tem": [["admin", "admin"]], "nguon": "tem iGate GW040-NSv2 / XSW050-NS (05/12/2026)"},
    {"ma": "vnpt_ax3000", "ten": "VNPT AX3000", "dong": _DONG_VNPT, "trinh": "vnpt_luci", "khop": ["AX3000"],
     "mat_khau_tem": [["admin", "admin"]], "nguon": "mẫu trang thật Tà Lài mở rộng điểm 4 (25/11/2026)"},
    {"ma": "igate_gw040_nsv2", "ten": "VNPT iGate GW040-NSv2", "dong": _DONG_VNPT, "may": "GW040-NSv2", "trinh": "vnpt_luci",
     "khop": ["GW040-NS"], "mat_khau_tem": [["admin", "admin"]], "phan_mem": "GX40E5VN0T0201", "nguon": "tem thật Tân Triều (05/12/2026)"},
    {"ma": "igate_xsw050_ns", "ten": "VNPT iGate XSW050-NS", "dong": _DONG_VNPT, "may": "XSW050-NS", "trinh": "vnpt_luci",
     "khop": ["XSW050-NS", "XSW050"], "mat_khau_tem": [["admin", "admin"]], "phan_mem": "X250E5VN0T0101", "nguon": "tem thật Tân Triều (05/12/2026)"},
    # Trình owrt — OpenWrt / LuCI qua ubus (trang "iGate - Overview - LuCI", mẫu Tà Lài 25/11). Chưa có mật khẩu tem → chỉ khoá hệ thống.
    {"ma": "owrt_luci", "ten": "OpenWrt / LuCI", "trinh": "owrt", "khop": ["LuCI"], "chung": True, "mat_khau_tem": [],
     "nguon": "mẫu trang thật Tà Lài (25/11/2026)"},
    # Trình bcm — iGate đời cũ nền Broadcom (hỏi mật khẩu kiểu Basic).
    {"ma": "igate_bcm", "ten": "VNPT iGate (Broadcom)", "trinh": "bcm", "khop": [], "chung": True, "mat_khau_tem": [["admin", "admin"]],
     "nguon": "mặc định iGate đời cũ"},
]}

_TAI = {}          # ma → mục tải về / AI sinh (đã kiểm sạch)
_DA_DOC = False


def _tep():
    try:
        import camlink_core
        return os.path.join(camlink_core.GOC, "thietbi_tai.json") if camlink_core.GOC else ""
    except Exception:
        return ""


def lam_moi():
    """Đọc lại hồ sơ đã nạp từ máy (lúc mở app)."""
    global _DA_DOC
    _TAI.clear()
    f = _tep()
    if f and os.path.exists(f):
        try:
            with open(f, encoding="utf-8") as fh:
                for m in json.load(fh).get("modem", []):
                    if hop_le(m)[0]:
                        _TAI[m["ma"]] = m
        except (OSError, ValueError):
            pass
    _DA_DOC = True


def _doc():
    if not _DA_DOC:
        lam_moi()


def hop_le(m):
    """(đúng/sai, lý do) — mục chỉ được chứa dữ liệu đúng kiểu, trình phải có trong app."""
    if not isinstance(m, dict):
        return False, "không phải một mục"
    la = set(m) - KHOA
    if la:
        return False, f"khoá lạ {sorted(la)}"
    if not isinstance(m.get("ma"), str) or not m["ma"] or not isinstance(m.get("ten"), str):
        return False, "thiếu mã / tên"
    if m.get("trinh") not in TRINH:
        return False, f"trình '{m.get('trinh')}' không có trong app"
    for k in ("dong", "may", "nguon", "phan_mem", "ghi_chu"):
        if k in m and not isinstance(m[k], str):
            return False, f"'{k}' phải là chữ"
    if not isinstance(m.get("khop", []), list) or not all(isinstance(x, str) for x in m.get("khop", [])):
        return False, "'khop' phải là danh sách chữ"
    mk = m.get("mat_khau_tem", [])
    if not isinstance(mk, list) or not all(isinstance(x, list) and len(x) == 2 and all(isinstance(y, str) for y in x) for x in mk):
        return False, "'mat_khau_tem' phải là danh sách cặp [user, mật khẩu]"
    if "chung" in m and not isinstance(m["chung"], bool):
        return False, "'chung' phải là đúng/sai"
    if "phien_ban" in m and not isinstance(m["phien_ban"], int):
        return False, "'phien_ban' phải là số"
    for k in ("dang_nhap", "them_nat", "dang_xuat"):
        if k in m and not (isinstance(m[k], list) and all(_buoc_ok(b) for b in m[k])):
            return False, f"'{k}' có bước không hợp lệ (chỉ được get/post tới đường dẫn trong modem)"
    if "doc_nat" in m and not (isinstance(m["doc_nat"], dict) and set(m["doc_nat"]) == {"duong"} and str(m["doc_nat"]["duong"]).startswith("/")):
        return False, "'doc_nat' phải là {duong: '/…'}"
    if "kiem_dang_nhap" in m and not (isinstance(m["kiem_dang_nhap"], str) and m["kiem_dang_nhap"].startswith("/")):
        return False, "'kiem_dang_nhap' phải là đường dẫn"
    if m.get("trinh") == "thao_tac" and not (m.get("dang_nhap") and m.get("khop")):
        return False, "hồ sơ thao tác phải có cách đăng nhập và chữ nhận diện"
    return True, ""


def tat_ca(loai="modem"):
    _doc()
    co = {m["ma"]: dict(m, phien_ban=m.get("phien_ban", CO_SAN["phien_ban"])) for m in CO_SAN.get(loai, [])}
    for ma, m in _TAI.items():
        if ma not in co or m.get("phien_ban", 0) > co[ma]["phien_ban"]:
            co[ma] = m
    return list(co.values())


def nhan_dien(trinh, trang):
    """Hồ sơ khớp nhất với trang modem cho trình đã nhận ra; không chữ nào khớp → hồ sơ chung của trình."""
    t = (trang or "").lower()
    ds = [m for m in tat_ca("modem") if m["trinh"] == trinh]
    khop = [(max(len(k) for k in m.get("khop", []) if k.lower() in t), m) for m in ds
            if not m.get("chung") and any(k.lower() in t for k in m.get("khop", []) if k)]
    if khop:
        return max(khop, key=lambda x: x[0])[1]
    chung = [m for m in ds if m.get("chung")]
    return chung[0] if chung else None      # trình không có hồ sơ chung (vd thao_tac) → phải khớp chữ mới nhận


def ten_hien(m):
    if not m:
        return ""
    if m.get("may"):
        return f"{m.get('dong') or m['ten']} ({m['may']})"
    return m.get("dong") or m["ten"]


def nap(du_lieu):
    """Nạp hồ sơ tải về / AI sinh: chỉ nhận mục sạch. Trả {nhan, bo, ly_do}."""
    _doc()
    pb = du_lieu.get("phien_ban", 0) if isinstance(du_lieu, dict) else 0
    nhan, bo, ly_do = 0, 0, []
    for m in (du_lieu.get("modem", []) if isinstance(du_lieu, dict) else []):
        ok, lo = hop_le(m)
        if not ok:
            bo += 1
            ly_do.append(f"{(m or {}).get('ma', '?') if isinstance(m, dict) else '?'}: {lo}")
            continue
        m = dict(m)
        m.setdefault("phien_ban", pb if isinstance(pb, int) else 0)
        _TAI[m["ma"]] = m
        nhan += 1
    f = _tep()
    if f:
        try:
            with open(f, "w", encoding="utf-8") as fh:
                json.dump({"modem": list(_TAI.values())}, fh, ensure_ascii=False)
        except OSError:
            pass
    return {"nhan": nhan, "bo": bo, "ly_do": ly_do}
