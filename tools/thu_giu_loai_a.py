# GIỮ NGUYÊN LOẠI A (anh Huan 09/12/2026: "code app hiện tại đã chạy thực chiến Tân Triều, phải tách phần đó ra tránh chồng dữ liệu").
# Chụp đầu ra của mọi hàm màn hình loại A đọc (Tân Triều · Phú Lý · Tà Lài) ở bản 2.17.8 vào tools/mau/giu_loai_a.json.
# Mỗi bản sau phải ra GIỐNG HỆT; và mở app (các hàm trang chủ) KHÔNG được ghi lại file dự án loại A.
#   python3 tools/thu_giu_loai_a.py          → so với mẫu
#   python3 tools/thu_giu_loai_a.py --chup   → chụp lại mẫu (CHỈ khi anh Huan duyệt một thay đổi có chủ ý ở loại A)
import os, sys, json, shutil, tempfile, hashlib, re
os.environ["CAMLINK_THU_NOI_BO"] = "1"
GOC_TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(GOC_TOOLS, "../app/src/main/python"))
MAU = os.path.join(GOC_TOOLS, "mau", "giu_loai_a.json")
G = tempfile.mkdtemp(prefix="camlink_giu_a_"); os.makedirs(G + "/ketqua")
import camlink_core as K, camlink_dt as C, camlink_tuxa as T
K.khoi_tao(G)
cd = C.doc_cai_dat(); cd.update(cam_user="admin", cam_pw="x@1"); C.ghi_cai_dat(cd)
T.cham = lambda host, port, *a, **k: "mo" if str(host).startswith("pl") and int(port) == 8080 else "dong"   # không gọi mạng thật


def tao(ten, da):
    ma = K._ma(K._ten_tu_file(ten + ".xlsx")); da["ten"] = ten; K._ghi_du_an(ma, da); return ma


hs = lambda n: {"luc": "25/11/2026", "cam": [{"so": i + 1} for i in range(n)]}
tt = tao("Cam an ninh tân triều 2", {"kho_ddns": [], "diem": {str(i): {"ten": f"TT{i:02d}", "domain": f"tt{i}.ddns.net" if i <= 30 else "", "u": "u", "p": "p",
                                                                    "so": 2 if i <= 36 else 1} for i in range(1, 50)},
                                     "toa_do": {str(i): [11.0 + i * 0.01, 107.0] for i in range(1, 50)}, "da_xong": {"26": "x", "44": "x"}, "ho_so": {"26": hs(2)}})
pl = tao("Camera Xa Phu Ly", {"diem": {str(i): {"ten": f"Cột {i}", "domain": f"pl{i}.ddns.net", "u": "u", "p": "p", "so": 3 if i == 8 else 2} for i in range(1, 12)},
                              "toa_do": {str(i): [12.0 + i * 0.01, 108.0] for i in range(1, 12)}, "da_xong": {str(i): "x" for i in range(1, 12)},
                              "ho_so": {str(i): hs(3 if i == 8 else 2) for i in range(1, 12)}})
d = {str(i): {"ten": f"Điểm {i}", "domain": f"tl{i}.ddns.net", "u": "u", "p": "p", "so": 1} for i in range(1, 6)}
d["6"] = {"ten": "Ngã 3 Tư Gia 2", "domain": "", "so": 0}
tl = tao("Dự án cam an ninh Tà Lài mở rộng", {"kho_ddns": [], "diem": d, "toa_do": {"1": [13.0, 109.0], "6": [13.0009, 109.0], **{str(i): [13.0 + i * 0.02, 109.0] for i in range(2, 6)}},
                                               "da_xong": {str(i): "x" for i in range(1, 6)}, "ho_so": {str(i): hs(1) for i in range(1, 6)}})
DA = {"tan_trieu": tt, "phu_ly": pl, "ta_lai": tl}


def file_da(ma):
    with open(os.path.join(K._thu_muc_du_an(), ma + ".json"), "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


GIO = re.compile(r"\d{1,2}[:h]\d{2}( \d{1,2}/\d{1,2}(/\d{4})?)?|\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2}T[\d:.+-]+|\"luc\": [\d.]+")


def chuan(x):
    """Bỏ giờ/ngày đổi theo lúc chạy để so được."""
    return GIO.sub("<giờ>", x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, sort_keys=True))


truoc = {k: file_da(m) for k, m in DA.items()}
out = {"trang_chu": {}}
# 1) Mở app: các hàm trang chủ — KHÔNG được ghi lại file dự án loại A
for ten in ("co_du_lieu", "so_du_an", "ds_du_an", "tom_tat_du_an", "tong_quan", "tom_tat"):
    out["trang_chu"][ten] = chuan(str(getattr(K, ten)()))
sau = {k: file_da(m) for k, m in DA.items()}
# 2) Mọi màn của từng dự án loại A
for k, ma in DA.items():
    r = {"so_cam_toi_da": chuan(str(K.so_cam_toi_da(ma))), "goi_y_chung": chuan(str(K.goi_y_chung(ma))),
         "tuxa_chon_diem": chuan(str(K.tuxa_chon_diem(ma))), "tuxa_gan_nhat": chuan(str(K.tuxa_gan_nhat(ma)))}
    for st in sorted(K._doc_du_an(ma)["diem"], key=int):
        r["ten_diem_" + st] = chuan(str(K.ten_diem(ma, st)))
        r["ten_mien_diem_" + st] = chuan(str(K.ten_mien_diem(ma, st)))
        r["thong_tin_cai_" + st] = chuan(str(K.thong_tin_cai(ma, st)))
    out[k] = r

if "--chup" in sys.argv:
    with open(MAU, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, sort_keys=True)
    print(f"Đã chụp mẫu loại A: {sum(len(v) for v in out.values())} đầu ra → {MAU}")
    sys.exit(0)

hong = []
for k in DA:
    if truoc[k] != sau[k]:
        hong.append(f"mở app đã GHI LẠI file dự án {k}")
mau = json.load(open(MAU, encoding="utf-8"))
for nhom, r in mau.items():
    for ten, gt in r.items():
        moi = out.get(nhom, {}).get(ten)
        if moi != gt:
            hong.append(f"{nhom}.{ten} khác mẫu 2.17.8:\n    cũ: {gt[:200]}\n    mới: {(moi or '—')[:200]}")
for h in hong:
    print("✖ TRƯỢT:", h)
print(f"{'✓' if not hong else '✖'} Loại A so {sum(len(v) for v in mau.values())} đầu ra với mẫu 2.17.8 + không ghi lại file khi mở app")
shutil.rmtree(G, True)
sys.exit(1 if hong else 0)
