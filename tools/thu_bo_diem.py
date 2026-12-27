# 26/12/2026 — anh Huan: tt-duongso7kcn (TT50) và tt-congquandoi (TT42) là điểm ĐÃ BỎ / DỜI mà vẫn nằm trong báo cáo, bị đếm "cam không lên".
# Nút "Điểm đã bỏ / dời": điểm + tên miền của nó ra khỏi quét, tổng cam, lưới Giám sát, hồ sơ, Excel, danh sách tên miền.
# KHÔNG xoá gì: hồ sơ điểm, tên miền, kết quả kiểm cũ vẫn nằm trong file; bấm nhầm thì khôi phục lại y nguyên.
import os, sys, json, shutil, time
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../app/src/main/python'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gialap_onvif as S, camlink_tuxa as T, camlink_core as K, camlink_hoso as H, camlink_litemark as L

G = os.path.join(__import__("tempfile").gettempdir(), "camlink_thu", "bodiem"); shutil.rmtree(G, True); os.makedirs(G + "/ketqua")
K.khoi_tao(G)
K.luu_cai_dat("admin", "Abc@12345", "", "")
dat = 0
def kt(ten, dk):
    global dat
    assert dk, "HỎNG: " + ten
    dat += 1; print("✓", ten)

def cam(ip, h, r):
    c = S.Cam(ip, isapi=False, stt=1); c.http, c.rtsp = h, r; c.gw, c.dns = "192.168.1.1", "8.8.8.8"
    c.model = "OR-IPC-B4"; c.mac = "78:CE:A5:%02X:%02X:%02X" % (int(ip.split(".")[3]), h // 256, h % 256); S.bat(c); return c

# số nội bộ (2, 4) KHÁC số ghim (31, 46) — mọi chữ đưa ra phải dùng số ghim
cam("127.0.4.2", 8080, 554); cam("127.0.4.4", 8080, 554); cam("127.0.4.4", 8081, 5541); time.sleep(0.3)
ma = "bd"
da = {"ten": "BD", "diem": {"2": {"ten": "TT31", "domain": "pl2.ddns.net", "so": 1, "bs": 0, "u": "", "p": "", "so_lm": "31"},
                            "4": {"ten": "TT50", "domain": "pl4.ddns.net", "so": 2, "bs": 0, "u": "", "p": "", "so_lm": "46"}},
      "kho_ddns": [{"domain": "pl2.ddns.net", "dung": "2"}, {"domain": "pl4.ddns.net", "dung": "4"}],
      "toa_do": {"2": [10.95, 106.81], "4": [11.04, 106.82]}}
K._ghi_du_an(ma, da)
kq0 = json.loads(K.tuxa_kiem(ma, None, False, json.dumps(["2", "4"])))
tong = lambda: K.doi_chieu_kiem(ma, (K._lich_su_kiem(ma) and json.loads(K.tuxa_gan_nhat(ma))["diem"]) or [])
stt_quet = lambda kq: sorted(str(p["stt"]) for p in kq["diem"])
kt("B0: trước khi bỏ — quét cả 2 điểm, tổng kế hoạch 3 cam", stt_quet(kq0) == ["2", "4"] and tong()["tong_kh"] == 3)
truoc = json.loads(json.dumps(K._doc_du_an(ma)["diem"]["4"]))

r = K.bo_diem(ma, "4")
kt("B1: bấm 'Điểm đã bỏ / dời' → lõi nhận, câu trả lời dùng số ghim 46 + tên, không in số nội bộ", "46" in r and "TT50" in r and "điểm 4:" not in r.lower())
d4 = K._doc_du_an(ma)["diem"]["4"]
kt("B2: KHÔNG xoá gì — hồ sơ điểm còn nguyên (tên, tên miền, số cam), chỉ thêm dấu đã bỏ", d4.get("da_bo") and all(d4.get(k) == v for k, v in truoc.items()))
kt("B3: tổng cam kế hoạch giảm đúng số cam của điểm đã bỏ (3 → 1)", tong()["tong_kh"] == 1)
kt("B4: hộp chọn điểm quét không còn điểm đã bỏ", [x["stt"] for x in json.loads(K.tuxa_chon_diem(ma))] == ["2"])
kt("B5: kết quả gần nhất (màn Kiểm tra, Xuất Excel) không còn điểm đã bỏ — ngay, không chờ quét lại", stt_quet(json.loads(K.tuxa_gan_nhat(ma))) == ["2"])
kt("B5: nhưng kết quả kiểm cũ của nó vẫn nằm trong file lịch sử (để khôi phục)", "4" in (T.doc_lich_su(G, ma).get("ngoai_luot") or {}))
kt("B6: lưới Giám sát không còn điểm đã bỏ", [p["ten"] for p in json.loads(K.giam_sat_ds(ma))["diem"]] == ["TT31"])
kq1 = json.loads(K.tuxa_kiem(ma, None, False, json.dumps(["2", "4"])))
kt("B7: Kiểm tra từ xa không quét điểm đã bỏ, kể cả khi danh sách chọn cũ còn nó và cam của nó đang sống", stt_quet(kq1) == ["2"])
kq2 = json.loads(K.tuxa_kiem(ma, None, True, None))
kt("B7: lượt quét mặc định cũng không quét, và không báo nó 'không lên'", stt_quet(kq2) == ["2"] and kq2["tong_cam"] == 1)
hs = H.du_lieu(G, ma)
kt("B8: hồ sơ hệ thống camera không còn điểm đã bỏ, tổng cam 1", [x["ten"] for x in hs["diem"]] == ["TT31"] and hs["tong"]["cam"] == 1)
import openpyxl
f = K.tuxa_khao_sat(ma, json.dumps(kq2, ensure_ascii=False))
dong = [[c for c in r] for r in openpyxl.load_workbook(f).active.iter_rows(values_only=True)]
kt("B9: file Khảo sát hiệu chỉnh không còn dòng TT50 / tên miền của nó", not any("TT50" in str(r) or "pl4.ddns.net" in str(r) for r in dong) and any("TT31" in str(r) for r in dong))
f2 = T.xuat_excel(G, kq2)
dong2 = [str(r) for ws in openpyxl.load_workbook(f2) for r in ws.iter_rows(values_only=True)]
kt("B9: file Kiểm tra từ xa không còn TT50 / tên miền của nó", not any("TT50" in r or "pl4.ddns.net" in r for r in dong2))
kt("B10: danh sách tên miền để chọn cho điểm khác không còn tên miền của điểm đã bỏ", [x["domain"] for x in json.loads(K.tat_ca_ten_mien(ma, "2"))] == ["pl2.ddns.net"])
bo = json.loads(K.ds_diem_da_bo(ma))
kt("B11: mục 'Điểm đã bỏ' liệt kê đúng: số ghim 46, tên, tên miền, số cam", len(bo) == 1 and bo[0]["so_hien"] == "46" and bo[0]["ten"] == "TT50" and bo[0]["domain"] == "pl4.ddns.net" and bo[0]["so"] == 2)
da_ = K._doc_du_an(ma)      # LiteMark đồng bộ lại (ghim vẫn còn bên đó) không được tự đưa điểm đã bỏ trở lại
da_["nguon"] = "litemark"; K._ghi_du_an(ma, da_)
da_ = K._doc_du_an(ma)
L.dong_bo_an_toan(da_, [{"stt": 31, "ten": "TT31", "lat": 10.95, "lng": 106.81, "so_camera": 1}, {"stt": 46, "ten": "TT50", "lat": 11.04, "lng": 106.82, "so_camera": 2}])
K._ghi_du_an(ma, da_)
kt("B12: LiteMark đồng bộ lại (ghim còn bên đó) không tự đưa điểm đã bỏ trở lại, không sinh điểm mới", tong()["tong_kh"] == 1 and len(K._doc_du_an(ma)["diem"]) == 2 and K._doc_du_an(ma)["diem"]["4"].get("da_bo"))
kt("B12: hồ sơ dự án LiteMark cũng không tính điểm đã bỏ", [x["ten"] for x in H.du_lieu(G, ma)["diem"]] == ["TT31"])

# ---- 27/12 (anh Huan mở LiteMark: ghim 46 TT50 và ghim của tt-congquandoi vẫn báo đỏ "TÊN MIỀN CHƯA GẮN LÊN CAM" từ lượt CamLink 10:15)
# Điểm đã bỏ không còn được quét nên không nằm trong bản tin gửi LiteMark → cảnh báo cũ nằm lại mãi. Phải báo LiteMark xoá cảnh báo của ghim đó:
# ngay lúc bấm "Điểm đã bỏ" và ở mọi bản tin sau. Không gọi mạng thật: thay hàm gửi bằng hàm ghi lại.
gui = []
L._goi = lambda duong, than=None, *a, **k: (gui.append((duong, json.loads(json.dumps(than)))), {"ok": True})[1]
L.noi(ma, {"id": "ct1", "ten": "BD"})
K.khoi_phuc_diem(ma, "4"); K._LM_BO and K._LM_BO.join(10); gui.clear()
K.bo_diem(ma, "4"); K._LM_BO.join(10)
cb = [x[1] for x in gui if x[0].endswith("/canh-bao")]
kt("B15: vừa bấm 'Điểm đã bỏ' là CamLink gửi LiteMark bản tin xoá cảnh báo của ghim 46 (không chờ lượt quét sau)", len(cb) == 1 and "46" in cb[0]["diem_dat"] and all(str(x["stt"]) != "46" for x in cb[0]["diem"]))
kt("B15: ghim còn lại (31) vẫn được báo đúng trạng thái của nó, không bị đụng", "31" in cb[0]["diem_dat"] or any(str(x["stt"]) == "31" for x in cb[0]["diem"]))
gui.clear()
kq3 = json.loads(K.tuxa_kiem(ma, None, False, None))
cb = [x[1] for x in gui if x[0].endswith("/canh-bao")]
kt("B16: mọi bản tin sau lượt quét cũng mang ghim 46 trong danh sách xoá cảnh báo", cb and "46" in cb[-1]["diem_dat"] and all(str(x["stt"]) != "46" for x in cb[-1]["diem"]))
gui.clear()

r = K.khoi_phuc_diem(ma, "4"); K._LM_BO and K._LM_BO.join(10)
kt("B13: khôi phục → trả lời dùng số ghim; hồ sơ điểm y như trước khi bỏ", "46" in r and not K._doc_du_an(ma)["diem"]["4"].get("da_bo") and K._doc_du_an(ma)["diem"]["4"]["domain"] == "pl4.ddns.net")
kt("B13: tổng về 3 cam, hộp chọn quét có lại, kết quả kiểm cũ hiện lại ngay", tong()["tong_kh"] == 3 and "4" in [x["stt"] for x in json.loads(K.tuxa_chon_diem(ma))] and stt_quet(json.loads(K.tuxa_gan_nhat(ma))) == ["2", "4"])
kt("B13: tên miền của nó có lại trong danh sách, vẫn gắn đúng điểm", any(x["domain"] == "pl4.ddns.net" and x["giu"] == "4" for x in json.loads(K.tat_ca_ten_mien(ma, "2"))))
kt("B14: không còn gì trong mục 'Điểm đã bỏ'", json.loads(K.ds_diem_da_bo(ma)) == [])
print(f"KẾT QUẢ: {dat} mục đạt — thu_bo_diem")
