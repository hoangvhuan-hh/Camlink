# ĐỌC ĐẦU GHI HIK (GĐ1, 09/12/2026) — camlink_daughi: nhận ra đầu ghi, đếm kênh, phân biệt cam PoE / cam LAN / analog.
# Đầu ghi giả: tools/gialap_daughi.py (dạng dữ liệu thật của 6 đời Hik công khai). Chỉ ĐỌC — không lệnh ghi nào tới đầu ghi.
#  D1  DS-7616NI-Q2/16P: là NVR, 16 kênh, đã dùng 9 (7 PoE + 2 cam LAN .64 .65)
#  D2  DS-7732NI-M4 (không có connMode): 18 cam đều cùng mạng modem → coi là cam LAN; 32 kênh
#  D3  DVR iDS-7208: là đầu ghi, 8 kênh analog tính vào "sau đầu ghi", còn 10 kênh IP trống
#  D4  cam thường (deviceType IPCamera) → KHÔNG phải đầu ghi
#  D5  sai mật khẩu → báo "sai_mk", không văng
#  D6  thiết bị không phải Hik (không có ISAPI) → None, không văng
#  D7  chỉ GET
#  P9  lập phương án: cam LAN ĐÃ có kênh trong đầu ghi → giữ IP (đổi IP là đầu ghi mất hình) và giữ đúng kênh cũ
import os, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import gialap_daughi as GD
import camlink_daughi as DG, camlink_diadiem as D

hong = []
def kt(t, dk, them=""):
    print(("✓ " if dk else "✖ TRƯỢT: ") + t + (f" — {them}" if them and not dk else ""))
    if not dk:
        hong.append(t)

MANG = "192.168.1"
q2 = GD.q2_16p().bat()
r = DG.doc("127.0.0.1", q2.port, "admin", "x", MANG)
kt("D1: Q2 là đầu ghi NVR", r and r["la_dau_ghi"] and r["loai"] == "NVR", str(r and {k: r[k] for k in ("la_dau_ghi", "loai", "model")}))
kt("D1: 16 kênh, đã dùng 9, PoE 7, cam LAN .64 .65", r and r["kenh_tong"] == 16 and r["kenh_dung"] == 9 and r["sau_dau_ghi"] == 7
   and sorted(r["lan"]) == ["192.168.1.64", "192.168.1.65"], str(r and {k: r[k] for k in ("kenh_tong", "kenh_dung", "sau_dau_ghi", "lan")}))
kt("D1: biết kênh của từng cam LAN", r and r["kenh_cua"].get("192.168.1.65") == 9, str(r and r.get("kenh_cua")))

m4 = GD.m4_32().bat()
r = DG.doc("127.0.0.1", m4.port, "admin", "x", MANG)
kt("D2: M4 32 kênh, 18 cam LAN (không có connMode → xét theo mạng)", r and r["kenh_tong"] == 32 and len(r["lan"]) == 18 and r["sau_dau_ghi"] == 0,
   str(r and {k: r[k] for k in ("kenh_tong", "sau_dau_ghi")}))

dvr = GD.dvr_7208().bat()
r = DG.doc("127.0.0.1", dvr.port, "admin", "x", MANG)
kt("D3: DVR là đầu ghi, 8 analog vào 'sau đầu ghi', tổng 18 kênh (8 analog + 10 IP), đã dùng 8",
   r and r["la_dau_ghi"] and r["sau_dau_ghi"] == 8 and r["kenh_tong"] == 18 and r["kenh_dung"] == 8, str(r and {k: r[k] for k in ("loai", "kenh_tong", "kenh_dung", "sau_dau_ghi")}))

ipc = GD.DauGhiGia("DS-2CD2346G2-ISU", loai="IPCamera", ten="IP CAMERA", kenh_ip_toi_da=0).bat()
r = DG.doc("127.0.0.1", ipc.port, "admin", "x", MANG)
kt("D4: cam thường không phải đầu ghi", r is not None and not r["la_dau_ghi"], str(r))

r = DG.doc("127.0.0.1", q2.port, "admin", "SAI", MANG)
kt("D5: sai mật khẩu → trang_thai sai_mk", r is not None and r.get("trang_thai") == "sai_mk", str(r))


class KhongPhaiHik(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(404); self.end_headers()


sv = ThreadingHTTPServer(("127.0.0.1", 0), KhongPhaiHik); threading.Thread(target=sv.serve_forever, daemon=True).start()
kt("D6: thiết bị không có ISAPI → None", DG.doc("127.0.0.1", sv.server_address[1], "admin", "x", MANG) is None)
kt("D7: chỉ GET tới đầu ghi", all(m == "GET" for g in (q2, m4, dvr, ipc) for m, _ in g.goi), str({m for g in (q2, m4, dvr) for m, _ in g.goi}))

# P9 — nối với lập phương án
dq = DG.doc("127.0.0.1", q2.port, "admin", "x", MANG)
tb = {"modem": {"ip": "192.168.1.1", "dhcp": [2, 150]},
      "dau_ghi": [{"id": "dg", "ip": "192.168.1.70", "http": 80, "rtsp": 554, "hang": "hik", "kenh_tong": dq["kenh_tong"], "kenh_dung": dq["kenh_dung"], "kenh_cua": dq["kenh_cua"]}],
      "cam": [{"id": "c65", "ip": "192.168.1.65", "hang": "hik", "trang_thai": "ok"}, {"id": "moi", "ip": "192.168.1.120", "hang": "hik", "trang_thai": "ok"}],
      "sau_dau_ghi": dq["sau_dau_ghi"]}
pa = D.lap_phuong_an(tb, {"che_do": "qua_dau_ghi"})
c65 = next(c for c in pa["cam"] if c["id"] == "c65"); moi = next(c for c in pa["cam"] if c["id"] == "moi")
kt("P9: cam đã có kênh 9 → giữ IP .65 + kênh 9, không thêm lại", c65["ip_moi"] == "192.168.1.65" and c65["kenh"] == 9 and "them_vao_dau_ghi" not in c65["viec"], str(c65))
kt("P9: cam mới → kênh kế tiếp 10", moi["kenh"] == 10, str(moi))
for g in (q2, m4, dvr, ipc):
    g.tat()
if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Đọc đầu ghi Hik: đạt")
