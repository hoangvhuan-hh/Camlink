"""2.14.8 — file tên miền có cột "camera…" chứa chữ (địa chỉ) không được làm hỏng việc đọc (int() lỗi, Huan 3/12)."""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "src", "main", "python"))
import openpyxl
import camlink_litemark as L

def tao(duong_dan, tieu_de, hang):
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(tieu_de)
    for h in hang: ws.append(h)
    wb.save(duong_dan)

ok = loi = 0
def kt(ten, dieu_kien):
    global ok, loi
    if dieu_kien: ok += 1
    else: loi += 1; print("✖", ten)

d = tempfile.mkdtemp()
# 1) cột "Camera" chứa địa chỉ (đúng lỗi Huan gặp) — vẫn đọc được, số cam = 0
f = os.path.join(d, "a.xlsx")
tao(f, ["No", "Tên bản vẽ", "Domain", "User", "PW", "Camera"],
    [[1, "TT01", "a1.ddns.net", "u", "p", "Ngã ba Bình Ý, kế chùa Pháp Hiệp"], [2, "TT02", "a2.ddns.net", "u", "p", "Cổng trường"]])
r = L.doc_file_ddns(f, lambda u: None, lambda s: None)
kt("1: đọc đủ 2 dòng", len(r) == 2)
kt("1: số cam 0", all(x["so"] == 0 for x in r))
# 2) hai cột: Camera = số, Camera BS = chữ
f = os.path.join(d, "b.xlsx")
tao(f, ["STT", "Vị trí", "Tên miền", "Camera", "Camera BS"], [[1, "TT01", "b1.ddns.net", 2, "Ghi chú tay"], [2, "TT02", "b2.ddns.net", "3", None]])
r = L.doc_file_ddns(f, lambda u: None, lambda s: None)
kt("2: số cam 2 và 3", [x["so"] for x in r] == [2, 3])
# 3) file bình thường vẫn đúng (số, số thực, "2 cam", BS)
f = os.path.join(d, "c.xlsx")
tao(f, ["No", "Tên", "Domain", "Camera", "Camera BS"], [[1, "TT01", "c1.ddns.net", 2, 1], [2, "TT02", "c2.ddns.net", 2.0, None], [3, "TT03", "c3.ddns.net", "2 cam", 0]])
r = L.doc_file_ddns(f, lambda u: None, lambda s: None)
kt("3: so=[3,2,2] bs=[1,0,0]", [x["so"] for x in r] == [3, 2, 2] and [x["bs"] for x in r] == [1, 0, 0])
print(f"{ok} đạt · {loi} lỗi")
sys.exit(1 if loi else 0)
