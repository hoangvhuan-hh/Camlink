"""Phiên bản lõi Python — tệp riêng, không import gì ở đầu tệp, để app so sánh lõi trong APK với lõi cập nhật đè.

19/12/2026 (anh Huan: "sao không nâng cấp dạng file update… có sai logic không"): việc CHỌN LÕI lúc mở app nằm ở đây (chon_loi),
chạy bằng bản trong APK: gói cập nhật chỉ được dùng khi đủ MỌI tệp lõi, đúng dấu kiểm từng tệp, mới hơn APK và không đòi màn hình mới hơn
bản đang cài; hỏng chỗ nào thì bỏ cả gói, chạy lõi trong APK."""
PHIEN_BAN = "2.41.0"
# Mọi tệp lõi — gói cập nhật phải mang đủ (bài thử thu_goi_loi G1 so với thư mục thật: thêm tệp lõi mới là phải thêm vào đây)
TEP = (
    "camlink_ai.py",
    "camlink_aiserver.py",
    "camlink_bienso.py",
    "camlink_caixa.py",
    "camlink_chandoan.py",
    "camlink_core.py",
    "camlink_daughi.py",
    "camlink_dd_trinh.py",
    "camlink_diadiem.py",
    "camlink_dotrang.py",
    "camlink_dt.py",
    "camlink_hoso.py",
    "camlink_litemark.py",
    "camlink_modem.py",
    "camlink_oryza.py",
    "camlink_phien_ban.py",
    "camlink_quantri.py",
    "camlink_server.py",
    "camlink_theodoi.py",
    "camlink_thietbi.py",
    "camlink_tuxa.py",
    "camlink_unv.py",
    "camlink_viec.py",
    "camlink_xem.py",
)


def _so(pb):
    import re
    return [int(x) for x in re.findall(r"\d+", str(pb))]


def ten_hop_le(f):
    import re
    return bool(re.fullmatch(r"camlink_[a-z0-9_]+\.py", str(f)))


def kiem_bo_tep(tep, dau, pb, can_apk=0, apk_code=0, pb_dang_chay=PHIEN_BAN):
    """Một bộ tệp lõi {tên: bytes} + dấu kiểm {tên: sha256} có dùng được không. Trả "" nếu được, không thì lý do (một câu)."""
    import hashlib
    la = sorted(f for f in set(tep) | set(dau) if not ten_hop_le(f))
    if la:
        return "gói chứa tệp lạ: " + ", ".join(la[:3])
    thieu = sorted((set(TEP) | set(dau)) - set(tep))
    if thieu:
        return f"gói thiếu {len(thieu)} tệp lõi ({', '.join(thieu[:3])}…) — phải đủ mọi tệp cùng một phiên bản"
    for f in sorted(tep):
        if f not in dau or hashlib.sha256(tep[f]).hexdigest() != dau[f]:
            return f"tệp {f} sai dấu kiểm — gói hỏng"
        try:
            compile(tep[f], f, "exec")
        except (SyntaxError, ValueError) as e:
            return f"tệp {f} viết hỏng ({type(e).__name__})"
    if _so(pb) <= _so(pb_dang_chay):
        return f"gói là lõi {pb}, app đang chạy lõi {pb_dang_chay} (bằng hoặc mới hơn) → không cần nạp"
    if int(apk_code or 0) and int(can_apk or 0) > int(apk_code):
        return f"lõi {pb} cần bản APK mới hơn bản đang cài → phải tải APK"
    return ""


def kiem_thu_muc(th, apk_code=0):
    """Thư mục cập nhật trên máy: (phiên bản, lý do không dùng được — rỗng là dùng được)."""
    import json, os
    try:
        with open(os.path.join(th, "manifest.json"), encoding="utf-8") as fh:
            mf = json.load(fh)
        tep = {}
        for f in os.listdir(th):
            if f.endswith(".py"):
                with open(os.path.join(th, f), "rb") as fh:
                    tep[f] = fh.read()
        return str(mf.get("phien_ban", "0")), kiem_bo_tep(tep, dict(mf.get("tep") or {}), mf.get("phien_ban", "0"), mf.get("can_apk", 0), apk_code)
    except Exception as e:
        return "0", f"không đọc được thư mục cập nhật ({type(e).__name__})"


def _bo_nap():
    import sys
    for m in [m for m in sys.modules if m.startswith("camlink_")]:
        del sys.modules[m]


def chon_loi(th, apk_code=0):
    """Gọi MỘT lần lúc mở app, trước khi nạp camlink_core. Trả "" (không có gói), "Đang dùng lõi cập nhật X" hoặc "BỎ: lý do".
    Không bao giờ ném lỗi: gói hỏng kiểu gì cũng quay về lõi trong APK."""
    import os, shutil, sys
    os.environ["CAMLINK_APK_CODE"] = str(int(apk_code or 0))
    ly = ""
    try:
        if not os.path.isdir(th):
            return ""
        pb, ly = kiem_thu_muc(th, apk_code)
        if not ly:
            sys.path.insert(0, th)
            _bo_nap()
            try:
                import camlink_core
                if os.path.dirname(os.path.abspath(camlink_core.__file__)) == os.path.abspath(th):
                    return "Đang dùng lõi cập nhật " + pb
                ly = "lõi cập nhật không được nạp"
            except BaseException as e:
                ly = f"lõi cập nhật {pb} không khởi động được ({type(e).__name__}: {str(e)[:120]})"
            if th in sys.path:
                sys.path.remove(th)
            _bo_nap()
        shutil.rmtree(th, ignore_errors=True)
        try:
            with open(os.path.join(os.path.dirname(th), "capnhat_bo.txt"), "w", encoding="utf-8") as fh:
                fh.write(ly)
        except OSError:
            pass
    except BaseException as e:
        ly = ly or type(e).__name__
    return "BỎ: " + ly
