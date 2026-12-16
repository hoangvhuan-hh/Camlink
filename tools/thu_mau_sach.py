# 16/12/2026 — mẫu hiện trường trong kho công khai không được mang tài khoản No-IP / mật khẩu thật: chỉ nhận giá trị giả
# (tài khoản giả bắt đầu bằng "x" + chữ số hệ 16; mật khẩu cam giả bắt đầu bằng "Mau")
import glob, os, re, sys
G = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mau")
hong = []
for f in glob.glob(G + "/*"):
    s = open(f, "rb").read().decode("utf-8", "ignore")
    for ten, v in re.findall(r'"(noip_pass|noip_user|pass)": "([^"]+)"', s):
        if not (re.fullmatch(r"x[0-9a-f]+", v) if ten.startswith("noip") else v.startswith("Mau")):
            hong.append(f"{os.path.basename(f)}: {ten} (giá trị không phải hàng giả)")
    for v in re.findall(r"rtsp://[^:/\s\"]+:([^\s\"/]+?)@+[a-z0-9]", s):
        if not v.startswith("Mau"):
            hong.append(f"{os.path.basename(f)}: mật khẩu trong link rtsp")
print("\n".join(sorted(set(hong))[:10]) or "KẾT QUẢ: đạt — mẫu không chứa tài khoản thật")
sys.exit(1 if hong else 0)
