"""2.16.0 — KHO HỒ SƠ THIẾT BỊ (anh Huan 06/12/2026: "quy trình vẫn vậy, chỉ khác đời modem"; bán toàn cầu nên không viết tay từng hãng).
- Mỗi đời modem là MỘT MỤC DỮ LIỆU (nhận diện, mật khẩu in trên tem, trình điều khiển dùng chung). Thêm đời mới = thêm dữ liệu, KHÔNG thêm code.
- Hồ sơ tải về chỉ được là DỮ LIỆU: mục nào mang thứ giống code / trình lạ thì bỏ (luật Google Play + Apple 2.5.2 cấm tải code về chạy).
- Bản lên chợ (kênh 'cho') KHÔNG tải / nạp lõi code qua mạng; bản nội bộ giữ nguyên.
Dữ liệu thật: trang chủ modem AX3000 + trang /cgi-bin/luci "iGate - Overview - LuCI" (mẫu Tà Lài 25/11), tem iGate GW040-NSv2 & XSW050-NS (ảnh 05/12)."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "src", "main", "python"))
import camlink_core as K
K.khoi_tao(tempfile.mkdtemp(prefix="camlink_thietbi_"))
import camlink_thietbi as H
ok = 0


def kt(ten, dk, them=""):
    global ok
    if not dk:
        print("✖ TRƯỢT:", ten, them); sys.exit(1)
    ok += 1; print("✓", ten)


MAU = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mau")
trang_ax = open(os.path.join(MAU, "modem_ax3000_talai_trangchu.txt"), encoding="utf-8", errors="replace").read()
trang_luci = open(os.path.join(MAU, "modem_igate_talai_luci.txt"), encoding="utf-8", errors="replace").read()

# H1 — kho có sẵn: mọi mục hợp lệ, đủ các đời đã gặp ngoài công trình
kho = H.tat_ca("modem")
ma = {m["ma"] for m in kho}
kt("H1: kho có sẵn đủ AX3000, iGate GW040-NSv2, iGate XSW050-NS, OpenWrt/LuCI, iGate Broadcom",
   {"vnpt_ax3000", "igate_gw040_nsv2", "igate_xsw050_ns", "owrt_luci", "igate_bcm"} <= ma, ma)
kt("H1: mỗi mục chỉ là dữ liệu (chữ / danh sách / số), trình thuộc bộ trình có sẵn trong app",
   all(H.hop_le(m)[0] for m in kho) and all(m["trinh"] in H.TRINH for m in kho))

# H2 — nhận diện theo trang thật
m = H.nhan_dien("vnpt_luci", trang_ax)
kt("H2: trang thật AX3000 → hồ sơ AX3000, tên giữ 'VNPT AX3000 / iGate', mật khẩu trên tem admin/admin",
   m and m["ma"] == "vnpt_ax3000" and H.ten_hien(m) == "VNPT AX3000 / iGate" and ["admin", "admin"] in m["mat_khau_tem"], m)
m = H.nhan_dien("vnpt_luci", "<title>iGate GW040-NSv2</title><script src='login.js'></script> GPON ONT")
kt("H2: trang có chữ GW040-NSv2 → hồ sơ GW040-NSv2, tên 'VNPT AX3000 / iGate (GW040-NSv2)'",
   m and m["ma"] == "igate_gw040_nsv2" and H.ten_hien(m) == "VNPT AX3000 / iGate (GW040-NSv2)", m)
m = H.nhan_dien("owrt", trang_luci)
kt("H2: trang thật 'iGate - Overview - LuCI' → hồ sơ OpenWrt/LuCI", m and m["ma"] == "owrt_luci", m)
m = H.nhan_dien("vnpt_luci", "<script src='login.js'></script> GPON ONT đời lạ chưa có chữ nào khớp")
kt("H2: đời chưa có chữ khớp → rơi về hồ sơ chung của trình (vẫn có mật khẩu trên tem), không trả rỗng",
   m and m["trinh"] == "vnpt_luci" and m.get("chung"), m)

# H3 — THÊM ĐỜI MỚI BẰNG DỮ LIỆU, không sửa code: nạp hồ sơ tải về → app nhận ra và dùng mật khẩu tem của nó
moi = {"phien_ban": 7, "modem": [{"ma": "vnpt_xs_moi", "ten": "VNPT iGate XS9000", "dong": "VNPT AX3000 / iGate", "trinh": "vnpt_luci",
                                    "khop": ["XS9000"], "mat_khau_tem": [["admin", "Tem#9000"]], "nguon": "ảnh tem thợ gửi"}]}
bc = json.loads(K.nap_ho_so(json.dumps(moi)))
m = H.nhan_dien("vnpt_luci", "<title>iGate XS9000</title> login.js GPON ONT")
kt("H3: nạp 1 đời mới bằng dữ liệu → nhận ra ngay, dùng đúng mật khẩu trên tem của đời đó", bc.get("nhan") == 1 and m and m["ma"] == "vnpt_xs_moi"
   and m["mat_khau_tem"] == [["admin", "Tem#9000"]], (bc, m))
H.lam_moi()
kt("H3: hồ sơ đã nạp còn sau khi mở lại app (lưu vào máy)", (H.nhan_dien("vnpt_luci", "XS9000 login.js") or {}).get("ma") == "vnpt_xs_moi")

# H4 — hồ sơ tải về mang thứ giống code / trình lạ → BỎ mục đó, giữ mục sạch
ban = {"modem": [{"ma": "doc_hai", "ten": "X", "trinh": "vnpt_luci", "khop": ["X"], "mat_khau_tem": [], "chay": "import os; os.system('x')"},
                 {"ma": "trinh_la", "ten": "Y", "trinh": "python_eval", "khop": ["Y"], "mat_khau_tem": []},
                 {"ma": "sach", "ten": "Z", "trinh": "owrt", "khop": ["ZZZ-1"], "mat_khau_tem": [["root", "z"]]}]}
bc = json.loads(K.nap_ho_so(json.dumps(ban)))
kt("H4: bỏ mục có khoá lạ (giống code) và mục dùng trình không có trong app; nhận mục sạch", bc.get("nhan") == 1 and bc.get("bo") == 2
   and "doc_hai" not in {m["ma"] for m in H.tat_ca("modem")} and "sach" in {m["ma"] for m in H.tat_ca("modem")}, bc)

# H5 — hồ sơ tải về KHÔNG được ghi đè mục có sẵn trong app bằng bản cũ hơn
cu = {"phien_ban": 1, "modem": [{"ma": "vnpt_ax3000", "ten": "cũ", "trinh": "vnpt_luci", "khop": ["AX3000"], "mat_khau_tem": []}]}
K.nap_ho_so(json.dumps(cu))
kt("H5: bản tải về cũ hơn không đè hồ sơ AX3000 trong app (vẫn còn admin/admin)",
   ["admin", "admin"] in H.nhan_dien("vnpt_luci", trang_ax)["mat_khau_tem"])

# H6 — BẢN LÊN CHỢ: không tải, không nạp lõi code qua mạng (luật Google Play / Apple 2.5.2); hồ sơ dữ liệu vẫn nạp được
K.dat_kenh("cho")
j = json.loads(K.kiem_cap_nhat("http://127.0.0.1:9/khong-goi", 999))
kt("H6: kênh 'cho' → kiểm cập nhật không gọi mạng, không tải lõi, báo cập nhật qua chợ", j.get("loi_moi") is None and "chợ" in j.get("ghi_chu", ""), j)
try:
    K.nap_cap_nhat_zip(os.path.join(MAU, "modem_ax3000_talai_trangchu.txt")); bi_chan = False
except RuntimeError as e:
    bi_chan = "chợ" in str(e)
kt("H6: kênh 'cho' → nạp gói lõi .zip bị chặn, nói rõ lý do", bi_chan)
bc = json.loads(K.nap_ho_so(json.dumps({"phien_ban": 9, "modem": [{"ma": "k_cho", "ten": "K", "trinh": "owrt", "khop": ["KCHO"], "mat_khau_tem": []}]})))
kt("H6: kênh 'cho' vẫn nạp được hồ sơ thiết bị (dữ liệu)", bc.get("nhan") == 1)
K.dat_kenh("noibo")

print(f"\n✓ Kho hồ sơ thiết bị + kênh lên chợ: {ok}/{ok} đạt")
