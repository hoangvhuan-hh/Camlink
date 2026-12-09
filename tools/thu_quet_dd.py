# QUÉT MẠNG — dự án một địa điểm (GĐ1, 09/12/2026). camlink_diadiem.quet_mang: tìm thiết bị trong mạng modem → phân loại
# đầu ghi / cam / trạng thái, ra đúng dữ liệu cho lap_phuong_an. Tự chạy, không hỏi gì (anh Huan: chỉ dừng ở WiFi / modem).
#  Q1  đầu ghi Hik Q2 (giả theo mẫu thật) + 2 cam ONVIF đăng nhập được + 1 cam ONVIF sai mật khẩu → 1 đầu ghi, 3 cam, 1 "sai_mk"
#  Q2  cam LAN đã nằm trong kênh đầu ghi được nhận ra (kenh_cua) → phương án giữ IP + kênh
#  Q3  số đầu ghi/cam dự kiến khác thực tế → phương án đếm "tìm thiếu"
#  Q4  thiết bị lạ (web không phải cam) bị bỏ qua, không văng
#  Q5  chỉ đọc: đầu ghi không nhận lệnh ghi nào trong lúc quét
import os, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import gialap_daughi as GD, gialap_onvif as GO
import camlink_diadiem as D

hong = []
def kt(t, dk, them=""):
    print(("✓ " if dk else "✖ TRƯỢT: ") + t + (f" — {them}" if them and not dk else ""))
    if not dk:
        hong.append(t)

dg = GD.q2_16p(); dg.user, dg.pw = "admin", "Abc@12345"; dg.bat("127.0.7.70", 8070)
cams = []
for i, ip in enumerate(["127.0.7.65", "127.0.7.120", "127.0.7.121"]):
    c = GO.Cam(ip); c.http = 8000 + i
    if i == 2:
        c.pw = "khac_mat_khau"
    GO.bat(c); cams.append(c)


class Web(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"<html>may in</html>")

    do_POST = do_GET


la = ThreadingHTTPServer(("127.0.7.9", 8009), Web); threading.Thread(target=la.serve_forever, daemon=True).start()
TIM = {"127.0.7.70": 8070, "127.0.7.65": 8000, "127.0.7.120": 8001, "127.0.7.121": 8002, "127.0.7.9": 8009}
# Kênh 8/9 của đầu ghi Q2 trỏ 192.168.1.64/.65 — ở bài này mạng modem là 127.0.7.x → đổi kênh 9 trỏ cam .65 thật
dg.kenh[-1]["ip"] = "127.0.7.65"; dg.kenh[-2]["ip"] = "127.0.7.64"
nk = []
tb = D.quet_mang("admin", "Abc@12345", nk.append, gw="127.0.7.1", may="127.0.7.2", _quet=lambda mang, bo: dict(TIM), _do_onvif=lambda: {})
dgs, cs = tb["dau_ghi"], {c["ip"]: c for c in tb["cam"]}
kt("Q1: 1 đầu ghi (Q2 16 kênh)", len(dgs) == 1 and dgs[0]["kenh_tong"] == 16, str(dgs))
kt("Q1: 3 cam, cam .121 sai mật khẩu, 2 cam còn lại ok", len(cs) == 3 and cs.get("127.0.7.121", {}).get("trang_thai") == "sai_mk"
   and cs.get("127.0.7.65", {}).get("trang_thai") == "ok" and cs.get("127.0.7.120", {}).get("trang_thai") == "ok", str({k: v.get("trang_thai") for k, v in cs.items()}))
kt("Q1: 7 cam PoE sau đầu ghi", tb["sau_dau_ghi"] == 7, str(tb["sau_dau_ghi"]))
pa = D.lap_phuong_an(tb, {"che_do": "qua_dau_ghi", "so_du_kien": 12})
c65 = next(c for c in pa["cam"] if c["ip"] == "127.0.7.65")
kt("Q2: cam .65 đã có kênh 9 → giữ IP + kênh 9", c65["ip_moi"] == "127.0.7.65" and c65["kenh"] == 9, str(c65))
kt("Q3: dự kiến 12, thấy 7 PoE + 3 LAN = 10 → tìm thiếu 2", pa["tu_lam"]["tim_thieu"] == 2, str(pa["tu_lam"]))
kt("Q4: máy in (web lạ) không bị tính là cam", "127.0.7.9" not in cs)
kt("Q5: không lệnh ghi nào tới đầu ghi khi quét", all(m == "GET" for m, _ in dg.goi), str({m for m, _ in dg.goi}))
dg.tat(); GO.tat_het(); la.shutdown()
if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Quét mạng một địa điểm: đạt")
