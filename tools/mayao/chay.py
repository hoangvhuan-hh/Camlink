# Chạy trong CI (mayao.yml): cài APK lên điện thoại ảo, đặt dự án giả, mở Giám sát → điểm → chờ AI nhìn, đếm giờ, báo. Chụp màn hình từng mốc.
import io, json, os, subprocess, sys, tempfile, time
from PIL import Image
GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")
sys.path.insert(0, os.path.join(GOC, "app/src/main/python"))
os.environ["CAMLINK_THU_NOI_BO"] = "1"; os.environ["CAMLINK_MAU_URL"] = ""
KQ = os.path.join(GOC, "kq"); os.makedirs(KQ, exist_ok=True)
PK = "vn.vinalite.camlink"; F = f"/data/data/{PK}/files"
def adb(*a, **k): return subprocess.run(["adb", *a], capture_output=True, **k).stdout
def sh(c): return adb("shell", c).decode("utf-8", "replace")
def chup(ten):
    d = adb("exec-out", "screencap", "-p"); im = Image.open(io.BytesIO(d)).convert("RGB"); im.save(f"{KQ}/{ten}.png"); return im
def tim_nut(im, maus):
    """Tâm nút rộng (≥ 60% màn) trên cùng có màu cho trước."""
    W, H = im.size; px = im.load()
    for y in range(int(H * .1), int(H * .85), 4):
        n = sum(1 for x in range(0, W, 8) if any(max(abs(a - b) for a, b in zip(px[x, y], m)) < 6 for m in maus))
        co = lambda y2: sum(1 for x in range(0, W, 8) if any(max(abs(a - b) for a, b in zip(px[x, y2], m)) < 6 for m in maus)) * 8 > W * .38
        if n * 8 > W * .38 and co(y + H // 150): return W // 4, y + H // 40
def cham(x, y): sh(f"input tap {x} {y}")
sys.path.insert(0, GOC)
import camlink_core as K, camlink_viec as V, camlink_server as S
g = tempfile.mkdtemp(); K.khoi_tao(g)
ma = "thuai"; os.makedirs(K._thu_muc_du_an(), exist_ok=True)
K._ghi_du_an(ma, {"ten": "Thu AI", "diem": {"1": {"ten": "TT05", "domain": "10.0.2.2", "so": 1}}, "cai_luc": {"1": time.time()}})
NUA = [[0.5, 0.02], [0.98, 0.02], [0.98, 0.98], [0.5, 0.98]]
K.ai_luu(ma, "1", 1, V.tao("duong", [{"loai": "dung_lau", "giay": 60}, {"loai": "di_bo"}], [{"vung": NUA, "huong": [[.6, .9], [.9, .9]]}]))
open(os.path.join(g, "kq.json"), "w").write(json.dumps({"diem": [{"stt": "1", "ten": "TT05", "domain": "10.0.2.2", "muc": "xanh", "tong": "ĐẠT",
    "cam": [{"so": 1, "http": 8080, "rtsp": 8554, "muc": "xanh", "nhan": "Đạt", "live": "rtsp://10.0.2.2:8554/cam"}]}]}))
K._ghi_du_an("thuchay", {"ten": "Thu xe chay", "diem": {"1": {"ten": "Xe chay", "domain": "10.0.2.2", "so": 1}}, "cai_luc": {"1": time.time()}})
K.ai_luu("thuchay", "1", 1, V.tao("duong", [{"loai": "nguoc_chieu"}, {"loai": "dung_lau"}], [{"vung": [[0, .2], [1, .2], [1, 1], [0, 1]], "huong": [[.8, .6], [.2, .6]]}]))      # xe chạy sang phải, làn chỉ sang trái
K._ghi_du_an("thudinh", {"ten": "Thu dinh", "diem": {"1": {"ten": "Xe dinh", "domain": "10.0.2.2", "so": 1}}, "cai_luc": {"1": time.time()}})
K.ai_luu("thudinh", "1", 1, V.tao("duong", [{"loai": "dung_lau"}], [{"vung": [[0, .2], [1, .2], [1, 1], [0, 1]], "huong": [[.2, .95], [.8, .95]]}]))
open(os.path.join(g, "kq3.json"), "w").write(json.dumps({"diem": [{"stt": "1", "ten": "Xe dinh", "domain": "10.0.2.2", "muc": "xanh", "tong": "ĐẠT", "cam": [{"so": 1, "http": 8080, "rtsp": 8554, "muc": "xanh", "nhan": "Đạt", "live": "rtsp://10.0.2.2:8554/cam2"}]}]}))
K._ghi_du_an("thudung", {"ten": "Thu cho dung", "diem": {"1": {"ten": "Diem xa", "domain": "10.0.2.2", "so": 1}, "2": {"ten": "Diem dang dung", "domain": "10.0.2.2", "so": 1}, "3": {"ten": "TT07 chua cai", "so": 2}}, "cai_luc": {"2": time.time()}, "toa_do": {"1": [10.95, 106.80], "2": [10.96, 106.80], "3": [10.97, 106.80]}})
open(os.path.join(g, "kq4.json"), "w").write(json.dumps({"du_an": "Thu cho dung", "diem": [{"stt": x, "ten": n, "domain": "10.0.2.2", "muc": "xanh", "tong": "ĐẠT", "cam": [{"so": 1, "http": 8080, "rtsp": 8554, "muc": "xanh", "nhan": "Đạt", "live": "rtsp://10.0.2.2:8554/cam"}]} for x, n in (("1", "Diem xa"), ("2", "Diem dang dung"))]}))
K.luu_cai_dat("admin", "Thu@12345", "admin", "Thu@12345")      # 2.33.1: thẻ Trang chủ — dự án 48 điểm 117 cam, cài xong 17 điểm 41 cam
SO = [2, 3] * 21 + [2] * 6
K._ghi_du_an("cam-an-ninh-tan-trieu-2", {"ten": "Cam an ninh tân triều 2", "diem": {str(i + 1): {"ten": f"TT{i + 1:02d}", "domain": f"t{i}.invalid", "so": n} for i, n in enumerate(SO)}, "toa_do": {}, "da_xong": {str(i): "15/12 09:00" for i in range(1, 18)}, "cai_luc": {"17": time.time()}})
K.chon_du_an("cam-an-ninh-tan-trieu-2")
KHOA = "khoa-bi-mat-32-ky-tu-cho-bai-thu"      # server canh cam thật chạy trên máy CI (mayao.yml), điện thoại ảo thấy nó ở 10.0.2.2
MS = S.ma_noi("127.0.0.1", 8443, KHOA)
print("server:", S.goi(MS, "POST", "/cam", {"cho_phep": True, "cam": [{"ma": "thuchay|1|1", "ten": "Cam 1", "diem": "Xe chay", "rtsp": "rtsp://127.0.0.1:8554/cam2", "luat": K.ai_doc("thuchay", "1", 1)}]}))
open(os.path.join(g, "ai_server.json"), "w").write(json.dumps({"ma": S.ma_noi("10.0.2.2", 8443, KHOA), "khoa": KHOA, "keo_tu": time.time()}))
open(os.path.join(g, "kq2.json"), "w").write(json.dumps({"diem": [{"stt": "1", "ten": "Xe chay", "domain": "10.0.2.2", "muc": "xanh", "tong": "ĐẠT",
    "cam": [{"so": 1, "http": 8080, "rtsp": 8554, "muc": "xanh", "nhan": "Đạt", "live": "rtsp://10.0.2.2:8554/cam2", "live_phu": "rtsp://10.0.2.2:8554/cam2p"}]}]}))
subprocess.run("sudo systemctl stop camlink-cam", shell=True)      # server và điện thoại ảo chung 4 nhân: đo điện thoại thì cho server nghỉ
adb("root"); time.sleep(3); adb("wait-for-device")
sh("wm size 540x1170; wm density 220")      # màn nhỏ: điện thoại ảo vẽ bằng CPU, màn lớn thì video tự đứng hình
sh("settings put secure immersive_mode_confirmations confirmed; settings put global hide_error_dialogs 1; settings put secure anr_show_background 0"); time.sleep(30)      # hộp "Launcher isn't responding" của điện thoại ảo che màn hình app
sh("am force-stop com.google.android.apps.nexuslauncher; am broadcast -a android.intent.action.CLOSE_SYSTEM_DIALOGS")
print(adb("install", "-r", "-g", os.path.join(GOC, "app/build/outputs/apk/debug/app-debug.apk")).decode())
uid = sh(f"stat -c %u /data/data/{PK}").strip()
sh(f"mkdir -p {F}"); adb("push", g + "/.", F); sh(f"chown -R {uid}:{uid} {F}; restorecon -R {F}; logcat -c")
# ---- 2.32.0: khung có DÍNH vào xe không — bản thử mắt giả 0,1 giây/lần (mat_gia.py); video đều, rồi video NGHẼN (mỗi 2,5 giây nghẽn 0,7 giây rồi dồn tới) như cam thật qua 4G
def do_dinh():
    subprocess.run("sudo systemctl stop camlink-cam", shell=True); sh(f"am force-stop {PK}"); print(adb("install", "-r", "-g", "/tmp/gia.apk").decode()); sh("logcat -c")
    sh(f"am start -n {PK}/.GiamSatActivity --es file {F}/kq3.json --es ma thudinh"); time.sleep(20); cham(270, 468); time.sleep(8); sh("input keyevent 4"); time.sleep(12)
    tot = True
    for ten in ("deu", "khung"):
        ng = subprocess.Popen("for i in $(seq 1 9); do sleep 1.8; pkill -STOP -f '[r]tsp://127.0.0.1:8554/cam2 *$'; sleep .7; pkill -CONT -f '[r]tsp://127.0.0.1:8554/cam2 *$'; done", shell=True) if ten == "khung" else None
        time.sleep(4); sh(f"screenrecord --time-limit 14 --bit-rate 12000000 /data/local/tmp/q_{ten}.mp4"); adb("pull", f"/data/local/tmp/q_{ten}.mp4", f"{KQ}/dinh_{ten}.mp4")
        if ng: ng.wait()
        tot &= subprocess.run([sys.executable, os.path.join(GOC, "tools/mayao/do_truot.py"), f"{KQ}/dinh_{ten}.mp4", KQ, ten]).returncode == 0
    nk = sh("logcat -d -s CamAI:I"); open(f"{KQ}/nhat_ky_dinh.txt", "w").write(nk); print("\n".join(l[-100:] for l in nk.splitlines() if "DONGBO" in l or "CANH" in l))
    return tot
dinh = do_dinh(); chup("0_dinh"); sh(f"am force-stop {PK}"); print(adb("install", "-r", "-g", "/tmp/that.apk").decode()); sh("logcat -c")
if not dinh: sys.exit("✖ TRƯỢT: khung không dính vào xe")
# ---- 2.32.1: mở Giám sát là về đúng điểm đang đứng (GPS giả cách điểm 2 khoảng 20 m); ở xa thì giữ lưới
def dung_o(lat, ten):
    sh(f"am force-stop {PK}; logcat -c; settings put secure location_mode 3"); adb("emu", "geo", "fix", "106.80", str(lat)); time.sleep(25); adb("emu", "geo", "fix", "106.80", str(lat)); sh(f"am start -n {PK}/.GiamSatActivity --es file {F}/kq4.json --es ma thudung")
    for _ in range(8): time.sleep(2); adb("emu", "geo", "fix", "106.80", str(lat))
    chup(ten); return [l.split("DUNG ")[1].strip() for l in sh("logcat -d -s CamAI:I").splitlines() if "DUNG " in l]
gan, xa = dung_o(10.9602, "0_dung_gan"), dung_o(10.9550, "0_dung_xa"); print("đang đứng:", gan, xa)
if not gan or "diem=2 " not in gan[0] or not xa or "diem= " not in xa[0]: sys.exit("✖ TRƯỢT: mở Giám sát không về đúng điểm đang đứng")
sh(f"am force-stop {PK}; logcat -c")
print(sh(f"am start -n {PK}/.GiamSatActivity --es file {F}/kq.json --es ma {ma}")); time.sleep(25)
im = chup("1_luoi"); W, H = im.size
# 2.31.0 — chạm hình cam ở lưới: phóng kín màn hình; Back: về màn điểm, video KHÔNG phải tải lại; chạm hình lần nữa rồi bấm nút Thoát
def nhat_ky(): return sh("logcat -d -s CamAI:I")
def so_phat(): return nhat_ky().count("PHAT moi")
def dang_to(): q = [l for l in nhat_ky().splitlines() if "PHONGTO" in l]; return bool(q) and "bat" in q[-1]
NUT_THOAT, NUT_HD = (60, 46), (1110, 46)      # màn 1170x540 lúc nằm ngang
def khop(ten, x0, x1):
    """Làn vẽ trên màn phóng to phải nằm đúng chỗ x0..x1 (phần bề ngang hình), hình phải đúng 16:9."""
    im = Image.open(f"{KQ}/{ten}.png").convert("RGB"); w, h = im.size
    y = int(h * .17); sang = [x for x in range(w) if sum(im.getpixel((x, y))) > 60]; a, b = sang[0], sang[-1]
    def mep(mau): q = [x for x in range(w) if any(sum(abs(u - v) for u, v in zip(p, mau)) < 60 for p in [im.getpixel((x, yy)) for yy in range(int(h * .5), int(h * .9), 9)])]; return (q[0], q[-1]) if q else None
    ds = [m for m in map(mep, ((54, 211, 153), (245, 185, 66), (226, 75, 74))) if m]      # viền làn: xanh, vàng (đang đếm), đỏ (đã báo)
    m0, m1 = (w - h * 16 / 9) / 2, (w + h * 16 / 9) / 2; can = (m0 + x0 * (m1 - m0), m0 + x1 * (m1 - m0))
    print(f"{ten}: hình {a}–{b} (cần {m0:.0f}–{m1:.0f}) · làn {ds} (cần {can[0]:.0f}–{can[1]:.0f})")
    if abs(a - m0) > 8 or abs(b - m1) > 8: sys.exit("✖ TRƯỢT: hình phóng to không đúng 16:9")
    if not any(abs(p - can[0]) <= 8 and abs(q - can[1]) <= 8 for p, q in ds): sys.exit("✖ TRƯỢT: làn vẽ lệch khỏi hình")
def doi(dk, ten, giay=40):
    t = time.time()
    while time.time() - t < giay:
        if dk(): print("✓", ten); return
        time.sleep(2)
    chup("loi_phong_to"); sys.exit("✖ TRƯỢT: " + ten)
cham(W // 2, int(H * .4)); t0 = time.time()
doi(dang_to, "chạm cam ở lưới → phóng kín màn hình, có nút Thoát"); time.sleep(15); a = chup("1b_phong_to"); n0 = so_phat()
sh("input keyevent 4"); doi(lambda: not dang_to(), "Back → về màn của điểm, không nhảy ra lưới"); time.sleep(4); chup("1c_thoat_ra")
cham(W // 2, int(H * .25)); doi(dang_to, "chạm hình ở màn điểm → phóng to"); time.sleep(6); chup("1d_phong_to_lan_2"); khop("1d_phong_to_lan_2", .5, .98)
cham(*NUT_THOAT); doi(lambda: not dang_to(), "bấm nút Thoát → về màn của điểm"); n1 = so_phat()
open(f"{KQ}/phong_to.txt", "w").write(nhat_ky())
if n1 != n0: sys.exit(f"✖ TRƯỢT: phóng to / thoát làm video tải lại ({n0} → {n1} lần phát)")
if a.size[0] <= a.size[1]: sys.exit(f"✖ TRƯỢT: phóng to phải nằm ngang, đang {a.size}")
print("✓ phóng to, thoát, phóng to lại: video phát liền, không tải lại")
for moc in (12, 45, 100, 150, 200):
    time.sleep(max(0, moc - (time.time() - t0))); im = chup(f"2_diem_{moc}s")
n = tim_nut(im, [(29, 122, 70), (245, 185, 66)]); print("nút AI:", n)
if not n: sys.exit("✖ TRƯỢT: không thấy nút AI")
def cai_ai(k="cam_ai"): return json.loads(sh(f"cat {F}/duan/{ma}.json")).get(k, {})
cu = cai_ai(); cham(W * 3 // 4, n[1]); doi(lambda: not cai_ai() and cai_ai("cam_ai_cat") == cu, "chạm Cam thường ở ngoài → hết AI, việc + làn được giữ"); time.sleep(6); im2 = chup("2b_cam_thuong")
m = tim_nut(im2, [(214, 222, 229)]); print("nút Cam thường đang sáng:", m)
if not m: sys.exit("✖ TRƯỢT: về cam thường mà nút Cam thường không sáng")
cham(W // 4, m[1]); doi(lambda: cai_ai() == cu, "chạm Chuyển cam sang AI → chạy lại đúng việc + làn cũ, không hỏi lại"); time.sleep(12); im3 = chup("2c_ve_ai")
n = tim_nut(im3, [(29, 122, 70), (245, 185, 66)])
if n:
    cham(*n); time.sleep(8); chup("3_caidat_1")
    for i in (2, 3, 4): sh("input swipe 60 950 60 250 500"); time.sleep(2); chup(f"3_caidat_{i}")
    sh("input keyevent 4"); time.sleep(5); chup("4_quay_lai")
# ---- xe CHẠY: quay màn hình, đo khung trắng so với vạch hồng giữa xe
sh(f"am force-stop {PK}; logcat -c"); sh(f"am start -n {PK}/.GiamSatActivity --es file {F}/kq2.json --es ma thuchay"); time.sleep(20)
cham(W // 2, int(H * .4)); doi(dang_to, "cam có luồng phụ → phóng to"); time.sleep(20); chup("6b_phong_to_704x576"); khop("6b_phong_to_704x576", 0, 1)
cham(*NUT_HD); time.sleep(12); chup("6c_phong_to_hd"); khop("6c_phong_to_hd", 0, 1); cham(*NUT_HD); time.sleep(8); sh("input keyevent 4"); time.sleep(8)
sh("screenrecord --time-limit 14 --bit-rate 12000000 /data/local/tmp/q.mp4"); adb("pull", "/data/local/tmp/q.mp4", f"{KQ}/xe_chay.mp4"); chup("6_xe_chay")
open(f"{KQ}/model_chay.txt", "w").write("\n".join(sh("logcat -d -s CamAI:I").splitlines()))
if "DONGBO" not in nhat_ky(): sys.exit("✖ TRƯỢT: hình không đi qua lớp đồng bộ")
subprocess.run("sudo systemctl start camlink-cam", shell=True); time.sleep(60)      # tự canh tiếp cam cũ, không cần app bật lại
# cam mất hình THẬT: tạm dừng máy phát luồng (kết nối còn, hình không tới) → app phải báo rớt
subprocess.run("pkill -STOP -f '[r]tsp://127.0.0.1:8554/cam2'", shell=True); time.sleep(32); chup("8_mat_hinh_that")
subprocess.run("pkill -CONT -f '[r]tsp://127.0.0.1:8554/cam2'", shell=True)
sh(f"am force-stop {PK}")
sh(f"am start -n {PK}/.CanhBaoActivity --es ma {ma}"); time.sleep(4); chup("5_canhbao")
adb("pull", f"{F}/canhbao_ai", "/tmp/cb")
for f in os.listdir("/tmp/cb") if os.path.isdir("/tmp/cb") else []:
    if f.endswith(".jpg"): os.replace(f"/tmp/cb/{f}", f"{KQ}/anh_{f}")
sh(f"am start -n {PK}/.CanhBaoActivity -a canhbao.thuchay --es ma thuchay"); time.sleep(12); chup("5_canhbao_server")
sh(f"am start -n {PK}/.XemLiveActivity --es url rtsp://10.0.2.2:8554/cam --es tieu_de ThuXem"); time.sleep(20); x = chup("6e_xem_mot_cam")
if x.size[0] <= x.size[1]: sys.exit("✖ TRƯỢT: màn xem một cam phải kín màn hình, nằm ngang")
cham(*NUT_THOAT); time.sleep(4); chup("6f_xem_mot_cam_thoat")
if "XemLive" in sh("dumpsys activity activities | grep -i ResumedActivity"): sys.exit("✖ TRƯỢT: nút Thoát ở màn xem một cam không thoát")
sh(f"am start -n {PK}/.ServerAiActivity"); time.sleep(8); chup("7_server"); sh("input swipe 60 950 60 250 500"); time.sleep(2); chup("7_server_2")
sh(f"am start -n {PK}/.CamAiDuAnActivity --es file {F}/kq.json --es ma {ma}"); time.sleep(8); chup("7_ca_du_an")
sh(f"mv {F}/ai_server.json {F}/x.json; am force-stop {PK}; am start -n {PK}/.ServerAiActivity"); time.sleep(15); chup("7_server_chua_noi")
open(f"{KQ}/model.txt", "w").write("\n".join(sh("logcat -d -s CamAI:I").splitlines()))
log = sh(f"cat {F}/canhbao_ai/{ma}.json"); open(f"{KQ}/canhbao.json", "w").write(log)
open(f"{KQ}/logcat.txt", "w").write(sh("logcat -d -v time *:W")[-200000:]); open(f"{KQ}/loi_cuoi.txt", "w").write(sh(f"cat {F}/loi_cuoi.txt"))
ds = json.loads(log) if log.strip().startswith("[") else []
loai = [x["loai"] for x in ds]; print("cảnh báo:", [(x["loai"], bool(x["anh"])) for x in ds])
srv = json.loads(sh(f"cat {F}/canhbao_ai/thuchay.json") or "[]"); print("cảnh báo kéo từ server:", [(x["loai"], bool(x["anh"])) for x in srv][:5])
if loai.count("dung_lau") != 1 or not 1 <= loai.count("di_bo") <= 8 or set(loai) != {"dung_lau", "di_bo"} or not all(x["anh"] for x in ds): sys.exit("✖ TRƯỢT: xe buýt đỗ phải báo đúng 1 lần, người dưới lòng đường phải báo, không báo việc khác, có ảnh")
if "QUET lan luot" not in open(f"{KQ}/model.txt").read() + open(f"{KQ}/model_chay.txt").read(): sys.exit("✖ TRƯỢT: app chưa lần nào đo xong quét lần lượt / song song")
if not any(x["loai"] == "nguoc_chieu" and x["anh"] for x in srv): sys.exit("✖ TRƯỢT: server bắt xe ngược chiều → app phải kéo về được kèm ảnh")
# 2.33.3 — đứng ở điểm CHƯA CÀI: phải hiện hộp có nút "Cài điểm này", bấm là sang đúng bước xác nhận cài
dung_o(10.9701, "9_chua_cai"); hoi = "HOICAI diem=3" in sh("logcat -d -s CamAI:I")
sh("uiautomator dump /data/local/tmp/u.xml"); u = sh("cat /data/local/tmp/u.xml"); import re as _r
o = _r.search(r'text="(?:Cài điểm này|CÀI ĐIỂM NÀY)"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', u)
if o: x1, y1, x2, y2 = map(int, o.groups()); cham((x1 + x2) // 2, (y1 + y2) // 2); time.sleep(25); chup("9_bam_cai")
print("chưa cài:", hoi, bool(o))
if sh(f"cat {F}/loi_cuoi.txt").strip().startswith("CamLink"): sys.exit("✖ TRƯỢT: app văng giữa chừng\n" + sh(f"cat {F}/loi_cuoi.txt"))
if not hoi or not o: sys.exit("✖ TRƯỢT: đứng ở điểm chưa cài mà không có nút Cài điểm này")
def bam_chu(mau):
    sh("uiautomator dump /data/local/tmp/u.xml"); o = _r.search(r'text="[^"]*' + mau + r'[^"]*"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', sh("cat /data/local/tmp/u.xml"), _r.I)
    if o: x1, y1, x2, y2 = map(int, o.groups()); cham((x1 + x2) // 2, (y1 + y2) // 2)
    return bool(o)
dung_o(10.9550, "9_luoi"); tk = bam_chu("Tìm điểm"); time.sleep(3); sh("input text tt07"); time.sleep(3); chup("9_tim_diem")
sh("uiautomator dump /data/local/tmp/u.xml"); thay = "TT07 chua cai" in sh("cat /data/local/tmp/u.xml")
# Trang chủ để CUỐI: mở nó là app đặt lại tên file dự án theo tên dự án
sh(f"am force-stop {PK}; am start -n {PK}/.MainActivity"); time.sleep(25); chup("8_trang_chu"); cham(120, 235); time.sleep(3); chup("8_trang_chu_doi"); sh("input keyevent 4"); time.sleep(2); cham(150, 272); time.sleep(3); chup("8_tung_diem")
dn = [l for l in sh("logcat -d -s CamAI:I").splitlines() if "DODDNS" in l]; print("dò DDNS:", dn[-1:] )
if not dn: sys.exit("✖ TRƯỢT: mở app không tự dò DDNS")
# 2.33.3 — "Vừa cài" ở Trang chủ bấm là ra hình; trong Giám sát có ô tìm điểm
sh(f"am force-stop {PK}; am start -n {PK}/.MainActivity"); time.sleep(25)
vc = bam_chu("Vừa cài"); time.sleep(20); chup("8_vua_cai"); dung = "GiamSat" in sh("dumpsys activity activities | grep -i ResumedActivity")
print("vừa cài:", vc, dung, "· tìm điểm:", tk, thay)
if not (vc and dung and tk and thay): sys.exit("✖ TRƯỢT: 'Vừa cài' ở Trang chủ / ô tìm điểm không chạy")
print("KẾT QUẢ: đạt — Cam AI đi trọn đường trên điện thoại ảo")
