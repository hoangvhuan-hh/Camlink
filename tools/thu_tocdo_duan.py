# ĐO TỐC ĐỘ QUÉT CẢ DỰ ÁN — anh Huan chốt 07/12/2026: nhanh ≥3 lần, quét đồng thời cả dự án bằng luồng độc lập,
# kết quả xanh/vàng/đỏ từng cam GIỐNG HỆT cách cũ (không tăng báo rớt sai).
# Dữ liệu cỡ Tân Triều: nhiều điểm, ~1/3 điểm IM LẶNG (4G thật: gói SYN bị rơi → mỗi cổng chờ hết giờ, không bị từ chối ngay).
# Điểm im lặng giả bằng cách thay hàm chạm cổng: giữ đúng van kết nối chung của app rồi chờ hết giờ — như mạng thật.
# Cách cũ = biến CAMLINK_QUET_CU=1 (10 điểm một lượt, lượt đo lại nối tiếp). Đo cũ/mới trong CÙNG một lần chạy.
import os, sys, shutil, tempfile, time
os.environ["CAMLINK_THU_NOI_BO"] = "1"
os.environ.setdefault("CAMLINK_GIA_TRE", "0.15")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python")); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gialap_onvif as S, camlink_tuxa as T, camlink_core as K

G = os.path.join(tempfile.gettempdir(), "camlink_thu", "tocdo_duan"); shutil.rmtree(G, True); os.makedirs(G + "/ketqua")
K.khoi_tao(G)
T.mang_dien_thoai_ok = lambda *a, **k: True
T.time.sleep = (lambda f: (lambda s: f(min(s, 2))))(T.time.sleep)     # không để chờ DDNS dài làm méo phép đo

SONG, IM = 16, 8          # 16 điểm có cam (2 cam/điểm) + 8 điểm im lặng = 24 điểm
cd = {"cam_user": "admin", "cam_pw": "Abc@12345"}
diem = {}
for p in range(1, SONG + 1):
    ip = f"127.0.6.{p}"
    for i in range(2):
        c = S.Cam(ip); c.http, c.rtsp = 8080 + i, 554 if i == 0 else 5541
        c.model = "OR-IPC-B4"; c.mac = "78:CE:A5:%02X:%02X:01" % (p, i); S.bat(c)
    diem[str(p)] = {"ten": f"Điểm {p}", "domain": ip, "so": 2, "u": "", "p": ""}
IM_IP = {f"127.0.7.{p}" for p in range(1, IM + 1)}
for j, ip in enumerate(sorted(IM_IP)):
    diem[str(SONG + j + 1)] = {"ten": f"Điểm im {j + 1}", "domain": ip, "so": 1, "u": "", "p": ""}
da = {"ten": "Đo tốc độ dự án", "diem": diem}

_cham_goc = T.cham
def _cham(host, port, cho=4):
    if host in IM_IP:
        with T._GIOI_HAN:
            time.sleep(cho)
        return "im_lang"
    return _cham_goc(host, port, cho)
T.cham = _cham


NK = []
def quet():
    t0 = time.time()
    NK.clear()
    r = T.kiem_du_an(G, da, "tdda", cd, log=NK.append, tu_sua=False)
    quet.r = r
    giay = time.time() - t0
    muc = {(p["stt"], c["so"]): c["muc"] for p in r["diem"] for c in p["cam"]}
    try:
        os.remove(T._f_lich_su(G, "tdda"))
    except OSError:
        pass
    return giay, muc


os.environ["CAMLINK_QUET_CU"] = "1"
g_cu, m_cu = quet()
del os.environ["CAMLINK_QUET_CU"]
g_moi, m_moi = quet()
# Điểm xong là bấm vào xem được chi tiết NGAY (anh Huan 07/12: điểm 49 đã xanh mà bấm vào báo "chờ quét xong"):
# mỗi điểm xong phải có dòng RADA_CT <stt>|<json điểm>, dòng CUỐI của mỗi điểm trùng kết quả cuối cùng
import json as _j
ct = {}
for l in NK:
    if l.startswith("RADA_CT "):
        x = l[8:]
        ct[x.split("|", 1)[0]] = _j.loads(x.split("|", 1)[1])
thieu_ct = [p["stt"] for p in quet.r["diem"] if p["stt"] not in ct or ct[p["stt"]].get("muc") != p["muc"]
            or [c["muc"] for c in ct[p["stt"]]["cam"]] != [c["muc"] for c in p["cam"]]]
S.tat_het()
lan = g_cu / g_moi if g_moi else 0
xanh = sum(1 for v in m_moi.values() if v == T.XANH)
print(f"QUÉT {SONG + IM} điểm ({IM} im lặng): cũ {g_cu:.1f}s → mới {g_moi:.1f}s = nhanh {lan:.1f}x · xanh {xanh}/{SONG * 2}")
loi = []
if thieu_ct:
    loi.append(f"{len(thieu_ct)} điểm xong mà chưa gửi chi tiết ngay (hoặc chi tiết khác kết quả cuối): {thieu_ct[:6]}")
if m_cu != m_moi:
    khac = [k for k in set(m_cu) | set(m_moi) if m_cu.get(k) != m_moi.get(k)]
    loi.append(f"kết quả khác cách cũ ở {len(khac)} cam: {sorted(khac)[:6]}")
if xanh != SONG * 2:
    loi.append(f"báo rớt oan: chỉ {xanh}/{SONG * 2} cam có thật đạt")
if lan < 3:
    loi.append(f"chỉ nhanh {lan:.1f}x (anh Huan chốt ≥3x)")
if loi:
    print("HỎNG:\n  - " + "\n  - ".join(loi)); sys.exit(1)
print("ĐẠT: quét cả dự án nhanh ≥3x, kết quả từng cam giống hệt cách cũ")
