# 2.35.2 — anh Huan 19/12/2026 18:09: hồ sơ PDF ghi "53 định vị · 96 cam" trong khi Trang chủ / LiteMark là 50 vị trí, ít cam hơn.
# Gốc: hồ sơ tự đếm theo luật riêng (mọi điểm trong máy kể cả điểm không còn trên LiteMark; mỗi điểm lấy số LỚN NHẤT app từng thấy).
# 21:24: "điểm 15 chỉ có 2 cam app đang ghi 3 cam" — hộp sửa số cam ở Kiểm tra từ xa không nút nào gọi tới.
# Đạt khi: (1) dòng tổng PDF = Trang chủ = Kiểm tra từ xa; (2) điểm không còn trên LiteMark không nằm trong hồ sơ; (3) điểm thấy nhiều cam
# hơn số chốt → một dòng "số cam lệch", không cộng ngầm; (4) sửa điểm 15 thành 2 cam → ba chỗ cùng giảm 1, kiểm lại vẫn 2.
import os, sys, json, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/"); sys.path.insert(0, R + "python")
import camlink_core as K
import camlink_tuxa as T
import camlink_hoso as H
G = tempfile.mkdtemp(prefix="camlink_tonghs_"); K.khoi_tao(G); os.makedirs(K._thu_muc_du_an(), exist_ok=True); dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten)
# số nội bộ (khoá) KHÁC số LiteMark (so_lm) như dự án thật
d = lambda ten, so, lm, so_lm, **k: {"ten": ten, "domain": ten.lower() + ".ddns.net", "so": so, "lm_hien": lm, "so_lm": so_lm, "lm_stt": so_lm, **k}
K._ghi_du_an("tt", {"ten": "TT", "nguon": "litemark", "litemark": {"id": "x"}, "toa_do": {}, "diem": {
    "1": d("TT01", 2, 2, 32), "17": d("TT36", 3, 2, 15, so_thuc=3),     # LiteMark 2, app từng đếm 3 (cam 1 là chỗ giữ ma, cam 2-3 lên)
    "3": d("TT03", 0, 0, 44),                                            # chưa ghi số cam, có 1 cam lên
    "4": d("TT40", 3, 3, 51, lm_mat=True),                               # không còn trên LiteMark
    "5": d("TT05", 1, 2, 28),                                            # LiteMark 2, app mới ghi 1
    "6": d("TT39", 3, 3, 18)}})                                          # chưa cài
cam = lambda ds: [{"so": i + 1, "muc": "xanh" if x else "do", "http": 8080 + i, "rtsp": 554 + i} for i, x in enumerate(ds)]
kq = {"luc": "19/12/2026 18:00", "diem": [{"stt": "1", "cam": cam([1, 1])}, {"stt": "17", "cam": cam([0, 1, 1])}, {"stt": "3", "cam": cam([1])},
                                           {"stt": "4", "cam": cam([1, 1, 1])}, {"stt": "5", "cam": cam([1])}]}
def ghi_kq():
    os.makedirs(os.path.dirname(T._f_lich_su(G, "tt")), exist_ok=True)
    json.dump(kq, open(T._f_lich_su(G, "tt"), "w", encoding="utf-8"), ensure_ascii=False)
ghi_kq()
chu = lambda: json.loads(K.tien_do_du_an("tt"))["tong"]
kiem = lambda: K.doi_chieu_kiem("tt", kq["diem"])
m = H.du_lieu(G, "tt"); t = m["tong"]; theo = {p["ten"]: p for p in m["diem"]}
print("   hồ sơ:", json.dumps({k: v for k, v in t.items() if k != "lech"}, ensure_ascii=False), "· Trang chủ", chu(), "· Kiểm tra", kiem()["dat_kh"], "/", kiem()["tong_kh"])
kt(f"H1: tổng cam của hồ sơ = Trang chủ = Kiểm tra từ xa ({chu()})", t["cam"] == chu() == kiem()["tong_kh"] == 9, t)
kt("H2: điểm không còn trên LiteMark không nằm trong hồ sơ, số định vị không tính nó", "TT40" not in theo and t["dinh_vi"] == 5, list(theo))
kt("H3: điểm app thấy 3, LiteMark 2 → hồ sơ in 2 cam, giữ đúng 2 cam đang lên", [(c["so"], c["dat"]) for c in theo["TT36"]["cam"]] == [(2, True), (3, True)], theo["TT36"]["cam"])
kt(f"H4: số cam ĐẠT của hồ sơ = số cam LÊN ở Kiểm tra từ xa ({kiem()['dat_kh']})", t["dat"] == kiem()["dat_kh"] == 5 and t["chua"] == 4, t)
kt("H5: điểm lệch nằm ở dòng riêng theo số LiteMark (15. TT36: app 3 · chốt 2), không cộng vào tổng", [(x["so_hien"], x["ten"], x["app"], x["kh"]) for x in t["lech"]] == [("15", "TT36", 3, 2)], t.get("lech"))
kt("H6: điểm chưa ghi số cam mà có cam lên → dòng riêng, hồ sơ không tự thêm cam", [x["ten"] for x in t["chua_ghi"]] == ["TT03"] and theo["TT03"]["cam"] == [], t.get("chua_ghi"))
kt("H7: LiteMark ghi 2 mà app mới thấy 1 → hồ sơ đủ 2 dòng cam (1 lên, 1 chưa)", [c["dat"] for c in theo["TT05"]["cam"]] == [True, False], theo["TT05"]["cam"])
kt("H8: điểm không còn trên LiteMark được đếm riêng", t["diem_mat"] == 1)
# chữ in ra PDF: ghi lại mọi đoạn văn reportlab nhận lúc vẽ (không dựa vào công cụ ngoài — máy CI không có pdftotext)
from reportlab.platypus.paragraph import Paragraph as _Pg
_goc, _doan = _Pg.__init__, []
def _ghi(self, text, *a, **k):
    _doan.append(str(text)); _goc(self, text, *a, **k)
_Pg.__init__ = _ghi
f = os.path.join(G, "a.pdf"); H.ve_pdf(m, f); _Pg.__init__ = _goc
chu_pdf = "\n".join(_doan)
kt("H9a: PDF vẽ ra được file thật", os.path.getsize(f) > 2000 and open(f, "rb").read(4) == b"%PDF")
kt("H9: PDF in dòng tổng 9 cam + dòng số cam lệch của điểm 15", "9 cam" in chu_pdf and "ĐẠT 5/9 cam" in chu_pdf and "Số cam lệch" in chu_pdf and "15. TT36" in chu_pdf and "TT40" not in chu_pdf, chu_pdf[:900])
# anh Huan báo: điểm 15 chỉ có 2 cam — ở ví dụ trên LiteMark đã 2; dựng ca LiteMark cũng ghi 3 để thấy cả ba chỗ giảm 1
da = K._doc_du_an("tt"); da["diem"]["17"]["lm_hien"] = 3; K._ghi_du_an("tt", da)
truoc = (H.du_lieu(G, "tt")["tong"]["cam"], chu(), kiem()["tong_kh"])
ra = K.sua_so_cam("tt", "17", 2)
sau = (H.du_lieu(G, "tt")["tong"]["cam"], chu(), kiem()["tong_kh"])
kt(f"H10: sửa điểm 15 thành 2 cam → hồ sơ, Trang chủ, Kiểm tra cùng giảm 1 ({truoc} → {sau})", truoc == (10, 10, 10) and sau == (9, 9, 9))
kt("H11: câu xác nhận sửa ghi số điểm theo LiteMark kèm tên, không ghi số nội bộ", "15" in ra and "TT36" in ra and "17" not in ra, ra)
K.sua_so_da_chot("tt"); ghi_kq()      # mở app lại + một lượt kiểm nữa vẫn thấy 3 cam trả lời
dd = K._doc_du_an("tt")["diem"]["17"]
kt("H12: kiểm lại xong số vẫn là 2 (số người dùng chốt không bị nâng lại)", (dd["so"], T.so_cam_biet(dd, {}, 3)[0], chu(), H.du_lieu(G, "tt")["tong"]["cam"]) == (2, 2, 9, 9))
K.sua_so_cam("tt", "3", 1)
kt("H13: điểm chưa ghi số cam: ghi 1 cam trong app → vào tổng ở cả ba chỗ, hết dòng 'chưa ghi'", (H.du_lieu(G, "tt")["tong"]["cam"], chu(), kiem()["tong_kh"], H.du_lieu(G, "tt")["tong"]["chua_ghi"]) == (10, 10, 10, []))
# dự án theo file (Phú Lý): giữ nguyên cách tính cũ
K._ghi_du_an("f", {"ten": "File", "diem": {"1": {"ten": "A", "domain": "a.ddns.net", "so": 2}, "2": {"ten": "B", "domain": "b.ddns.net", "so": 1}}})
tf = H.du_lieu(G, "f")["tong"]
kt("H14: dự án theo file: tổng theo file như cũ, không có dòng lệch", (tf["dinh_vi"], tf["cam"], tf["lech"], tf["chua_ghi"]) == (2, 3, [], []) == (2, json.loads(K.tien_do_du_an("f"))["tong"], [], []), tf)
kx = open(R + "java/vn/vinalite/camlink/TuXaActivity.kt", encoding="utf-8").read(); km = open(R + "java/vn/vinalite/camlink/MainActivity.kt", encoding="utf-8").read()
the = kx[kx.find("private fun theDiem("):]; the = the[:the.find("\n    }\n")]
hop = kx[kx.find("private fun suaSoCam("):]; hop = hop[:hop.find("\n    }\n")]
kt("H15: thẻ điểm ở Kiểm tra từ xa có nút sửa số cam gọi đúng hộp chọn", "suaSoCam(p)" in the, the[-600:])
kt("H16: hộp chọn ghi số điểm theo LiteMark + tên, không ghi số nội bộ", "soHien(p)" in hop and 'optString("ten")' in hop and '"Điểm $stt' not in hop, hop[:400])
ct = km[km.find("Cam đã cài từng điểm"):][:2600]
kt("H17: 'Cam đã cài từng điểm' ở Trang chủ sửa được số cam của điểm", '"sua_so_cam"' in ct, ct[:300])
kt("H18: sửa số cam xong màn Kiểm tra tính lại dòng tổng (không giữ tổng cũ)", "tinhLaiTong()" in hop and "doi_chieu_json" in kx and json.loads(K.doi_chieu_json("tt", json.dumps(kq["diem"])))["tong_kh"] == chu())
print(f"KẾT QUẢ: {dat} mục đạt — thu_tong_hoso")
