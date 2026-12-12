#!/usr/bin/env python3
# SOÁT GÓI LÊN CHỢ (2.22.0) — đọc gói .aab kênh chợ + bản kê (manifest dạng chữ do bundletool xuất) rồi nói thẳng gói có nộp CH Play được không.
#   python3 tools/kiem_goi.py <app-release.aab> <manifest.xml> [báo_cáo.txt]        thoát mã 1 nếu còn điểm chặn
# Soát: mức Android nhắm tới ≥ 36 · không bật gỡ lỗi · không còn quyền bị Google soát kỹ (tự chạy khi khởi động máy, bỏ tối ưu pin) ·
#       MỌI thư viện gốc đạt trang nhớ 16 KB — cả thư viện nằm trong các gói Python (assets/chaquopy/*.imy là file zip) ·
#       gói không mang lõi tải về / khoá ký nội bộ.
import io, re, struct, sys, zipfile

MUC_TOI_THIEU = 36
TEN_GOI_CHO = "vn.vinalite.camlink.app"      # bản chợ cài song song với bản nội bộ (vn.vinalite.camlink), không đè lên nhau
# gói Python lõi cần lúc chạy — bản chợ cài theo danh sách tường minh (--no-deps) nên thiếu một gói là hỏng lúc chạy mà build vẫn xanh
GOI_PYTHON = ("PIL", "reportlab", "requests", "urllib3", "idna", "charset_normalizer", "certifi", "openpyxl", "et_xmlfile", "rsa", "pyasn1", "chardet")
QUYEN_CAM = ("android.permission.RECEIVE_BOOT_COMPLETED", "android.permission.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS",
             # dịch vụ chạy nền kiểu foreground service: chợ đòi tờ khai + video cho từng loại → bản chợ đầu tiên không dùng
             "android.permission.FOREGROUND_SERVICE", "android.permission.FOREGROUND_SERVICE_DATA_SYNC")


def can_le_elf(b):
    """Căn lề nhỏ nhất của các đoạn nạp (PT_LOAD) trong thư viện ELF 64-bit; None nếu không phải ELF64."""
    if len(b) < 0x40 or b[:4] != b"\x7fELF" or b[4] != 2:
        return None
    phoff = struct.unpack_from("<Q", b, 0x20)[0]
    phentsize, phnum = struct.unpack_from("<HH", b, 0x36)
    al = []
    for k in range(phnum):
        p = phoff + k * phentsize
        if p + 0x38 > len(b):
            break
        if struct.unpack_from("<I", b, p)[0] == 1:
            al.append(struct.unpack_from("<Q", b, p + 0x30)[0])
    return min(al) if al else None


def thu_vien_goc(aab):
    """[(tên, căn lề, nằm_trong)] của mọi file .so trong gói, kể cả trong các file zip lồng bên trong assets/."""
    ra = []
    with zipfile.ZipFile(aab) as z:
        for i in z.infolist():
            ten = i.filename
            if ten.endswith(".so"):
                ra.append((ten, can_le_elf(z.read(i)), ""))
            elif "/assets/" in "/" + ten and i.file_size > 4:
                b = z.read(i)
                if b[:2] == b"PK":
                    try:
                        with zipfile.ZipFile(io.BytesIO(b)) as z2:
                            for j in z2.infolist():
                                if j.filename.endswith(".so"):
                                    ra.append((j.filename, can_le_elf(z2.read(j)), ten))
                    except zipfile.BadZipFile:
                        pass
    return ra


def goi_python(aab):
    """Tên các thư mục gói Python cấp trên cùng nằm trong những file zip của assets/chaquopy."""
    co = set()
    with zipfile.ZipFile(aab) as z:
        for i in z.infolist():
            if "/assets/chaquopy/" in "/" + i.filename and i.file_size > 4:
                b = z.read(i)
                if b[:2] == b"PK":
                    try:
                        with zipfile.ZipFile(io.BytesIO(b)) as z2:
                            co |= {n.split("/")[0] for n in z2.namelist() if "/" in n}
                    except zipfile.BadZipFile:
                        pass
    return co


def soat(aab, manifest_xml):
    """Trả (danh sách điểm chặn, danh sách dòng báo cáo)."""
    chan, bc = [], []
    m = manifest_xml
    muc = re.search(r'targetSdkVersion="(\d+)"', m)
    muc = int(muc.group(1)) if muc else 0
    bc.append(f"mức nhắm tới: {muc}")
    if muc < MUC_TOI_THIEU:
        chan.append(f"mức nhắm tới {muc} < {MUC_TOI_THIEU}")
    if re.search(r'android:debuggable="true"', m):
        chan.append("gói đang bật gỡ lỗi (debuggable)")
    quyen = sorted(set(re.findall(r'<uses-permission[^>]*android:name="([^"]+)"', m)))
    bc.append("quyền: " + ", ".join(q.split(".")[-1] for q in quyen))
    for q in QUYEN_CAM:
        if q in quyen:
            chan.append(f"còn quyền {q.split('.')[-1]}")
    if "foregroundServiceType" in m:
        chan.append("còn dịch vụ khai loại foreground service")
    if "BOOT_COMPLETED" in m:
        chan.append("còn bộ nhận tự chạy khi khởi động máy")
    goi_ = re.search(r'package="([^"]+)"', m)
    goi_ = goi_.group(1) if goi_ else "?"
    bc.append(f"tên gói: {goi_}")
    if goi_ != TEN_GOI_CHO:
        chan.append(f"tên gói {goi_} không phải tên gói kênh chợ ({TEN_GOI_CHO})")
    vn = re.search(r'android:versionName="([^"]+)"', m)
    vc = re.search(r'android:versionCode="(\d+)"', m)
    bc.append(f"phiên bản: {vn.group(1) if vn else '?'} (mã {vc.group(1) if vc else '?'})")
    so = thu_vien_goc(aab)
    xau = [(t, a, o) for t, a, o in so if a is None or a < 16384]
    bc.append(f"thư viện gốc: {len(so)} · đạt 16 KB: {len(so) - len(xau)} · chưa đạt: {len(xau)}")
    for t, a, o in xau:
        bc.append(f"  ✖ {t} (căn lề {a}){' trong ' + o if o else ''}")
        chan.append(f"thư viện {t.split('/')[-1]} chưa đạt 16 KB")
    co = goi_python(aab)
    thieu = [g for g in GOI_PYTHON if g not in co]
    bc.append(f"gói Python: đủ {len(GOI_PYTHON) - len(thieu)}/{len(GOI_PYTHON)}" + (f" · THIẾU {', '.join(thieu)}" if thieu else ""))
    chan += [f"thiếu gói Python {g}" for g in thieu]
    with zipfile.ZipFile(aab) as z:
        ten = z.namelist()
        if any(t.endswith(".jks") or t.endswith(".keystore") for t in ten):
            chan.append("gói mang theo file khoá ký")
        bc.append(f"cỡ gói: {sum(i.compress_size for i in z.infolist()) / 1e6:.1f} MB · {len(ten)} file")
        bc.append("chữ ký: " + ("có" if any(t.startswith("META-INF/") and t.endswith((".RSA", ".EC", ".DSA")) for t in ten) else "CHƯA KÝ"))
    return chan, bc


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__ or "cách dùng: kiem_goi.py <aab> <manifest.xml> [báo_cáo.txt]"); sys.exit(2)
    chan, bc = soat(sys.argv[1], open(sys.argv[2], encoding="utf-8", errors="replace").read())
    dong = bc + [""] + (["ĐIỂM CHẶN:"] + ["  - " + c for c in chan] if chan else []) + [f"KẾT QUẢ GÓI: {'ĐẠT — không còn điểm chặn kỹ thuật' if not chan else 'CHƯA ĐẠT — ' + str(len(chan)) + ' điểm chặn'}"]
    print("\n".join(dong))
    if len(sys.argv) > 3:
        open(sys.argv[3], "w", encoding="utf-8").write("\n".join(dong) + "\n")
    sys.exit(1 if chan else 0)
