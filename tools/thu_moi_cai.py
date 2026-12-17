# CAM VỪA CÀI LÊN ĐẦU — anh Huan 16/12/2026 18:09: "cam nào cài sau thì cho hình lên đầu để xem luôn, đồng thời cho người dùng sắp xếp theo thứ tự nếu muốn.
# Hiện tại cài xong muốn xem lại hình khi thoát quá trình cài đặt thì chả biết tìm đâu".
import os, sys, json, time, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_core as K; K.khoi_tao(tempfile.mkdtemp(prefix="camlink_moi_"))
import camlink_tuxa as T, camlink_dt as C
dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)
    dat += 1; print("✓", ten, flush=True)
K.luu_cai_dat("admin", "Thu@12345", "admin", "Thu@12345")
ma = "tt"; hom_qua = time.strftime("%d/%m/%Y 09:00", time.localtime(time.time() - 86400))
K._ghi_du_an(ma, {"ten": "TT", "nguon": "litemark", "litemark": {"id": "x"}, "toa_do": {}, "diem": {str(i): {"ten": f"TT0{i}", "so": 1, "lm_hien": 1, "so_lm": str(i), "lm_stt": str(i), "domain": f"d{i}.ddns.net", "u": "u", "p": "p"} for i in range(1, 6)},
    "ho_so": {"2": {"luc": hom_qua, "cam": [{"so": 1, "ok": True}]}}})
cam = lambda i: {"stt": str(i), "ten": f"TT0{i}", "muc": "xanh", "cam": [{"so": 1, "http": 8080, "muc": "xanh", "live": f"rtsp://{i}"}]}
T.ghi_lich_su(K.GOC, ma, {"luc": "16/12/2026 18:00", "diem": [cam(i) for i in (1, 2, 3)]})
luc = lambda: {p["stt"]: p["cai_luc"] for p in json.loads(K.giam_sat_ds(ma))["diem"]}
K._nho_cam_len(ma, [cam(1), cam(3)], lan_dau=True)
l = luc(); kt("A1: cam cài tay từ trước, lần dò đầu tiên mới thấy → không nhận là 'vừa cài'", l["1"] == 0 and l["3"] == 0, l)
kt("A2: điểm app cài hôm qua có giờ cài", l["2"] == time.mktime(time.strptime(hom_qua, "%d/%m/%Y %H:%M")), l)
def luot(s, cam_, dung):
    def chay(*a, **k): C.KQ_CUOI.clear(); C.KQ_CUOI.update(stt=s, domain="", cam=cam_, bao_cao=[]); C.DUNG.clear(); C.DUNG.update(dung)
    cu, C.chay = C.chay, chay
    try: K.chay(ma, s, "", "", lambda t: None)
    finally: C.chay = cu
luot("3", [{"so": 1, "ip": "", "mac": "m", "ok": True}], {})
l = luc(); kt("B1: vừa cài TT03 bằng app → mới nhất", max(l, key=l.get) == "3" and time.time() - l["3"] < 60, l)
v = json.loads(K.trang_chu())["vua_cai"]; kt("B2: Trang chủ có dòng 'vừa cài' để bấm xem hình", (v["stt"], v["ten"]) == ("3", "TT03"), v)
luot("3", [], {"buoc": "wifi", "loai": "loi", "cau": "x"}); kt("B3: lượt cài hỏng không làm mất giờ cài", time.time() - luc()["3"] < 60)
time.sleep(1.1); T.sua_lich_su(K.GOC, ma, lambda ls: ls["diem"].append(cam(5))); K._nho_cam_len(ma, [cam(5)])
l = luc(); kt("C1: thợ cài tay TT05, lần dò sau mới thấy → cũng lên đầu", max(l, key=l.get) == "5", l)
K._nho_cam_len(ma, [cam(1)]); kt("C2: cam cũ lên lại sau mất điện → không bị coi là vừa cài", luc()["1"] == 0)
# anh Huan 18:10: "phải đi tìm xem điểm này là điểm nào trong danh sách 100 con cam quá thủ công"
x = K._doc_du_an(ma); x["diem"]["4"].update(domain="tt-chogan-xang26.ddns.net"); x["diem"]["1"]["lm_mat"] = True; K._ghi_du_an(ma, x)
tim = lambda q: [r["stt"] for r in json.loads(K.tim_diem(ma, q))]
kt("T1: gõ số điểm, mã TT, chữ có dấu / không dấu trong tên miền đều ra", tim("4")[0] == "4" and tim("tt04") == ["4"] and tim("chợ gần xăng") == ["4"] and tim("xang26") == ["4"], tim("chợ gần xăng"))
kt("T2: để trống = đủ mọi điểm, mới cài lên đầu; điểm không còn trên LiteMark không hiện", tim("")[:2] == ["5", "3"] and "1" not in tim("") and len(tim("")) == 4, tim(""))
# điện thoại ảo 16/12: Giám sát đang mở dự án, Trang chủ đổi tên file dự án theo tên → bấm "Cài điểm này" là app văng
K._ghi_du_an("ten-cu", {"ten": "Dự án đổi tên", "diem": {"1": {"ten": "TT01", "so": 1}}}); K.ds_du_an()
try:
    x = K._doc_du_an("ten-cu"); x["diem"]["1"]["domain"] = "a.invalid"; K._ghi_du_an("ten-cu", x); ok = K.ten_diem("ten-cu", "1")
    moi = [m for m, d in K._cac_du_an().items() if d["ten"] == "Dự án đổi tên"]
    kt("D1: mã dự án cũ vẫn đọc / ghi đúng vào file mới, không đẻ ra bản thứ hai", len(moi) == 1 and moi[0] != "ten-cu" and K._doc_du_an(moi[0])["diem"]["1"].get("domain") == "a.invalid", moi)
except FileNotFoundError as e:
    kt("D1: mã dự án cũ vẫn đọc / ghi đúng vào file mới", False, e)
J = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/java/vn/vinalite/camlink/")
m, g = (open(J + f + ".kt", encoding="utf-8").read() for f in ("MainActivity", "GiamSatActivity"))
kt("M1: Giám sát mặc định mới cài trước, có nút đổi sang theo số điểm, nhớ lựa chọn", "Mới cài trước" in g and "Theo số điểm" in g and '"gs_sap"' in g and '"cai_luc"' in g)
kt("M3: ô tìm nằm ở Giám sát", '"tim_diem"' in g and "Tìm điểm" in g)
kt("M2: bấm dòng vừa cài → mở thẳng hình điểm đó", '"vua_cai"' in m and '"mo_diem"' in m and '"mo_diem"' in g)
print(f"\nKẾT QUẢ: {dat} mục đạt — thu_moi_cai")
