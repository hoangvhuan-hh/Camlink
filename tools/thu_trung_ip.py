# NHIỀU CAM MỚI CÙNG IP XUẤT XƯỞNG, KHỞI ĐỘNG CHẬM — anh Huan báo 16/12/2026: cam 1 đổi IP xong còn đang khởi động, app quét lại chưa thấy IP mới
# → cấp lại đúng IP đó cho cam khác → TRÙNG IP, phải bấm "Cài điểm này" 3–4 lần.
#  T1  3 cam cùng IP, lên chậm hơn giờ app chờ: MỘT lần bấm là đủ 3 cam, không trùng IP
#  T2  app tắt ngang ngay sau khi đổi IP cam 1 → mở lại, cài lại: số của cam 1 vẫn được giữ, cam khác không lấy
#  T3  điểm ĐANG trùng sẵn (2 cam cùng .200 do bản cũ) → app tự tách
#  T4  cam đã giữ số mà hỏng, thay cam mới sau 15 phút → cam mới được lấy lại số đó, không bị nhảy số
#  T5  lần trước cài dở → tới điểm vẫn TỰ cài tiếp (không coi là "đã cài")
#  T6  một cam hỏng RTSP không chặn các cam còn lại
#  T7  modem sai mật khẩu → không tự lặp lượt (tránh khoá modem)
# Cam giả: ONVIF theo nhật ký thật Oryza; phần "cùng IP, con nào nhả thì con kế mới trả lời" là mô phỏng. CHƯA thử trên cam thật.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_trung import *          # noqa: F401,F403
import gialap_trung as _g
globals().update({k: v for k, v in vars(_g).items() if not k.startswith("__")})

# T1
X = "127.0.8.64"; CHAM = float(os.environ.get("CHAM", 14))
du_an(3); sach(*[CamThat(f"cam{i}", X, cham=CHAM) for i in (1, 2, 3)], so=3)
lan, d = 0, {}
for lan in range(1, 5):
    t0 = time.time(); d = bam()
    if "--do" in sys.argv: print(f"   lần {lan}: {time.time()-t0:.0f}s {ip3()} trùng {TRUNG} · {str(d.get('cau'))[:80]}", flush=True)
    if not d and ip3() == DU3: break
print(f"   T1 đo: bấm {lan} lần · trùng IP {len(TRUNG)} lần {TRUNG} · cam {ip3()} · dừng {d.get('loai')}: {str(d.get('cau'))[:90]}")
if "--do" in sys.argv: print("\n".join(nk[-40:])); os._exit(0)
kt("T1: 3 cam cùng IP, lên chậm → một lần bấm là đủ, không trùng IP", lan == 1 and not TRUNG and ip3() == DU3 and not d)
kt("T1: mỗi cam giữ đúng số theo MAC", len(K._doc_du_an("tt").get("cap_ip", {}).get("44", {})) == 3)
kt("T1: điểm tính là đã cài", bool(K._doc_du_an("tt").get("da_xong", {}).get("44")))
kt(f"T1: quét được 3 cam → đúng 3 luật HTTPS 443/4431/4432 — {[x for x in Modem.nat if x.startswith('Cam')]}", [(x.split("|")[1], x.split("|")[6]) for x in Modem.nat if x.startswith("Cam")] == [("443", "127.0.8.200"), ("4431", "127.0.8.201"), ("4432", "127.0.8.202")])
kt("T1: cổng modem mở đủ cho 3 cam", sum(1 for x in Modem.nat if re.match(r"cam\d", x)) == 6)
het()

# T2: cam 1 đã nhận .200 rồi app bị tắt; cam 1 còn đang khởi động khi cài lại
du_an(2, cap_ip={"44": {"78:ce:a5:00:8b:1a": {"so": 0, "luc": time.time() - 20, "xong": False}}})
sach(CamThat("cam2", X, cham=1), so=2)
def len_muon():
    time.sleep(6); CAM.append(CamThat("cam1", "127.0.8.200"))      # lên IP mới nhưng chưa kịp đổi cổng (cổng 80)
threading.Thread(target=len_muon, daemon=True).start()
d = bam()
so_cua = {c.ten: (c.ip, c.http) for c in CAM}
kt(f"T2: app tắt ngang rồi cài lại → chờ cam 1 lên, cam 2 lấy số khác — {so_cua}",
   not TRUNG and so_cua == {"cam1": ("127.0.8.200", 8080), "cam2": ("127.0.8.201", 8081)} and not d)
het()

# T3: trùng sẵn
du_an(2); sach(CamThat("cam1", "127.0.8.200", http=8080, cham=1), CamThat("cam2", "127.0.8.200", http=8080, cham=1), so=2)
d = bam()
kt(f"T3: hai cam đang trùng .200 → tự tách — {ip3()}", ip3() == DU3[:2] and not d)
het()

# T4: số giữ quá hạn
du_an(1, cap_ip={"44": {"aa:bb:cc:00:00:01": {"so": 0, "luc": time.time() - 3600, "xong": False}}})
sach(CamThat("cam5", X, cham=1), so=1); t0 = time.time(); d = bam()
kt(f"T4: cam cũ hỏng đã lâu → cam thay thế lấy lại .200 — {ip3()}", ip3() == DU3[:1] and not d)
het()

# T5: tự cài tiếp
hs = {"44": {"cam": [{"so": 1, "ip": "127.0.8.200", "mac": ""}], "bao_cao": [{"viec": "Cấu hình cam", "ngan": "Cấu hình cam", "xong": False, "ly_do": "cam không lên lại"}]}}
du_an(3, ho_so=hs); r = json.loads(K.tu_dong_xet(10.95, 106.82)); kt("T5: lần trước cài dở → tới điểm vẫn tự cài tiếp", r["ok"])
hs["44"]["bao_cao"][0]["xong"] = True; du_an(3, ho_so=hs); kt("T5: lần trước xong hết → không cài lại", not json.loads(K.tu_dong_xet(10.95, 106.82))["ok"])
hs["44"]["bao_cao"] = [{"viec": "HTTPS", "xong": False, "ghi_chu": True, "ly_do": "x"}]; du_an(3, ho_so=hs); kt("T5: chỉ còn ghi chú phụ → không cài lại", not json.loads(K.tu_dong_xet(10.95, 106.82))["ok"])

# T6: cam 1 hỏng RTSP
du_an(3); sach(CamThat("cam1", X, cham=1, rtsp_hong=True), CamThat("cam2", X, cham=1), CamThat("cam3", X, cham=1), so=3)
d = bam()
kt(f"T6: cam 1 hỏng RTSP → cam 2, 3 vẫn cài xong, báo đúng cam 1 — {ip3()} · {d.get('cau', '')[:70]}", ip3() == DU3 and "Cam 1" in d.get("cau", "") and not TRUNG
   and sum(1 for c in C.KQ_CUOI["cam"] if c["ok"]) == 2)
het()

# T7
du_an(2); sach(CamThat("cam1", X, cham=1, rtsp_hong=True), CamThat("cam2", X, cham=1), so=2); Modem.pw = "khac-hoan-toan"
d = bam()
kt(f"T7: modem từ chối mật khẩu → chỉ một lượt, modem không bị khoá (thử {Modem.lan} lần)", not Modem.khoa and not [x for x in nk if "tự làm tiếp" in x])
het()
print(f"\nKẾT QUẢ: {G.dat} mục đạt — thu_trung_ip · cam giả, chưa thử trên cam thật")
os._exit(0)
