# 17/12/2026 (anh Huan, điểm 42) — quét tới khi hết cam ở IP gốc; IP đã cấp không bị cam khác đè; cam tốt luôn được mở cổng
#  T8  cam đã xong đang khởi động lại vẫn giữ IP · T9 cam mất điện lâu vẫn giữ IP, cam khác vẫn mở cổng · T10 cam lỗi không chặn mở cổng
#  T11 thay cam hỏng lấy lại số cũ · T12 IP đang có máy lạ thì tránh · T13 số cam = quét tới hết, không theo số ghi sẵn · T14 cam lên nguồn muộn
# Cam giả mô phỏng, CHƯA thử trên cam thật.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_trung import *          # noqa: F401,F403
import gialap_trung as _g
globals().update({k: v for k, v in vars(_g).items() if not k.startswith("__")})

# 17/12/2026 09:35 (anh Huan, điểm 42: "cam chưa khởi động xong đã bị đè IP… sửa lại thứ tự code để không lặp lại")
MAC1 = "78:ce:a5:00:8b:1a"
def cong_cam(): return sorted(int(x.split("|")[1]) for x in Modem.nat if re.match(r"cam\d", x))
# T8: cam 1 đã xong, vừa khởi động lại (đổi cổng / RTSP) nên đang im; bấm cài tiếp để thêm cam 2
du_an(2, cap_ip={"44": {MAC1: {"so": 0, "luc": time.time() - 40, "xong": True}}})
sach(CamThat("cam2", X, cham=1), so=2)
def len_lai():
    time.sleep(6); CAM.append(CamThat("cam1", "127.0.8.200", http=8080))
threading.Thread(target=len_lai, daemon=True).start(); d = bam()
sc = {c.ten: c.ip.rsplit(".", 1)[1] for c in CAM}; kt(f"T8: cam 1 đã xong đang khởi động lại → cam 2 không lấy .200 — {sc}", sc == {"cam1": "200", "cam2": "201"} and not TRUNG and not d)
het(); Modem.nat[:] = []
# T9: cam 1 đã cài từ lâu, đang mất điện; điểm ghi 2 cam → cam mới là cam 2, không chiếm IP của cam 1; cổng của cam 2 phải mở luôn dù điểm còn thiếu cam
du_an(2, cap_ip={"44": {MAC1: {"so": 0, "luc": time.time() - 7200, "xong": True}}})
sach(CamThat("cam2", X, cham=1), so=2); d = bam()
kt(f"T9: cam 1 mất điện lâu → cam 2 vẫn lấy .201 — {ip3()}", ip3() == DU3[1:2])
kt(f"T9: còn thiếu cam 1 vẫn mở cổng cho cam 2 để xem được ngay — {cong_cam()}", {8081, 5541} <= set(cong_cam()))
het(); Modem.nat[:] = []
# T10: cam 1 hỏng → cổng của MỌI cam đã giữ IP đều phải mở trước, cam 1 lên sau là xem được, không phải cài lại
du_an(2); sach(CamThat("cam1", X, cham=1, rtsp_hong=True), CamThat("cam2", X, cham=1), so=2); Modem.lan = 0; d = bam()
kt(f"T10: cam 1 lỗi → vẫn mở đủ cổng cam 1 + cam 2 trên modem — {cong_cam()}", cong_cam() == [554, 5541, 8080, 8081] and "Cam 1" in d.get("cau", ""))
het(); Modem.nat[:] = []
# T11: cam 1 hỏng hẳn, thay con mới; cam 2 còn chạy, điểm ghi đúng 2 cam → con mới nhận lại số 1
du_an(2, cap_ip={"44": {MAC1: {"so": 0, "luc": time.time() - 7200, "xong": True}, "78:ce:a5:00:8b:1b": {"so": 1, "luc": time.time() - 7200, "xong": True}}})
sach(CamThat("cam2", "127.0.8.201", http=8081), CamThat("cam9", X, cham=1), so=2); d = bam()
kt(f"T11: thay cam hỏng → cam mới nhận lại số của cam cũ — {ip3()}", ip3() == DU3[:2] and not d)
het(); Modem.nat[:] = []
# T12: .200 đang có máy trả lời mạng nhưng chưa mở cổng nào (cam khởi động dở, hoặc điện thoại / tivi được modem cấp) → không cấp .200
import socket as _sk, subprocess as _sp
_u = _sk.socket(_sk.AF_INET, _sk.SOCK_DGRAM); _u.connect(("10.255.255.1", 9)); _ta = _u.getsockname()[0]; _u.close()
kt("T12: nhận ra máy đang giữ IP mà không mở cổng nào (từ chối kết nối)", C._co_may(_ta))
_cc, _run = _sk.create_connection, C.subprocess.run
def _im(*a, **k): raise _sk.timeout("im")
_sk.create_connection = _im; C.subprocess.run = lambda *a, **k: _sp.CompletedProcess(a, 0)
p1 = C._co_may("192.168.1.200"); C.subprocess.run = lambda *a, **k: _sp.CompletedProcess(a, 1); p0 = C._co_may("192.168.1.200")
_sk.create_connection, C.subprocess.run = _cc, _run
kt("T12: cổng im hết thì hỏi ping: có trả lời = có máy, không = trống", p1 and not p0)
C._co_may = lambda ip: ip.endswith(".200")
du_an(1); sach(CamThat("cam1", X, cham=1), so=1); d = bam()
kt(f"T12: IP đang có máy khác giữ → cấp IP kế tiếp — {ip3()}", ip3() == DU3[1:2])
het()
# T13–T15 (17/12 09:42, anh Huan): "quét điểm không dừng lại ở bất kỳ số cố định nào, quét đến khi không thấy IP cố định của nhà sản xuất nữa thì dừng và quy ra số cam"
C._co_may = lambda ip: False
def do_mot():      # gói dò ONVIF chỉ thấy MỘT cam mỗi IP (điện thoại / modem lọc bớt) → app phải tự quét lại IP gốc, không dựa vào số đếm
    _d = C.do_onvif
    def do(cho=2.5):
        kq = _d(cho); C.DEM_DO.update({i: 1 for i in C.DEM_DO}); C.MA_DO.clear(); return kq
    C.do_onvif = do; return _d
def so_luu(): return int(K._doc_du_an("tt")["diem"]["44"]["so"])
_d0 = do_mot()
for ghi, that in ((1, 3), (2, 4), (0, 2)):
    Modem.nat[:] = []; du_an(ghi, so_cam_toi_da=ghi or 1); sach(*[CamThat(f"cam{i}", X, cham=1) for i in range(1, that + 1)], so=ghi); d = bam()
    sc = [x[0] for x in ip3()]
    kt(f"T13: điểm ghi {ghi} cam, thật {that} cam cùng IP gốc → một lần bấm đủ {that}, lưu {that} cam — {sc} lưu {so_luu()} {str(d.get('cau'))[:80]}",
       sc == [str(200 + i) for i in range(that)] and not TRUNG and not d and so_luu() == that and len(cong_cam()) == 2 * that)
    het()
# T14: cam 2 lên nguồn muộn ở IP gốc, sau khi app tưởng đã hết → kiểm IP gốc lần cuối vẫn bắt được
Modem.nat[:] = []; du_an(1); c1 = CamThat("cam1", X, cham=9); sach(c1, so=1)
def muon():
    while c1.ip == X: time.sleep(0.2)
    time.sleep(C.CHO_CAM_TRUNG + 4); CAM.append(CamThat("cam2", X, cham=1))
_cho = C.CHO_CAM_TRUNG; C.CHO_CAM_TRUNG = 3; threading.Thread(target=muon, daemon=True).start(); d = bam(); C.CHO_CAM_TRUNG = _cho
kt(f"T14: cam lên nguồn muộn ở IP gốc vẫn được cài trong cùng lần bấm — {ip3()} {str(d.get('cau'))[:80]}", [x[0] for x in ip3()] == ["200", "201"] and not d and so_luu() == 2)
het(); C.do_onvif = _d0
print(f"\nKẾT QUẢ: {G.dat} mục đạt — thu_quet_het · cam giả, chưa thử trên cam thật")
os._exit(0)
