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
# 2.33.3 — anh Huan 17:51: bấm "Chỗ tôi đứng" → tự kéo về điểm đó và xổ hình nếu đã cài; chưa có hình thì cho cài luôn (đừng chỉ báo một dòng chữ)
K._ghi_du_an("bh", {"ten": "Bình Hoà", "nguon": "litemark", "diem": {"7": {"ten": "TT07", "so": 2, "lm_hien": 2, "so_lm": "24", "domain": "tt07.ddns.net"}, "8": {"ten": "TT08", "so": 1, "lm_hien": 1, "so_lm": "23"}, "40": {"ten": "TT40 cũ", "so": 3, "lm_mat": True}},
    "cam_ok": {"7": {"1": "app cài 16/12"}}, "toa_do": {"7": [10.98150, 106.79910], "8": [10.98130, 106.79930], "40": [10.98151, 106.79910]}})
r = g(["bh"], 10.98151, 106.79910); kt("V10: trả đủ để màn hình tự quyết: có tên miền chưa, đã cài mấy / mấy cam", (r["stt"], r["so"], r["domain"], r["cai"], r["tong"]) == ("7", "24", "tt07.ddns.net", 1, 2), r)
kt("V11: điểm không còn trên LiteMark thì không kéo về, dù sát hơn", r["ten"] == "TT07", r)
kt("V12: hai điểm sát nhau (TT07, TT08 cách 31 m) → đưa điểm kia để đổi, GPS lệch không cài nhầm", [x["stt"] for x in r["gan"]] == ["8"] and r["gan"][0]["so"] == "23", r)
kt("V13: điểm chưa có trong lưới → tự vào cam lấy hình rồi mở điểm; không có hình thì có nút Cài", all(x in gs for x in ("layHinhDiem", "Cài điểm này", '"cai_stt"')) and "điểm này chưa được quét" not in gs)
kt("V14: nút Cài đưa thẳng sang lượt cài đúng điểm, không hỏi chọn lại", '"cai_stt"' in mn and "nhanLenhCai" in mn)
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_dang_dung · chưa thử GPS trên điện thoại thật")
