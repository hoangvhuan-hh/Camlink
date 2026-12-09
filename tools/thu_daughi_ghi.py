# GHI VÀO ĐẦU GHI HIK (GĐ1) — camlink_daughi.them_kenh / dat_ip_isapi + DDNS trên đầu ghi (camlink_dt.ddns_isapi có sẵn).
# ⚠ Đầu ghi giả phần GHI dựng theo tài liệu ISAPI, CHƯA có mẫu thật — anh Huan 09/12: hoàn thiện trước, thu mẫu rồi sửa sau.
#  G1  thêm cam Hik vào kênh 10 → đầu ghi có kênh 10 trỏ đúng IP, giao thức HIKVISION cổng 8000, mật khẩu cam được gửi
#  G2  cam hãng khác → ONVIF cổng 80
#  G3  kênh đã trỏ đúng IP → không ghi lại
#  G4  đầu ghi hết kênh → báo lỗi rõ, không văng lung tung
#  G5  đặt IP tĩnh đầu ghi: chỉ đổi IP + kiểu tĩnh + cổng ra, giữ subnet
#  G6  đặt tên miền NO-IP trên đầu ghi
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import gialap_daughi as GD
import camlink_daughi as DG, camlink_dt as C

hong = []
def kt(t, dk, them=""):
    print(("✓ " if dk else "✖ TRƯỢT: ") + t + (f" — {them}" if them and not dk else ""))
    if not dk:
        hong.append(t)

g = GD.q2_16p(); g.cho_ghi = True; g.bat()
A = ("127.0.0.1", g.port, "admin", "x")
ok = DG.them_kenh(*A, 10, "192.168.1.201", "admin", "Mk&<cam>", "hik")
k10 = next((k for k in g.kenh if k["id"] == 10), {})
kt("G1: thêm cam Hik vào kênh 10 (HIKVISION:8000), gửi đúng mật khẩu cam", ok and k10.get("ip") == "192.168.1.201" and k10.get("giao_thuc") == "HIKVISION"
   and k10.get("cong") == 8000 and g.mk_kenh.get(10) == "Mk&amp;&lt;cam&gt;", str((ok, k10, g.mk_kenh.get(10))))
ok = DG.them_kenh(*A, 11, "192.168.1.202", "admin", "p", "dahua")
k11 = next((k for k in g.kenh if k["id"] == 11), {})
kt("G2: cam hãng khác → ONVIF:80", ok and k11.get("giao_thuc") == "ONVIF" and k11.get("cong") == 80, str(k11))
n = len([1 for m, _ in g.goi if m != "GET"])
DG.them_kenh(*A, 11, "192.168.1.202", "admin", "p", "dahua")
kt("G3: kênh đã đúng → không ghi lại", len([1 for m, _ in g.goi if m != "GET"]) == n)
g.toi_da = len(g.kenh)
try:
    DG.them_kenh(*A, 12, "192.168.1.203", "admin", "p", "hik"); loi = ""
except RuntimeError as e:
    loi = str(e)
kt("G4: hết kênh → lỗi rõ 'từ chối thêm kênh'", "từ chối thêm kênh 12" in loi, loi)
DG.dat_ip_isapi(*A, "192.168.1.200", "192.168.1.1")
kt("G5: IP tĩnh đầu ghi", g.mang["ip"] == "192.168.1.200" and g.mang["kieu"] == "static", str(g.mang))
C.ddns_isapi("127.0.0.1", g.port, "admin", "x", "xuong.ddns.net", "tk", "mk")
kt("G6: tên miền trên đầu ghi", g.ddns.get("ten") == "xuong.ddns.net" and g.ddns.get("enabled") == "true" and g.ddns.get("user") == "tk", str(g.ddns))
g.tat()
if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Ghi vào đầu ghi Hik: đạt")
