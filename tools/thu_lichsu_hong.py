# LỊCH SỬ KIỂM BỊ HỎNG → APP KHÔNG MỞ ĐƯỢC (anh Huan 07/12/2026 19:56, CamLink 2.17.2, Samsung A56):
# GiamSatActivity văng vì tuxa_<dự án>.json bị hai lượt ghi chồng nhau (một đoạn bị cắt giữa chuỗi rồi chép lại) → JSON hỏng.
# Mẫu thật: tools/mau/lichsu_hong_tantrieu_0712.json (lấy nguyên từ file BaoLoi_CamLink.txt anh gửi).
#  L1  file lịch sử hỏng: tuxa_gan_nhat KHÔNG trả chuỗi hỏng (trả "" hoặc JSON đọc được), file hỏng được cất sang .hong để app chạy tiếp
#  L2  mọi chỗ đọc lịch sử khác (đếm điểm lỗi trang chủ, danh sách chọn điểm…) không văng khi file hỏng
#  L3  nhiều luồng cùng ghi lịch sử (quét cả dự án + kiểm một điểm + sửa từ xa cùng lúc) → file luôn là JSON hợp lệ, không mất cập nhật
#  L4  không còn chỗ nào ghi thẳng open(_f_lich_su, "w") ngoài hàm ghi chung (ghi tạm rồi thay nguyên khối)
import os, sys, json, re, glob, shutil, tempfile, threading
os.environ["CAMLINK_THU_NOI_BO"] = "1"
GOC_MA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(GOC_MA, "app/src/main/python"))
import camlink_core as K, camlink_tuxa as T

G = os.path.join(tempfile.gettempdir(), "camlink_thu", "lichsu_hong"); shutil.rmtree(G, True); os.makedirs(G + "/ketqua")
K.khoi_tao(G)
hong = []
def kt(ten, dk):
    print(("✓ " if dk else "✖ TRƯỢT: ") + ten)
    if not dk:
        hong.append(ten)

ma = "cam-an-ninh-tan-trieu-2"
K._ghi_du_an(ma, {"ten": "Cam an ninh tân triều 2", "diem": {str(i): {"ten": f"Điểm {i}", "domain": f"tt{i}.ddns.net", "so": 1} for i in range(1, 6)}})
mau = open(os.path.join(GOC_MA, "tools/mau/lichsu_hong_tantrieu_0712.json"), encoding="utf-8").read()
f = T._f_lich_su(G, ma)
open(f, "w", encoding="utf-8").write(mau)

# L1
try:
    r = K.tuxa_gan_nhat(ma)
    ok = r == "" or isinstance(json.loads(r), dict)
except Exception as e:
    ok = False; print("   văng:", e)
kt("L1: file lịch sử hỏng (mẫu thật 07/12) → tuxa_gan_nhat không trả chuỗi hỏng cho màn Giám sát", ok)
kt("L1: file hỏng được cất sang bản .hong (giữ để tra), chỗ cũ trống cho lượt kiểm sau",
   not os.path.exists(f) and bool(glob.glob(f + "*.hong*") or glob.glob(f.replace(".json", "") + "*hong*")))

# L2
open(f, "w", encoding="utf-8").write(mau)
loi2 = []
for ten, goi in [("tuxa_chon_diem", lambda: K.tuxa_chon_diem(ma)), ("_lich_su_kiem", lambda: K._lich_su_kiem(ma)),
                 ("tom_tat_du_an", lambda: K.tom_tat_du_an())]:
    try:
        goi()
    except Exception as e:
        loi2.append(f"{ten}: {e}")
kt(f"L2: các chỗ đọc lịch sử khác không văng khi file hỏng — {loi2 or 'không lỗi'}", not loi2)

# L3
if os.path.exists(f):
    os.remove(f)
T.ghi_lich_su(G, ma, {"luc": "0", "diem": [{"stt": str(i), "muc": "do", "cam": []} for i in range(1, 6)]})
dung = []
def quet_ca(n):
    for k in range(n):
        T.ghi_lich_su(G, ma, {"luc": str(k), "diem": [{"stt": str(i), "muc": "xanh", "cam": [{"so": 1, "ghi": ["x" * 3000]}]} for i in range(1, 6)]})
def kiem_mot(stt, n):
    for k in range(n):
        T.sua_lich_su(G, ma, lambda ls: ls.update(diem=[dict(x, muc="vang", dem=x.get("dem", 0) + 1) if x["stt"] == stt else x for x in ls.get("diem", [])]))
def doc(n):
    for k in range(n):
        try:
            with open(f, encoding="utf-8") as fh:
                json.load(fh)
        except FileNotFoundError:
            pass
        except ValueError as e:
            dung.append(str(e)[:60])
lu = [threading.Thread(target=quet_ca, args=(40,)), threading.Thread(target=kiem_mot, args=("2", 40)),
      threading.Thread(target=kiem_mot, args=("4", 40)), threading.Thread(target=doc, args=(400,))]
[t.start() for t in lu]; [t.join() for t in lu]
with open(f, encoding="utf-8") as fh:
    cuoi = json.load(fh)
kt(f"L3: 3 luồng ghi + 1 luồng đọc cùng lúc — đọc thấy JSON hỏng {len(dung)} lần", not dung)
kt("L3: file cuối cùng hợp lệ và đủ 5 điểm", len(cuoi.get("diem", [])) == 5)

# L4
ghi_thang = []
for p in glob.glob(os.path.join(GOC_MA, "app/src/main/python/camlink_*.py")):
    s = open(p, encoding="utf-8").read()
    for m in re.finditer(r'open\(\s*(?:T\.)?_f_lich_su\([^)]*\)\s*,\s*"w"', s):
        ghi_thang.append(os.path.basename(p))
    # dạng f = _f_lich_su(...) rồi open(f, "w") trong cùng hàm
    for fn in re.split(r"\ndef ", s):
        if re.search(r"(\w+)\s*=\s*(?:T\.)?_f_lich_su\(", fn) and re.search(r'open\(\s*f\s*,\s*"w"', fn) and not fn.startswith("ghi_lich_su"):
            ghi_thang.append(os.path.basename(p) + ":" + fn.split("(")[0][:30])
kt(f"L4: không còn chỗ ghi thẳng file lịch sử — {sorted(set(ghi_thang)) or 'sạch'}", not ghi_thang)

if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Lịch sử kiểm hỏng / ghi chồng: đạt")
