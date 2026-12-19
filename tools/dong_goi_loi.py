"""Đóng gói lõi Python thành gói cập nhật nhẹ: thư mục kênh (phien_ban.json + py/) + một tệp CamLink-loi-<số>.camlink để gửi tay.

19/12/2026: gói luôn mang ĐỦ mọi tệp lõi (danh sách lấy từ camlink_phien_ban.TEP — đúng danh sách app dùng để kiểm), kèm "can_apk" =
bản APK tối thiểu chạy được lõi này. CI chỉ gọi tệp này ở bước build, tức là sau khi bộ thử đã xanh.

  python3 tools/dong_goi_loi.py [thư mục ra] [--mb=98]     đóng gói
  python3 tools/dong_goi_loi.py --ghi-dau                  phần màn hình (Kotlin / res) vừa đổi → ghi lại dấu, can_apk = versionCode hiện tại
"""
import base64, hashlib, json, os, re, sys, zipfile
G = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(G, "app/src/main/python")
F_DAU = os.path.join(G, "tools/mau/dau_kotlin.json")
KHO = "https://github.com/hoangvhuan-hh/Camlink/raw/apk"


def _gradle():
    return open(os.path.join(G, "app/build.gradle.kts"), encoding="utf-8").read()


def ma_apk():
    return int(re.search(r"versionCode = (\d+)", _gradle()).group(1))


def dau_kotlin():
    """Dấu của mọi thứ KHÔNG đi theo gói lõi: mã Kotlin, giao diện, manifest, cấu hình dựng (bỏ hai dòng số phiên bản)."""
    h = hashlib.sha256()
    goc = os.path.join(G, "app/src/main")
    ds = [os.path.join(goc, "AndroidManifest.xml")]
    for th in ("java", "res"):
        for d, _, fs in os.walk(os.path.join(goc, th)):
            ds += [os.path.join(d, f) for f in fs]
    for f in sorted(ds):
        if os.path.isfile(f):
            h.update(os.path.relpath(f, goc).replace(os.sep, "/").encode() + b"\0" + open(f, "rb").read() + b"\0")
    h.update(re.sub(r"version(Code|Name) = [^\n]+", "", _gradle()).encode())
    return h.hexdigest()


def ghi_dau():
    json.dump({"dau": dau_kotlin(), "can_apk": ma_apk()}, open(F_DAU, "w", encoding="utf-8"), indent=1)
    print("đã ghi dấu màn hình, can_apk =", ma_apk())


def dong_goi(out, apk_mb=""):
    sys.path.insert(0, PY)
    import camlink_phien_ban as PB
    pb, ds = PB.PHIEN_BAN, sorted(PB.TEP)
    dau = json.load(open(F_DAU, encoding="utf-8"))
    if dau["dau"] != dau_kotlin():
        raise SystemExit("Phần màn hình (Kotlin / res) đã đổi mà chưa ghi lại dấu → chạy: python3 tools/dong_goi_loi.py --ghi-dau")
    os.makedirs(os.path.join(out, "py"), exist_ok=True)
    nd = {f: open(os.path.join(PY, f), "rb").read() for f in ds}
    tep = {f: hashlib.sha256(d).hexdigest() for f, d in nd.items()}
    for f, d in nd.items():
        open(os.path.join(out, "py", f), "wb").write(d)
    cl = os.path.join(out, f"CamLink-loi-{pb}.camlink")      # một tệp JSON — điện thoại không tự giải nén như .zip
    json.dump({"loai": "camlink-loi", "phien_ban": pb, "can_apk": dau["can_apk"],
               "tep": {f: {"sha256": tep[f], "b64": base64.b64encode(nd[f]).decode()} for f in ds}}, open(cl, "w"), ensure_ascii=False)
    ten = re.search(r'versionName = "([^"]+)"', _gradle()).group(1)
    json.dump({"loi": pb, "tep": tep, "can_apk": dau["can_apk"], "apk_code": ma_apk(), "apk_ten": f"CamLink-{ten}.apk",
               "apk_url": f"{KHO}/CamLink-{ten}.apk", "apk_mb": apk_mb, "goi": f"CamLink-loi-{pb}.camlink"},
              open(os.path.join(out, "phien_ban.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(cl, os.path.getsize(cl) // 1024, "KB ·", len(ds), "tệp · cần APK ≥", dau["can_apk"])
    return cl


if __name__ == "__main__":
    if "--ghi-dau" in sys.argv:
        ghi_dau()
    else:
        thu = [a for a in sys.argv[1:] if not a.startswith("--")]
        mb = next((a[5:] for a in sys.argv[1:] if a.startswith("--mb=")), "")
        dong_goi(thu[0] if thu else os.path.join(G, "kenh"), mb)
