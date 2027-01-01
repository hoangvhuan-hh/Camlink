# ĐI THỬ NHƯ NGƯỜI DÙNG (anh Huan 26/11/2026: "code không sai nhưng sai logic, show những thứ không đủ điều kiện, làm rắc rối thứ không yêu cầu").
# Dựng đúng 3 dự án như máy anh Huan rồi kiểm NHỮNG GÌ MÀN HÌNH SẼ HIỆN: thứ không đủ điều kiện thì không được hiện.
# Chạy: python3 tools/thu_nguoidung.py
import os, sys, json, shutil, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
G = os.path.join(tempfile.gettempdir(), "camlink_thu", "nguoidung"); shutil.rmtree(G, True); os.makedirs(G + "/ketqua")
import camlink_core as K, camlink_dt as C, camlink_tuxa as T
K.khoi_tao(G)
cd = C.doc_cai_dat(); cd.update(cam_user="admin", cam_pw="x@1"); C.ghi_cai_dat(cd)
def tao(ten, da):
    ma = K._ma(K._ten_tu_file(ten + ".xlsx")); da["ten"] = ten; K._ghi_du_an(ma, da); return ma
hs = lambda n: {"luc": "25/11/2026", "cam": [{"so": i + 1} for i in range(n)]}
cam = lambda so, muc, dom="": {"so": so, "http": 8079 + so, "muc": muc, "nhan": "", "sua": [], "anh_url": f"http://{dom}:{8079 + so}/anh.jpg" if muc == "xanh" and dom else ""}
# Tân Triều: 49 ghim từ LiteMark, CHƯA cài, chưa có tên miền
tt = tao("Cam an ninh tân triều 2", {"kho_ddns": [], "diem": {str(i): {"ten": f"Ghim {i}", "domain": "", "so": 2 if i <= 36 else 1} for i in range(1, 50)},
                                     "toa_do": {str(i): [11.0 + i * 0.01, 107.0] for i in range(1, 50)}, "da_xong": {}, "ho_so": {}})
# Phú Lý: 11 điểm, 23 cam (điểm 8 có 3 cam), đã cài hết, file Excel (không từ LiteMark); điểm 6 đang lỗi
pl_d = {str(i): {"ten": f"Cột {i}", "domain": f"pl{i}.ddns.net", "u": "u", "p": "p", "so": 3 if i == 8 else 2} for i in range(1, 12)}
pl = tao("Camera Xa Phu Ly", {"diem": pl_d, "toa_do": {str(i): [12.0 + i * 0.01, 108.0] for i in range(1, 12)}, "da_xong": {str(i): "x" for i in range(1, 12)},
                              "ho_so": {str(i): hs(3 if i == 8 else 2) for i in range(1, 12)}})
with open(T._f_lich_su(G, pl), "w") as fh:
    json.dump({"luc": "15:33 26/11/2026", "diem": [{"stt": str(i), "ten": f"Cột {i}", "domain": f"pl{i}.ddns.net", "muc": "do" if i == 6 else "xanh", "tong": "0/2 cam đạt" if i == 6 else "ĐẠT",
               "cam": [cam(n + 1, "do" if i == 6 else "xanh", f"pl{i}.ddns.net") for n in range(3 if i == 8 else 2)]} for i in range(1, 12)]}, fh)
# Tà Lài mở rộng: 6 ghim từ LiteMark, 5 tên miền; cài TAY nên app có thể KHÔNG có hồ sơ 2 cam ở điểm 1 (đúng như máy anh Huan đang hiện "5 cam")
def talai(co_ho_so_2cam):
    d = {str(i): {"ten": f"Điểm {i}", "domain": f"tl{i}.ddns.net", "u": "u", "p": "p", "so": 1} for i in range(1, 6)}
    d["6"] = {"ten": "Ngã 3 Tư Gia 2", "domain": "", "so": 0}
    return tao("Dự án cam an ninh Tà Lài mở rộng", {"kho_ddns": [], "diem": d, "toa_do": {"1": [13.0, 109.0], "6": [13.0009, 109.0], **{str(i): [13.0 + i * 0.02, 109.0] for i in range(2, 6)}},
               "da_xong": {str(i): "x" for i in range(1, 6)}, "ho_so": {"1": hs(2 if co_ho_so_2cam else 1), **{str(i): hs(1) for i in range(2, 6)}}})

dat = 0
def kt(ten, dk):
    global dat
    assert dk, "HỎNG: " + ten
    dat += 1; print("✓", ten)

def dong(ma):
    """Đúng những gì một dòng dự án hiện ra (theo công thức của màn Dự án)."""
    d = next(x for x in json.loads(K.tom_tat_du_an())["du_an"] if x["ma"] == ma)
    n, modem = d["diem"], d.get("modem", d["diem"]); thieu = modem - d["ten_mien"]
    return {"hoan_thanh": d["hoan_thanh"], "thieu": thieu, "dong2": f"{n} định vị · {d['cam']} cam · {modem} modem" if modem != n else f"{n} điểm · {d['cam']} cam",
            "nut_chung": bool(d.get("chon_chung")), "hoi": json.loads(K.goi_y_chung(ma))}

# ---- máy anh Huan lúc này: Tà Lài cài TAY nên app chưa có hồ sơ 2 cam ở điểm 1
tl = talai(False)
x = dong(tt)
kt("N1: Tân Triều (chưa cài, chưa có modem nào) — KHÔNG hiện nút 'Ghim dùng chung modem', không hỏi gì", not x["nut_chung"] and x["hoi"] == [] and x["dong2"] == "49 điểm · 85 cam")
x = dong(pl)
kt("N2: Phú Lý (đủ tên miền, hoàn thành) — không hiện nút ghim chung, không hỏi gì, vẫn '11 điểm · 23 cam'", x["hoan_thanh"] and not x["nut_chung"] and x["hoi"] == [] and x["dong2"] == "11 điểm · 23 cam")
x = dong(tl)
kt("N3: Tà Lài cài tay (app chưa thấy 2 cam ở điểm 1) — app KHÔNG tự hỏi (không đoán), nhưng CÓ nút chọn tay vì đủ điều kiện (có modem + có ghim trống)",
   x["hoi"] == [] and x["nut_chung"] and x["thieu"] == 1)
# ---- app đã thấy 2 cam ở điểm 1 → hỏi đúng một câu
tl = talai(True)
x = dong(tl)
kt("N4: app thấy 2 cam ở điểm 1 → hỏi đúng MỘT câu: ghim 6 chung modem điểm 1, cam 2", [(g["a"], g["b"], g["cam"]) for g in x["hoi"]] == [("1", "6", 2)])
K.dat_chung(tl, "6", "1", 2)
x = dong(tl)
kt("N5: bấm Đúng → 'Hoàn thành', '6 định vị · 6 cam · 5 modem', hết thiếu tên miền, không hỏi lại; nút chọn tay còn để gỡ khi bấm nhầm",
   x["hoan_thanh"] and x["dong2"] == "6 định vị · 6 cam · 5 modem" and x["thieu"] == 0 and x["hoi"] == [] and x["nut_chung"])
kt("N6: Tân Triều và Phú Lý không bị ảnh hưởng gì sau khi Tà Lài gắn chung", not dong(tt)["nut_chung"] and dong(pl)["dong2"] == "11 điểm · 23 cam")
# ---- Trang chủ
tq = json.loads(K.tong_quan()); dl = json.loads(K.diem_loi_tat_ca())
kt("N7: Trang chủ 1 điểm lỗi → bấm là tới thẳng Phú Lý điểm 6 (không hỏi dự án)", tq["diem_loi"] == 1 and [(d["du_an"], d["stt"]) for d in dl] == [("Camera Xa Phu Ly", "6")])
kt("N8: hộp chọn dự án kiểm tra chỉ có Phú Lý + Tà Lài; Tân Triều chưa cài không hiện", sorted(r[1] for r in K.ds_du_an_kiem()) == ["Camera Xa Phu Ly", "Dự án cam an ninh Tà Lài mở rộng"])
# ---- mục Hồ sơ hệ thống camera hiện tại (một dòng trong tab Thêm)
hs_ = json.loads(K.ho_so_ds())
# 2.21.1: mở mục chỉ LIỆT KÊ (hiện ngay); dòng chưa có file ghi "bấm để lập", bấm là lập đúng dự án đó. Sau mỗi lượt kiểm / cài, lõi vẫn tự xuất file như cũ.
mo_ = {x["ma"]: json.loads(K.ho_so_mo(x["ma"])) for x in hs_}
kt("N9: mục Hồ sơ hệ thống camera hiện tại chỉ có Phú Lý + Tà Lài (đã cài); Tân Triều chưa cài không hiện; bấm dòng nào là có file của dự án đó",
   sorted(x["ten"] for x in hs_) == ["Camera Xa Phu Ly", "Dự án cam an ninh Tà Lài mở rộng"] and all(r["tep"] and os.path.exists(r["tep"]) and not r["loi"] for r in mo_.values()))
hs_ = json.loads(K.ho_so_ds())
kt("N9b: mở lại mục Hồ sơ: mọi dòng đã có file hiện tại (không còn 'bấm để lập'), bấm là mở ngay", all(x["tep"] and not x["can_ve"] for x in hs_))
x = next(x for x in hs_ if x["ten"] == "Camera Xa Phu Ly")
kt("N10: dòng Phú Lý nói đúng sự thật: 21/23 cam đạt (điểm 6 đang rớt) — khớp Trang chủ", (x["dat"], x["cam"]) == (21, 23) and tq["dat"] - 0 >= 21)
# ---- 2.12.22: mở hồ sơ ra, người cầm file (không có LiteMark, không có CamLink) phải vào xem được từng cam
import camlink_hoso as H
for ten_da in ("Camera Xa Phu Ly", "Dự án cam an ninh Tà Lài mở rộng"):
    mh = H.du_lieu(K.GOC, next(x["ma"] for x in hs_ if x["ten"] == ten_da))
    cams = [c for d in mh["diem"] for c in d["cam"]]
    print(f"   {ten_da}: {len(cams)} cam trong hồ sơ, ví dụ: {cams[0]['link']}")
    c0 = cams[0]
    print(f"      cạnh mã của cam đầu: QR → {c0['qr']} | User: {c0['user']} | Mật khẩu: {c0['pass']}")
    kt(f"N11 ({ten_da}) — 2.14.4: QR dùng ĐÚNG tài khoản admin khách cấp; cam đang lên → QR ra ảnh lúc quét, cam chưa có ảnh → QR mở trang cam; "
       "mọi link là http; app KHÔNG tạo tài khoản nào (không có xemhoso); không còn trang trung gian / lời mời tải app / LiteMark; không có thứ gì ngoài cam (modem, DDNS)",
       all(c["link"].startswith("http://") and c["qr"].startswith("http://") for c in cams if c["link"]) and all(c["link"] for d in mh["diem"] if d["domain"] for c in d["cam"])
       and all((c["qr"].endswith("/anh.jpg") and c["user"] == "admin") if c["qr_anh"] else (c["qr"] == c["link"] and c["user"] == "admin") for c in cams if c["link"])
       and not any(x in json.dumps(mh).lower().replace("https://www.google.com/maps/", "") for x in ("litemark", "https://", "xem.html", ".apk", "rtsp://", "xemhoso"))
       and all("qr" not in d for d in mh["diem"]))
    co_td = [d for d in mh["diem"] if d["toa_do"]]
    print(f"      chỉ đường: {len(co_td)}/{len(mh['diem'])} điểm có link, ví dụ: {co_td[0]['chi_duong'] if co_td else '(dự án chưa có toạ độ)'}")
    kt(f"N11b ({ten_da}): điểm nào có toạ độ thì có link chỉ đường Google Maps, điểm không có toạ độ thì không hiện dòng chỉ đường",
       all(d["chi_duong"].startswith("https://www.google.com/maps/dir/") for d in co_td) and all(d["chi_duong"] == "" for d in mh["diem"] if not d["toa_do"]))
# ---- 2.14.4: sau lượt kiểm, app KHÔNG để lại tài khoản nào trên cam; hồ sơ gửi ra ngoài chỉ nhắc lại tài khoản admin khách đã cấp
mh = H.du_lieu(K.GOC, pl); cams = [c for d in mh["diem"] for c in d["cam"]]; chuoi_pl = json.dumps(mh, ensure_ascii=False)
print(f"   Phú Lý: QR cam đầu → {cams[0]['qr']} | User: {cams[0]['user']} | Mật khẩu: {cams[0]['pass']}")
kt("N13: app không tạo tài khoản nào trên cam (không có sổ xem_<mã>.json, không có tên xemhoso trong hồ sơ)",
   not os.path.exists(os.path.join(G, "ketqua", f"xem_{pl}.json")) and "xemhoso" not in chuoi_pl)
kt("N13b: 21 cam đang lên → QR ra ảnh lúc quét bằng tài khoản admin khách cấp (admin/x@1); 2 cam rớt ở điểm 6 → QR mở trang cam, vẫn in tài khoản admin",
   sum(1 for c in cams if c["qr"].startswith("http://admin:x%401@") and c["qr_anh"]) == 21
   and [(c["qr"], c["user"], c["pass"]) for d in mh["diem"] if d["stt"] == "6" for c in d["cam"]] == [("http://pl6.ddns.net:8080/", "admin", "x@1"), ("http://pl6.ddns.net:8081/", "admin", "x@1")])
# ---- 2.13.0: trên máy anh Huan Phú Lý cài TAY (chưa có cửa vào modem). Bấm Sửa từ xa ở điểm mất luật mở port → màn báo cáo hiện gì?
import camlink_tuxa as T
kq_gia = {"du_an": "Camera Xa Phu Ly", "diem": [{"stt": "6", "ten": "Cột 6", "domain": "pl6.ddns.net", "muc": "vang", "tong": "1/2 cam đạt", "viec": [], "cam": [
    {"so": 1, "http": 8080, "rtsp": 554, "muc": "xanh", "nhan": "Đạt", "nguyen_nhan": "", "viec": [], "sua": []},
    {"so": 2, "http": 8081, "rtsp": 5541, "muc": "vang", "nhan": "Không thấy cam / thiếu NAT", "nguyen_nhan": "Modem có mạng nhưng từ chối port 8081", "viec": ["Không vào được web modem: ra điểm chạy lại CamLink."], "sua": ["them_nat"]}]}]}
quet_lai = []
goc_kiem = T.kiem_du_an; T.kiem_du_an = lambda *a, **k: quet_lai.append(1) or goc_kiem(*a, **k)
bc = T.sua_tat_ca(K.GOC, K._doc_du_an(pl), pl, kq_gia, C.doc_cai_dat(), log=lambda s: None)["bao_cao_sua"]
T.kiem_du_an = goc_kiem
for b in bc:
    print("   BÁO CÁO SỬA:", b["diem"], "·", b["cam"], "·", b["ket_qua"]); [print("      →", g) for g in b["giai_phap"]]
chu = json.dumps(bc, ensure_ascii=False)
kt("N12: điểm cài tay chưa có cửa modem → báo cáo nói thật 'chưa có cửa vào modem từ xa' + 'Ai xử lý: Cần người tại điểm'; không còn câu 'chờ mẫu modem'; app không quét lại vô ích",
   len(bc) == 1 and bc[0]["ket_qua"] == "CHƯA" and bc[0]["giai_phap"][0] == "Ai xử lý: Cần người tại điểm" and "chưa có cửa vào modem từ xa" in chu and "chờ mẫu" not in chu and quet_lai == [])
# N13 (2.17.2): hộp "Chọn điểm quét" — Phú Lý đã cài hết → tick sẵn cả 11; Tân Triều chưa cài (chưa tên miền) → không có dòng nào để hộp hiện vô ích
chon_pl = json.loads(K.tuxa_chon_diem(pl)); chon_tt = json.loads(K.tuxa_chon_diem(tt))
print("   HỘP CHỌN ĐIỂM Phú Lý:", [(x["stt"], x["tick"], x["da_cai"][:20]) for x in chon_pl][:3], "…")
kt("N13: hộp chọn điểm quét — Phú Lý tick sẵn đủ 11 điểm đã cài; Tân Triều chưa có tên miền → danh sách rỗng (không hỏi)",
   len(chon_pl) == 11 and all(x["tick"] for x in chon_pl) and chon_tt == [])
# N14 (2.18.2): đang cài một điểm mà bấm cài điểm khác → chỉ hiện MỘT câu "đang cài …", không mở lượt thứ hai, không hỏi gì thêm.
# (Hộp "cam thuộc điểm khác → Chuyển sang điểm đúng" đi trọn đường trên cam giả ở tools/thu_motluot.py mục D1.)
import threading, time as _t
goc_chay = C.chay; C.chay = lambda *a, **k: _t.sleep(1.2)
K.lam_moi_so_cam = lambda *a, **k: None
th = threading.Thread(target=lambda: K.chay(pl, "1", "", "", lambda s: None, "bấm Cài điểm này")); th.start(); _t.sleep(0.3)
thay = []
tra = K.chay(pl, "2", "", "", thay.append, "tự cài theo GPS"); th.join(); C.chay = goc_chay
print("   BẤM CÀI ĐIỂM 2 KHI ĐANG CÀI ĐIỂM 1 →", thay)
kt("N14: đang cài điểm 1 mà khởi động cài điểm 2 → màn chỉ hiện một câu 'Đang cài … Cột 1 …', lượt thứ hai không chạy",
   tra.startswith("BAN|") and len(thay) == 1 and "Cột 1" in thay[0])
# N15 (2.20.0): "Cài từ xa (có IP WAN)" ở điểm chưa ai mở cổng → màn chỉ hiện MỘT câu nói thật, không hỏi thêm, không hứa cài được.
# (Đường cài trọn qua cổng đã mở: tools/thu_caixa.py X4.)
import json as _j, re
thay = []
tra = _j.loads(K.cai_tu_xa(pl, "1", "127.0.9.99", thay.append))
print("   CÀI TỪ XA Ở ĐIỂM KHÔNG CÓ CỬA →", tra.get("cau"))
kt("N15: cài từ xa mà điểm không có cửa → một câu 'cần một người tại chỗ', không báo đạt",
   tra.get("dat") is False and tra.get("dung") == "khong_cua" and "tại chỗ" in tra.get("cau", ""))
# N16 (2.21.0): máy chưa có địa điểm nào → màn "Nhà / xưởng" không hiện dòng chuỗi rỗng, không hiện hồ sơ / nút nào của thứ chưa có.
# (Chuỗi, chỉ giám sát, thay modem, hồ sơ theo kênh, cam nhập tay: in màn hình và soát ở tools/thu_mr.py.)
import camlink_diadiem as _D
kt("N16: chưa có địa điểm nào → danh sách chuỗi rỗng, không có dòng tổng thừa", _j.loads(_D.dd_chuoi()) == [])
# N17 (2.21.1): mục "Hồ sơ hệ thống camera hiện tại" — bấm là thấy danh sách NGAY (không vẽ gì), mỗi dòng nói thật file đang ở trạng thái nào.
def _dong_hs(d):      # đúng câu chữ màn hình ghép (MainActivity.hoSoNghiemThu)
    return d["ten"] + " — " + ("✔" if d["chua"] == 0 and d["cam"] > 0 else "⚠") + f" Đạt {d['dat']}/{d['cam']} cam · " + (
        "chưa lập — bấm để lập" if not d["tep"] else ("bản cũ — bấm để cập nhật" if d["can_ve"] else "cập nhật " + d["luc"]))
_ve = []; _goc_ve = H.ve_pdf
H.ve_pdf = lambda m_, f_, *a, **k: (_ve.append(m_["ma"]), _goc_ve(m_, f_, *a, **k))[1]
for _d in _j.loads(K.ho_so_ds()):      # các bước thử phía trên đã đổi dữ liệu bằng tay; trên máy thật mỗi lượt kiểm / cài xong lõi tự gọi hàm này
    K.ho_so_tu_dong(_d["ma"])
_ve.clear()
man = [_dong_hs(d) for d in _j.loads(K.ho_so_ds())]
print("   MỤC HỒ SƠ (mở lại, không gì đổi):"); [print("     ·", x) for x in man]
kt("N17a: mở mục Hồ sơ không vẽ gì; 2 dòng (Phú Lý, Tà Lài) đều 'cập nhật <giờ>', không có dòng Tân Triều, không có chữ thừa",
   _ve == [] and len(man) == 2 and all("cập nhật " in x and "bấm" not in x for x in man) and not any("tân triều" in x.lower() or "tan trieu" in x.lower() for x in man))
_f = H.tep(K.GOC, pl); open(_f + ".ban", "w").write("2.21.0")      # vừa cập nhật app: file do bản trước vẽ
man = [_dong_hs(d) for d in _j.loads(K.ho_so_ds())]
print("   MỤC HỒ SƠ (vừa cập nhật app):"); [print("     ·", x) for x in man]
kt("N17b: file do bản app trước vẽ → đúng dòng đó ghi 'bản cũ — bấm để cập nhật', dòng kia giữ nguyên; vẫn chưa vẽ gì",
   _ve == [] and sum("bản cũ — bấm để cập nhật" in x for x in man) == 1 and "Phu Ly" in next(x for x in man if "bản cũ" in x))
_r = _j.loads(K.ho_so_mo(pl)); _td = _j.loads(K.ho_so_tien_do())
kt("N17c: bấm dòng Phú Lý → lập đúng 1 hồ sơ (Phú Lý), xong có file, tiến độ báo hết chạy; mở lại mục thì dòng đó về 'cập nhật <giờ>'",
   _ve == [pl] and _r["tep"] and _td["chay"] is False and all("bấm" not in _dong_hs(d) for d in _j.loads(K.ho_so_ds())))
_kt_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/java/vn/vinalite/camlink/MainActivity.kt"), encoding="utf-8").read()
kt("N17d: câu chữ trên màn hình đúng như bài thử in ra", all(x in _kt_src for x in ("chưa lập — bấm để lập", "bản cũ — bấm để cập nhật", "Đang lập hồ sơ · ")))
H.ve_pdf = _goc_ve
# N18 (2.22.1): mục "Tỉ lệ cài trọn" — phía trên bài này đã bấm cài đúng MỘT lượt (Phú Lý, lượt đó không trọn). Tà Lài / các điểm khác là cài tay hoặc cài từ bản cũ.
_chu = K.thong_ke_cai_chu(); print("   MỤC TỈ LỆ CÀI TRỌN:"); [print("     " + x) for x in _chu.splitlines()]
kt("N18: chỉ đếm đúng lượt cài bằng app (1 lượt Phú Lý, chưa trọn → 0/1); KHÔNG bịa số cho Tà Lài / Tân Triều (cài tay, chưa cài); có câu nói rõ cài tay không tính",
   "0/1 điểm" in _chu and "tổng 1 lượt" in _chu and "Phu Ly" in _chu and "Tà Lài" not in _chu and "tan trieu" not in _chu.lower() and "không tính" in _chu)
# N19 (2.23.0): "Cài từ xa" đi từ ĐỊA CHỈ — người hỗ trợ chỉ có địa chỉ khách gửi. Soát màn hình: (a) không bắt có dự án / chọn dự án trước khi nhập địa chỉ;
# (b) ô mật khẩu chỉ xuất hiện SAU bước xác nhận thiết bị; (c) nút "Chọn điểm trong dự án" chỉ hiện khi máy có dự án; (d) hộp hỏi lưu mặc định là không lưu.
# (Đi trọn đường trên cam giả: tools/thu_hotro_tuxa.py.)
_tx = _kt_src[_kt_src.index("    private fun caiTuXa() {"):_kt_src.index("    private fun doTuXa(")]
_do = _kt_src[_kt_src.index("    private fun doTuXa("):_kt_src.index("    // 2.24.0 — CÀI TỪ XA QUA CỬA MODEM")] + _kt_src[_kt_src.index("    /** Xác nhận ĐÚNG thiết bị rồi mới tới bước nhập tài khoản"):_kt_src.index("    private fun nhapTaiKhoanTuXa(")]
_kq = _kt_src[_kt_src.index("    private fun ketQuaTuXa("):_kt_src.index("    private fun hoiTenRoiLuu(")]
print("   MÀN 1 CÀI TỪ XA:", re.findall(r'setTitle\("([^"]+)"', _tx), "· nút:", re.findall(r'set(?:Positive|Neutral|Negative)Button\("([^"]+)"', _tx))
print("   MÀN XÁC NHẬN:", re.findall(r'setTitle\("([^"$]+)', _do), "· nút:", re.findall(r'set(?:Positive|Neutral|Negative)Button\("([^"]+)"', _do))
print("   MÀN KẾT QUẢ:", re.findall(r'set(?:Positive|Neutral|Negative)Button\("([^"]+)"', _kq))
kt("N19a: mở Cài từ xa là ô nhập địa chỉ — không gọi kiểm 'đã có dự án' (sanSang), không hỏi chọn dự án trước", "sanSang()" not in _tx and "danh_sach" not in _tx and "nhập địa chỉ" in _tx)
kt("N19b: bước dò và bước xác nhận thiết bị không có ô mật khẩu nào; ô mật khẩu chỉ nằm ở bước sau khi bấm 'Đúng — nhập tài khoản'",
   "PASSWORD" not in _tx and "PASSWORD" not in _do and "Mật khẩu" not in _do and "Đúng — nhập tài khoản" in _do)
kt("N19c: nút 'Chọn điểm trong dự án' chỉ hiện khi máy có dự án (máy người hỗ trợ trống thì không hiện nút thừa)", 'if (coDuAn) b.setNeutralButton("Chọn điểm trong dự án")' in _tx)
kt("N19d: hộp kết quả hỏi lưu — nút 'Không lưu' gọi bỏ phiên (tx_bo), nói rõ không lưu thì tài khoản của khách không nằm lại trên máy",
   'setNegativeButton("Không lưu") { _, _ -> core.callAttr("tx_bo")' in _kq and "không nằm lại trên máy" in _kq)
_do0 = _j.loads(K.tx_do("127.0.9.99", lambda s: None))
print("   DÒ ĐỊA CHỈ KHÔNG CÓ CỬA →", _do0.get("cau"))
kt("N19e: địa chỉ không có cửa → một câu nói thật, không có phiên để đi tiếp tới bước nhập mật khẩu", _do0.get("co_cua") is False and not _do0.get("phien") and "tại chỗ" in _do0.get("cau", ""))
# N20 (2.24.0): cài từ xa QUA CỬA MODEM — soát màn hình: (a) địa chỉ nội bộ có tiêu đề riêng, không lẫn với "chưa có cửa"; (b) hộp tài khoản modem chỉ hiện khi app
# thật sự thấy trang modem mà chưa thấy cam; (c) chưa bấm "Mở cổng" thì không gọi lệnh thêm luật; (d) sai mật khẩu modem không tự thử lại.
# (Đi trọn đường trên modem giả có bộ NAT thật: tools/thu_tuxa_modem.py.)
_md = _kt_src[_kt_src.index("    private fun nhapModemTuXa("):_kt_src.index("    /** Xác nhận ĐÚNG thiết bị rồi mới tới bước nhập tài khoản")]
_do_full = _kt_src[_kt_src.index("    private fun doTuXa("):_kt_src.index("    // 2.24.0 — CÀI TỪ XA QUA CỬA MODEM")]
print("   MÀN MODEM:", re.findall(r'setTitle\((?:if \([^)]*\) )?"([^"$]+)', _md), "· nút:", re.findall(r'set(?:Positive|Neutral|Negative)Button\("([^"]+)"', _md))
kt("N20a: nhập địa chỉ nội bộ → hộp có tiêu đề riêng 'Đây là địa chỉ nội bộ' (không dùng chung tiêu đề 'Chưa có cửa vào')", '"Đây là địa chỉ nội bộ"' in _do_full and 'optString("dung") == "noi_bo"' in _do_full)
kt("N20b: hộp 'Nhập tài khoản modem' chỉ mở khi lõi báo co_modem (thấy trang modem, chưa thấy cam) — điểm đã có cửa tới cam không bị hỏi mật khẩu modem",
   'if (j.optBoolean("co_modem"))' in _do_full and _do_full.count("nhapModemTuXa(") == 1)
kt("N20c: lệnh thêm luật (tx_modem_mo) chỉ được gọi trong nút 'Mở cổng' sau khi người dùng tick / nhập IP cam; bước vào modem chỉ đọc",
   _md.count('"tx_modem_mo"') == 1 and _md.index('"tx_modem_mo"') > _md.index('setPositiveButton("Mở cổng")') and _md.index('"tx_modem_vao"') < _md.index("private fun chonMayTuXa("))
kt("N20d: sai mật khẩu modem → app không tự thử lại; chỉ thử lại khi người dùng bấm 'Nhập lại tài khoản modem', và có nút 'Dừng'",
   _md.count('"tx_modem_vao"') == 1 and "Nhập lại tài khoản modem" in _md and 'setNegativeButton("Dừng")' in _md)
_nb = _j.loads(__import__("subprocess").run([sys.executable, "-c", "import os,sys;os.environ.pop('CAMLINK_THU_NOI_BO',None);sys.path.insert(0,%r);import camlink_core as K;print(K.tx_do('10.10.26.2',None))" % os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python")], capture_output=True, text=True).stdout.strip().splitlines()[-1])
print("   NHẬP 10.10.26.2 →", _nb.get("cau"))
kt("N20e: đúng địa chỉ anh Huan nhập (10.10.26.2) → một câu 'địa chỉ nội bộ' + cách làm tiếp, không có chữ 'modem chưa mở cổng'", _nb.get("dung") == "noi_bo" and "chưa mở cổng" not in _nb.get("cau", ""))
_cc = _kt_src[_kt_src.index("    private fun chonCamTuXa("):_kt_src.index("    private fun nhapTaiKhoanTuXa(")]
kt("N20f: nút 'Mở thêm cam qua modem' chỉ hiện khi điểm vừa có cam vừa có trang modem (mo_them) — điểm không có trang modem không hiện nút thừa",
   'if (j.optBoolean("mo_them")) hop.setNeutralButton("Mở thêm cam qua modem")' in _cc)
kt("N20g: modem đang khoá / không đủ quyền → hộp báo chỉ có nút 'Dừng', không mời thử lại ngay (thử lại chỉ làm khoá lâu hơn)",
   'vi == "sai_pass_modem" || vi == "thieu" || vi == "noi_khac" || vi == "khong_vao"' in _md and '"khoa"' not in _md)
# N22 (2.26.0): màn Cam AI — soát màn hình (đọc nguồn Kotlin + lõi), không cần thiết bị.
_kdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/java/vn/vinalite/camlink")
_ai = open(os.path.join(_kdir, "CamAiActivity.kt"), encoding="utf-8").read()
_vv = open(os.path.join(_kdir, "VungView.kt"), encoding="utf-8").read()
_gs = open(os.path.join(_kdir, "GiamSatActivity.kt"), encoding="utf-8").read()
_pyai = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python/camlink_ai.py"), encoding="utf-8").read()
_mf = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/AndroidManifest.xml"), encoding="utf-8").read()
kt("N22a: nút 'Chuyển cam sang AI' ở ô cam Giám sát, mở CamAiActivity kèm định danh cam (ma/stt/cam) + url",
   '🤖 Chuyển cam sang AI' in _gs and 'Bật cam AI' not in _gs and "CamAiActivity::class.java" in _gs and 'putExtra("stt"' in _gs and 'putExtra("cam"' in _gs and 'putExtra("url"' in _gs)
kt("N22b: CamAiActivity khai báo trong AndroidManifest (không thì bấm là văng)", ".CamAiActivity" in _mf)
_sv, _da = (open(os.path.join(_kdir, f), encoding="utf-8").read() for f in ("ServerAiActivity.kt", "CamAiDuAnActivity.kt"))
# 2.30.0 (anh Huan duyệt 15/12): màn cài đặt theo VIỆC thay cho lọc người/xe + độ nhạy + ô số điện thoại Zalo chưa gửi được
kt("N22c: màn đủ 5 bước — cam nhìn gì, việc cần canh, vẽ lên hình, giờ canh, ai canh + báo tới đâu",
   all(x in _ai for x in ("1. Cam này nhìn gì?", "2. Việc cần canh", "3. Vẽ lên hình cam", "4. Canh lúc nào?", "5. Ai canh, báo tới đâu?")))
kt("N22d: danh mục việc lấy từ lõi (một nguồn duy nhất cho màn trong, màn ngoài, server)", 'callAttr("ai_viec_json")' in _ai and 'callAttr("ai_viec_json")' in _gs)
kt("N22e: thiếu làn / mũi tên → báo còn thiếu gì, KHÔNG lưu", 'optJSONArray("thieu")' in _ai and _ai.index('"Còn thiếu"') < _ai.index('callAttr("ai_luu_json", ma, stt, cam, r'))
kt("N22f: không hứa thứ chưa có — hết ô chọn Động vật, hết ô số điện thoại Zalo/SMS; Zalo ghi rõ chưa có", "dong_vat" not in _ai and "Số điện thoại" not in _ai and "Zalo, SMS: chưa có" in _sv)
kt("N22g: chưa nối server thì nói thẳng 'chỉ canh khi đang mở xem', ở cả màn cài lẫn màn xem cam", "chỉ canh khi đang mở xem" in _ai and "Chỉ canh khi mở xem" in _gs and "Server canh 24/7" in _gs)
kt("N22h: mở lại màn NẠP đúng việc + làn + vùng + vạch đã lưu", 'callAttr("ai_doc_json"' in _ai and "vung.nap(" in _ai and "fun nap(" in _vv)
kt("N22i: nút đổi chiều vạch chỉ hiện khi vẽ vạch; nút xong làn chỉ hiện khi đang vẽ làn", 'if (vung.cheDo == "vach") View.VISIBLE else View.GONE' in _ai and "vung.dangDo()" in _ai)
kt("N22j: đưa cam lên server phải xác nhận chủ cam cho phép — cả từng cam lẫn cả dự án, không tick sẵn", "Chủ cam đã cho phép" in _ai and "Chủ cam đã cho phép" in _da and 'lên server", false)' in _da)
kt("N22k: cả dự án — tick sẵn mọi cam, thiếu chỗ thì khoá nút và nói bỏ bớt cam hoặc nâng server", 'Cam ${c.optInt("so")}", true)' in _da and "bỏ bớt cam hoặc nâng server" in _da and "t == 0" in _da)
kt("N22o: 3 màn / dịch vụ mới khai báo trong manifest; có lối vào từ lưới Giám sát", all(x in _mf for x in (".CamAiDuAnActivity", ".ServerAiActivity", ".CanhServerJob")) and "CamAiDuAnActivity::class.java" in _gs and "ServerAiActivity::class.java" in _gs)
kt("N22l: nút cam AI nói theo SỰ THẬT (2.29.0): 'AI đang nhìn' chỉ khi vừa có khung hình qua model, không thì 'AI chưa có hình' — hết chữ 'ĐANG BẬT' (chỉ là đã lưu cài đặt)",
   'callAttr("ai_doc_json"' in _gs and "AI đang nhìn · sửa" in _gs and "AI chưa có hình · sửa" in _gs and "ĐANG BẬT" not in _gs and "🤖 AI" in _gs)
kt("N22m: bật/tắt xong quay về Giám sát tự vẽ lại điểm để nhãn cập nhật ngay (không phải thoát vào lại)",
   "override fun onResume" in _gs and "daRoiMan" in _gs and "moDiem(p)" in _gs)
kt("N22n (anh Huan 16/12: 'bật thì ở ngoài mà tắt phải vào trong'): nút về cam thường nằm ngoài, màn trong không còn nút tắt",
   "📷 Cam thường" in _gs and '"tat_du_an_json"' in _gs and '"ve_ai_json"' in _gs and "Tắt cam AI" not in _ai)

_cb = open(os.path.join(_kdir, "CanhBaoActivity.kt"), encoding="utf-8").read()
kt("N23a: màn Cảnh báo đọc nhật ký thật (ai_log_doc_json) + khai báo trong manifest",
   'callAttr("ai_log_doc_json"' in _cb and ".CanhBaoActivity" in _mf)
kt("N23b: có lối vào 'Cảnh báo cam AI' từ lưới Giám sát",
   "CanhBaoActivity::class.java" in _gs and "Cảnh báo cam AI" in _gs)
kt("N23c: chưa có cảnh báo thì nói rõ cách để có (bật cam AI), không để màn trống khó hiểu",
   "Chưa có cảnh báo" in _cb and "Chuyển một cam sang AI" in _cb)

# N24 (2.27.0): chặn trùng hàm vòng đời Kotlin (CI nhánh không biên dịch Kotlin — lỗi 2.26.2 đụng onPause/onResume lọt tới main)
import glob as _glob, re as _re
_voi_doi = ("onCreate", "onResume", "onPause", "onStop", "onStart", "onDestroy", "onRestart", "onBackPressed")
_trung = []
for _f in _glob.glob(os.path.join(_kdir, "*.kt")):
    _src = open(_f, encoding="utf-8").read()
    _ten = _re.findall(r"override fun (\w+)\(", _src)
    for _n in set(_ten):
        if _n in _voi_doi and _ten.count(_n) > 1:
            _trung.append(os.path.basename(_f) + ":" + _n)
kt(f"N24: không có Activity nào khai báo trùng một hàm vòng đời (đụng = không biên dịch) — {_trung}", not _trung)

# N25 (2.28.0): con mắt — model on-device + vòng chạy + thông báo (đọc nguồn, chưa thử trên máy thật)
_nd = open(os.path.join(_kdir, "NhanDang.kt"), encoding="utf-8").read()
_tb = open(os.path.join(_kdir, "ThongBaoAI.kt"), encoding="utf-8").read()
_gradle = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/build.gradle.kts"), encoding="utf-8").read()
_ci = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.github/workflows/build.yml"), encoding="utf-8").read()
kt("N25a: cầu model dùng ObjectDetector (TFLite), đọc model từ assets, lỗi/không có model → trả [] (không văng)",
   "ObjectDetector" in _nd and "camlink_nhandang.tflite" in _nd and 'return "[]"' in _nd)
kt("N25b: gradle có thư viện TFLite + không nén .tflite; CI tải model lúc build",
   "tensorflow-lite-task-vision" in _gradle and 'noCompress += "tflite"' in _gradle and "camlink_nhandang.tflite" in _ci and "exit 1" in _ci)
kt("N25c: Giám sát có vòng chạy AI cho cam đã bật (chụp khung → model → động cơ luật)",
   "aiTick" in _gs and "NhanDang.nhan" in _gs and 'callAttr("ai_khung_ve_json"' in _gs and "aiMotCam" in _gs)
kt("N25d: chỉ chạy AI cho cam ĐÃ bật + có hình; rời điểm/màn thì DỪNG vòng (không chạy nền tốn pin ngoài ý)",
   "if (aiBat && c.optString(\"live\").isNotEmpty()) aiCam.add" in _gs and "ui.removeCallbacks(aiTick)" in _gs)
kt("N25e: có cảnh báo → bắn thông báo kênh app (miễn phí), bấm vào mở màn Cảnh báo",
   "ThongBaoAI.bao" in _gs and "NotificationChannel" in _tb and "CanhBaoActivity" in _tb)
kt("N25f: xin quyền thông báo (Android 13+) khi bắt đầu chạy AI", "POST_NOTIFICATIONS" in _gs and "xinQuyenThongBao" in _gs)
kt("N25g: ô cam hiện dòng trạng thái AI realtime — câu từ lõi + số lần quét/giây đo thật; không có hình thì nêu lý do",
   "aiTT" in _gs and 'optString("cau")' in _gs and "lần/giây" in _gs and "lyDoChuaCoHinh" in _gs)

# N26 (2.29.0): AI lấy hình từ video ĐANG PHÁT + vẽ lên video
_bp = open(os.path.join(_kdir, "BoPhat.kt"), encoding="utf-8").read()
_lv_f = os.path.join(_kdir, "LopVeAI.kt")
_lv = open(_lv_f, encoding="utf-8").read() if os.path.exists(_lv_f) else ""
kt("N26a: AI lấy khung từ video đang phát (TextureView), KHÔNG mở thêm kết nối tới cam mỗi nhịp như 2.28.1",
   "fun khungHinh(" in _bp and "TextureView" in _bp and "boPhat.khungHinh(" in _gs and "chupAnh(" not in _gs and "takeSnapshot" not in _bp)
kt("N26b: lớp vẽ nằm TRÊN video, không chắn chạm (chạm đổi HD/nhẹ vẫn ăn), vẽ theo đúng ô hình thật của video",
   "class LopVeAI" in _lv and "LopVeAI(" in _gs and "oHinh" in _lv and "isClickable = false" in _lv)
kt("N26c: hình cũ quá 3 giây thì bỏ khung đối tượng (không vẽ hộp xe đã đi lên hình mới)", "CU_QUA_MS = 3000L" in _lv)
kt("N26d: model lỗi thì NÓI là lỗi, không giả thành 'không thấy ai'", "var loi" in _nd and "NhanDang.loi" in _gs)
kt("N26e: một lúc chỉ một khung đang xử lý (không dồn việc làm nóng máy)", "aiBan" in _gs)
kt("N26f (LỖI ảnh anh Huan 15/12: mục 1 trống, không chọn được kiểu cam): danh mục mở không được thì NÓI ra, không nuốt lỗi", "Chưa mở được danh mục việc" in _ai and "catch (_: Exception) {}" not in _ai)
kt("N26g: mở lại màn thì việc đã tick, giờ phải SÁNG đúng cái đã lưu → đọc cấu hình trước khi dựng nút",
   _ai.index("; docDaLuu()") < _ai.index("1. Cam này nhìn gì?"))
kt("N26h: màn cài đặt nhận ảnh vừa lấy từ video đang xem; không hứa lửa/khói",
   'putExtra("anh"' in _gs and 'getStringExtra("anh")' in _ai and "Lửa/khói" not in _ai)
kt("N26i: cảnh báo kèm ảnh (có khung vẽ) và màn Cảnh báo hiện ảnh đó", 'callAttr("ai_gan_anh"' in _gs and 'optString("anh")' in _cb)

# N27 (2.29.1): khung chạy cùng xe — quét liên tục, vẽ theo màn hình
kt("N27a: quét xong là quét tiếp ngay (nhịp 100 mili giây), không chờ nhịp 500 cứng như 2.29.0", "NHIP_QUET = 100L" in _gs and "aiNhanh" in _gs)
kt("N27b (2.32.0): hình và khung bám đi cùng nhau — lớp vẽ chiếu đúng khung hình đã quét, không đoán theo đồng hồ; đang tải xong thì trả lại chữ TRỰC TIẾP",
   "DongBo()" in _lv and "drawBitmap(a.bmp" in _lv and "a.lop.dat(k, soHinh)" in _gs and "val luc = phim / 1000.0" in _gs and "chuTruocTai" in open(os.path.join(_kdir, "BoPhat.kt"), encoding="utf-8").read())
kt("N27c: rời điểm / rời màn thì vòng quét nhanh cũng dừng", _gs.count("ui.removeCallbacks(aiTick)") == _gs.count("ui.removeCallbacks(aiTick); ui.removeCallbacks(aiNhanh)") >= 4 and "if (!dangMoMan" in _gs)

kt("N27d: app cắt đúng ô quét của vùng canh trước khi đưa vào model; ảnh lưu kèm cảnh báo vẫn là cả khung hình",
   'callAttr("ai_o_quet_json"' in _gs and "Bitmap.createBitmap(bmp" in _gs and "NhanDang.nhanManh(this, anhQuet" in _gs and "luuAnhCanhBao(a, bmp" in _gs)

kt("N27e: máy yếu (quét một lần lâu hơn 150 mili giây) thì nghỉ giữa hai lần quét, không để AI chiếm hết máy làm giật video", "fun nghi(" in _gs and "nghi(cho, System.currentTimeMillis() - chup)" in _gs)

kt("N27g: trên hình đang chiếu không có xe thì không vẽ khung xám (phim 15/12: xe đã đi mà khung còn đứng đó); đo mất dấu ở thu_ai_dinh D3", 'theoHinh == null && (muc == "xam" ||' in _lv)
kt("N27g2: mắt giả của bài thử không lọt vào bản phát hành", "nhanManhThat" not in open(os.path.join(_kdir, "NhanDang.kt"), encoding="utf-8").read() and "mat_gia" not in open(os.path.join(_kdir, "../../../../../../../.github/workflows/build.yml"), encoding="utf-8").read())
kt("N27f: nhiều đối tượng sát nhau thì nhãn không đè lên nhau (dời lên, hết chỗ thì bỏ nhãn, giữ khung)", "RectF.intersects" in _lv and "daCoNhan" in _lv)

kt("N28 (LỖI rớt giả — đo 15/12: video chạy mà bộ đếm giờ của trình phát đứng ở 0 → app tự ngắt ở giây 15): chỉ coi là đứng hình khi SỐ KHUNG ĐÃ CHIẾU cũng không tăng",
   "displayedPictures" in _bp and "hinh != hinhCu" in _bp and "Hình đứng im" in _bp)

# N29 (2.30.0): màn ngoài khớp màn trong
kt("N29a: dải đen hai bên không vào model, vùng vẽ không lấn ra dải đen (ảnh 16:16 ngày 15/12)", "OAnh.tinh(" in _bp and "Bitmap.createBitmap(a.bmp, a.o.left" in _bp)
kt("N29b: màn xem cam vẽ từng làn + mũi tên; đối tượng đúng luật không dán chữ che hình", 'optJSONArray("lan")' in _lv and "muiTen(" in _lv and 'optString("nhan").isEmpty()' in _lv)
kt("N29c: cam đang trên server thì hỏi trước khi về cam thường; không rút được thì báo lỗi, không báo đã tắt", "Server sẽ thôi canh cam này" in _gs and "Chưa về cam thường được" in _gs)
kt("N34 (anh Huan 16/12): hai nút cùng hàng, rộng bằng nhau, nút đang dùng sáng lên; hết câu doạ mất làn đã vẽ", "hangNut.addView(nutCamAi" in _gs and "hangNut.addView(nutThuong" in _gs and "đã vẽ sẽ mất" not in _ai and "đã vẽ sẽ mất" not in _da)
kt("N29e (đo điện thoại ảo 15/12: cắt 2 mảnh mất 2–5 giây/lần): máy yếu thì tự về 1 mảnh và NÓI ra", "a.cham >= 5" in _gs and "máy yếu nên quét gọn" in _gs)
kt("N29f: bấm thông báo của dự án nào mở đúng dự án đó, kể cả khi đang mở màn Cảnh báo của dự án khác", 'setAction("canhbao.$ma")' in open(os.path.join(_kdir, "ThongBaoAI.kt"), encoding="utf-8").read())
kt("N29d: ngắt máy khỏi server thì nói rõ server vẫn canh tiếp", "Server vẫn canh các cam đang có" in _sv)

kt("N30 (ảnh TT24 15/12: quét tụt còn 3–4 lần/giây): lần quét tới 250 mili giây thì quét tiếp ngay, không nghỉ thêm nửa thời gian", "if (mat <= 250) (nhip - mat).coerceAtLeast(5)" in _gs)
kt("N31: hai mảnh ảnh quét SONG SONG khi máy đo thấy nhanh hơn; không nhanh hơn thì quét lần lượt", "fun chonCach(" in _nd and "invokeAll" in _nd and "availableProcessors()" in _nd)

kt("N32: đang đo xem quét kiểu nào nhanh hơn thì chưa được kết luận 'máy yếu'", "NhanDang.dangDo()" in _gs and "fun dangDo()" in _nd)

# N33 (2.31.0, anh Huan 15/12 21:52: "khi chọn bất kỳ một cam nào thì phóng full màn hình cam đó, có nút thoát hoặc nút back")
_xl = open(os.path.join(_kdir, "XemLiveActivity.kt"), encoding="utf-8").read()
_lu = _gs[_gs.index("private fun veLuoi"):_gs.index("private fun moDiem")]; _md = _gs[_gs.index("private fun moDiem"):_gs.index("CHẨN ĐOÁN THEO")]
kt("N33a: chạm cam ở lưới hoặc ở màn điểm đều phóng kín màn hình; cam không có hình thì chỉ mở điểm", "moDiem(p, khoa(p, c))" in _lu and "phongTo(" in _md and 'optString("live").isNotEmpty()' in _lu)
kt("N33b: có nút Thoát nhìn thấy được, và nút Back của máy thoát phóng to TRƯỚC, không nhảy thẳng ra lưới", "✕ Thoát" in _gs and _gs.index("if (full != null) thoatFull()") < _gs.index("else if (dangMo != null) veLuoi()"))
kt("N33c: phóng ngay tại chỗ, không nhấc ô video đi (nhấc là video tắt, phải tải lại)", "removeView(x.boc" not in _gs and "boPhat.kin(x.khung" in _gs)
kt("N33d: đang phóng to thì cam khác nghỉ, AI dồn cho cam đang xem; thoát ra thì các cam kia phát lại", "boPhat.tat(q.khung)" in _gs and "it.khung === full" in _gs and "phatLai" in _gs)
kt("N33e: chuyển app rồi quay lại vẫn ở cam đang phóng to", "moDiem(p, f)" in _gs)
kt("N33f: đổi nét / nhẹ vẫn còn, nay là nút trong màn phóng to (trước là chạm hình)", "xemHd" in _gs and "chạm để xem HD" not in _gs and "Nét HD" in _gs)
kt("N33g: cam mở từ Sơ đồ, Kiểm tra từ xa, mã QR cũng kín màn hình và có nút Thoát", "KinMan.bat(this)" in _xl and "✕ Thoát" in _xl)
import re as _re2
for _t in ("GiamSatActivity", "XemLiveActivity"):
    _k = _re2.search(r'<activity android:name="\.' + _t + r'".*?>', _mf, _re2.S).group(0)
    kt(f"N33h: xoay màn không dựng lại {_t} (dựng lại là mất video đang xem)", all(x in _k for x in ("orientation", "screenSize", "smallestScreenSize", "screenLayout")))

# N35 (25/12, anh Huan — lỗi hộp xác nhận in "Điểm 51" thay số ghim "Điểm 12"): Giám sát KHÔNG được in số nội bộ $stt ra màn cho người dùng
kt("N35 (số nội bộ không lọt ra màn Giám sát): dùng soHien/soH, không in 'Điểm $stt' trong hộp/Toast → tránh tưởng thao tác nhầm điểm",
   "Điểm $stt" not in _gs and "điểm $stt" not in _gs and "fun soH(" in _gs)
# N36 (25/12, anh Huan — luồng Xóa khung an toàn): xóa xong báo đã cập nhật + kiểm lại; xóa nhầm cho thêm lại
kt("N36a: xóa khung xong hiện Toast xác nhận 'Đã cập nhật · đã kiểm lại' kèm số cam mới", "✔ Đã cập nhật · đã kiểm lại điểm" in _gs)
_core_py = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python/camlink_core.py"), encoding="utf-8").read()
kt("N36b: có hành động khôi phục them_lai_cam (thêm lại cam khi xóa nhầm) trong lõi", '"them_lai_cam"' in _core_py and "khôi phục sau khi xóa nhầm" in _core_py)
kt("N36c: có hành động xoa_khung (xóa khung cam bất kỳ) trong lõi", '"xoa_khung"' in _core_py)
# N37 (25/12, anh Huan — điểm 42/43: hình cam 42 nhảy sang khung 43): bộ phát khoá player + watchdog theo KHUNG, không theo URL
kt("N37 (hai khung cùng URL không cướp luồng nhau): BoPhat khoá dang/canh theo FrameLayout, không theo String (url)",
   "dang = HashMap<FrameLayout, MediaPlayer>" in _bp and "canh = HashMap<FrameLayout, Runnable>" in _bp
   and "dang = HashMap<String" not in _bp and "fun dungKhung(khung: FrameLayout)" in _bp)

# N41 (26/12, anh Huan: tt-duongso7kcn là điểm đã bỏ mà vẫn nằm trong báo cáo): nút "Điểm đã bỏ / dời" ở thẻ điểm màn Kiểm tra + mục khôi phục
_tx = open(os.path.join(_kdir, "TuXaActivity.kt"), encoding="utf-8").read()
kt("N41a: thẻ điểm có nút 'Điểm đã bỏ / dời', bấm là HỎI xác nhận (số ghim + tên + tên miền) rồi mới gọi lõi", "Điểm đã bỏ / dời" in _tx and 0 < _tx.find("private fun boDiem(") and _tx[_tx.find("private fun boDiem("):][:1500].find("AlertDialog.Builder") < _tx[_tx.find("private fun boDiem("):][:1500].find('callAttr("bo_diem"'))
_bd = _tx[_tx.find("private fun boDiem("):][:1500]
kt("N41b: hộp xác nhận dùng số ghim, nói rõ không xoá dữ liệu và khôi phục được", "soHien(p)" in _bd and "Điểm $stt" not in _bd and "khôi phục" in _bd.lower())
kt("N41c: đầu bảng có mục 'Điểm đã bỏ' để xem và khôi phục (chỉ hiện khi có)", '"ds_diem_da_bo"' in _tx and '"khoi_phuc_diem"' in _tx)
kt("N41d: bỏ / khôi phục xong màn hình nạp lại bảng và tổng ngay", _tx.count("napLaiBang(") >= 3)

# N40 (25/12 21:47, anh Huan: chọn đúng tên miền của điểm 43 thì app doạ "đã cài ở một điểm… điểm kia mất tên miền", lại in "điểm 42" là số nội bộ)
_mn = open(os.path.join(_kdir, "MainActivity.kt"), encoding="utf-8").read()
_tm = _mn[_mn.find("private fun tatCaTenMien("):]; _tm = _tm[:_tm.find("\n    }\n") + 6]
kt("N40a: hộp chọn tên miền không in số nội bộ của điểm ($stt / $giu) ra chữ cho người dùng", "điểm $stt" not in _tm and "điểm $giu" not in _tm and "Điểm $stt" not in _tm)
kt("N40b: tên miền đang chạy mà CHƯA gắn điểm nào → nói đúng (thường là cam của chính điểm này), không doạ 'điểm kia mất tên miền'", "điểm kia mất tên miền" not in _tm and "chưa gắn cho điểm nào" in _tm)
_lh = _mn[_mn.find("private fun ganRoiLayHinh("):][:900]
kt("N40c: có lối gắn rồi chỉ lấy hình, không bắt cài lại cam — và hình phải vào lịch sử cho Giám sát (tuxa_kiem_diem), có nhật ký", "chỉ lấy hình" in _tm and "ganRoiLayHinh(ma, stt" in _tm and '"tuxa_kiem_diem", ma, stt, nhatKy' in _lh)

# N39 (25/12 19:31, anh Huan: bấm Xóa khung → OK → khung vẫn đứng nguyên): bấm xong khung phải mất NGAY, có hộp tiến trình nghe lõi nói, không bấm chồng
_gs = open(os.path.join(_kdir, "GiamSatActivity.kt"), encoding="utf-8").read()
_hd = _gs[_gs.find("private fun hanhDong(p: JSONObject, c: JSONObject, id: String)"):][:4200]
kt("N39a: xóa khung → dựng lại điểm NGAY với cam đó đã bỏ, trước khi gọi lõi kiểm lại", 0 < _hd.find("moDiem(boCam(p, c))") < _hd.find('callAttr("tuxa_hanh_dong"'))
kt("N39b: không truyền null cho nhật ký — có hộp tiến trình hiện từng dòng lõi nói", '"tuxa_hanh_dong", ma, stt, c.optInt("so"), c.optInt("http"), id, kq.toString(), null)' not in _gs and "NkHd" in _hd and "hop.setMessage" in _hd)
kt("N39c: đang chạy thì không nhận lần bấm thứ hai", "if (dangHd) return" in _hd and _hd.count("dangHd = false") >= 2)
kt("N39d: lõi lỗi thì trả khung về như cũ và báo lỗi", _hd.find("moDiem(p)") > _hd.find("catch (e: Exception)") > 0)

# N38 (25/12, anh Huan: đang kiểm tra từ xa mà rời app thì mất lượt): lượt quét có dịch vụ nền + không quét chồng + màn đã đóng thì không đụng giao diện
_qn = open(os.path.join(_kdir, "QuetNen.kt"), encoding="utf-8").read()
_tx = open(os.path.join(_kdir, "TuXaActivity.kt"), encoding="utf-8").read()
_kiem = _tx[_tx.find("private fun kiem(nhanh: Boolean = true"):][:4200]
kt("N38a: bắt đầu quét là bật dịch vụ nền, kết thúc (kể cả lỗi) là tắt — gọi trong finally", "QuetNen.batDau(this, ma, tenDuAn)" in _kiem and _kiem.find("QuetNen.xong(") > _kiem.find("} finally {") > 0)
kt("N38b: đang có lượt quét nền thì không quét chồng, chờ rồi hiện kết quả đã lưu", "if (QuetNen.dangChay) { choQuetNen(); return }" in _kiem and 'callAttr("tuxa_gan_nhat", ma)' in _tx[_tx.find("private fun choQuetNen("):][:900])
kt("N38c: màn đã đóng thì phần hiện kết quả không chạy (không văng app)", _kiem.count("if (isFinishing || isDestroyed) return@post") == 2)
kt("N38d: dịch vụ khai báo trong manifest, chạy foreground + giữ máy thức, tự nhả khi xong", 'android:name=".QuetService"' in _mf and "startForeground(11" in _qn and "PARTIAL_WAKE_LOCK" in _qn and "it.release()" in _qn)
kt("N38e: quét xong lúc người dùng không nhìn màn thì báo một dòng; đang nhìn thì không báo thừa", "QuetNen.xong(this, tenDuAn, tomQuet, !dangHien)" in _kiem and "if (!bao) return" in _qn)

# N34 (18/12, anh Huan): cài THỦ CÔNG thì hỏi số cam của điểm rồi mới chạy; cài TỰ ĐỘNG không hỏi (app tự quét đếm)
_m34 = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/java/vn/vinalite/camlink/MainActivity.kt"), encoding="utf-8").read()
_hoi = _m34[_m34.find("private fun hoiSoCam("):][:1600] if "private fun hoiSoCam(" in _m34 else ""
print("   HỘP HỎI SỐ CAM:", re.findall(r'setTitle\("([^"]+)', _hoi), "· các dòng:", re.findall(r'"(\$\{?[^"]*cam[^"]*)"', _hoi))
kt("N34a: bấm BẮT ĐẦU CÀI ở màn xác nhận → hỏi 'Điểm này mấy cam?' rồi mới chạy", 'setPositiveButton("ĐÚNG, BẮT ĐẦU CÀI") { _, _ -> hoiSoCam(ma, stt, ten) }' in _m34 and "Điểm này mấy cam?" in _hoi)
kt("N34b: chọn số → ghi số vừa nhập vào lõi TRƯỚC khi chạy lượt cài; lõi từ chối thì báo, không chạy", _hoi.find('"dat_so_cam_nhap"') > 0 and _hoi.find('"dat_so_cam_nhap"') < _hoi.find("chayDiem(ma, stt, ten") and "Toast" in _hoi)
kt("N34c: cài tự động (theo GPS) không hỏi số cam", "hoiSoCam" not in _m34[_m34.find("Tự cài: $ten") - 400:_m34.find("Tự cài: $ten") + 400] and _m34.count("hoiSoCam(") == 2)
kt("N34d: hộp hỏi chỉ một chạm (danh sách 1…tối đa, dòng đang ghi được đánh dấu), bấm ra ngoài = không cài", "setItems(" in _hoi and "đang ghi" in _hoi and "setNegativeButton" in _hoi)

# N42 (30/12, anh Huan chốt 7 tiêu chí cài qua đầu ghi, điểm không Internet): đi qua các màn của dự án "một địa điểm" ở cả hai chế độ
import camlink_diadiem as _D
_dd = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/java/vn/vinalite/camlink/DiaDiemActivity.kt"), encoding="utf-8").read()
_tb42 = {"modem": {"ip": "192.168.1.1", "dhcp": [2, 150]}, "sau_dau_ghi": 0,
         "dau_ghi": [{"id": "dg", "ip": "192.168.1.64", "http": 80, "rtsp": 554, "hang": "hik", "model": "DS-7616", "kenh_tong": 16, "kenh_dung": 0, "kenh_cua": {}}],
         "cam": [{"id": f"c{i}", "ip": f"192.168.1.{110 + i}", "http": 80, "rtsp": 554, "hang": "hik", "trang_thai": "ok"} for i in range(3)]}
class _T42:
    khong_modem = False
    def quet_gia(self):
        return json.loads(json.dumps(_tb42))
_D._TRINH = _T42()
_ma_a = _D.dd_tao("N42 có modem", "B", "mk", 3)
_pa_a = json.loads(_D.dd_quet(_ma_a, "192.168.1.50", "192.168.1.1", None))
_ma_b = _D.dd_tao("N42 không modem", "B", "mk", 3)
_D._TRINH.khong_modem = True
_pa_b = json.loads(_D.dd_quet(_ma_b, "192.168.1.50", "", None))
_D._TRINH = None
print("   MÀN PHƯƠNG ÁN (có modem):", [d[0] + ": " + d[1] for d in _pa_a["dong"]])
print("   MÀN PHƯƠNG ÁN (không modem):", [d[0] + ": " + d[1] for d in _pa_b["dong"]])
kt("N42a: điểm có modem — màn Phương án vẫn đúng 4 dòng như trước (Khách xem, IP tĩnh, Tên miền, Mở trên modem 3 cổng)",
   [d[0] for d in _pa_a["dong"]] == ["Khách xem", "IP tĩnh", "Tên miền", "Mở trên modem"] and _pa_a["dong"][3][1] == "3 cổng" and not _pa_a.get("noi_bo"))
kt("N42b: điện thoại không có cổng mạng → app tự lập phương án nội bộ: không dòng Tên miền / Mở trên modem, có dòng nói rõ không ra Internet",
   _pa_b.get("noi_bo") is True and [d[0] for d in _pa_b["dong"]] == ["Khách xem", "IP tĩnh", "Ra Internet"])
kt("N42c: không có cổng mạng không còn chặn quét / cài (chỉ chặn khi điện thoại chưa vào mạng nào)", "gw.isEmpty()) { manDung" not in _dd[_dd.find("private fun batDauQuet("):_dd.find("private fun manDung(")] and _dd.count('if (may.isEmpty()) { manDung("wifi"') >= 3)
_pa42 = _dd[_dd.find("private fun manPhuongAn("):_dd.find("private fun datNoiBo(")]
kt("N42d: nút 'không ra Internet' chỉ hiện khi phương án CHƯA là nội bộ; đã nội bộ thì chỉ hiện lối quay lại khi máy thấy có cổng mạng",
   'if (!pa.optBoolean("noi_bo")) khung.addView(nut("Điểm này không ra Internet' in _pa42 and 'else if (mangWifi().second.isNotEmpty())' in _pa42)
_kq42 = _dd[_dd.find("private fun manKetQua("):_dd.find("private fun moGiamSat(")]
kt("N42e: kết quả nội bộ không hiện cảnh báo 'Kiểm từ ngoài', không hiện nút mở lại cổng modem / hồ sơ cổng ngoài",
   'if (noiBo) khung.addView(chu("Điểm không ra Internet' in _kq42 and "if (!noiBo) {" in _kq42 and _kq42.find("if (!noiBo) {") < _kq42.find("moLaiCong()"))
kt("N42f: có nút xuất danh sách kênh · IP · model · số seri, gọi đúng hàm lõi và gửi file Excel", "guiDanhSach()" in _kq42 and 'guiTep("dd_danh_sach"' in _dd and "callAttr(ham, ma)" in _dd and "spreadsheetml.sheet" in _dd)
_md42 = _dd[_dd.find("private fun manDung("):_dd.find("private fun oSo(")]
kt("N42g: màn dừng WiFi / modem có lối 'điểm này không có modem' (chỉ khi điện thoại đã vào một mạng)", "if (mangWifi().first.isNotEmpty()) khung.addView(nut(\"Điểm này không có modem" in _md42 and "datNoiBo(true)" in _md42)

# ---- N43 (2.42.0): theo dõi biển số — nút phải dẫn tới màn thật, màn gọi đúng hàm lõi có thật, không in mã nội bộ
_bs = open(os.path.join(_kdir, "BienSoActivity.kt"), encoding="utf-8").read()
_mf = open(os.path.join(_kdir, "../../../../AndroidManifest.xml"), encoding="utf-8").read()
import camlink_aiserver as _R43
kt("N43a: màn Server canh cam có nút 'Theo dõi biển số' mở đúng màn, màn đã khai báo trong app", 'u.nut("🚘 Theo dõi biển số") { startActivity(Intent(this, BienSoActivity::class.java)) }' in _sv and 'android:name=".BienSoActivity"' in _mf)
_goi43 = re.findall(r'u\.goi\("camlink_aiserver", "(\w+)"', _bs)
kt("N43b: mọi hàm lõi màn biển số gọi đều có thật: " + ", ".join(sorted(set(_goi43))), set(_goi43) == {"bien_json", "bien_them_json", "bien_xoa_json", "bien_lo_trinh_json"} and all(callable(getattr(_R43, h, None)) for h in _goi43))
kt("N43c: chưa nối server / server bản cũ thì nói rõ việc cần làm, KHÔNG hiện ô nhập biển", _bs.find('if (!r.optBoolean("noi"))') < _bs.find('if (!r.optBoolean("co_may_doc"))') < _bs.find('u.oNhap("Biển số') and _bs[:_bs.find('u.oNhap("Biển số')].count("return") >= 3)
kt("N43d: bỏ theo dõi phải hỏi lại; hiện biển in đẹp (hien), không hiện chuỗi nội bộ", "Thôi theo dõi biển $hien?" in _bs and 'h.addView(u.chu(hien, 18f, true))' in _bs and "$bien" not in _bs)
kt("N43e: màn Server canh cam hiện tình trạng đọc biển của từng cam (đọc được / biển quá nhỏ / nhoè)", 'c.optJSONObject("bien")?.let' in _sv)

# N43f (2.42.1): anh Huan mở màn Server lúc CHƯA nối → không thấy "Theo dõi biển số" ở đâu. Màn chưa nối phải nói mục đó nằm sau bước nối.
_cn = _sv[_sv.find("private fun chuaNoi()"):_sv.find("private fun daNoi(")]
kt("N43f: màn chưa nối server ghi rõ nối xong mới có mục Theo dõi biển số (không đặt nút bấm vào chỗ chưa dùng được)", "Theo dõi biển số" in _cn and "Nối xong" in _cn and "BienSoActivity" not in _cn)

print(f"\n✓ đi thử như người dùng: {dat}/{dat} đạt")
