# Luồng Xóa khung an toàn (anh Huan 25/12): xóa cam "file ghi dư" → MẤT khung đó + khóa số;
# nếu XÓA NHẦM (cam thực ra trả lời) → app phát hiện + cho THÊM LẠI, không mất luôn.
import os, sys, json, shutil, time
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../app/src/main/python'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gialap_onvif as S, camlink_tuxa as T, camlink_core as K

G = os.path.join(__import__("tempfile").gettempdir(), "camlink_thu", "xoakhung"); shutil.rmtree(G, True); os.makedirs(G + "/ketqua")
K.khoi_tao(G)
cd = {"cam_user": "admin", "cam_pw": "Abc@12345"}
dat = 0
def kt(ten, dk):
    global dat
    assert dk, "HỎNG: " + ten
    dat += 1; print("✓", ten)

def cam(ip, h, r):
    c = S.Cam(ip, isapi=False, stt=1); c.http, c.rtsp = h, r; c.gw, c.dns = "192.168.1.1", "8.8.8.8"
    c.model = "OR-IPC-B4"; c.mac = "78:CE:A5:%02X:%02X:%02X" % (int(ip.split(".")[3]), h // 256, h % 256); S.bat(c); return c

# Điểm hiển thị "12" (so_lm), khóa nội bộ stt="4". File ghi 2 cam; cam 1 (8080) LÊN, cam 2 (8081) KHÔNG phục vụ → không trả lời.
ma = "pl"; stt = "4"
cam("127.0.4.4", 8080, 554)
diem = {"4": {"ten": "Ngã ba", "domain": "pl4.ddns.net", "so": 2, "bs": 0, "u": "", "p": "", "so_lm": "12"}}
da = {"ten": "PL", "diem": diem}
K._ghi_du_an(ma, da)

def kiem():
    return T.kiem_du_an(G, K._doc_du_an(ma), ma, cd, log=lambda s: None, chi_diem=[stt], tu_sua=False)

r = kiem(); p = r["diem"][0]
c8081 = next((c for c in p["cam"] if c["http"] == 8081), None)
kt("X1: trước khi xóa — điểm có 2 khung cam (cam 2 port 8081 'không trả lời')", len(p["cam"]) == 2 and c8081 is not None)
kt("X1: cam 2 chưa từng thấy → có nút 'Thực tế KHÔNG có cam này (file ghi dư)'",
   any(h.get("id") == "khong_co_cam" for h in (c8081.get("hanh_dong") or [])))

# ---- XÓA: xác nhận không có cam 2 (file ghi dư)
moi = json.loads(K.tuxa_hanh_dong(ma, stt, 2, 8081, "khong_co_cam", json.dumps(r, ensure_ascii=False), None))
d_sau = K._doc_du_an(ma)["diem"][stt]
kt("X2 (mất khung): sau khi xóa, điểm chỉ còn 1 khung cam — khung cam 2 BIẾN MẤT khỏi dữ liệu màn hình",
   len(moi["cam"]) == 1 and all(c["http"] != 8081 for c in moi["cam"]))
kt("X2 (khóa số): số cam người dùng chốt = 1 (không tự nâng lại)", T.so_chot(d_sau) == 1 and T.nguoi_chot_so(d_sau))
kt("X2 (nhớ đã xóa port nào): để còn phát hiện xóa nhầm về sau", 8081 in [int(x) for x in (d_sau.get("da_xoa_port") or [])])

# ---- KHÓA GIỮ QUA SCAN: cam 2 vẫn im → quét lại vẫn 1 khung, tổng không nhảy
r2 = kiem(); p2 = r2["diem"][0]
kt("X3 (khóa giữ qua scan): quét lại vẫn 1 khung, tổng đứng yên", len(p2["cam"]) == 1 and p2["tong"] in ("ĐẠT", "1/1 cam đạt"))

# ---- XÓA NHẦM: thực ra cam 2 CÓ, giờ nó trả lời (bật cam ở 8081)
cam("127.0.4.4", 8081, 5541)
time.sleep(0.3)
r3 = kiem(); p3 = r3["diem"][0]
c_phat = next((c for c in p3["cam"] if c["http"] == 8081), None)
kt("X4 (phát hiện xóa nhầm): cam port đã-xóa nay TRẢ LỜI → app nêu rõ 'có thể xóa nhầm', không gom thành 'cam lạ' chung",
   c_phat is not None and "xóa nhầm" in (c_phat.get("nguyen_nhan", "") + str(c_phat.get("viec", ""))).lower())
kt("X4 (cho thêm lại): cam đó có nút '✚ Thêm lại cam này' để khôi phục",
   any(h.get("id") == "them_lai_cam" for h in (c_phat.get("hanh_dong") or [])))

# ---- THÊM LẠI: khôi phục cam đã xóa nhầm
moi2 = json.loads(K.tuxa_hanh_dong(ma, stt, 2, 8081, "them_lai_cam", json.dumps(r3, ensure_ascii=False), None))
d2 = K._doc_du_an(ma)["diem"][stt]
kt("X5 (khôi phục): thêm lại xong số chốt = 2, port 8081 không còn trong danh sách đã-xóa",
   T.so_chot(d2) == 2 and 8081 not in [int(x) for x in (d2.get("da_xoa_port") or [])])
kt("X5 (cam về đủ): điểm nay 2 khung, cam 8081 được tính là cam của điểm",
   len(moi2["cam"]) == 2 and any(c["http"] == 8081 for c in moi2["cam"]))

# ================= XÓA KHUNG CAM ĐANG LÊN (anh Huan 25/12: cho xóa khung cam bất kỳ) =================
# Điểm có 2 cam ĐỀU đang lên; người dùng xóa khung cam 2 (vd cam này thực ra của điểm bên cạnh).
stt2 = "6"
cam("127.0.4.6", 8080, 554); cam("127.0.4.6", 8081, 5541)
diem2 = {"6": {"ten": "Ngã tư", "domain": "pl6.ddns.net", "so": 2, "bs": 0, "u": "", "p": "", "so_lm": "20"}}
da2 = {"ten": "PL6", "diem": diem2}
ma2 = "pl6"; K._ghi_du_an(ma2, da2)
def kiem2():
    return T.kiem_du_an(G, K._doc_du_an(ma2), ma2, cd, log=lambda s: None, chi_diem=[stt2], tu_sua=False)
rb = kiem2(); pb = rb["diem"][0]
kt("Y1: trước khi xóa — 2 khung cam đều LÊN (ĐẠT 2/2)", len(pb["cam"]) == 2 and all(c["muc"] == "xanh" for c in pb["cam"]))

mb = json.loads(K.tuxa_hanh_dong(ma2, stt2, 2, 8081, "xoa_khung", json.dumps(rb, ensure_ascii=False), None))
db = K._doc_du_an(ma2)["diem"][stt2]
kt("Y2: xóa khung cam đang lên → số chốt hạ còn 1, nhớ port đã xóa 8081", T.so_chot(db) == 1 and 8081 in [int(x) for x in (db.get("da_xoa_port") or [])])

rb2 = kiem2(); pb2 = rb2["diem"][0]
cp = next((c for c in pb2["cam"] if c["http"] == 8081), None)
kt("Y3: cam vừa xóa VẪN trả lời → hiện 'có thể xóa nhầm' + nút Thêm lại, KHÔNG tính vào số đạt của điểm",
   cp is not None and any(h.get("id") == "them_lai_cam" for h in (cp.get("hanh_dong") or [])) and cp["muc"] != "xanh")
kt("Y3: điểm nay tính 1 cam (cam đã xóa không bị cộng lại sau lưng)", pb2["tong"] in ("ĐẠT", "1/1 cam đạt") or pb2["cam"][0]["http"] == 8080)

S.tat_het()
print(f"KẾT QUẢ: {dat} mục đạt — thu_xoakhung")

# ================= ĐIỂM 42 TT12 THẬT (25/12 19:31, anh Huan: bấm Xóa khung → OK → khung vẫn đứng nguyên) =================
# File/LiteMark ghi 1 cam, nhưng sổ cấp IP lúc cài còn giữ 2 cam → app dựng 2 khung, cam 2 (8081) không trả lời.
stt3 = "8"; ma3 = "pl8"
cam("127.0.4.8", 8080, 554)
da3 = {"ten": "PL8", "diem": {"8": {"ten": "TT12", "domain": "pl8.ddns.net", "so": 1, "bs": 0, "u": "", "p": "", "so_lm": "42"}},
       "cap_ip": {"8": {"78:CE:A5:00:00:01": {"so": 0, "ip": "192.168.1.200"}, "78:CE:A5:00:00:02": {"so": 1, "ip": "192.168.1.201"}}}}
K._ghi_du_an(ma3, da3)
def kiem3():
    return T.kiem_du_an(G, K._doc_du_an(ma3), ma3, cd, log=lambda s: None, chi_diem=[stt3], tu_sua=False)
r = kiem3(); p = r["diem"][0]
kt("Z1: tái hiện — file 1 cam + sổ cấp IP 2 cam → 2 khung, cam 2 không trả lời", len(p["cam"]) == 2 and p["cam"][1]["http"] == 8081)
nk = []
moi = json.loads(K.tuxa_hanh_dong(ma3, stt3, 2, 8081, "xoa_khung", json.dumps(r, ensure_ascii=False), nk.append))
kt("Z2: xóa khung cam 2 → còn đúng 1 khung (8080)", [c["http"] for c in moi["cam"]] == [8080])
kt("Z3: quét lại vẫn 1 khung (sổ cấp IP không kéo số lên lại)", len(kiem3()["diem"][0]["cam"]) == 1)
kt("Z4: lõi có nói ra từng bước cho màn hình hiện (ghi hồ sơ → đang kiểm lại → kết quả)", len(nk) >= 3 and any("kiểm lại" in s for s in nk))

# ---- 25/12 19:58 (anh Huan: "điểm 42 xóa thì không mất khung thừa, lại mất view điểm 43 kế đó")
# Màn hình mở lại (lưới Giám sát) đọc từ LỊCH SỬ: xóa khung xong lịch sử phải mang kết quả mới của điểm đó, và KHÔNG đụng điểm bên cạnh.
da3 = K._doc_du_an(ma3)
da3["diem"]["9"] = {"ten": "TT13", "domain": "", "so": 2, "bs": 0, "u": "", "p": "", "so_lm": "43"}      # điểm kế bên, hồ sơ không có tên miền (như file 17:49)
da3["diem"]["8"].pop("hieu_chinh", None); da3["diem"]["8"].pop("da_xoa_port", None); da3["diem"]["8"]["so"] = 1; da3["diem"]["8"].pop("so_thuc", None)
K._ghi_du_an(ma3, da3)
r = kiem3()
p43 = {"stt": "9", "ten": "TT13", "domain": "pl8.ddns.net", "muc": "xanh", "tong": "ĐẠT",
       "cam": [{"so": 1, "http": 8080, "rtsp": 554, "muc": "xanh", "live": "rtsp://gia/1"}, {"so": 2, "http": 8081, "rtsp": 5541, "muc": "xanh", "live": "rtsp://gia/2"}]}
def trong_ls(k):
    ls = T.doc_lich_su(G, ma3)
    return next((p for p in ls.get("diem", []) if str(p["stt"]) == k), None) or (ls.get("ngoai_luot") or {}).get(k)
for cho in ("diem", "ngoai_luot"):
    T.ghi_lich_su(G, ma3, {"du_an": "PL8", "luc": "25/12/2026 17:49", "diem": [r["diem"][0]] + ([p43] if cho == "diem" else []), "ngoai_luot": {} if cho == "diem" else {"9": p43}})
    d = K._doc_du_an(ma3); d["diem"]["8"].pop("hieu_chinh", None); d["diem"]["8"].pop("da_xoa_port", None); d["diem"]["8"]["so"] = 1; d["diem"]["8"].pop("so_thuc", None); K._ghi_du_an(ma3, d)
    kt(f"Z5[{cho}]: trước khi xóa lịch sử ghi điểm 42 có 2 khung", len(trong_ls("8")["cam"]) == 2)
    K.tuxa_hanh_dong(ma3, stt3, 2, 8081, "xoa_khung", json.dumps(r, ensure_ascii=False), None)
    kt(f"Z5[{cho}]: xóa xong, LỊCH SỬ (thứ lưới Giám sát đọc khi mở lại) ghi điểm 42 còn 1 khung", len((trong_ls("8") or {}).get("cam") or []) == 1)
    kt(f"Z6[{cho}]: điểm 43 kế bên còn nguyên trong lịch sử, đủ 2 cam, link xem không đổi", [c["live"] for c in (trong_ls("9") or {}).get("cam") or []] == ["rtsp://gia/1", "rtsp://gia/2"])
kt("Z6: hồ sơ điểm 43 trong file dự án không bị đụng", K._doc_du_an(ma3)["diem"]["9"] == da3["diem"]["9"])

# ---- 25/12 21:44 (anh Huan: 43 vẫn chưa lên sau 2.39.1): bấm Kiểm tra từ xa là lịch sử ghi lại và LÀM RƠI kết quả cũ của điểm không được quét
# (điểm 43 không có tên miền trong hồ sơ nên không bao giờ được quét) → hình đã cài mất. Quét xong phải mang theo kết quả cũ của mọi điểm không quét.
for che_do, nhanh in (("mặc định", True), ("đầy đủ", False)):
    T.ghi_lich_su(G, ma3, {"du_an": "PL8", "luc": "25/12/2026 17:49", "diem": [], "ngoai_luot": {"9": p43}})
    K.tuxa_kiem(ma3, None, nhanh, None)
    kt(f"Z7[{che_do}]: Kiểm tra từ xa xong, kết quả cũ của điểm 43 (không quét) vẫn còn đủ 2 cam", len((trong_ls("9") or {}).get("cam") or []) == 2)
    kt(f"Z7[{che_do}]: điểm vừa quét (42) có kết quả mới trong lịch sử", trong_ls("8") is not None)
T.ghi_lich_su(G, ma3, {"du_an": "PL8", "luc": "x", "diem": [p43], "ngoai_luot": {}})
K.tuxa_kiem(ma3, None, True, None)
kt("Z7: điểm 43 đang nằm trong bảng lượt trước cũng không bị rơi khi lượt này không quét nó", len((trong_ls("9") or {}).get("cam") or []) == 2)
kq8 = json.loads(K.tuxa_kiem(ma3, None, False, None))
K.tuxa_sua_diem(ma3, json.dumps(kq8, ensure_ascii=False), stt3, None)
kt("Z8: bấm Sửa điểm 42 từ màn Kiểm tra (màn hình gửi cả bảng về lõi) cũng không làm rơi điểm 43", len((trong_ls("9") or {}).get("cam") or []) == 2)
T.ghi_lich_su(G, ma3, {"du_an": "PL8", "luc": "x", "diem": [], "ngoai_luot": {"9": p43}})
T.kiem_du_an(G, K._doc_du_an(ma3), ma3, cd, log=lambda s: None, tu_sua=False)      # quét cả dự án, KHÔNG có danh sách "không chọn quét"
kt("Z9: quét không kèm danh sách chọn điểm cũng giữ kết quả cũ của điểm 43", len((trong_ls("9") or {}).get("cam") or []) == 2)

# ---- 25/12 21:47–22:01 (anh Huan: tên miền thật của điểm 43 đang sống mà app chưa gắn; "muốn add lại phải vào modem?") — KHÔNG:
# gắn tên miền chỉ ghi vào hồ sơ app, rồi lấy hình qua Internet; không đăng nhập modem, không đổi gì trên cam.
d = K._doc_du_an(ma3); d["diem"]["9"]["domain"] = ""; K._ghi_du_an(ma3, d)
T.ghi_lich_su(G, ma3, {"du_an": "PL8", "luc": "x", "diem": [], "ngoai_luot": {}})
cam("127.0.4.2", 8080, 554); cam("127.0.4.2", 8081, 5541); time.sleep(0.3)
K.luu_cai_dat("admin", "Abc@12345", "", "")
kt("Z10: gắn tay tên miền đang sống cho điểm chưa có tên miền → nhận", K.dat_ten_mien_tay(ma3, "9", "pl2.ddns.net") == "")
p9 = json.loads(K.tuxa_kiem_diem(ma3, "9", None))
kt("Z10: lấy hình qua tên miền xong, điểm 43 có 2 cam lên kèm link xem", sum(1 for c in p9["cam"] if c["muc"] == "xanh" and c.get("live")) == 2)
kt("Z10: và nằm trong lịch sử (thứ lưới Giám sát đọc) — mở Giám sát là thấy", sum(1 for c in (trong_ls("9") or {}).get("cam") or [] if c.get("live")) == 2)
