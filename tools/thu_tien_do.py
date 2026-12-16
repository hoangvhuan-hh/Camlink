# TRANG CHỦ: TIẾN ĐỘ ĐÚNG MỘT DỰ ÁN — anh Huan 16/12/2026 14:01: "Tổng dự án bao nhiêu cam thì load bấy nhiêu cam, ko lấy dự án khác bỏ vào;
# đếm cam đã cài trên tổng để biết chính xác tiến độ bao nhiêu %. 67/117 là chưa đúng" (67/117 = cộng 3 dự án, mà chỉ tính điểm có trong lần kiểm gần nhất).
import os, sys, json, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_core as K; K.khoi_tao(tempfile.mkdtemp(prefix="camlink_td_"))
import camlink_tuxa as T, camlink_litemark as L
dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten, flush=True)
cam = lambda i, m="xanh", **k: {"so": i, "muc": m, **k}
def tao(ma, ten, diem, **them):
    K._ghi_du_an(ma, {"ten": ten, "diem": diem, "toa_do": {}, "da_xong": {}, "ho_so": {}, **them})
def kiem(ma, ds, ngoai=None):
    f = T._f_lich_su(K.GOC, ma); os.makedirs(os.path.dirname(f), exist_ok=True); json.dump({"luc": "15:00 15/12/2026", "diem": ds, "ngoai_luot": ngoai or {}}, open(f, "w"))
d = lambda ten, so, **k: {"ten": ten, "domain": ten.lower() + ".ddns.net", "so": so, **k}
# Tân Triều: 6 điểm, 17 cam; Phú Lý 2 điểm 5 cam (xong hết)
tao("tan-trieu-2", "Tân Triều 2", {"1": d("TT01", 4), "2": d("TT02", 4), "3": d("TT03", 4), "4": d("TT04", 2), "5": d("TT05", 2), "6": d("TT06", 1)},
    da_xong={"1": "x"}, ho_so={"1": {"cam": [{"so": i, "ip": "", "mac": ""} for i in (1, 2, 3, 4)], "bao_cao": []},                                            # app cài trọn 4
                               "2": {"cam": [{"so": i, "ok": i < 4} for i in (1, 2, 3, 4)], "bao_cao": [{"viec": "Cấu hình cam", "xong": False}]}},          # cài dở 3/4
    vet={"5": {"mac": ["SN1", "SN2", "AA:BB:CC:00:00:01"]}})                                                                                                 # cài tay, từng thấy 2 cam
kiem("tan-trieu-2", [{"stt": "1", "muc": "do", "cam": [cam(1), cam(2), cam(3, "do"), cam(4, "do")]}], {"4": {"stt": "4", "muc": "vang", "cam": [cam(1), cam(2, "do")]}})
tao("phu-ly", "Phú Lý", {"1": d("A", 3), "2": d("B", 2)}, da_xong={"1": "x", "2": "x"}); kiem("phu-ly", [{"stt": "1", "muc": "xanh", "cam": [cam(1), cam(2), cam(3)]}, {"stt": "2", "muc": "xanh", "cam": [cam(1), cam(2)]}])
r = json.loads(K.tien_do_du_an("tan-trieu-2"))
kt("T1: tổng = đủ cam của dự án, kể cả điểm chưa cài / chưa kiểm", r["tong"] == 17, r)
kt("T2: đã cài: 4 (xong) + 3 (dở 3/4) + 1 (cam đang lên) + 2 (cài tay, từng thấy) = 10; cam đã cài mà đang rớt vẫn tính đã cài", r["da_cai"] == 10, r)
kt("T3: % làm tròn xuống, chỉ 100 khi đủ thật", r["pt"] == 58 and json.loads(K.tien_do_du_an("phu-ly"))["pt"] == 100, r)
kt("T4: điểm lỗi chỉ của dự án này", r["diem_loi"] == 1 and r["ten"] == "Tân Triều 2", r)
# chọn dự án hiện ở Trang chủ
now = time.time(); os.utime(T._f_lich_su(K.GOC, "phu-ly"), (now - 999, now - 999))
t = json.loads(K.trang_chu()); kt("C1: chưa chọn gì → dự án vừa kiểm gần nhất, KHÔNG cộng dự án khác", (t["ma"], t["tong"], t["so_du_an"]) == ("tan-trieu-2", 17, 2), t)
K.chon_du_an("phu-ly"); t = json.loads(K.trang_chu()); kt("C2: bấm chọn Phú Lý → 5/5, 100%", (t["ma"], t["da_cai"], t["tong"], t["pt"]) == ("phu-ly", 5, 5, 100), t)
K._DANG_CAI.update(ma="tan-trieu-2", stt="3"); kt("C3: đang cài ở Tân Triều → hiện Tân Triều", json.loads(K.trang_chu())["ma"] == "tan-trieu-2"); K._DANG_CAI.clear()
os.remove(os.path.join(K._thu_muc_du_an(), "phu-ly.json")); kt("C4: dự án đã chọn không còn → về dự án khác, không lỗi", json.loads(K.trang_chu())["ma"] == "tan-trieu-2")
# tổng theo LiteMark hiện tại
g = [{"stt": i, "id": f"g{i}", "ten": f"TT0{i}", "lat": 10.9 + i / 100, "lng": 106.8, "so_camera": s} for i, s in enumerate((4, 4, 4, 2, 2, 3), 1)]
tao("tan-trieu-2", "Tân Triều 2", {str(i): d(f"TT0{i}", s, lm_so=s) for i, s in enumerate((4, 4, 4, 2, 2, 1), 1)}, nguon="litemark", litemark={"id": "x"})
da = K._doc_du_an("tan-trieu-2"); da["diem"]["4"].update(so=1, so_tay=True); L.dong_bo_an_toan(da, g); K._ghi_du_an("tan-trieu-2", da)
r = json.loads(K.tien_do_du_an("tan-trieu-2")); kt("S1: LiteMark thêm cam ở TT06 (1 → 3) → tổng tăng theo; điểm anh đã chốt số cam tay (TT04) giữ nguyên", r["tong"] == 4 + 4 + 4 + 1 + 2 + 3, r)
m = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/java/vn/vinalite/camlink/MainActivity.kt"), encoding="utf-8").read()
v = m[m.index("private fun lamMoiTrangChu"):]; v = v[:v.index("private var dhLoc")]
kt("M1: Trang chủ dùng số của MỘT dự án, không còn cộng dồn", '"trang_chu"' in v and '"tong_cam"' not in v and "cam đã cài" in v)
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_tien_do")
