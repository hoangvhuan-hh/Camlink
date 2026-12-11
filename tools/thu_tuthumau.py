# KẸT LÀ TỰ THU MẪU + TỰ GỬI — anh Huan chốt 10/12/2026 (bản 2.19.0): khách dùng app không ai bấm "Thu mẫu" hộ,
# app phải tự thu ngay trong lượt cài bị kẹt và tự gửi về khi có mạng.
# Dựng từ nhật ký thật TT06 10/12: modem được NHẬN RA nhưng từ chối mọi khoá → app xếp vào "sai mật khẩu" và KHÔNG thu mẫu.
#  T1  modem từ chối đăng nhập → cuối lượt cài có file mẫu, không cần bấm Thu mẫu
#  T2  lúc thu mẫu KHÔNG thử đăng nhập modem thêm lần nào (không đẩy modem tới khoá tài khoản)
#  T3  file mẫu có trang modem + nhật ký lượt cài, KHÔNG chứa mật khẩu nào
#  G1  chưa có kho nhận / mất mạng → mẫu nằm hàng chờ, không mất, không văng
#  G2  có mạng → tự gửi, nhận mã số; gửi rồi không gửi lại
#  G3  kho nhận từ chối (lỗi máy chủ) → giữ hàng chờ, lần sau gửi lại
import os, sys, time, json, zipfile, threading, tempfile, http.server
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_diem import *          # noqa: F401,F403
import gialap_diem as G
import camlink_core as K

MK_SAI, MK_RIENG = "ThoDatRieng#1", "MatKhauLuu@77"
C.tu_thu_mau = C._tu_thu_mau_that          # gialap_diem tắt tự thu mẫu cho các bài khác; bài này thử chính nó
C.doc_cai_dat = lambda: {"cam_user": "admin", "cam_pw": HE_THONG, "modem_user": "admin", "modem_pw": MK_RIENG}

for c in CAM: c.tat()
del CAM[:]
lam_moi(Cam("cam1", "127.0.8.200", HE_THONG, http=8080, rtsp=554), so=1)
Modem.pw = MK_SAI                          # modem do thợ đặt mật khẩu riêng — app không có
C.chay("44", "admin", HE_THONG, "admin", MK_RIENG); time.sleep(1)
lan_sau_cai = Modem.lan
mau = sorted(f for f in os.listdir(RA) if f.startswith("camlink_mau_") and f.endswith(".zip"))
kt(f"T1: modem từ chối đăng nhập → lượt cài tự để lại file mẫu — {mau}", len(mau) == 1)
time.sleep(0.5)
kt(f"T2: thu mẫu không thử đăng nhập modem thêm (số lần đăng nhập modem giữ nguyên sau lượt cài: {lan_sau_cai})",
   Modem.lan == lan_sau_cai and not Modem.khoa and any("không đăng nhập modem thêm" in x for x in nk))
z = zipfile.ZipFile(os.path.join(RA, mau[0]))
ten = z.namelist()
tat_ca = "\n".join(z.read(n).decode("utf-8", "replace") for n in ten)
kt(f"T3: mẫu có trang modem ({sum(1 for n in ten if n.startswith('127.0.8.1_'))} tệp) + nhật ký lượt cài",
   any(n.startswith("127.0.8.1_") for n in ten) and "nhat_ky.txt" in ten and "Bước 2/6" in z.read("nhat_ky.txt").decode("utf-8"))
kt("T3: mẫu không chứa mật khẩu nào (cam, modem đã lưu)", HE_THONG not in tat_ca and MK_RIENG not in tat_ca and MK_SAI not in tat_ca)

# ---------------- G0: bản phát hành trỏ sẵn về kho nhận của VINA LITE; bộ thử (chay_test đặt CAMLINK_MAU_URL rỗng) thì KHÔNG gọi ra kho thật
import subprocess
lenh = "import sys; sys.path.insert(0, %r); import camlink_core as K; print(K.MAU_URL)" % os.path.dirname(K.__file__)
mt = {k: v for k, v in os.environ.items() if k != "CAMLINK_MAU_URL"}
ra = subprocess.run([sys.executable, "-c", lenh], env=mt, capture_output=True, text=True).stdout.strip()
kt(f"G0: bản phát hành có sẵn địa chỉ kho nhận — {ra.split('?')[0]}", ra.startswith("https://camlink-ai.hoangvhuan.workers.dev/mau?k="))
ra = subprocess.run([sys.executable, "-c", lenh], env=dict(mt, CAMLINK_MAU_URL=""), capture_output=True, text=True).stdout.strip()
kt("G0: đặt CAMLINK_MAU_URL rỗng (bộ thử) → tắt gửi, không gọi ra kho thật", ra == "")
kt("G0: bộ chạy thử tự đặt CAMLINK_MAU_URL rỗng cho mọi bài", 'CAMLINK_MAU_URL=""' in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "chay_test.py"), encoding="utf-8").read())

# ---------------- hàng chờ gửi
K.khoi_tao(tempfile.mkdtemp(prefix="camlink_tuthumau_"))
kq_dir = os.path.join(K.GOC, "ketqua"); os.makedirs(kq_dir, exist_ok=True)
f_mau = os.path.join(kq_dir, mau[0]); open(f_mau, "wb").write(open(os.path.join(RA, mau[0]), "rb").read())
NHAN, TRA = [], {"ma": 200}


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        b = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if TRA["ma"] == 200:
            NHAN.append((self.path, self.headers.get("X-Ten"), len(b), b[:2]))
        t = json.dumps({"ma": f"M{len(NHAN):03d}"} if TRA["ma"] == 200 else {"loi": "x"}).encode()
        self.send_response(TRA["ma"]); self.send_header("Content-Length", str(len(t))); self.end_headers(); self.wfile.write(t)


sv = http.server.ThreadingHTTPServer(("127.0.8.77", 8787), H); threading.Thread(target=sv.serve_forever, daemon=True).start()
nk2 = []
# ---------------- Y: hỏi một lần TRƯỚC khi gửi (2.19.2 — anh Huan 11/12: khách không được hiểu lầm là bị thu thập thông tin lén)
K.MAU_URL = "http://127.0.8.77:8787/mau?k=a"
kt(f"Y1: máy mới chưa từng được hỏi — «{K.mau_dong_y()}»", K.mau_dong_y() == "")
r = json.loads(K.gui_mau_cho(nk2.append))
kt(f"Y1: chưa đồng ý → KHÔNG gửi gì, báo cần hỏi — {r} · kho nhận {len(NHAN)} lượt", r["gui"] == 0 and r["cho"] == 1 and r.get("can_hoi") is True and NHAN == [] and nk2 == [])
gg = K.mau_gui_gi()
print("   HỘP HỎI: Thiết bị này app chưa xử lý được. Gửi mẫu cấu hình (đã che mật khẩu) về CamLink để được hỗ trợ?\n   [Xem gửi những gì] [Đồng ý] [Không gửi]\n   XEM GỬI NHỮNG GÌ:\n   " + gg.replace("\n", "\n   "))
kt("Y2: 'Xem gửi những gì' nói rõ gửi gì, không gửi gì, ai nhận, và tắt ở đâu",
   all(x in gg for x in ("đã che mật khẩu", "KHÔNG gửi", "Công ty TNHH VINA LITE", "cài đặt")) and "mật khẩu" in gg)
K.dat_mau_dong_y(False)
r = json.loads(K.gui_mau_cho(nk2.append))
kt(f"Y3: bấm 'Không gửi' → không gửi, không hỏi lại, mẫu vẫn nằm trên máy — {r}", K.mau_dong_y() == "khong" and r["gui"] == 0 and r.get("can_hoi") is False and NHAN == [] and os.path.exists(f_mau))
K.dat_mau_dong_y(True)
kt("Y4: bấm 'Đồng ý' (hoặc bật lại trong Cài đặt) → được gửi", K.mau_dong_y() == "co")
K.MAU_URL = ""
r = json.loads(K.gui_mau_cho(nk2.append))
kt(f"G1: chưa có kho nhận → mẫu nằm hàng chờ, màn hình không hiện thêm dòng nào — {r} · {nk2}", r["cho"] == 1 and r["gui"] == 0 and nk2 == [])
K.MAU_URL = "http://127.0.8.78:9/mau?k=a"          # không ai nghe = mất mạng
r = json.loads(K.gui_mau_cho(nk2.append))
kt(f"G1: mất mạng → vẫn nằm hàng chờ, không văng — {r}", r["cho"] == 1 and r["gui"] == 0 and os.path.exists(f_mau))
K.MAU_URL = "http://127.0.8.77:8787/mau?k=a"
TRA["ma"] = 500
r = json.loads(K.gui_mau_cho(nk2.append))
kt(f"G3: kho nhận lỗi 500 → giữ hàng chờ — {r}", r["cho"] == 1 and r["gui"] == 0)
TRA["ma"] = 200
r = json.loads(K.gui_mau_cho(nk2.append))
kt(f"G2: có mạng → tự gửi đúng 1 file zip, nhận mã số — {r} · {NHAN}", r["gui"] == 1 and r["cho"] == 0 and len(NHAN) == 1 and NHAN[0][3] == b"PK" and NHAN[0][1] == mau[0])
kt(f"G2: người dùng thấy đúng một dòng có mã số, ghi gửi về CamLink để hỗ trợ — {nk2[-1:]}", len(nk2) == 1 and "M001" in nk2[-1] and "CamLink hỗ trợ" in nk2[-1] and "VINA" not in nk2[-1])
r = json.loads(K.gui_mau_cho(nk2.append))
kt(f"G2: gửi rồi không gửi lại — {r} · {len(NHAN)} lượt nhận", r["gui"] == 0 and r["cho"] == 0 and len(NHAN) == 1)

print(f"\nKẾT QUẢ: {G.dat} mục đạt — thu_tuthumau")
