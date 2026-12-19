# 2.35.2 — anh Huan 19/12/2026 21:26: "sao mày không nâng cấp dạng file update, mỗi lần thay đổi nhỏ lại phải tải 100 MB… có bị sai logic code không".
# Gốc: đường cập nhật nhẹ có sẵn nhưng hỏng — công cụ gói 12 tệp, app chỉ nhận 6, lõi đã 23 tệp → nạp là lệch nửa mới nửa cũ.
# Đạt khi: (1) gói luôn đủ mọi tệp lõi cùng một phiên bản, thiếu / lệch một tệp là từ chối cả gói, không nạp nửa chừng;
# (2) gói chỉ tạo sau khi bộ thử xanh; gói cần màn hình mới hơn bản đang cài thì báo "cần tải APK", không nạp;
# (3) gói hỏng thì app tự quay về lõi trong APK, không văng.
import os, sys, json, tempfile, shutil, subprocess, base64, hashlib, zipfile, re
G0 = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PY = os.path.join(G0, "app/src/main/python"); sys.path.insert(0, PY); sys.path.insert(0, os.path.join(G0, "tools"))
import camlink_phien_ban as PB
import camlink_core as K
import dong_goi_loi as DG
G = tempfile.mkdtemp(prefix="camlink_goiloi_"); K.khoi_tao(G); dat = 0
TH = os.path.join(G, "capnhat")
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten)
def tu_choi(ham):
    try:
        ham(); return ""
    except RuntimeError as e:
        return str(e)
that = sorted(f for f in os.listdir(PY) if re.fullmatch(r"camlink_[a-z0-9_]+\.py", f))
kt(f"G1: danh sách tệp lõi trong app = đúng mọi tệp lõi trong kho ({len(that)} tệp)", sorted(PB.TEP) == that, sorted(set(that) ^ set(PB.TEP)))
MOI = "9.0.0"
def nguon(sua=None, pb=MOI):
    """Bộ tệp lõi của 'bản mới': mã thật của kho, chỉ đổi số phiên bản (+ sửa riêng từng ca)."""
    t = {f: open(os.path.join(PY, f), "rb").read() for f in that}
    t["camlink_phien_ban.py"] = re.sub(rb'PHIEN_BAN = "[^"]+"', f'PHIEN_BAN = "{pb}"'.encode(), t["camlink_phien_ban.py"])
    for f, nd in (sua or {}).items():
        if nd is None: t.pop(f, None)
        else: t[f] = nd
    return t
def goi(t, pb=MOI, can_apk=1, kieu="camlink", sai_sha=None):
    sha = {f: hashlib.sha256(d).hexdigest() for f, d in t.items()}
    if sai_sha: sha[sai_sha] = "0" * 64
    f = os.path.join(G, f"goi_{len(os.listdir(G))}.{kieu}")
    if kieu == "zip":
        with zipfile.ZipFile(f, "w") as z:
            for n, d in t.items(): z.writestr(n, d)
            z.writestr("manifest.json", json.dumps({"phien_ban": pb, "tep": sha, "can_apk": can_apk}))
    else:
        json.dump({"loai": "camlink-loi", "phien_ban": pb, "can_apk": can_apk, "tep": {n: {"sha256": sha[n], "b64": base64.b64encode(d).decode()} for n, d in t.items()}}, open(f, "w"))
    return f
os.environ["CAMLINK_APK_CODE"] = "172"
kt("G2: gói thiếu một tệp → từ chối cả gói, không ghi gì", "thiếu" in tu_choi(lambda: K.nap_cap_nhat_zip(goi(nguon({"camlink_hoso.py": None})))) and not os.path.exists(TH))
kt("G3: gói có một tệp sai dấu kiểm → từ chối cả gói, không ghi gì", "sai" in tu_choi(lambda: K.nap_cap_nhat_zip(goi(nguon(), sai_sha="camlink_modem.py"))) and not os.path.exists(TH))
kt("G4: gói có tệp lạ → từ chối", "lạ" in tu_choi(lambda: K.nap_cap_nhat_zip(goi(nguon({"evil.py": b"x=1"})))) and "lạ" in tu_choi(lambda: K.nap_cap_nhat_zip(goi(nguon({"../camlink_x.py": b"x=1"})))) and not os.path.exists(TH))
kt("G5: gói có tệp viết hỏng (lỗi cú pháp) → từ chối ngay lúc nạp", "hỏng" in tu_choi(lambda: K.nap_cap_nhat_zip(goi(nguon({"camlink_tuxa.py": b"def x(:\n"})))) and not os.path.exists(TH))
r = tu_choi(lambda: K.nap_cap_nhat_zip(goi(nguon(), can_apk=999)))
kt("G6: gói cần màn hình mới hơn bản đang cài → báo cần tải APK, không nạp", "APK" in r and not os.path.exists(TH), r)
kt("G7: gói bằng / cũ hơn lõi đang chạy → không nạp", "không cần nạp" in tu_choi(lambda: K.nap_cap_nhat_zip(goi(nguon(pb=PB.PHIEN_BAN), pb=PB.PHIEN_BAN))) and not os.path.exists(TH))
tb = K.nap_cap_nhat_zip(goi(nguon()))
mf = json.load(open(os.path.join(TH, "manifest.json")))
kt(f"G8: gói đủ → nạp trọn {len(that)} tệp cùng phiên bản ({tb[:40]}…)", sorted(f for f in os.listdir(TH) if f.endswith(".py")) == that and mf["phien_ban"] == MOI and sorted(mf["tep"]) == that)
cu = open(os.path.join(TH, "camlink_core.py"), "rb").read()
kt("G9: đang có gói tốt, nạp tiếp gói hỏng → gói tốt còn nguyên", "sai" in tu_choi(lambda: K.nap_cap_nhat_zip(goi(nguon(pb="9.1.0"), pb="9.1.0", sai_sha="camlink_dt.py"))) and open(os.path.join(TH, "camlink_core.py"), "rb").read() == cu and json.load(open(os.path.join(TH, "manifest.json")))["phien_ban"] == MOI)
shutil.rmtree(TH); K.nap_cap_nhat_zip(goi(nguon(), kieu="zip"))
kt("G10: gói dạng .zip cũng nạp trọn như gói .camlink", sorted(f for f in os.listdir(TH) if f.endswith(".py")) == that)
K.dat_kenh("cho"); r = tu_choi(lambda: K.nap_cap_nhat_zip(goi(nguon(pb="9.2.0"), pb="9.2.0"))); K.dat_kenh("noibo")
kt("G11: bản trên chợ không nạp gói lõi", "chợ" in r)
# ---- lúc mở app: chọn lõi (chạy tiến trình riêng như app khởi động)
def mo_app(th, apk=172):
    ma = ("import sys, json; sys.path.insert(0, %r); import camlink_phien_ban as P; r = P.chon_loi(%r, %d); import camlink_core as K\n"
          "print(json.dumps({'r': r, 'tu': K.__file__, 'pb': K.PHIEN_BAN_LOI, 'con': __import__('os').path.isdir(%r)}))") % (PY, th, apk, th)
    p = subprocess.run([sys.executable, "-c", ma], capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, "app VĂNG lúc mở: " + p.stderr[-600:]
    return json.loads(p.stdout.strip().splitlines()[-1])
def dat_thu_muc(t, pb=MOI, can_apk=1, sha_cua=None):
    shutil.rmtree(TH, ignore_errors=True); os.makedirs(TH)
    for f, d in t.items(): open(os.path.join(TH, f), "wb").write(d)
    json.dump({"phien_ban": pb, "can_apk": can_apk, "tep": {f: hashlib.sha256((sha_cua or t)[f]).hexdigest() for f in t}}, open(os.path.join(TH, "manifest.json"), "w"))
dat_thu_muc(nguon()); r = mo_app(TH)
kt(f"G12: mở app có gói tốt → chạy lõi của gói ({r['pb']})", r["tu"].startswith(TH) and r["pb"] == MOI and r["con"], r)
dat_thu_muc(nguon(), sha_cua=nguon({"camlink_dt.py": b"x = 1\n"})); r = mo_app(TH)
kt("G13: một tệp trong thư mục cập nhật bị đổi / hỏng trên máy → bỏ cả gói, chạy lõi trong APK, không văng", r["tu"].startswith(PY) and r["pb"] == PB.PHIEN_BAN and not r["con"] and "BỎ" in r["r"], r)
t = nguon(); t.pop("camlink_viec.py"); dat_thu_muc(t); r = mo_app(TH)
kt("G14: thư mục cập nhật thiếu tệp (nạp dở) → bỏ, chạy lõi trong APK", r["tu"].startswith(PY) and not r["con"], r)
dat_thu_muc(nguon({"camlink_core.py": b"import camlink_khong_co_that\n"})); r = mo_app(TH)
kt("G15: lõi cập nhật không khởi động được → tự quay về lõi trong APK, không văng", r["tu"].startswith(PY) and r["pb"] == PB.PHIEN_BAN and not r["con"], r)
dat_thu_muc(nguon(pb="1.0.0"), pb="1.0.0"); r = mo_app(TH)
kt("G16: APK mới hơn gói cũ còn nằm trên máy → dùng lõi APK, dọn gói cũ", r["tu"].startswith(PY) and not r["con"], r)
dat_thu_muc(nguon(), can_apk=500); r = mo_app(TH, 172)
kt("G17: gói cần bản APK mới hơn bản đang cài → không dùng", r["tu"].startswith(PY) and not r["con"], r)
shutil.rmtree(TH, ignore_errors=True); r = mo_app(TH)
kt("G18: không có gói nào → chạy lõi trong APK như thường", r["tu"].startswith(PY) and r["r"] == "", r)
# ---- công cụ đóng gói + kênh tự động
ra = os.path.join(G, "kenh"); DG.dong_goi(ra, apk_mb=98)
pbj = json.load(open(os.path.join(ra, "phien_ban.json")))
kt("G19: công cụ đóng gói lấy đúng danh sách tệp của app, ghi kèm bản APK tối thiểu", sorted(pbj["tep"]) == that and pbj["loi"] == PB.PHIEN_BAN and int(pbj["can_apk"]) > 0 and os.path.exists(os.path.join(ra, f"CamLink-loi-{PB.PHIEN_BAN}.camlink")), pbj.keys())
dau = json.load(open(os.path.join(G0, "tools/mau/dau_kotlin.json")))
kt("G20: phần màn hình (Kotlin) đổi thì 'bản APK tối thiểu' phải được ghi lại — dấu đang lưu khớp mã hiện tại", dau["dau"] == DG.dau_kotlin() and int(dau["can_apk"]) <= DG.ma_apk(), "chạy: python3 tools/dong_goi_loi.py --ghi-dau")
class _R:
    def __init__(s, d): s.content = d; s.status_code = 200
    def raise_for_status(s): pass
    def json(s): return json.loads(s.content)
def kenh(t, pb=MOI, can_apk=1, hong=None):
    sha = {f: hashlib.sha256(d).hexdigest() for f, d in t.items()}
    def get(url, **k):
        ten = url.rsplit("/", 1)[-1]
        if ten == "phien_ban.json":
            return _R(json.dumps({"loi": pb, "tep": sha, "can_apk": can_apk, "apk_code": 300, "apk_ten": "CamLink-9.apk", "apk_url": "https://x/a.apk", "apk_mb": 98}).encode())
        return _R(b"hong" if ten == hong else t[ten])
    import requests; requests.get = get
shutil.rmtree(TH, ignore_errors=True); kenh(nguon(), hong="camlink_oryza.py"); j = json.loads(K.kiem_cap_nhat("https://kenh.test", 172))
kt("G21: kênh tự động: một tệp tải về hỏng → không nạp gì, báo lý do", not j["loi_moi"] and not os.path.exists(TH) and j.get("ghi_chu"), j)
kenh(nguon(), can_apk=300); j = json.loads(K.kiem_cap_nhat("https://kenh.test", 172))
kt("G22: kênh tự động: lõi mới cần màn hình mới → không nạp, chỉ đường tải APK", not j["loi_moi"] and j["apk_moi"] and not os.path.exists(TH), j)
kenh(nguon()); j = json.loads(K.kiem_cap_nhat("https://kenh.test", 172))
kt("G23: kênh tự động: lõi mới chạy được trên bản đang cài → nạp trọn, KHÔNG bắt tải APK", j["loi_moi"] == MOI and not j["apk_moi"] and sorted(f for f in os.listdir(TH) if f.endswith(".py")) == that, j)
kx = open(os.path.join(G0, "app/src/main/java/vn/vinalite/camlink/CamLinkApp.kt"), encoding="utf-8").read(); km = open(os.path.join(G0, "app/src/main/java/vn/vinalite/camlink/MainActivity.kt"), encoding="utf-8").read()
ci = open(os.path.join(G0, ".github/workflows/build.yml"), encoding="utf-8").read()
kt("G24: lúc mở app, phần Android giao việc chọn lõi cho đúng hàm đã thử ở trên", '"chon_loi"' in kx)
kt("G25: kênh tự động trỏ vào nơi CI đưa gói ra (nhánh apk của kho), CI chỉ đóng gói ở bước sau khi bộ thử xanh", "Camlink/apk/loi" in K.KENH_CAP_NHAT and "dong_goi_loi.py" in ci[ci.find("\n  build:"):] and "needs: test" in ci)
print(f"KẾT QUẢ: {dat} mục đạt — thu_goi_loi")
