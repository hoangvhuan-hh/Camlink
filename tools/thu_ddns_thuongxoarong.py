"""2.14.9 — file DDNS thật của bên cấp (Tân Triều 2): cột MÃ (TT01..), cột CAMERA là tên chỗ, bảng phụ "STT/AI/TỔNG" bên phải.
Đạt khi: đọc đủ 53 dòng, ghép chắc theo mã TT cho 50 điểm, không còn bị hỏi. + quy tắc 100 m cho file có toạ độ."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "src", "main", "python"))
import camlink_litemark as L
ok = loi = 0
def kt(ten, c):
    global ok, loi
    if c: ok += 1
    else: loi += 1; print("✖", ten)
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mau", "ddns_tantrieu2.xlsx")
dong = L.doc_file_ddns(F, lambda u: None, lambda s: None)
kt("đọc 53 dòng", len(dong) == 53)
kt("dòng 1 mã TT01, tên chỗ, số thứ tự 1", dong[0]["ma"] == "TT01" and dong[0]["ten"].startswith("Ngã ba Bình Ý") and dong[0]["no"] == "1")
kt("dòng 5 không bị 'Tổng' thay số thứ tự", dong[4]["no"] == "5")
# dự án giả: 50 ghim tên TT01..TT50 đánh số lệch (ghim 3 = TT01...)
da = {"diem": {str(i + 3): {"ten": f"TT{i+1:02d}", "lm_ten": f"TT{i+1:02d}", "so": 1} for i in range(50)}, "toa_do": {}}
da, bc = L.ghep_ddns(da, dong, lambda s: None)
kt("tự gán 50/50 theo mã", bc["tu_gan"] == 50 and not bc["diem_thieu"])
kt("TT46 → bendotanluong2", da["diem"]["48"]["domain"] == "tt-bendotanluong2.ddns.net")
kt("kho còn 3 dòng tầm cao chưa dùng", sorted(d["domain"] for d in da["kho_ddns"] if not d["dung"]) == ["tt-tamcao1.ddns.net", "tt-tamcao2.ddns.net", "tt-tamcao3.ddns.net"])
# quy tắc 100 m (dòng có toạ độ, không mã)
def dg(no, dom, td): return {"no": no, "ma": "", "ten": "", "domain": dom, "u": "", "p": "", "so": 1, "bs": 0, "map": "", "toa_do": td, "dung": ""}
da2 = {"diem": {"1": {"ten": "A", "so": 1}, "2": {"ten": "B", "so": 1}, "3": {"ten": "C", "so": 1}}, "toa_do": {"1": [10.0, 106.0], "2": [10.01, 106.0], "3": [10.02, 106.0]}}
dong2 = [dg("1", "gan80.net", [10.00072, 106.0]), dg("2", "xa300.net", [10.0127, 106.0]), dg("3", "gan40.net", [10.02036, 106.0])]
da2, bc2 = L.ghep_ddns(da2, dong2, lambda s: None)
kt("80 m → tự gán", da2["diem"]["1"].get("domain") == "gan80.net")
kt("40 m → tự gán", da2["diem"]["3"].get("domain") == "gan40.net")
kt("300 m → không gán", not da2["diem"]["2"].get("domain"))
kt("danh sách chọn cho điểm 2 loại dòng 300 m", all(x["domain"] != "xa300.net" for x in L.ung_vien_ten_mien(da2, "2")))
print(f"{ok} đạt · {loi} lỗi"); sys.exit(1 if loi else 0)
