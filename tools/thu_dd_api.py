# ĐI TRỌN ĐƯỜNG NHƯ NGƯỜI DÙNG — dự án một địa điểm qua đúng các hàm màn hình gọi (dd_*): tạo → quét → phương án → cài → kết quả → giám sát.
#  A1  tạo dự án: file nằm ở <GOC>/diadiem/, KHÔNG sinh file nào trong <GOC>/duan/ (loại A không bị chồng dữ liệu)
#  A2  quét xong → màn Phương án có tiêu đề "Tìm thấy 15/16 cam", 4 dòng tóm tắt, danh sách việc app tự làm
#  A3  cài: sai mật khẩu modem → kết quả dung = "modem" + câu hỏi; nhập lại (dd_dat) → chạy trọn, 15/15
#  A4  nhật ký có dòng TIEN_DO để màn hình vẽ %
#  A5  dữ liệu Giám sát: 15 kênh, link video theo kênh đầu ghi Hik (/Streaming/Channels/k01), không có kênh thừa
#  A6  mật khẩu không nằm trong JSON trả cho màn Phương án / Kết quả
#  A7  danh sách dự án: có tên + "15/15 cam lên"
import os, sys, json, tempfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import camlink_core as K, camlink_diadiem as D
import thu_cai_dd as TC      # mạng giả TrinhGia + dung_15 (chạy luôn bài điều phối khi nạp)

G = tempfile.mkdtemp(prefix="camlink_dd_api_"); K.khoi_tao(G)
hong = []
def kt(t, dk, them=""):
    print(("✓ " if dk else "✖ TRƯỢT: ") + t + (f" — {them}" if them and not dk else ""))
    if not dk:
        hong.append(t)

t, tb = TC.dung_15()
t.quet_gia = lambda: tb
t.ngu = lambda s: None
D._TRINH = t
ma = D.dd_tao("Xưởng cơ khí Bình Dương", "B", "mk_cam", 16, "xuong.ddns.net", "u", "bi_mat_ddns")
kt("A1: file dự án ở diadiem/, không có gì trong duan/", os.path.exists(os.path.join(G, "diadiem", ma + ".json"))
   and not [f for f in os.listdir(K._thu_muc_du_an())] if os.path.isdir(K._thu_muc_du_an()) else True, ma)
pa = json.loads(D.dd_quet(ma))
kt("A2: tiêu đề + 4 dòng + việc tự làm", pa["tieu_de"] == "Tìm thấy 15/16 cam" and len(pa["dong"]) == 4 and any("Kích hoạt" in x[0] for x in pa["tu_lam"])
   and any("vòng 2" in x[0] for x in pa["tu_lam"]), str(pa)[:300])
nk = []
r = json.loads(D.dd_cai(ma, "", "", nk.append))
kt("A3: chưa có mật khẩu modem → dừng 'modem' + câu hỏi", r["dung"] == "modem" and "modem" in r["cau"].lower(), str(r))
D.dd_dat(ma, "modem_pw", "mk_modem"); D.dd_dat(ma, "mk_them", "mk_rieng")
nk.clear()
r = json.loads(D.dd_cai(ma, "", "", nk.append))
kt("A3: nhập lại → chạy trọn 15/15", r["dung"] is None and r["len_hinh"] == 15 and r["tong"] == 15 and r["chua_duoc"] == 0, str(r))
kt("A4: có dòng TIEN_DO cho thanh %", any(s.startswith("TIEN_DO 100|") for s in nk) and any(s.startswith("TIEN_DO 15|") for s in nk))
gs = json.loads(D.dd_giam_sat(ma))
cams = [c for p in gs["diem"] for c in p["cam"]]
kt("A5: Giám sát 15 kênh, link theo kênh đầu ghi", len(cams) == 15 and cams[13]["live"].endswith(":554/Streaming/Channels/1401") and "xuong.ddns.net" in cams[0]["live"]
   and all(c["muc"] == "xanh" for c in cams), str(cams[13]) if len(cams) > 13 else str(len(cams)))
lo = D.dd_phuong_an(ma) + D.dd_ket_qua(ma) + D.dd_ds()
kt("A6: không lộ mật khẩu ra màn Phương án / Kết quả / danh sách", not any(x in lo for x in ("mk_cam", "mk_modem", "bi_mat_ddns", "mk_rieng")))
ds = json.loads(D.dd_ds())
kt("A7: danh sách dự án", len(ds) == 1 and ds[0]["ten"] == "Xưởng cơ khí Bình Dương" and ds[0]["tom_tat"] == "15/15 cam lên" and ds[0]["loai"] == "B", str(ds))
D._TRINH = None
if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Một địa điểm — đi trọn đường qua hàm màn hình: đạt")
