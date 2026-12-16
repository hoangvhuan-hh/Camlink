# 2.32.1 — anh Huan 16/12/2026 10:14: "khi vào app view cam điểm này thì phải load về vị trí đang đứng".
# Đạt khi: mở Giám sát trong vòng 300 m của một điểm → vào thẳng điểm đó, nhiều dự án cũng không hỏi; ở xa → giữ như cũ.
import os, sys, json, tempfile
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/"); sys.path.insert(0, R + "python")
import camlink_core as K
K.khoi_tao(tempfile.mkdtemp(prefix="camlink_dung_")); os.makedirs(K._thu_muc_du_an(), exist_ok=True); dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten)
K._ghi_du_an("tt", {"ten": "Tân Triều", "diem": {"1": {"ten": "TT05"}, "2": {"ten": "TT22"}, "3": {"ten": "Ghim cam 2", "chung": {"stt": "2"}}, "4": {"ten": "Chưa có toạ độ"}},
    "toa_do": {"1": [10.9500, 106.8000], "2": [10.9600, 106.8000], "3": [10.9609, 106.8000]}})
K._ghi_du_an("pl", {"ten": "Phú Lý", "diem": {"1": {"ten": "PL01"}}, "toa_do": {"1": [11.3000, 107.1000]}})
g = lambda ds, a, b: json.loads(K.dang_dung(json.dumps(ds), a, b))
r = g(["tt", "pl"], 10.9603, 106.8001); kt("V1: đứng cách TT22 35 m → đúng dự án, đúng điểm", (r["ma"], r["stt"], r["ten"]) == ("tt", "2", "TT22") and 20 < r["m"] < 60, r)
r = g(["tt", "pl"], 11.3005, 107.1); kt("V2: hai dự án → tự chọn dự án đang đứng", (r["ma"], r["stt"]) == ("pl", "1"), r)
kt("V3: ở văn phòng, cách điểm gần nhất hơn 300 m → không nhảy đi đâu", g(["tt", "pl"], 10.9550, 106.8000) == {})
r = g(["tt"], 10.9609, 106.8); kt("V4: đứng ở ghim dùng chung modem → mở điểm có modem chứa cam đó", r["stt"] == "2", r)
kt("V5: dự án không nằm trong danh sách xem được thì bỏ qua; dự án chưa có toạ độ không làm hỏng", g(["pl"], 10.9603, 106.8) == {} and g(["khong_co"], 10.96, 106.8) == {})
gs, mn, vt = (open(R + f"java/vn/vinalite/camlink/{f}.kt", encoding="utf-8").read() for f in ("GiamSatActivity", "MainActivity", "ViTri"))
kt("V6: mở Giám sát là dò vị trí; người dùng đã chạm màn hình trước thì không tự nhảy", "toiChoDung(false)" in gs and "daCham" in gs and '"dang_dung"' in gs)
kt("V7: nút 'Chỗ tôi đứng' để dò lại khi đã sang điểm khác", "📍 Chỗ tôi đứng" in gs and "toiChoDung(true)" in gs)
kt("V8: nhiều dự án → chỉ hỏi khi không đứng ở điểm nào", '"dang_dung"' in mn and "Giám sát dự án nào?" in mn)
kt("V9: đang chạy xe thì không tin vị trí cũ quá 20 giây", "20_000" in vt)
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_dang_dung · chưa thử GPS trên điện thoại thật")
