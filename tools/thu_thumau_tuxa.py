# THU MẪU ĐẦU GHI TỪ XA (2.18.1, 10/12/2026) — anh Huan không có công trình đầu ghi để đứng tại chỗ; có sẵn một đầu ghi Hik đang chạy thật xem qua tên miền.
# App đọc các trang CHỈ ĐỌC qua tên miền:cổng với tài khoản anh tự nhập TRONG APP → file zip gửi Claude.
#  X1  file zip có deviceInfo, danh sách kênh, mạng, cổng, tên miền của đầu ghi
#  X2  tuyệt đối chỉ GET (đầu ghi đang chạy thật)
#  X3  mật khẩu không nằm trong file; sai mật khẩu → báo rõ, không sinh file rỗng
#  X4  đọc thêm chi tiết từng kênh đang có (để biết dạng dữ liệu kênh thật)
import os, sys, tempfile, zipfile
os.environ["CAMLINK_THU_NOI_BO"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../app/src/main/python"))
import gialap_daughi as GD
import camlink_core as K

G = tempfile.mkdtemp(prefix="camlink_mau_tuxa_"); K.khoi_tao(G)
hong = []
def kt(t, dk, them=""):
    print(("✓ " if dk else "✖ TRƯỢT: ") + t + (f" — {them}" if them and not dk else ""))
    if not dk:
        hong.append(t)

g = GD.q2_16p(); g.pw = "MatKhau@DauGhi9"; g.cho_ghi = True; g.bat()
nk = []
zp = K.thu_mau_tu_xa("127.0.0.1", g.port, "admin", "MatKhau@DauGhi9", nk.append)
ten = zipfile.ZipFile(zp).namelist() if zp else []
noi = "".join(zipfile.ZipFile(zp).read(n).decode("utf-8", "ignore") for n in ten) if zp else ""
kt("X1: có deviceInfo + danh sách kênh + mạng + tên miền", "<DeviceInfo" in noi and "<InputProxyChannelList" in noi and "<IPAddress" in noi and "<DDNS" in noi, str(ten)[:300])
kt("X2: chỉ GET", g.goi and all(m == "GET" for m, _ in g.goi), str({m for m, _ in g.goi}))
kt("X3: không lộ mật khẩu", "MatKhau@DauGhi9" not in noi and os.path.basename(zp).startswith("camlink_mau_tuxa_"), os.path.basename(zp or ""))
kt("X4: có chi tiết từng kênh", any("channels_1." in n or "channels-1" in n or n.endswith("InputProxy_channels_1.txt") for n in ten), str([n for n in ten if "channels" in n])[:300])
nk.clear()
zp2 = K.thu_mau_tu_xa("127.0.0.1", g.port, "admin", "SAI", nk.append)
kt("X3: sai mật khẩu → không ra file, báo rõ", not zp2 and any("mật khẩu" in s for s in nk), str(nk))
g.tat()
if hong:
    print(f"HỎNG {len(hong)} mục"); sys.exit(1)
print("✓ Thu mẫu đầu ghi từ xa: đạt")
