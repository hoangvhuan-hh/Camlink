# ĐẾM DƯ CAM — anh Huan 16/12/2026 14:42: "điểm 9 10 11 mỗi điểm đều 2 cam, app đếm ra 4 cam rồi báo chưa hoàn thành".
# Gốc (đối chiếu dữ liệu thật trên LiteMark): so_camera ĐÃ GỒM cam biển số ("Lắp 2 cam: 2 cam biển số"), so_camera_bs chỉ là "trong đó"; app cộng hai số → 24 điểm dư 38 cam.
# Kèm: máy anh Huan đã lưu số sai → tự sửa lại khi đồng bộ, bỏ ô "Cam 3 / Cam 4" không có thật, điểm chỉ kẹt vì "thiếu cam" giả thì thành đã cài.
import os, sys, json, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_core as K; K.khoi_tao(tempfile.mkdtemp(prefix="camlink_dem_"))
import camlink_litemark as L, camlink_tuxa as T
dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten, flush=True)
# số thật trên LiteMark 16/12 (tổng / trong đó biển số)
THAT = {9: ("TT31", 2, 1), 10: ("TT30", 2, 2), 11: ("TT40", 2, 2), 5: ("TT22", 4, 0), 8: ("TT29", 3, 1), 12: ("TT19", 2, 2), 13: ("TT37", 1, 0)}
g = [{"stt": i, "id": f"g{i}", "ten": t, "lat": 10.9 + i / 100, "lng": 106.8, "so_camera": s, "so_camera_bs": b} for i, (t, s, b) in THAT.items()]
L._goi = lambda duong, *a, **k: {"ten": "Tân Triều 2", "diem": g}
kt("A1: tạo dự án từ LiteMark: 2 cam (2 biển số) là 2, không phải 4; tổng đúng", (lambda d: {s: x["so"] for s, x in d["diem"].items()})(L.tao_du_an_tu_lm("f7", "", lambda s: None)) == {str(i): v[1] for i, v in THAT.items()})
# máy anh Huan: đã lưu số cộng hai lần
ma = "tan-trieu-2"
cam = lambda i, m: {"so": i, "muc": m, "http": 8079 + i}
thieu = [{"ngan": "Cam 1", "viec": "c", "xong": True}, {"ngan": "Cam 2", "viec": "c", "xong": True}, {"ngan": "Đủ số cam", "viec": "Đủ 4 cam theo file", "xong": False, "ly_do": "mới cài 2/4"}, {"ngan": "Sửa modem từ xa", "viec": "x", "xong": False, "ghi_chu": True}]
def may(**sua):
    d = {str(i): {"ten": t, "lm_ten": t, "domain": f"d{i}.ddns.net", "u": "u", "p": "p", "so": s + b, "bs": b, "lm_so": s + b, "lm_stt": str(i)} for i, (t, s, b) in THAT.items()}
    for k, v in sua.items(): d[k[1:]].update(v)
    K._ghi_du_an(ma, {"ten": "Tân Triều 2", "nguon": "litemark", "litemark": {"id": "f7"}, "diem": d, "toa_do": {str(i): [10.9 + i / 100, 106.8] for i in THAT}, "da_xong": {},
        "ho_so": {"9": {"cam": [{"so": 1, "ok": True, "mac": "a"}, {"so": 2, "ok": True, "mac": "b"}], "bao_cao": thieu},
                  "11": {"cam": [{"so": 1, "ok": True, "mac": "c"}, {"so": 2, "ok": True, "mac": "d"}], "bao_cao": [{"ngan": "Đăng nhập cam", "viec": "x", "xong": False, "ly_do": "Điểm này 4 cam, mới thấy 2 cam"}]}}})
    T.ghi_lich_su(K.GOC, ma, {"luc": "16/12 14:40", "diem": [{"stt": "10", "muc": "do", "tong": "2/4 cam đạt", "so": 4, "cam": [cam(1, "xanh"), cam(2, "xanh"), cam(3, "do"), cam(4, "do")]},
        {"stt": "12", "muc": "do", "tong": "1/4 cam đạt", "so": 4, "cam": [cam(1, "xanh"), cam(2, "do"), cam(3, "do"), cam(4, "do")]}, {"stt": "8", "muc": "xanh", "tong": "ĐẠT", "so": 4, "cam": [cam(i, "xanh") for i in (1, 2, 3, 4)]}]})
    K._SO_LM_LUC.clear()
may(_13={"so": 2, "so_thuc": 2}, _5={"so": 3})      # điểm 13 anh sửa tay 2 cam; điểm 5 anh chốt 3 cam
K.lam_moi_so_ghim(ma, lambda s: None, ep=True); x = K._doc_du_an(ma); so = {s: d["so"] for s, d in x["diem"].items()}
kt("B1: số đã lưu sai tự về đúng: điểm 9, 10, 11, 12 còn 2 cam", [so[k] for k in ("9", "10", "11", "12")] == [2] * 4, so)
kt("B2: điểm thật sự thấy 4 cam chạy (điểm 8) thì không hạ xuống 3", so["8"] == 4, so)
kt("B3: số anh sửa tay giữ nguyên", so["13"] == 2 and so["5"] == 3, so)
kt("B4: tên miền, user, pass, hồ sơ còn nguyên", all(d["domain"] and d["u"] == "u" and d["p"] == "p" for d in x["diem"].values()) and len(x["ho_so"]["9"]["cam"]) == 2)
ls = {p["stt"]: p for p in T.doc_lich_su(K.GOC, ma)["diem"]}
kt("C1: ô Cam 3, Cam 4 không có thật biến khỏi kết quả kiểm; điểm 10 thành ĐẠT", [c["so"] for c in ls["10"]["cam"]] == [1, 2] and ls["10"]["muc"] == "xanh" and ls["10"]["tong"] == "ĐẠT", ls["10"])
kt("C2: cam 2 thật đang rớt thì vẫn báo đỏ", len(ls["12"]["cam"]) == 2 and ls["12"]["muc"] == "do" and ls["12"]["tong"] == "1/2 cam đạt", ls["12"])
kt("D1: điểm 9 chỉ kẹt vì 'thiếu cam' giả → thành đã cài xong", bool(x["da_xong"].get("9")))
kt("D2: điểm 11 bị dừng trước khi mở cổng modem → vẫn để 'chưa xong' (tới nơi app tự cài tiếp)", not x["da_xong"].get("11"))
K.lam_moi_so_ghim(ma, lambda s: None, ep=True); kt("E1: đồng bộ lần nữa không đổi gì thêm", {s: d["so"] for s, d in K._doc_du_an(ma)["diem"].items()} == so)
may(); kt("F1: lúc bấm cài cũng lấy đúng 2 cam", K.lam_moi_so_cam(ma, "10", lambda s: None) == 2 and K._doc_du_an(ma)["diem"]["10"]["so"] == 2)
may(); L.lien_ket = lambda ma: {"id": "f7", "ten": "Tân Triều 2"}; L.gui_bu = lambda *a, **k: None; r = json.loads(K.lm_dong_bo(ma, lambda s: None)); x = K._doc_du_an(ma)
kt("F2: bấm Đồng bộ tay cũng sửa y như vậy và nói rõ đã sửa", x["diem"]["10"]["so"] == 2 and x["diem"]["8"]["so"] == 4 and x["da_xong"].get("9") and any("cộng cam biển số hai lần" in c for c in r["ghi_chu"]), r)
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_dem_cam")
