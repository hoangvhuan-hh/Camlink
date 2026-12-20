# 2.36.0 — anh Huan 20/12/2026 06:56 + chốt 07:23: khung cam nào rớt thì nút Sửa từ xa nằm NGAY trên khung đó, bấm một lần là chạy:
# sửa nhanh → kiểm lại → chưa lên thì tự kiểm sâu + sửa tiếp; có thanh trạng thái (bước, %, đếm ngược), kết thúc có MỘT câu rõ — không im lặng.
# Bài này thử BỘ ĐIỀU PHỐI (thứ tự, hỏi, khoá, tiến độ, câu kết) trên "thế giới giả" có tác dụng thật: lệnh sửa đổi trạng thái cam, lượt kiểm đọc
# lại trạng thái đó. Từng lệnh sửa nói chuyện với cam / modem thật đã có bài riêng (thu_suamodem, thu_tuxa_modem…).
import os, sys, json, time, tempfile, threading
os.environ["CAMLINK_THU_NOI_BO"] = "1"
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/")
sys.path.insert(0, R + "python")
import camlink_core as K, camlink_dt as C, camlink_tuxa as T
G = tempfile.mkdtemp(prefix="camlink_suakhung_"); os.makedirs(G + "/ketqua"); K.khoi_tao(G); dat = 0
def kt(ten, dk, them=""):
    global dat
    assert dk, "HỎNG: " + ten + " — " + str(them)[:900]
    dat += 1; print("✓", ten)

# ---- thế giới giả: mỗi cam {len: bool, sua: [việc sẽ được lượt kiểm sâu đề xuất], chua: {việc: True nếu làm việc đó thì cam lên}, nhan}
TG, GOI, KIEM = {}, [], []
def cam_kq(stt, so):
    w = TG[(stt, so)]
    c = {"so": so, "http": 8079 + so, "rtsp": 553 + so, "muc": "xanh" if w["len"] else "do", "nhan": "ĐẠT" if w["len"] else w.get("nhan", "Mất kết nối"),
         "nguyen_nhan": "" if w["len"] else w.get("nn", "Cam không trả lời"), "viec": [] if w["len"] else [w.get("viec", "Ra điểm kiểm tra nguồn cam")], "sua": [] if w["len"] else list(w.get("sua", []))}
    if w["len"]: c["live"] = f"rtsp://x/{stt}/{so}"
    return c
def diem_kq(stt):
    cs = [cam_kq(s, so) for (s, so) in sorted(TG) if s == stt]
    n = sum(1 for c in cs if c["muc"] == "xanh")
    return {"stt": stt, "ten": f"TT{stt}", "domain": f"d{stt}.ddns.net", "so_hien": str(int(stt) + 10), "muc": "xanh" if n == len(cs) else ("do" if n == 0 else "vang"),
            "tong": "ĐẠT" if n == len(cs) else f"{n}/{len(cs)} cam đạt", "cam": cs, "viec": []}
def kiem_gia(goc, da, ma, cd, log=print, chi_diem=None, tu_sua=True, nhanh=False):
    KIEM.append(list(chi_diem or [])); time.sleep(0.05)
    return {"luc": "x", "du_an": "TT", "diem": [diem_kq(s) for s in (chi_diem or [])]}
TRONG_SUA = []
def sua_gia(d, so, viec, cd, log=print, gw_dung=""):
    stt = d["_stt"]; GOI.append((stt, int(so), viec))
    TRONG_SUA.append(json.loads(K.sua_khung_tt(MA, stt)))
    w = TG[(stt, int(so))]; time.sleep(0.05)
    if viec in ("them_nat", "khoi_dong_modem") and w.get("modem_sai"):
        return False, "Không vào được modem qua cửa từ xa (port 8098): sai tài khoản"
    if w.get("chua", {}).get(viec):
        w["len"] = True
        if viec == "khoi_dong_modem":
            for k in TG:
                if k[0] == stt: TG[k]["len"] = True
        return True, "xong"
    return False, "đã gửi lệnh nhưng chưa lên"
T.kiem_du_an, T.sua = kiem_gia, sua_gia
T.co_cua = lambda hs: True
MA = "tt"
def dung(tg, cu=None):
    """Dựng dự án + lần quét cũ. cu = trạng thái ghi trong LẦN QUÉT CŨ (mặc định giống thế giới thật lúc đó, nhưng KHÔNG có việc sửa sẵn nếu cu chỉ định)."""
    TG.clear(); TG.update(tg); GOI.clear(); KIEM.clear(); TRONG_SUA.clear()
    ds = sorted({s for s, _ in tg})
    K._ghi_du_an(MA, {"ten": "TT", "toa_do": {}, "ho_so": {}, "diem": {s: {"ten": f"TT{s}", "domain": f"d{s}.ddns.net", "so": sum(1 for a, _ in tg if a == s), "_stt": s, "so_lm": int(s) + 10} for s in ds}})
    luu = dict(TG)
    if cu is not None:
        TG.clear(); TG.update(cu)
    T.ghi_lich_su(G, MA, {"luc": "06:00 20/12/2026", "du_an": "TT", "diem": [diem_kq(s) for s in ds]})
    TG.clear(); TG.update(luu)
    for s in ds: K.sua_khung_xoa(MA, s)
def chay(stt, http=0, cho=20):
    r = K.sua_khung_bat_dau(MA, stt, http)
    assert r == "", r
    assert K._sua_khung_cho(MA, stt, cho), "lượt sửa không kết thúc"
    return json.loads(K.sua_khung_tt(MA, stt))
len_ = lambda **k: dict({"len": True}, **k)
rot = lambda **k: dict({"len": False}, **k)

# S1: có sẵn việc sửa từ lần quét → bấm là sửa, kiểm lại, lên
dung({("1", 1): len_(), ("1", 2): rot(sua=["dat_port_rtsp"], chua={"dat_port_rtsp": True})})
t = chay("1", 8081)
kt("S1a: cam rớt có sẵn cách sửa → chạy đúng lệnh đó rồi kiểm lại, cam lên", GOI == [("1", 2, "dat_port_rtsp")] and t["kq"]["len"] is True and not t["chay"] and t["pt"] == 100, t)
kt("S1b: kết quả trả về kèm điểm đã cập nhật (để khung phát hình ngay) + lịch sử kiểm đã ghi cam lên", [c["muc"] for c in t["kq"]["p"]["cam"]] == ["xanh", "xanh"]
   and [c["muc"] for c in next(p for p in T.doc_lich_su(G, MA)["diem"] if p["stt"] == "1")["cam"]] == ["xanh", "xanh"])
kt("S1c: câu kết nói rõ đã lên hình, theo số điểm LiteMark", "lên" in t["kq"]["cau"] and "11" in t["kq"]["cau"], t["kq"]["cau"])
kt("S1d: nhật ký từng bước được giữ để thanh trạng thái hiện (không im lặng)", any("Đặt lại port RTSP" in b for b in t["nhat_ky"]) and any("iểm tra" in b for b in t["nhat_ky"]), t["nhat_ky"])

# S2: lần quét cũ không có cách sửa → tự kiểm sâu → thấy cách sửa → sửa → lên (không phải bấm Kiểm tra sâu)
dung({("1", 1): rot(sua=["khoi_dong_cam"], chua={"khoi_dong_cam": True})}, cu={("1", 1): rot()})
t = chay("1")
kt("S2: lần quét cũ không có cách sửa → app TỰ kiểm sâu rồi sửa, không cần bấm thêm", KIEM[0] == ["1"] and GOI == [("1", 1, "khoi_dong_cam")] and t["kq"]["len"] is True, (KIEM, GOI, t["kq"]))

# S3: lần quét cũ ghi cam đang lên, nhưng cam rớt ngay lúc đang xem → bấm vẫn chạy (kiểm sâu trước)
dung({("1", 1): rot(sua=["khoi_phuc_mang"], chua={"khoi_phuc_mang": True})}, cu={("1", 1): len_()})
t = chay("1", 8080)
kt("S3: cam rớt lúc đang xem (lần quét cũ còn ghi 'lên') → kiểm sâu, sửa, lên", KIEM and GOI == [("1", 1, "khoi_phuc_mang")] and t["kq"]["len"] is True, (KIEM, GOI))

# S4: không có cách sửa từ xa → một câu rõ: nguyên nhân + việc cần làm + ai xử lý
dung({("1", 1): rot(nn="Cam không có nguồn", viec="Ra điểm kiểm tra adapter cam")})
t = chay("1")
kt("S4: không sửa được từ xa → KHÔNG im lặng: có nguyên nhân, việc cần làm, ai xử lý", t["kq"]["len"] is False and "Cam không có nguồn" in t["kq"]["nguyen_nhan"] and any("adapter" in v for v in t["kq"]["viec"]) and t["kq"]["ai"] and "chưa" in t["kq"]["cau"].lower() and GOI == [], t["kq"])

# S5: nhẹ trước nặng sau, mỗi lệnh xong kiểm lại — lệnh nhẹ đã làm cam lên thì KHÔNG khởi động lại cam
dung({("1", 1): rot(sua=["khoi_dong_cam", "dat_port_rtsp"], chua={"dat_port_rtsp": True})})
t = chay("1")
kt("S5a: lệnh nhẹ (đặt lại port) chạy trước lệnh nặng (khởi động lại cam); nhẹ xong cam lên thì không chạy lệnh nặng", GOI == [("1", 1, "dat_port_rtsp")] and t["kq"]["len"], GOI)
dung({("1", 1): rot(sua=["khoi_dong_cam", "dat_port_rtsp"], chua={"khoi_dong_cam": True})})
t = chay("1")
kt("S5b: lệnh nhẹ không ăn → tự chạy tiếp lệnh nặng, cam lên", GOI == [("1", 1, "dat_port_rtsp"), ("1", 1, "khoi_dong_cam")] and t["kq"]["len"], GOI)

# S6: khởi động lại modem — để CUỐI; điểm còn cam đang lên thì HỎI trước
def chay_hoi(tra_loi):
    r = K.sua_khung_bat_dau(MA, "1", 8081); assert r == "", r
    for _ in range(200):
        tt_ = json.loads(K.sua_khung_tt(MA, "1"))
        if tt_["hoi"] or not tt_["chay"]: break
        time.sleep(0.05)
    hoi = tt_["hoi"]; truoc = list(GOI)
    if hoi: K.sua_khung_tra_loi(MA, "1", tra_loi)
    assert K._sua_khung_cho(MA, "1", 20)
    return hoi, truoc, json.loads(K.sua_khung_tt(MA, "1"))
dung({("1", 1): len_(), ("1", 2): rot(sua=["khoi_dong_modem", "khoi_dong_cam"], chua={"khoi_dong_modem": True})})
hoi, truoc, t = chay_hoi("khong")
kt("S6a: điểm còn cam đang lên → trước khi khởi động lại modem app DỪNG LẠI HỎI (các lệnh khác đã chạy trước)", hoi == "modem" and truoc == [("1", 2, "khoi_dong_cam")], (hoi, truoc))
kt("S6b: trả lời Không → không khởi động lại modem, câu kết nói rõ còn cách này", ("1", 2, "khoi_dong_modem") not in GOI and t["kq"]["len"] is False and "modem" in t["kq"]["cau"].lower(), (GOI, t["kq"]["cau"]))
dung({("1", 1): len_(), ("1", 2): rot(sua=["khoi_dong_modem", "khoi_dong_cam"], chua={"khoi_dong_modem": True})})
hoi, truoc, t = chay_hoi("co")
kt("S6c: trả lời Có → khởi động lại modem (sau cùng), cam lên", GOI == [("1", 2, "khoi_dong_cam"), ("1", 2, "khoi_dong_modem")] and t["kq"]["len"] is True, GOI)
dung({("1", 1): rot(sua=["khoi_dong_modem"], chua={"khoi_dong_modem": True}), ("1", 2): rot(sua=["khoi_dong_modem"], chua={"khoi_dong_modem": True})})
t = chay("1")
kt("S6d: cả điểm đang rớt (không còn cam nào lên) → khởi động lại modem không cần hỏi, một lần cho cả điểm", t["hoi"] == "" and GOI == [("1", 1, "khoi_dong_modem")] and t["kq"]["len"] is True, GOI)

# S7: khoá — không chạy chồng
dung({("1", 1): rot(sua=["khoi_dong_cam"], chua={"khoi_dong_cam": True}), ("2", 1): rot(sua=["khoi_dong_cam"], chua={"khoi_dong_cam": True})})
goc_sua = T.sua; cho = threading.Event()
def sua_cham(*a, **k):
    cho.wait(5); return goc_sua(*a, **k)
T.sua = sua_cham
assert K.sua_khung_bat_dau(MA, "1", 0) == ""
time.sleep(0.3)
r2 = K.sua_khung_bat_dau(MA, "1", 0)
r3 = K.chay(MA, "1", "192.168.1.9", "192.168.1.1", lambda s: None, "thử")
tt_ = json.loads(K.sua_khung_tt(MA, "1"))
kt("S7a: đang sửa mà bấm lần nữa → từ chối, không chạy chồng", r2.startswith("BẬN|") and "sửa" in r2, r2)
kt("S7b: đang sửa điểm này thì không cho bấm Cài điểm này (hai lượt cùng ghi lên một modem / cam)", str(r3).startswith("BAN|") and "sửa" in r3, r3)
kt("S7c: thoát màn rồi quay lại vẫn hỏi được trạng thái đang chạy (bước, %)", tt_["chay"] and tt_["buoc"] and 0 < tt_["pt"] < 100, tt_)
cho.set(); assert K._sua_khung_cho(MA, "1", 20); T.sua = goc_sua
K._DANG_CAI.update(ma=MA, stt="2")
r = K.sua_khung_bat_dau(MA, "2", 0); K._DANG_CAI.clear()
kt("S7d: điểm đang được cài thì không cho sửa từ xa chồng lên", r.startswith("BẬN|") and "cài" in r, r)
kt("S7e: sửa xong, kết quả còn đó tới khi màn hình đã nhận (thoát ra quay lại vẫn thấy câu kết)", json.loads(K.sua_khung_tt(MA, "1"))["kq"]["len"] is True)

# S8: bước phải chờ có hạn đếm ngược
dung({("1", 1): rot(sua=["khoi_dong_cam"], chua={"khoi_dong_cam": True})})
t = chay("1")
kt("S8: bước phải chờ (khởi động lại cam) có giờ đếm ngược + tên bước đang làm", TRONG_SUA and TRONG_SUA[0]["han"] > time.time() + 60 and "Khởi động lại cam" in TRONG_SUA[0]["buoc"], TRONG_SUA[:1])

# S9: thiếu / sai mật khẩu → nói đúng cần nhập gì để hỏi ngay tại khung
dung({("1", 1): rot(nhan="Sai user/pass cam", nn="Cam từ chối tài khoản")})
t = chay("1")
kt("S9a: cam từ chối tài khoản → kết quả ghi cần nhập mật khẩu CAM", t["kq"]["len"] is False and t["kq"]["can"] == "mk_cam", t["kq"])
dung({("1", 1): rot(sua=["them_nat"], modem_sai=True)})
t = chay("1")
kt("S9b: modem từ chối tài khoản → kết quả ghi cần nhập mật khẩu MODEM", t["kq"]["len"] is False and t["kq"]["can"] == "mk_modem", t["kq"])
TG[("1", 1)].update(modem_sai=False, chua={"them_nat": True}); K.sua_khung_luu_mk(MA, "1", "modem", "admin", "dung")
t = chay("1")
kt("S9c: nhập xong chạy lại → làm tiếp việc trên modem, cam lên", GOI[-1] == ("1", 1, "them_nat") and t["kq"]["len"] is True and t["kq"]["can"] == "", GOI)

# S10: bấm ở khung của MỘT cam → không đụng cam lỗi khác của điểm
dung({("1", 1): rot(sua=["khoi_dong_cam"], chua={"khoi_dong_cam": True}), ("1", 2): rot(sua=["dat_port_rtsp"], chua={"dat_port_rtsp": True}), ("1", 3): len_()})
t = chay("1", 8081)
kt("S10: bấm ở khung cam 2 → chỉ sửa cam 2, cam 1 (cũng lỗi) không bị khởi động lại", GOI == [("1", 2, "dat_port_rtsp")] and "cam 2" in t["kq"]["cau"].lower(), (GOI, t["kq"]["cau"]))

# S11: lõi sửa văng lỗi giữa chừng → thanh trạng thái không treo mãi
dung({("1", 1): rot(sua=["khoi_dong_cam"])})
def sua_vang(*a, **k): raise RuntimeError("mất mạng giữa chừng")
T.sua = sua_vang; t = chay("1"); T.sua = goc_sua
kt("S11: lệnh sửa văng lỗi → kết thúc gọn với câu báo, không treo 'đang sửa' mãi", not t["chay"] and t["kq"]["len"] is False and t["kq"]["cau"], t)

# S12: đường cũ (Sửa tất cả / bấm điểm lỗi ở Trang chủ) giữ nguyên cách chạy: mọi lệnh của một cam trong một vòng, đúng thứ tự chẩn đoán
dung({("1", 1): rot(sua=["khoi_dong_cam", "dat_port_rtsp"], chua={"khoi_dong_cam": True})})
kq0 = T.doc_lich_su(G, MA)
K.tuxa_sua_diem(MA, json.dumps(kq0), "1", lambda s: None)
kt("S12: đường 'Sửa tất cả' cũ không đổi (thứ tự theo chẩn đoán, không tách vòng)", GOI == [("1", 1, "khoi_dong_cam"), ("1", 1, "dat_port_rtsp")], GOI)

# ---- màn hình (Kotlin): nút nằm trên khung, một chạm, có thanh trạng thái
gs = open(R + "java/vn/vinalite/camlink/GiamSatActivity.kt", encoding="utf-8").read(); bp = open(R + "java/vn/vinalite/camlink/BoPhat.kt", encoding="utf-8").read()
def ham(ten):
    i = gs.find("private fun " + ten + "("); j = gs.find("\n    }\n", i)
    return gs[i:j] if i >= 0 else ""
kt("S13a: khung cam rớt trong màn điểm có vùng sửa ngay trên khung (nút / thanh trạng thái / câu kết)", "vungSua" in ham("moDiem") and ham("veSua") != "", ham("veSua")[:200])
bd = ham("batDauSua")
kt("S13b: bấm là chạy — không qua hộp xác nhận, gọi đúng bộ điều phối đã thử ở trên", '"sua_khung_bat_dau"' in bd and "AlertDialog" not in bd, bd[:400])
vs = ham("veSua")
kt("S13c: thanh trạng thái hiện bước, %, đếm ngược; có câu hỏi khởi động lại modem ngay trên khung", "ProgressBar" in vs and '"han"' in vs and '"hoi"' in vs and '"sua_khung_tra_loi"' in gs, vs[:300])
kt("S13d: nút ghi % khả năng sửa được; khi không sửa từ xa được thì ghi việc cần làm + ai xử lý thay cho nút", "p_tu_xa" in vs and '"an"' in vs and '"ai"' in vs)
kt("S13e: cần mật khẩu thì hỏi ngay tại khung rồi chạy tiếp", '"mk_cam"' in gs and '"mk_modem"' in gs and '"sua_khung_luu_mk"' in gs)
kt("S13f: cam rớt quá 20 giây lúc đang xem cũng hiện nút (hỏi bộ phát giờ rớt)", "fun rotLuc(" in bp and "rotLuc(" in gs and "20_000" in gs)
kt("S13g: đang chạy thì màn tự hỏi lại trạng thái (thoát ra quay lại vẫn thấy)", '"sua_khung_tt"' in gs and "nhipSua" in gs and "nhipSua" in ham("moDiem"))
kt("S13h: lưới tổng: ô đỏ có dấu 🔧", "🔧" in ham("capNhatLuoi"))
kt("S13i: bỏ đường sửa cũ của Giám sát (hộp xác nhận + hộp 'Kết quả sửa từ xa' + toast im lặng)", "Kết quả sửa từ xa" not in gs and "Đang sửa từ xa…" not in gs)
print(f"KẾT QUẢ: {dat} mục đạt — thu_sua_khung · bộ điều phối trên thế giới giả; màn hình chưa thử trên thiết bị thật")
