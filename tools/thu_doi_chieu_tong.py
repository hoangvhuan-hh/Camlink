# 2.34.3 — anh Huan 18/12/2026 21:16: Trang chủ ghi 81/88, Kiểm tra từ xa ghi 74/93 — "số nào đúng, do sai là gì".
# Gốc: hai màn tính TỔNG CAM bằng hai luật (Trang chủ theo LiteMark / số người chốt; Kiểm tra theo số lớn nhất app từng đếm, tính cả điểm
# không còn trên LiteMark, điểm chưa ghi số cam vẫn tính 1). Đạt khi: (1) hai màn cùng một tổng; (2) điểm app thấy khác LiteMark được liệt kê
# riêng, không cộng ngầm; (3) điểm không còn trên LiteMark không tính vào tổng.
import os, sys, json, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/"); sys.path.insert(0, R + "python")
import camlink_core as K
K.khoi_tao(tempfile.mkdtemp(prefix="camlink_dctong_")); os.makedirs(K._thu_muc_du_an(), exist_ok=True); dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten)
d = lambda ten, so, lm, **k: {"ten": ten, "domain": ten.lower() + ".ddns.net", "so": so, "lm_hien": lm, "so_lm": ten[2:], "lm_stt": ten[2:], **k}
K._ghi_du_an("tt", {"ten": "TT", "nguon": "litemark", "litemark": {"id": "x"}, "toa_do": {}, "diem": {
    "1": d("TT01", 2, 2), "2": d("TT36", 3, 2, so_thuc=3),      # app tự nâng lên 3 (lượt cài hỏng), LiteMark ghi 2
    "3": d("TT03", 0, 0),                                        # chưa ghi số cam
    "4": d("TT04", 2, 2, lm_mat=True),                           # không còn trên LiteMark nhưng còn tên miền
    "5": d("TT05", 1, 1)}})
cam = lambda n, xanh: [{"so": i + 1, "muc": "xanh" if i < xanh else "do"} for i in range(n)]
kq = [{"stt": "1", "cam": cam(2, 2)}, {"stt": "2", "cam": cam(3, 2)}, {"stt": "3", "cam": cam(1, 1)}, {"stt": "4", "cam": cam(2, 2)}, {"stt": "5", "cam": cam(1, 0)}]
print("   Kiểm tra cũ:", sum(1 for p in kq for c in p["cam"] if c["muc"] == "xanh"), "/", sum(len(p["cam"]) for p in kq))
r = K.doi_chieu_kiem("tt", kq)
tc = json.loads(K.tien_do_du_an("tt"))
print("   đối chiếu:", json.dumps(r, ensure_ascii=False))
kt(f"D1: tổng ở Kiểm tra = tổng ở Trang chủ ({tc['tong']})", r["tong_kh"] == tc["tong"] == 5)
kt("D2: số cam lên chỉ tính trong số cam của kế hoạch, điểm không còn trên LiteMark không tính", r["dat_kh"] == 4)
kt("D3: điểm app thấy khác LiteMark được liệt kê riêng (TT36: app 3 · LiteMark 2)", [(x["ten"], x["app"], x["kh"]) for x in r["lech"]] == [("TT36", 3, 2)])
kt("D4: điểm chưa ghi số cam mà có cam lên → báo riêng để ghi số, không cộng ngầm", [x["ten"] for x in r["chua_ghi"]] == ["TT03"])
kt("D5: điểm không còn trên LiteMark → đếm riêng", r["diem_mat"] == 1)
K._ghi_du_an("f", {"ten": "File", "diem": {"1": {"ten": "A", "domain": "a.ddns.net", "so": 2}, "2": {"ten": "B", "domain": "b.ddns.net", "so": 1}}})
r2 = K.doi_chieu_kiem("f", [{"stt": "1", "cam": cam(2, 1)}, {"stt": "2", "cam": cam(1, 1)}])
kt("D6: dự án theo file: tổng theo file, không có dòng lệch", (r2["tong_kh"], r2["dat_kh"], r2["lech"]) == (3, 2, []))
kt("D7: dự án không đọc được → trả rỗng, màn Kiểm tra dùng số cũ chứ không văng", K.doi_chieu_kiem("khong_co", kq) == {})
t = open(R + "python/camlink_tuxa.py", encoding="utf-8").read(); kx = open(R + "java/vn/vinalite/camlink/TuXaActivity.kt", encoding="utf-8").read()
kt("D8: cả ba chỗ Kiểm tra tính tổng (sau lượt 1, kết quả cuối, tính lại sau sửa) đều gắn số đối chiếu", t.count("_gan_doi_chieu(") >= 4)
kt("D9: màn Kiểm tra hiện tổng theo kế hoạch + dòng điểm lệch", 'optInt("tong_kh"' in kx and 'optJSONArray("lech")' in kx and "LiteMark" in kx[kx.find('optJSONArray("lech")'):][:900])
# TT36 18/12: anh Huan nhập 2 cam, lượt cài hỏng tự nâng điểm lên 3 → Trang chủ cũng tính 3. Số NGƯỜI DÙNG chốt phải thắng ở mọi màn, kể cả dữ liệu đã lỡ ghi.
import camlink_tuxa as T
hc = [{"luc": "18/12/2026 19:40", "ly_do": "Người dùng xác nhận số cam lúc bấm Cài điểm này", "cu": 2, "moi": 2},
      {"luc": "18/12/2026 19:45", "ly_do": "đếm thực tế lúc cài tại chỗ", "cu": 2, "moi": 3}]
K._ghi_du_an("c", {"ten": "C", "nguon": "litemark", "litemark": {"id": "x"}, "toa_do": {}, "diem": {
    "15": d("TT36", 3, 2, so_thuc=3, so_tay=True, hieu_chinh=hc), "16": d("TT37", 2, 2)},
    "ho_so": {"15": {"cam": [{"so": 1, "ok": False}, {"so": 2, "ok": True}, {"so": 3, "ok": True}]}}, "cap_ip": {"15": {"a": {"so": 0}, "b": {"so": 1}, "c": {"so": 2}}}})
dd = lambda: K._doc_du_an("c")["diem"]["15"]
tong = lambda: json.loads(K.tien_do_du_an("c"))["tong"]
biet = lambda: T.so_cam_biet(dd(), K._doc_du_an("c")["ho_so"]["15"], 3)[0]
kt(f"D10: người dùng đã nhập 2, app lỡ nâng lên 3 → Trang chủ và Kiểm tra đều tính 2 (tổng {tong()}, điểm {biet()})", (tong(), biet()) == (4, 2))
kt(f"D14: mở app là dữ liệu đã lỡ ghi được trả về số đã chốt (so / so_thuc = 2), lượt cài tự động sau không còn đòi 3 cam", K.sua_so_da_chot("c") == 1 and (dd()["so"], dd()["so_thuc"]) == (2, 2) and K.sua_so_da_chot("c") == 0)
K.sua_so_cam("c", "15", 1)
kt(f"D11: sửa số cam ở màn Kiểm tra từ xa → cả hai màn theo số mới ({tong()}, {biet()})", (tong(), biet()) == (3, 1))
K.chot_so_cam("c", "15", 2)
kt(f"D12: chốt 'điểm chỉ có N cam' lúc cài → cả hai màn theo số mới ({tong()}, {biet()})", (tong(), biet()) == (4, 2))
K.dat_so_cam_nhap("c", "15", 3)
kt(f"D13: nhập số cam lúc bấm Cài điểm này → cả hai màn theo số mới ({tong()}, {biet()})", (tong(), biet()) == (5, 3))
print(f"KẾT QUẢ: {dat} mục đạt — thu_doi_chieu_tong")
