# 2.22.0 — KÊNH CHỢ: gói nộp CH Play (anh Huan giao 12/12/2026: "tự quyết và làm, ổn thì áp vào code")
#  Soát 12/12: bản nội bộ không nộp được vì (1) nhắm Android 14 trong khi chợ đòi 36; (2) 17/20 thư viện gốc chưa đạt trang nhớ 16 KB (Python nhúng đời cũ);
#  (3) chỉ có APK bản thử ký bằng khoá để mật khẩu trong kho công khai; (4) biểu tượng mặc định; (5) tự chạy khi khởi động máy + xin bỏ tối ưu pin;
#  (6) chính sách quyền riêng tư chưa có link công khai.
#  Nguyên tắc: bản NỘI BỘ anh Huan đang dùng ở công trình giữ nguyên bộ công cụ + khoá ký + hành vi; mọi thay đổi cho chợ đi theo -Pkenh=cho.
#  Đạt khi:
#   G1  công cụ soát gói (tools/kiem_goi.py) bắt đúng từng điểm chặn trên gói giả, và cho qua gói đạt
#   G2  cấu hình build: kênh chợ nhắm 36, Python 3.13, khoá ký lấy từ biến môi trường; kênh nội bộ y như 2.21.1
#   G3  bản chợ bỏ quyền tự chạy khi khởi động + bỏ tối ưu pin (bản kê riêng của bản phát hành) và code không xin các quyền đó; theo dõi nền tự dừng trước hạn 6 giờ
#   G4  biểu tượng riêng của app (không dùng hình mặc định của Android)
#   G5  trang chính sách công khai = đúng câu chữ trong app; có nêu quyền vị trí, dịch vụ ngoài, email liên hệ; không lộ gì nhạy cảm
#   G6  quy trình CI kênh chợ: test xanh mới build gói, soát gói xong mới đưa ra; quy trình nội bộ không bị nới
#   G7  màn hình bản chợ không tràn dưới thanh trạng thái (Android 15+ ép tràn viền)
# Chạy: python3 tools/thu_cho.py
import io, os, re, struct, sys, tempfile, zipfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
T = os.path.dirname(os.path.abspath(__file__)); GOC = os.path.join(T, "..")
sys.path.insert(0, T); sys.path.insert(0, os.path.join(GOC, "app/src/main/python"))
hong = []
def kt(ten, dk, them=""):
    print(("✓ " if dk else "✖ TRƯỢT: ") + ten + (f"   [{them}]" if them and not dk else ""))
    if not dk:
        hong.append(ten)
def doc(*p):
    f = os.path.join(GOC, *p)
    return open(f, encoding="utf-8").read() if os.path.exists(f) else ""

# ================= G1: công cụ soát gói
try:
    import kiem_goi as KG
except ImportError:
    KG = None
kt("G1-: có tools/kiem_goi.py", KG is not None)
def elf(can):      # thư viện ELF64 giả có một đoạn nạp với căn lề cho trước
    b = bytearray(0x40 + 0x38); b[:5] = b"\x7fELF\x02"
    struct.pack_into("<Q", b, 0x20, 0x40); struct.pack_into("<HH", b, 0x36, 0x38, 1)
    struct.pack_into("<I", b, 0x40, 1); struct.pack_into("<Q", b, 0x40 + 0x30, can)
    return bytes(b)
def goi(tm, ten, so_lib=16384, so_banh=16384, them=(), thieu_goi=()):
    f = os.path.join(tm, ten)
    banh = io.BytesIO()
    with zipfile.ZipFile(banh, "w") as z2:
        z2.writestr("PIL/_imaging.so", elf(so_banh))
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("base/lib/arm64-v8a/libpython3.13.so", elf(so_lib))
        z.writestr("base/assets/chaquopy/requirements-arm64-v8a.imy", banh.getvalue())
        z.writestr("base/dex/classes.dex", b"dex")
        chung = io.BytesIO()
        with zipfile.ZipFile(chung, "w") as z3:
            for g_ in thieu_goi and [x for x in KG.GOI_PYTHON if x not in thieu_goi] or KG.GOI_PYTHON:
                if g_ != "PIL":
                    z3.writestr(g_ + "/__init__.pyc", b"")
        z.writestr("base/assets/chaquopy/requirements-common.imy", chung.getvalue())
        for t in them:
            z.writestr(t, b"x")
    return f
MF = ('<manifest android:versionCode="134" android:versionName="2.22.0" package="vn.vinalite.camlink.app">\n<uses-sdk android:minSdkVersion="24" android:targetSdkVersion="{muc}"/>\n'
      '<uses-permission android:name="android.permission.INTERNET"/>\n{them}<application android:label="CamLink"{dbg}>{nhan}</application></manifest>')
if KG:
    with tempfile.TemporaryDirectory() as tm:
        c, bc = KG.soat(goi(tm, "tot.aab"), MF.format(muc=36, them="", dbg="", nhan=""))
        kt("G1a: gói đạt (mức 36, thư viện 16 KB, không quyền cấm) → không điểm chặn; báo cáo ghi rõ CHƯA KÝ để biết còn bước ký", c == [] and any("CHƯA KÝ" in x for x in bc), c)
        c, _ = KG.soat(goi(tm, "a.aab"), MF.format(muc=34, them="", dbg="", nhan=""))
        kt("G1b: nhắm mức 34 → chặn", len(c) == 1 and "34" in c[0], c)
        c, _ = KG.soat(goi(tm, "a2.aab"), MF.format(muc=36, them="", dbg="", nhan="").replace("vn.vinalite.camlink.app", "vn.vinalite.camlink"))
        kt("G1i: gói mang tên gói của bản nội bộ (vn.vinalite.camlink) → chặn: lên chợ phải là vn.vinalite.camlink.app", len(c) == 1 and "tên gói" in c[0], c)
        c, _ = KG.soat(goi(tm, "b.aab", so_lib=4096), MF.format(muc=36, them="", dbg="", nhan=""))
        kt("G1c: thư viện gốc căn lề 4 KB → chặn, nêu tên thư viện", len(c) == 1 and "libpython3.13.so" in c[0], c)
        c, bc = KG.soat(goi(tm, "c.aab", so_banh=4096), MF.format(muc=36, them="", dbg="", nhan=""))
        kt("G1d: thư viện 4 KB nằm TRONG gói Python (file zip lồng trong assets) cũng bị bắt — chỗ máy soát của chợ không nhìn tới nhưng máy 16 KB thật sẽ hỏng",
           len(c) == 1 and "_imaging.so" in c[0] and any("requirements-arm64-v8a.imy" in x for x in bc), c)
        q = '<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED"/>\n<uses-permission android:name="android.permission.REQUEST_IGNORE_BATTERY_OPTIMIZATIONS"/>\n'
        c, _ = KG.soat(goi(tm, "d.aab"), MF.format(muc=36, them=q, dbg="", nhan='<receiver><intent-filter><action android:name="android.intent.action.BOOT_COMPLETED"/></intent-filter></receiver>'))
        kt("G1e: còn quyền tự chạy khi khởi động / bỏ tối ưu pin / bộ nhận khởi động → 3 điểm chặn", len(c) == 3, c)
        q2 = '<uses-permission android:name="android.permission.FOREGROUND_SERVICE"/>\n<uses-permission android:name="android.permission.FOREGROUND_SERVICE_DATA_SYNC"/>\n'
        c, _ = KG.soat(goi(tm, "d2.aab"), MF.format(muc=36, them=q2, dbg="", nhan='<service android:foregroundServiceType="dataSync"/>'))
        kt("G1h: còn quyền / loại dịch vụ chạy nền kiểu foreground service → chặn (3 điểm)", len(c) == 3, c)
        c, _ = KG.soat(goi(tm, "e.aab", them=("base/root/camlink.jks",)), MF.format(muc=36, them="", dbg=' android:debuggable="true"', nhan=""))
        kt("G1f: bật gỡ lỗi hoặc mang theo file khoá ký → chặn", len(c) == 2, c)
        c, _ = KG.soat(goi(tm, "f.aab", thieu_goi=("urllib3", "pyasn1")), MF.format(muc=36, them="", dbg="", nhan=""))
        kt("G1g: thiếu gói Python mà lõi cần (vd urllib3, pyasn1 — bản chợ cài gói theo danh sách tường minh) → chặn, nêu tên gói; không có thiết bị thật để phát hiện lúc chạy nên phải bắt ở đây",
           len(c) == 2 and "urllib3" in " ".join(c) and "pyasn1" in " ".join(c), c)

# ================= G2: cấu hình build
g = doc("app", "build.gradle.kts"); st = doc("settings.gradle.kts"); gp = doc("gradle.properties"); goc_g = doc("build.gradle.kts")
kt("G2a: kênh chợ nhắm + biên dịch mức 36; kênh nội bộ giữ 34", re.search(r"compileSdk = if \(cho\) 36 else 34", g) and re.search(r"targetSdk = if \(cho\) 36 else 34", g))
kt("G2b: kênh chợ dùng Python 3.13 (đời đạt 16 KB); nội bộ giữ 3.11", re.search(r'version = if \(cho\) "3\.13" else "3\.11"', g))
kt("G2c: phiên bản bộ công cụ là tham số (-Pagp, -PkotlinV, -Pchaquopy), MẶC ĐỊNH đúng bộ nội bộ 2.21.1 (8.5.2 · 1.9.24 · 15.0.1)",
   all(x in gp for x in ("agp=8.5.2", "kotlinV=1.9.24", "chaquopy=15.0.1")) and all(x in st for x in ("version agp", "version kotlinV", "version chaquopy"))
   and not re.search(r'version "\d', goc_g))
kt("G2d: khoá ký bản chợ lấy từ biến môi trường (CAMLINK_CHO_KHOA…), không ghi mật khẩu vào kho; khoá nội bộ 'chung' vẫn còn cho bản thử",
   "CAMLINK_CHO_KHOA" in g and "CAMLINK_CHO_MK" in g and 'create("chung")' in g and len(re.findall(r'Password = "', g)) == 2)
import glob as _glob
_kt_all = "".join(open(f, encoding="utf-8").read() for f in _glob.glob(os.path.join(GOC, "app/src/main/java/vn/vinalite/camlink/*.kt")))
kt("G2h: bản chợ mang tên gói RIÊNG (vn.vinalite.camlink.app) để cài song song với bản nội bộ đang giữ dữ liệu công trình (hai bản khác khoá ký, trùng tên gói thì phải gỡ bản cũ = mất dữ liệu); "
   "nơi chia sẻ file đi theo tên gói, không còn ghi cứng",
   re.search(r'applicationId = if \(cho\) "vn\.vinalite\.camlink\.app" else "vn\.vinalite\.camlink"', g) and 'android:authorities="${applicationId}.files"' in doc("app", "src", "main", "AndroidManifest.xml")
   and '"vn.vinalite.camlink.files"' not in _kt_all and _kt_all.count('BuildConfig.APPLICATION_ID + ".files"') == 8)
kt("G2e: bản phát hành không dừng vì bộ soát lint (đã có cổng test riêng)", "checkReleaseBuilds = false" in g)
kt("G2f: kênh chợ cài gói Python theo danh sách tường minh, KHÔNG kéo chaquopy-freetype (thư viện vẽ chữ dựng từ 2018, căn lề 4 KB — app không dùng: PDF dùng bộ đọc phông của reportlab); nội bộ cài như cũ",
   '"--no-deps"' in g and "chaquopy-libjpeg" in g and "chaquopy-freetype" not in re.sub(r"//.*", "", g) and all(f'"{x}"' in g for x in ("urllib3", "idna", "charset_normalizer", "certifi", "et-xmlfile", "pyasn1", "chardet")))
# lõi phải chạy được khi KHÔNG có phần vẽ chữ của Pillow (bản chợ không mang libfreetype)
import json as _json, shutil as _sh
sys.modules["PIL._imagingft"] = None      # chặn hẳn: ai nạp phần vẽ chữ của Pillow là lỗi ngay
G_ = os.path.join(tempfile.gettempdir(), "camlink_thu", "cho"); _sh.rmtree(G_, True); os.makedirs(G_ + "/ketqua")
import camlink_core as K, camlink_dt as C, camlink_tuxa as TX, camlink_hoso as H
from PIL import Image as _Im
K.khoi_tao(G_); cd_ = C.doc_cai_dat(); cd_.update(cam_user="admin", cam_pw="x"); C.ghi_cai_dat(cd_)
ma_ = K._ma(K._ten_tu_file("Thu cho.xlsx")); fa_ = os.path.join(G_, "ketqua", "a.jpg"); _Im.new("RGB", (1280, 720), (40, 90, 60)).save(fa_, "JPEG")
K._ghi_du_an(ma_, {"ten": "Thử chợ", "diem": {"1": {"ten": "Điểm 1", "domain": "a.ddns.net", "u": "u", "p": "p", "so": 1}}, "toa_do": {"1": [11.0, 106.8]}, "da_xong": {"1": "x"}, "ho_so": {}})
TX.ghi_lich_su(G_, ma_, {"luc": "x", "diem": [{"stt": "1", "ten": "Điểm 1", "muc": "xanh", "tong": "ĐẠT", "cam": [
    {"so": 1, "http": 8080, "rtsp": 554, "muc": "xanh", "user": "admin", "pass": "x", "anh": fa_, "anh_url": "http://a.ddns.net:8080/a.jpg"}]}]})
r_ = _json.loads(K.ho_so_mo(ma_))
kt("G2g: không có phần vẽ chữ của Pillow, hồ sơ PDF (ảnh thu nhỏ + mã QR + chữ tiếng Việt) vẫn lập được", r_.get("tep") and os.path.getsize(r_["tep"]) > 5000 and not r_.get("loi"), r_)
del sys.modules["PIL._imagingft"]

# ================= G3: quyền nền
mf_ph = doc("app", "src", "release", "AndroidManifest.xml"); td = doc("app", "src", "main", "java", "vn", "vinalite", "camlink", "TheoDoi.kt")
kt("G3a: bản kê riêng của bản phát hành gỡ RECEIVE_BOOT_COMPLETED, REQUEST_IGNORE_BATTERY_OPTIMIZATIONS và bộ nhận TheoDoiKhoiDong",
   all(x in mf_ph for x in ("RECEIVE_BOOT_COMPLETED", "REQUEST_IGNORE_BATTERY_OPTIMIZATIONS", "TheoDoiKhoiDong")) and mf_ph.count('tools:node="remove"') == 5)
i = td.find("private fun xinChayNen")
kt("G3b: bản chợ không mở màn xin bỏ tối ưu pin", i > 0 and re.search(r'BuildConfig\.KENH != "cho"', td[i:i + 900]))
kt("G3c: bản chợ KHÔNG dùng dịch vụ chạy nền kiểu 'foreground service' (chợ đòi tờ khai + video cho từng loại, hay bị từ chối): bản kê gỡ 2 quyền FOREGROUND_SERVICE*, "
   "gỡ loại dịch vụ; code bản chợ khởi động dịch vụ thường và không gọi startForeground",
   mf_ph.count("FOREGROUND_SERVICE") == 2 and 'tools:remove="android:foregroundServiceType"' in mf_ph
   and len(re.findall(r'BuildConfig\.KENH == "cho"\) \w+\.startService\(i\)', td)) == 2 and re.search(r'if \(BuildConfig\.KENH != "cho"\) \{[^}]*startForeground\(9', td, re.S))
kt("G3f: bật theo dõi trên bản chợ thì nói thật: chỉ theo dõi khi CamLink đang mở", "theo dõi khi CamLink đang mở" in td)
kt("G3e: bản chợ (nhắm 36) tắt kiểu 'vuốt quay lại xem trước' để nút Quay lại vẫn chạy code hiện có (onBackPressed ở Giám sát, Nhà/xưởng…)",
   'android:enableOnBackInvokedCallback="false"' in mf_ph)
kt("G3d: bản nội bộ giữ nguyên bản kê gốc (vẫn tự chạy lại sau khi khởi động máy)", "RECEIVE_BOOT_COMPLETED" in doc("app", "src", "main", "AndroidManifest.xml"))

# ================= G4: biểu tượng
mf = doc("app", "src", "main", "AndroidManifest.xml")
kt("G4: app có biểu tượng riêng (mipmap ic_launcher dạng thích ứng + hình nền/tiền cảnh), không còn dùng hình mặc định của Android làm biểu tượng app",
   'android:icon="@mipmap/ic_launcher"' in mf and doc("app", "src", "main", "res", "mipmap-anydpi-v26", "ic_launcher.xml") and doc("app", "src", "main", "res", "drawable", "ic_launcher_tien.xml")
   and doc("app", "src", "main", "res", "mipmap-anydpi-v26", "ic_launcher_round.xml"))

# ================= G5: chính sách công khai
cs = K.chinh_sach(); web = doc("web", "chinh-sach.html")
try:
    import dung_chinh_sach as DCS
    kt("G5a: web/chinh-sach.html đúng là bản dựng từ câu chữ trong app (sửa trong app mà quên dựng lại là đỏ)", web and web == DCS.trang())
except ImportError:
    kt("G5a: có tools/dung_chinh_sach.py", False)
kt("G5b: chính sách nêu quyền VỊ TRÍ dùng để làm gì, các dịch vụ ngoài app có gọi (bản đồ, xem địa chỉ IP), và email liên hệ",
   all(x in cs for x in ("Vị trí", "OpenStreetMap", "địa chỉ IP công khai", "@")))
kt("G5c: giữ nguyên các cam kết cũ (gửi mẫu chỉ khi đồng ý, không gửi mật khẩu / hình ảnh)", "chỉ khi bạn đồng ý" in cs and "KHÔNG gửi: mật khẩu, hình ảnh camera" in cs)
kt("G5d: app có đường link chính sách công khai để khai trên chợ", getattr(K, "CHINH_SACH_URL", "").startswith("https://") and K.CHINH_SACH_URL.endswith("/chinh-sach.html"))

# ================= G6: quy trình CI
ci = doc(".github", "workflows", "cho.yml"); ci_nb = doc(".github", "workflows", "build.yml")
kt("G6a: quy trình kênh chợ: job gói CẦN job test xanh; build bằng -Pkenh=cho; chạy tools/kiem_goi.py rồi mới đưa gói ra nhánh goi-cho",
   "needs: test" in ci and "chay_test.py --du" in ci and "-Pkenh=cho" in ci and "bundleRelease" in ci and ci.find("kiem_goi.py") < ci.find("goi-cho") and "kiem_goi.py" in ci)
kt("G6b: quy trình nội bộ không bị nới: vẫn test → build APK bản thử, và đưa thêm trang chính sách lên web",
   "needs: test" in ci_nb and "chay_test.py --du" in ci_nb and "assembleDebug" in ci_nb and "chinh-sach.html" in ci_nb)

kt("G6c: hai kênh bản nội bộ — đẩy nhánh `thu` ra APK bản Thử ở nhánh apk-thu (tên file có chữ 'thu'), nhánh main vẫn là bản Ổn định ở nhánh apk; cả hai đều phải qua test; trang web chỉ cập nhật từ main",
   "refs/heads/thu" in ci_nb and "apk-thu" in ci_nb and "CamLink-thu-" in ci_nb and ci_nb.count("needs: test") == 1
   and re.search(r"Publish trang xem[^\n]*\n\s+if: github\.ref == 'refs/heads/main'", ci_nb))
# ================= G7: tràn viền
app = doc("app", "src", "main", "java", "vn", "vinalite", "camlink", "CamLinkApp.kt")
kt("G7: bản chợ trên Android 15+ đệm nội dung khỏi thanh trạng thái / thanh điều hướng / bàn phím cho MỌI màn (một chỗ, theo vòng đời Activity)",
   "registerActivityLifecycleCallbacks" in app and "setOnApplyWindowInsetsListener" in app and re.search(r'BuildConfig\.KENH == "cho" && Build\.VERSION\.SDK_INT >= 35', app))

# ================= G8: bản chợ không tạo tài khoản trên cam của bên khác (anh Huan chốt 12/12/2026)
qt_kt = doc("app", "src", "main", "java", "vn", "vinalite", "camlink", "QuanTriActivity.kt")
dong_nut = [d for d in qt_kt.splitlines() if "Tạo tài khoản Xem cho khách" in d]
kt("G8a: màn Quản trị — nút 'Tạo tài khoản Xem cho khách' chỉ hiện ở bản nội bộ (bản chợ không có nút)",
   len(dong_nut) == 1 and 'BuildConfig.KENH != "cho"' in dong_nut[0], str(dong_nut)[:120])
_goi_cam = []
_cu_onvif, _cu_kenh = K.C.Onvif, K.KENH
K.C.Onvif = lambda *a, **k: _goi_cam.append(a) or (_ for _ in ()).throw(RuntimeError("không được chạm cam"))
try:
    K.dat_kenh("cho")
    try:
        K.qt_tao_tai_khoan_xem("0000", "may-thu", "khong-co", "1", "khach", "x")
        tu_choi = ""
    except PermissionError as e:
        tu_choi = str(e)
    except Exception as e:
        tu_choi = ""
finally:
    K.dat_kenh(_cu_kenh); K.C.Onvif = _cu_onvif
kt("G8b: lõi ở kênh chợ TỪ CHỐI tạo tài khoản Xem ngay từ đầu (nói rõ lý do), không chạm tới cam nào",
   "chợ" in tu_choi and not _goi_cam, tu_choi[:80])
kt("G8c: kênh nội bộ không bị chặn bởi lý do kênh (giữ nguyên cách làm đang dùng ở công trình)", K.KENH == _cu_kenh)

print(f"\nKẾT QUẢ: {'ĐẠT' if not hong else 'HỎNG ' + str(len(hong)) + ' mục'} — cấu hình kênh chợ; gói thật do CI dựng và soát, chưa thử trên thiết bị thật")
sys.exit(1 if hong else 0)
