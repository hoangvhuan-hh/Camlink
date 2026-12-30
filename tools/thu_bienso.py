# ĐỌC BIỂN SỐ + THEO DÕI BIỂN SỐ (2.42.0) — phần lõi thuần: chuẩn hoá, đúng dạng biển Việt Nam, so với danh sách theo dõi,
# gộp nhiều lần đọc của một xe, tình trạng đọc của từng cam. Không model, không mạng.
import os, sys
GOC = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(GOC, "../app/src/main/python"))
import camlink_bienso as B
dat = 0
def kt(ten, dk):
    global dat
    if not dk: raise SystemExit("✖ TRƯỢT: " + ten)
    dat += 1; print("✓", ten, flush=True)

# ---- A: chuẩn hoá + đúng dạng (mẫu lấy từ 22 biển thật đã đọc thử 30/12)
kt("A1: bỏ gạch, chấm, khoảng trắng, chữ thường", B.chuan(" 59-u1 161.24 ") == "59U116124" and B.chuan("30A-339.18") == "30A33918")
kt("A2: Đ coi như D, ký tự lạ bỏ", B.chuan("50LĐ-004.54") == "50LD00454" and B.chuan("51F_999*99") == "51F99999")
DUNG = ["59U116124", "30A33918", "50LD00454", "29V52108", "30L90860", "75A18283", "29AA12345", "51F1234"]
kt("A3: 8 dạng biển ô tô / xe máy thật đều đúng dạng", all(B.hop_le(x) for x in DUNG))
SAI = ["18C1", "", "9U116124", "59U1", "ABCDEFGH", "59U1161245678", "5911612"]
kt("A4: đọc cụt / thiếu / thừa thì KHÔNG đúng dạng", not any(B.hop_le(x) for x in SAI))
kt("A5: in ra cho người đọc", B.hien("59U116124") == "59U1-161.24" and B.hien("30A33918") == "30A-339.18" and B.hien("51F1234") == "51F-1234" and B.hien("50LD00454") == "50LD-004.54")
kt("A6: thứ không đúng dạng in nguyên", B.hien("TC1234") == "TC1234")

# ---- B: so với danh sách theo dõi
DS = ["59U1-161.24", "30A-339.18"]
kt("B1: trùng hẳn", B.so_khop("59U116124", DS) == ("trung", "59U116124"))
kt("B2: lệch một ký tự → gần giống", B.so_khop("59U116724", DS) == ("gan", "59U116124"))
kt("B3: thiếu / thừa một ký tự → gần giống", B.so_khop("59U11624", DS) == ("gan", "59U116124") and B.so_khop("30A339188", DS) == ("gan", "30A33918"))
kt("B4: lệch hai ký tự → không liên quan", B.so_khop("59U117724", DS) is None and B.so_khop("51F99999", DS) is None)
kt("B5: danh sách trống thì không khớp gì", B.so_khop("59U116124", []) is None)
e = B.loi_bien("abc")
kt("B6: nhập biển sai dạng thì báo, nhập đúng thì không", e and "biển" in e.lower() and B.loi_bien("59u1 16124") == "" and B.loi_bien("") != "")

# ---- C: gộp nhiều lần đọc (một cam)
def doc(chu, tin=.97, rong=120): return {"chu": chu, "tin": tin, "rong": rong}
t = B.TheoDoi(DS)
kt("C1: đọc MỘT lần chưa báo (một khung có thể đọc nhầm)", t.nhan([doc("59U116124")], 100.0) == [])
r = t.nhan([doc("59U116124")], 100.5)
kt("C2: đọc giống nhau lần 2 trong 3 giây → báo trùng, kèm giờ", len(r) == 1 and r[0]["loai"] == "trung" and r[0]["bien"] == "59U116124" and r[0]["luc"] == 100.5)
kt("C3: xe còn đứng đó → không báo lại trong 60 giây", t.nhan([doc("59U116124")], 101.0) == [] and t.nhan([doc("59U116124")], 130.0) == [] and t.nhan([doc("59U116124")], 131.0) == [])
t.nhan([doc("59U116124")], 200.0)
kt("C4: quá 60 giây xe quay lại → báo lần nữa", len(t.nhan([doc("59U116124")], 200.4)) == 1)
t = B.TheoDoi(DS)
t.nhan([doc("59U116124")], 10.0)
kt("C5: hai lần đọc cách nhau quá 3 giây → chưa đủ chắc", t.nhan([doc("59U116124")], 14.0) == [])
t = B.TheoDoi(DS)
kt("C6: biển KHÔNG trong danh sách đọc bao nhiêu lần cũng không báo", all(t.nhan([doc("51F99999")], 10 + i * .3) == [] for i in range(10)))
kt("C7: và không được giữ lại trong sổ quá 3 giây (không lưu biển người ngoài)", (t.nhan([], 20.0), t.dang_nho())[1] == [])
t = B.TheoDoi(DS)
t.nhan([doc("59U116724")], 10.0); r = t.nhan([doc("59U116724")], 10.4)
kt("C8: đọc 2 lần ra biển lệch 1 ký tự → báo 'gần giống' kèm biển đã đọc", len(r) == 1 and r[0]["loai"] == "gan" and r[0]["bien"] == "59U116124" and r[0]["doc"] == "59U116724")
t = B.TheoDoi(DS)
t.nhan([doc("59U116724")], 10.0); t.nhan([doc("59U116124")], 10.3); r = t.nhan([doc("59U116124")], 10.6)
kt("C9: một khung đọc nhầm xen giữa → vẫn ra đúng MỘT tin trùng, không thêm tin gần giống", [x["loai"] for x in r] == ["trung"] and t.nhan([doc("59U116724")], 10.9) == [])
t = B.TheoDoi(DS)
kt("C10: biển nhỏ dưới 60 điểm ảnh → bỏ, không đoán", t.nhan([doc("59U116124", rong=40)], 1.0) == [] and t.nhan([doc("59U116124", rong=40)], 1.3) == [])
kt("C11: độ chắc thấp → bỏ, không đoán", t.nhan([doc("59U116124", tin=.6)], 2.0) == [] and t.nhan([doc("59U116124", tin=.6)], 2.3) == [])
kt("C12: đọc cụt (18C1) → bỏ", t.nhan([doc("18C1")], 3.0) == [] and t.nhan([doc("18C1")], 3.3) == [])
t = B.TheoDoi(["TC-12-34"])
t.nhan([doc("TC1234")], 1.0)
kt("C13: biển dạng đặc biệt người dùng tự nhập thì trùng hẳn vẫn báo", [x["loai"] for x in t.nhan([doc("TC1234")], 1.4)] == ["trung"])

# ---- D: tình trạng đọc biển của cam (để người dùng biết vì sao không có tin)
t = B.TheoDoi(DS)
kt("D1: chưa thấy biển nào", t.tinh_trang(0.0)["ma"] == "chua_thay")
for i in range(6): t.nhan([doc("51F99999", rong=35)], 10 + i)
kt("D2: toàn biển nhỏ → nói rõ biển quá nhỏ, kèm cỡ đang thấy", t.tinh_trang(16.0)["ma"] == "bien_nho" and "35" in t.tinh_trang(16.0)["chu"])
t = B.TheoDoi(DS)
for i in range(6): t.nhan([doc("51F99999", tin=.5)], 10 + i)
kt("D3: đủ to mà không chắc → nói rõ biển nhoè", t.tinh_trang(16.0)["ma"] == "nhoe")
t = B.TheoDoi(DS)
for i in range(6): t.nhan([doc("51F99999")], 10 + i * .4)
kt("D4: đọc được → nói đọc được, KHÔNG in biển người ngoài ra", t.tinh_trang(13.0)["ma"] == "doc_duoc" and "51F" not in t.tinh_trang(13.0)["chu"])
kt("D5: quá 10 phút không thấy biển nào → về 'chưa thấy'", t.tinh_trang(13.0 + 601)["ma"] == "chua_thay")

# ---- E: soạn tin + lộ trình
tin = B.soan_tin({"loai": "trung", "bien": "59U116124", "doc": "59U116124", "luc": 0}, "Cam 1", "TT05", "https://maps.google.com/?q=11,107", "xe tải vàng")
kt("E1: tin trùng có biển in đẹp, điểm, cam, ghi chú, bản đồ", all(x in tin for x in ("59U1-161.24", "TT05", "Cam 1", "xe tải vàng", "maps.google.com")))
tin = B.soan_tin({"loai": "gan", "bien": "59U116124", "doc": "59U116724", "luc": 0}, "Cam 1", "TT05", "", "")
kt("E2: tin gần giống nói rõ cần người xem + cả hai biển", "gần giống" in tin.lower() and "59U1-167.24" in tin and "59U1-161.24" in tin and "cần người xem" in tin.lower())
LT = [{"bien": "59U116124", "diem": "TT05", "cam": "Cam 1", "luc": 300, "loai": "trung"}, {"bien": "59U116124", "diem": "TT01", "cam": "Cam 2", "luc": 100, "loai": "trung"},
      {"bien": "30A33918", "diem": "TT09", "cam": "Cam 1", "luc": 200, "loai": "trung"}, {"bien": "59U116124", "diem": "TT03", "cam": "Cam 1", "luc": 200, "loai": "gan"}]
r = B.lo_trinh(LT, "59u1-161.24")
kt("E3: lộ trình một biển: đúng biển đó, xếp theo giờ", [x["diem"] for x in r] == ["TT01", "TT03", "TT05"])
print(f"\nKẾT QUẢ thu_bienso: {dat} mục đạt")
