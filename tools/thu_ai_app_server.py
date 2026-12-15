# APP ↔ SERVER CANH CAM (2.30.0): chuyển từng cam / cả dự án, quá chỗ, kéo cảnh báo về máy, server mất. Lõi app thật + server thật, nguồn hình + mắt giả.
import json, os, sys, tempfile, time
GOC = os.path.dirname(os.path.abspath(__file__)); os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path[:0] = [os.path.join(GOC, "../app/src/main/python"), os.path.join(GOC, "../maychu_cam")]
import numpy as np
import camlink_core as K, camlink_viec as V, camlink_server as S, camlink_aiserver as R, camlink_ai as A, maychu as M
dat = 0
def kt(ten, dk):
    global dat
    if not dk: raise SystemExit("✖ TRƯỢT: " + ten)
    dat += 1; print("✓", ten, flush=True)
def cho(dk, giay=12):
    t = time.time()
    while time.time() - t < giay:
        if dk(): return True
        time.sleep(.1)
    return False
g = tempfile.mkdtemp(prefix="camlink_as_"); K.khoi_tao(g); os.makedirs(K._thu_muc_du_an(), exist_ok=True)
K._ghi_du_an("tt", {"ten": "Tân Triều", "diem": {str(i): {"ten": f"TT{i:02d}", "so": 1} for i in range(1, 7)}})
class N(M.Nguon):
    def mo(self): self.t0 = time.time(); return 320, 180
    def doc(self): time.sleep(.25); a = np.zeros((180, 320, 3), np.uint8); a[0, 0, 0] = min(255, int((time.time() - self.t0) * 20)); return a
    def dong(self): pass
class Mat:
    def quet(self, a): x = .05 + .12 * a[0, 0, 0] / 20; return [] if x > .95 else [{"lop": "car", "do_tin": .8, "x1": (x - .06) * 320, "x2": (x + .06) * 320, "y1": 72, "y2": 90}]
ds = [{"stt": str(i), "cam": 1, "url": f"rtsp://admin:Mk@c{i}.vidu:554/1", "ten": "Cam 1", "diem": f"TT{i:02d}", "ban_do": ""} for i in range(1, 7)]
J = lambda f, *a: json.loads(f(*[json.dumps(x) if isinstance(x, (list, dict)) else x for x in a]))
# ---- chưa có server
t = J(R.trang_thai_json); kt("A1: chưa nối server → nói chưa nối", t["noi"] is False)
r = J(R.bat_du_an_json, "tt", ds[:2], "duong", False)
kt(f"A2: bật cả dự án khi chưa có server → cam bật AI nhưng nói thật: chỉ canh lúc đang mở xem — {r['cau']}", r["ok"] and "chỉ canh khi đang mở" in r["cau"] and K.ai_doc("tt", "1", 1)["viec"])
c = K.ai_doc("tt", "1", 1); kt(f"A3: cam chưa vẽ làn → chỉ tick việc chạy được ngay, nói việc nào còn cần vẽ làn — {[v['loai'] for v in c['viec']]}", V.loi_cau_hinh(c) == [] and "nguoc_chieu" not in [v["loai"] for v in c["viec"]] and "vẽ làn" in r["cau"])
# ---- dựng server bằng lệnh app tạo
l = R.lenh_cai(); kt("A4: app tạo sẵn lệnh cài có khoá riêng; mở lại vẫn đúng khoá đó", "caidat.sh" in l and l == R.lenh_cai() and l.startswith("#!/bin/bash"))
khoa = l.split("CAMLINK_KHOA=")[1].split()[0]
s = M.MayChu(tempfile.mkdtemp(), khoa, Mat, N, so_luong=1, chua=3); s.khoi_dong = 1; s.chay(0); S.CONG = s.cong
r = J(R.noi_json, "127.0.0.1"); kt(f"A5: chỉ cần gõ địa chỉ máy → nối được — {r}", r["ok"])
kt("A6: mã nối chép cho máy thứ hai dùng được", S.goi(J(R.trang_thai_json)["ma"], "GET", "/suc")["chua"] == 3)
r = J(R.noi_json, "10.1.1.1 linh tinh"); kt(f"A7: gõ sai địa chỉ → báo lỗi, vẫn giữ server đang nối — {r['loi']}", not r["ok"] and J(R.trang_thai_json)["noi"])
# ---- chuyển cam
r = J(R.bat_du_an_json, "tt", ds[:2], "duong", False); kt(f"B1: chưa tick 'chủ cam đã cho phép' → không đưa lên — {r['loi']}", not r["ok"] and "cho phép" in r["loi"])
r = J(R.bat_du_an_json, "tt", ds, "duong", True)
kt(f"B2: cả dự án 6 cam, server chứa 3 → từ chối, KHÔNG bật dở cam nào — {r['loi']}", not r["ok"] and "bỏ bớt cam hoặc nâng server" in r["loi"] and K.ai_doc("tt", "5", 1) is None and s.suc()["dang"] == 0)
LAN = [{"vung": [[0, .3], [1, .3], [1, .6], [0, .6]], "huong": [[.8, .45], [.2, .45]]}]
K.ai_luu("tt", "1", 1, V.tao("duong", [{"loai": "nguoc_chieu"}], LAN)); K.ai_luu("tt", "3", 1, A.tao_luat("duong"))
r = J(R.bat_du_an_json, "tt", ds[:3], "duong", True)
kt(f"B3: 3 cam → lên đủ; cam đã cài riêng giữ nguyên, cam cài kiểu cũ chuyển sang việc mới — {r['cau']}", r["ok"] and s.suc()["dang"] == 3 and K.ai_doc("tt", "1", 1)["lan"] == LAN and K.ai_doc("tt", "3", 1)["viec"] and "3/3" in r["cau"])
t = J(R.trang_thai_json); kt(f"B4: app biết cam nào đang canh trên server — {t['cam']}", set(t["cam"]) == {"tt|1|1", "tt|2|1", "tt|3|1"})
# ---- cảnh báo về máy
kt("C1: server bắt được → app kéo về nhật ký của đúng dự án, có ảnh mở được", cho(lambda: J(R.keo_json)["moi"]) and (x := K.ai_log_doc("tt")[0])["loai"] == "nguoc_chieu" and x["noi_dung"] == "Ô tô, làn 1" and x["stt"] == "1" and open(x["anh"], "rb").read(2) == b"\xff\xd8")
n = len(K.ai_log_doc("tt")); s.cam["tt|1|1"].tat(); time.sleep(.5); R.keo_json(); n = len(K.ai_log_doc("tt")); R.keo_json(); kt("C2: kéo lại không nhân đôi", len(K.ai_log_doc("tt")) == n)
def nhin(stt, cam):      # xe đỗ 130 giây trên màn điện thoại
    ra = []
    for i in range(260): ra += json.loads(K.ai_khung_ve_json("tt", stt, cam, json.dumps([{"lop": "car", "do_tin": .8, "x1": 400, "x2": 520, "y1": 300, "y2": 380}]), 960, 540, 5e5 + i * .5))["canh_bao"]
    return len(ra)
kt("C3: cam đang do server canh → mở xem trên điện thoại không báo trùng", nhin("2", 1) == 0)
# ---- sửa / tắt
K.ai_luu("tt", "2", 1, V.tao("duong", [{"loai": "dung_lau", "giay": 45}])); r = J(R.day_lai_json, "tt", "2", 1, ds[1]["url"], "Cam 1", "TT02", "")
kt("D1: sửa việc trong app → server đổi theo", r["ok"] and s.cam["tt|2|1"].dong_co.viec[0]["giay"] == 45)
r = J(R.tat_json, "tt", [{"stt": "2", "cam": 1}]); kt("D2: rút cam khỏi server", r["ok"] and "tt|2|1" not in s.cam)
r = J(R.tat_du_an_json, "tt", [{"stt": "1", "cam": 1}]); kt("D3: tắt hàng loạt → rút khỏi server lẫn tắt trên máy", r["ok"] and "tt|1|1" not in s.cam and K.ai_doc("tt", "1", 1) is None)
# ---- 2.31.1 (anh Huan 16/12 06:43): nút "Cam thường" ở ngoài, một chạm
K.ai_luu("tt", "5", 1, V.tao("duong", [{"loai": "nguoc_chieu"}, {"loai": "dung_lau", "giay": 45}], LAN)); truoc = K.ai_doc("tt", "5", 1)
x5 = [{"stt": "5", "cam": 1}]
r = J(R.tat_du_an_json, "tt", x5); kt("F1: chạm 'Cam thường' → hết AI", r["ok"] and K.ai_doc("tt", "5", 1) is None)
r = J(R.ve_ai_json, "tt", "5", 1); kt("F2: chạm 'Chuyển cam sang AI' lại → chạy ngay, việc + làn + số giây y nguyên, không phải vẽ lại", r["co"] is True and K.ai_doc("tt", "5", 1) == truoc)
r = J(R.ve_ai_json, "tt", "6", 1); kt("F3: cam chưa từng cài → app mở màn cài đặt, không tự bật khống", r["ok"] and r["co"] is False and K.ai_doc("tt", "6", 1) is None)
K.ai_luu("tt", "6", 1, A.tao_luat("duong")); J(R.tat_du_an_json, "tt", [{"stt": "6", "cam": 1}]); kt("F4: cam cài kiểu cũ (chưa có việc) → cũng mở màn cài đặt", J(R.ve_ai_json, "tt", "6", 1)["co"] is False)
J(R.tat_du_an_json, "tt", x5); r = J(R.bat_du_an_json, "tt", [ds[4]], "duong", True); kt("F5: chuyển cả dự án → cam từng cài riêng lấy lại đúng việc cũ", r["ok"] and K.ai_doc("tt", "5", 1) == truoc and "tt|5|1" in s.cam)
r = J(R.tat_du_an_json, "tt", x5); kt("F6: cam đang trên server mà chạm 'Cam thường' → server cũng thôi canh", r["ok"] and "tt|5|1" not in s.cam)
J(R.bat_du_an_json, "tt", [ds[4]], "duong", True); K.ai_luu("tt", "4", 1, truoc)
# ---- server mất
s.tat(); r = [J(R.keo_json) for _ in range(3)]
kt(f"E1: server mất → lần 2 liên tiếp mới báo, báo một lần — {[x.get('bao_mat') for x in r]}", [bool(x.get("bao_mat")) for x in r] == [False, True, False] and "không canh" in r[1]["bao_mat"])
kt("E1b: server mất → điện thoại đang mở xem thì tự báo thay", nhin("3", 1) == 1)
r = J(R.tat_du_an_json, "tt", x5); kt(f"E1c: server mất, cam đang giao server canh → KHÔNG báo đã về cam thường — {r.get('loi')}", not r["ok"] and K.ai_doc("tt", "5", 1) is not None)
r = J(R.tat_du_an_json, "tt", [{"stt": "4", "cam": 1}]); kt("E1d: server mất, cam chỉ chạy trên điện thoại → vẫn về cam thường được", r["ok"] and K.ai_doc("tt", "4", 1) is None)
t = J(R.trang_thai_json); kt(f"E2: màn server nói rõ không tới được — {t['loi']}", t["noi"] and "Không tới được" in t["loi"])
kt("E3: ngắt server → quên mã nối", J(R.bo_json)["ok"] and not J(R.trang_thai_json)["noi"])
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_ai_app_server · nguồn hình + mắt giả"); os._exit(0)
