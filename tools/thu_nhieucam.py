# MỘT ĐIỂM 1–4 CAM — anh Huan chốt 08/12/2026:
#  N1  điểm 4 cam mới: app tự thấy đủ 4 (không cần ai báo số), đặt .200–.203 · web 8080–8083 · RTSP 554/5541/5542/5543,
#      DDNS chỉ ở cam 1, mở đủ 8 port trên modem, điểm tính "đã cài"
#  N2  thêm cam vào điểm đã có 2 cam (.200/.201): 2 cam cũ GIỮ NGUYÊN IP + port, cam mới nhận .202 / 8082 / 5542, không trùng IP
#  N3  file ghi 4 cam mà mới thấy 3: đặt xong 3 cam rồi DỪNG báo "4 cam, mới thấy 3"; anh chọn "Cài 3 cam trước" → cài 3 cam,
#      điểm ghi tồn "thiếu 1 cam" (chưa tính đã cài); lắp cam thứ 4 rồi cài lại → chỉ cam mới đổi, điểm thành đã cài
#  N4  cam đặt cổng web lạ (8000, ngoài dải quét) → dò ONVIF chung vẫn thấy và cài được; cam để IP dải khác (192.168.0.x)
#      → app thấy nhưng điện thoại không vào được: báo đúng IP cam đó + cách xử lý, không im lặng bỏ sót
# Gói trả lời dò ONVIF (WS-Discovery ProbeMatch) dựng theo chuẩn ONVIF — CHƯA có mẫu thật của cam Oryza (cần thu mẫu ở hiện trường).
import os, sys, socket, threading, time, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gialap_diem import *          # noqa: F401,F403 — modem + cam giả, C = camlink_dt
import camlink_core as K

DO = ("127.0.8.250", 3702)
TRA_DO = []                        # [(ip, port)] cam "trả lời" gói dò ONVIF


def _may_do():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(DO)
    while True:
        b, ai = s.recvfrom(65535)
        mid = re.search(rb"MessageID>(.*?)<", b)
        for mt in list(TRA_DO):
            ip, port = mt[0], mt[1]
            uid = mt[2] if len(mt) > 2 else f"{ip}-{port}"
            x = (f'<?xml version="1.0" encoding="UTF-8"?><SOAP-ENV:Envelope xmlns:SOAP-ENV="http://www.w3.org/2003/05/soap-envelope" '
                 f'xmlns:wsa="http://schemas.xmlsoap.org/ws/2004/08/addressing" xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery">'
                 f'<SOAP-ENV:Header><wsa:RelatesTo>{(mid.group(1).decode() if mid else "")}</wsa:RelatesTo></SOAP-ENV:Header><SOAP-ENV:Body>'
                 f'<d:ProbeMatches><d:ProbeMatch><wsa:EndpointReference><wsa:Address>urn:uuid:{uid}</wsa:Address></wsa:EndpointReference><d:Types>dn:NetworkVideoTransmitter</d:Types>'
                 f'<d:XAddrs>http://{ip}:{port}/onvif/device_service</d:XAddrs></d:ProbeMatch></d:ProbeMatches></SOAP-ENV:Body></SOAP-ENV:Envelope>')
            s.sendto(x.encode(), ai)


threading.Thread(target=_may_do, daemon=True).start()
C.DO_ONVIF_DICH = DO
C.CHO_CAM_LO = 20      # thật: 75 giây (cam giả trả lời gói dò theo danh sách cố định nên lượt nào cũng chờ hết giờ này)


def ip_cam():
    """Theo ĐÚNG từng cam (thứ tự lắp), không sắp xếp — để thấy cam cũ có bị đổi số hay không."""
    return [(c.ip, c.http, c.rtsp) for c in CAM]


def song():
    """Mọi cam còn trả lời đúng IP:cổng của nó (không cam nào chết vì trùng IP)."""
    return all(C.mo(c.ip, c.http, 1) for c in CAM)


# N1
lam_moi(Cam("cam1", "127.0.8.21", HE_THONG), Cam("cam2", "127.0.8.22", HE_THONG), Cam("cam3", "127.0.8.23", HE_THONG), Cam("cam4", "127.0.8.24", HE_THONG), so=4)
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt("N1: không dừng, thấy đủ 4 cam", not dung() and len(C.KQ_CUOI.get("cam", [])) == 4)
kt(f"N1: 4 cam về .200–.203 · web 8080–8083 · RTSP 554/5541/5542/5543 — {ip_cam()}",
   ip_cam() == [("127.0.8.200", 8080, 554), ("127.0.8.201", 8081, 5541), ("127.0.8.202", 8082, 5542), ("127.0.8.203", 8083, 5543)])
kt(f"N1: DDNS chỉ nhập 1 lần (cam 1) — {DDNS_GHI}", len(DDNS_GHI) == 1)
kt(f"N1: mở đủ 8 port cam trên modem — {Modem.nat}", sum(1 for x in Modem.nat if re.match(r"cam\d", x)) == 8)
kt("N1: điểm tính đã cài", K.da_cai_xong(C.KQ_CUOI, dung()))

# N2 (tắt cam N1 TRƯỚC khi dựng cam mới cùng IP .200/.201 — đối số của lam_moi được dựng trước khi nó kịp tắt cam cũ)
for c in CAM: c.tat()
del CAM[:]
lam_moi(Cam("cam1", "127.0.8.200", HE_THONG, http=8080, rtsp=554), Cam("cam2", "127.0.8.201", HE_THONG, http=8081, rtsp=5541),
        Cam("cam3", "127.0.8.5", HE_THONG), so=3)
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt(f"N2: 2 cam cũ giữ nguyên, cam mới .202/8082/5542 — {ip_cam()}",
   ip_cam() == [("127.0.8.200", 8080, 554), ("127.0.8.201", 8081, 5541), ("127.0.8.202", 8082, 5542)] and song() and not dung())

# N3
lam_moi(Cam("cam1", "127.0.8.31", HE_THONG), Cam("cam2", "127.0.8.32", HE_THONG), Cam("cam3", "127.0.8.33", HE_THONG), so=4)
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
d3 = dung()
kt(f"N3: dừng ở bước cam, báo 4 cam mới thấy 3 — {d3.get('loai')} · {d3.get('cau', '')[:80]}",
   d3.get("buoc") == "cam" and d3.get("loai") == "thieu_cam" and "3" in d3.get("cau", "") and "4" in d3.get("cau", ""))
# anh Huan 08/12 09:35: như làm tay — đặt xong mọi cam vào được RỒI mới hỏi phần thiếu
kt("N3: 3 cam đã đặt IP xong trước khi hỏi thiếu", ip_cam() == [("127.0.8.200", 8080, 554), ("127.0.8.201", 8081, 5541), ("127.0.8.202", 8082, 5542)])
C.CAI_THIEU = True
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt(f"N3: chọn 'Cài 3 cam trước' → 3 cam cài xong — {ip_cam()}",
   ip_cam() == [("127.0.8.200", 8080, 554), ("127.0.8.201", 8081, 5541), ("127.0.8.202", 8082, 5542)])
kt("N3: điểm ghi tồn thiếu 1 cam, CHƯA tính đã cài", C.KQ_CUOI.get("thieu_cam") == 1 and not K.da_cai_xong(C.KQ_CUOI, dung())
   and any(not b.get("xong") and "thiếu" in (b.get("ly_do", "") + b.get("viec", "")).lower() for b in C.KQ_CUOI.get("bao_cao", [])))
kt("N3: lựa chọn 'cài trước' chỉ dùng một lần", not getattr(C, "CAI_THIEU", False))
c4 = Cam("cam4", "127.0.8.34", HE_THONG); CAM.append(c4); del nk[:]
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt(f"N3: lắp cam 4 rồi cài lại → cam 4 nhận .203, 3 cam cũ giữ nguyên, điểm đã cài — {ip_cam()}",
   ip_cam() == [("127.0.8.200", 8080, 554), ("127.0.8.201", 8081, 5541), ("127.0.8.202", 8082, 5542), ("127.0.8.203", 8083, 5543)]
   and K.da_cai_xong(C.KQ_CUOI, dung()))

# N4
lam_moi(Cam("cam1", "127.0.8.41", HE_THONG), Cam("cam2", "127.0.8.42", HE_THONG, http=8000), so=2)
TRA_DO[:] = [("127.0.8.42", 8000)]
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt(f"N4: cam cổng web 8000 vẫn được tìm thấy (dò ONVIF) và cài — {ip_cam()}",
   ip_cam() == [("127.0.8.200", 8080, 554), ("127.0.8.201", 8081, 5541)] and not dung())
lam_moi(Cam("cam1", "127.0.8.43", HE_THONG), so=2)
TRA_DO[:] = [("192.168.0.64", 80)]
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
d4 = dung()
kt(f"N4: cam ở dải khác → dừng, nêu đúng IP 192.168.0.64 và cách xử lý — {d4.get('cau', '')[:120]}",
   d4.get("loai") == "thieu_cam" and "192.168.0.64" in d4.get("cau", "") and "dải" in d4.get("cau", ""))
TRA_DO[:] = []
# N5: file ghi dư (thực tế điểm chỉ có 1 cam) → anh bấm "Điểm chỉ có 1 cam" → sửa số cam của điểm, cài lại không hỏi nữa, điểm đã cài
K.khoi_tao(tempfile.mkdtemp(prefix="camlink_nc_")); os.makedirs(os.path.join(K.GOC, "duan"), exist_ok=True)
K.chot_so_cam("khong-co", "44", 1)          # dự án chưa có trong kho: chỉ sửa số đang dùng cho lượt cài
del nk[:]
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt("N5: 'Điểm chỉ có 1 cam' → cài lại không hỏi, điểm đã cài", not dung() and K.da_cai_xong(C.KQ_CUOI, dung()) and C.PHU_LY["44"]["so"] == 1)
# N6 (điểm 43 Tân Triều 08/12: 2 cam chỉ lên 1, cài tay thì lên đủ): 2 cam mới CÙNG IP xuất xưởng → mạng chỉ thấy 1 con;
#     con thứ 2 chỉ lộ ra ở IP đó khi con thứ nhất đã đổi đi (như ARP thật). App phải quét lại sau khi cài và cài nốt con thứ 2.
for c in CAM: c.tat()
del CAM[:]
class CamTrung(Cam):
    """Cam thứ nhất ở IP xuất xưởng chung; khi nó đổi IP đi thì cam thứ hai (cùng IP cũ) mới trả lời."""
    def doi(self, ip=None, http=None, khoi_dong=False, rtsp=None):
        cu = self.ip
        Cam.doi(self, ip=ip, http=http, khoi_dong=khoi_dong, rtsp=rtsp)
        if ip and ip != cu and not getattr(self, "da_nha", False):
            self.da_nha = True
            def len2():
                time.sleep(2.5)
                CAM.append(Cam("cam2", cu, HE_THONG))
            threading.Thread(target=len2, daemon=True).start()
lam_moi(CamTrung("cam1", "127.0.8.60", HE_THONG), so=2)
TRA_DO[:] = []
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
d6 = dung()
kt(f"N6: 2 cam cùng IP xuất xưởng → app quét lại, cài đủ 2 cam .200/.201 — {ip_cam()} · dừng: {d6.get('loai')}",
   sorted(ip_cam()) == [("127.0.8.200", 8080, 554), ("127.0.8.201", 8081, 5541)] and not d6 and K.da_cai_xong(C.KQ_CUOI, d6))
# N7: file KHÔNG ghi số cam (dự án mới, số cam 0) nhưng dò ONVIF thấy 2 cam khác nhau cùng trả lời ở một IP → app vẫn đặt đủ 2 cam
for c in CAM: c.tat()
del CAM[:]
lam_moi(CamTrung("cam1", "127.0.8.61", HE_THONG))
C.PHU_LY["44"]["so"] = 0
TRA_DO[:] = [("127.0.8.61", 80, "cam-a"), ("127.0.8.61", 80, "cam-b")]
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt(f"N7: không có số cam trong file, dò ONVIF đếm 2 cam cùng IP → đặt đủ 2 cam — {ip_cam()}",
   sorted(ip_cam()) == [("127.0.8.200", 8080, 554), ("127.0.8.201", 8081, 5541)] and not dung())
TRA_DO[:] = []
# ---- 2.17.5: đích = số cam ghim LiteMark, chặn trên = số cam tối đa mỗi điểm, không quét lại cả mạng, chờ IP cũ tối đa 12 giây
class CamChuoi(Cam):
    """Chuỗi cam mới cùng IP xuất xưởng: con nào đổi IP đi thì con kế tiếp (còn n con) lộ ra ở IP cũ."""
    def __init__(self, ten, ip, pw, con=0, **k):
        Cam.__init__(self, ten, ip, pw, **k); self.con = con
    def doi(self, ip=None, http=None, khoi_dong=False, rtsp=None):
        cu = self.ip
        Cam.doi(self, ip=ip, http=http, khoi_dong=khoi_dong, rtsp=rtsp)
        if ip and ip != cu and self.con > 0 and not getattr(self, "da_nha", False):
            self.da_nha = True
            n, so = self.con, len(CAM) + 1
            threading.Thread(target=lambda: (time.sleep(2.5), CAM.append(CamChuoi(f"cam{so}", cu, HE_THONG, n - 1))), daemon=True).start()

def chay_do():
    t0 = time.time(); C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1); return time.time() - t0

def nk_co(chu):
    return [x for x in nk if chu in x]

# N8: ghim ghi 2, 2 cam cùng IP, dò ONVIF đếm đúng 2 → đặt xong 2 là sang mở port, không chờ / không quét lại
for c in CAM: c.tat()
del CAM[:]
lam_moi(CamChuoi("cam1", "127.0.8.70", HE_THONG, 1), so=2)
TRA_DO[:] = [("127.0.8.70", 80, "a"), ("127.0.8.70", 80, "b")]
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt(f"N8 (đổi 17/12): đủ 2 cam theo LiteMark vẫn quét lại IP gốc tới khi hết, không quét lại cả mạng — {sorted(ip_cam())}",
   sorted(ip_cam()) == [("127.0.8.200", 8080, 554), ("127.0.8.201", 8081, 5541)] and not dung()
   and nk_co("Quét lại IP gốc: không còn cam nào") and not nk_co("quét lại cả mạng"))

# N9: ghim ghi 2 mà thực tế 1 (dò ONVIF không đếm được) → chờ IP cũ tối đa 12 giây rồi hỏi, không quét lại cả mạng
for c in CAM: c.tat()
del CAM[:]
lam_moi(Cam("cam1", "127.0.8.71", HE_THONG), so=2)
TRA_DO[:] = []
t9 = chay_do()
d9 = dung()
kt(f"N9: thiếu → chờ IP cũ ≤ 12 giây rồi hỏi (CHO_CAM_TRUNG={C.CHO_CAM_TRUNG}), không quét lại cả mạng — {d9.get('loai')}",
   d9.get("loai") == "thieu_cam" and C.CHO_CAM_TRUNG <= 12 and not nk_co("quét lại cả mạng"))

# N10: ghim ghi 2 mà thực tế 3 (dò ONVIF đếm 3), tối đa 4 → cài đủ 3, báo chênh lệch
for c in CAM: c.tat()
del CAM[:]
lam_moi(CamChuoi("cam1", "127.0.8.72", HE_THONG, 2), so=2)
C.PHU_LY["44"]["lm_stt"] = "44"      # điểm của dự án nhận từ LiteMark (số cam lấy từ ghim)
C.MAX_CAM = 4
TRA_DO[:] = [("127.0.8.72", 80, "a"), ("127.0.8.72", 80, "b"), ("127.0.8.72", 80, "c")]
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt(f"N10: LiteMark 2, thực tế 3 → cài đủ 3 cam, báo chênh lệch — {sorted(ip_cam())}",
   sorted(ip_cam()) == [("127.0.8.200", 8080, 554), ("127.0.8.201", 8081, 5541), ("127.0.8.202", 8082, 5542)] and not dung()
   and any("LiteMark ghi 2" in (b.get("viec", "") + b.get("ly_do", "")) and "3" in b.get("viec", "") for b in C.KQ_CUOI.get("bao_cao", [])))

# N11 (đổi 17/12 theo anh Huan: không dừng ở số cố định nào): thực tế 5 cam cùng IP, điểm ghi 4 → cài đủ 5
for c in CAM: c.tat()
del CAM[:]
lam_moi(CamChuoi("cam1", "127.0.8.73", HE_THONG, 4), so=4)
C.MAX_CAM = 4
TRA_DO[:] = [("127.0.8.73", 80, x) for x in "abcde"]
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
co_ip = sorted(x for x in ip_cam() if x[0].endswith((".200", ".201", ".202", ".203", ".204", ".205")))
kt(f"N11: điểm ghi 4, thực tế 5 cam → cài đủ 5, không dừng ở số cố định — {co_ip}",
   co_ip == [("127.0.8.200", 8080, 554), ("127.0.8.201", 8081, 5541), ("127.0.8.202", 8082, 5542), ("127.0.8.203", 8083, 5543), ("127.0.8.204", 8084, 5544)])
C.MAX_CAM = 0
C.PHU_LY["44"].pop("lm_stt", None)

# N13: nhật ký có giờ từng bước
kt(f"N13: nhật ký ghi giờ từng bước — {nk_co('-- Bước 4/6')[:1]}", nk_co("-- Bước") and all("⏱" in x for x in nk_co("-- Bước")))
# ---- 2.17.6: điểm 38 Tân Triều (08/12 11:55, nhật ký thật camlink_diem38_1155.txt): cam PTZ ORZ-PTZ52Z30 từ chối cổng 8083 "ONVIF 400: Port in use";
#      thợ đặt tay PTZ sang 8088 thì lên. Cam giả: một dịch vụ trong cam giữ 8083 (dịch vụ thật là gì CHƯA biết — giả định HTTPS để có chỗ đọc ra).
# N14: cam 4 từ chối 8083 → app tự lấy cổng trống khác, mở đúng cổng đó trên modem, nhật ký nêu cổng bị chiếm
for c in CAM: c.tat()
del CAM[:]
ptz = Cam("cam4", "127.0.8.84", HE_THONG); ptz.cong_ban = {8083}
lam_moi(Cam("cam1", "127.0.8.81", HE_THONG), Cam("cam2", "127.0.8.82", HE_THONG), Cam("cam3", "127.0.8.83", HE_THONG), ptz, so=4)
TRA_DO[:] = []
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
nat_ptz = [x for x in Modem.nat if "127.0.8.203" in x]
kt(f"N14: PTZ từ chối 8083 → tự sang cổng trống, cài đủ 4 cam — {ip_cam()} · NAT cam4: {[x.split('|')[1] for x in nat_ptz]}",
   not dung() and ptz.ip == "127.0.8.203" and ptz.http not in (8080, 8081, 8082, 8083) and song()
   and sorted(int(x.split("|")[1]) for x in nat_ptz) == sorted([ptz.http, ptz.rtsp, 4434]) and nk_co("8083"))

# N15: điểm 38 hiện tại — 3 cam đúng sẵn + PTZ thợ đã đặt tay .203 / 8088 → cài lại: PTZ GIỮ 8088, không đặt về 8083
for c in CAM: c.tat()
del CAM[:]
ptz = Cam("cam4", "127.0.8.203", HE_THONG, http=8088, rtsp=5543); ptz.cong_ban = {8083}
lam_moi(Cam("cam1", "127.0.8.200", HE_THONG, http=8080, rtsp=554), Cam("cam2", "127.0.8.201", HE_THONG, http=8081, rtsp=5541),
        Cam("cam3", "127.0.8.202", HE_THONG, http=8082, rtsp=5542), ptz, so=4)
C.chay("44", "admin", HE_THONG, "admin", HE_THONG); time.sleep(1)
kt(f"N15: PTZ đã đặt tay 8088 → giữ nguyên 8088, mở port 8088 trên modem — {ip_cam()}",
   not dung() and (ptz.ip, ptz.http, ptz.rtsp) == ("127.0.8.203", 8088, 5543) and any("|8088|" in x for x in Modem.nat))
TRA_DO[:] = []
for c in CAM: c.tat()
import gialap_diem as _GD
print(f"✓ Một điểm 1–4 cam: {_GD.dat}/{_GD.dat} đạt")
