#!/usr/bin/env python3
# Dựng web/chinh-sach.html từ ĐÚNG câu chữ app đang hiện (camlink_core.chinh_sach) — CH Play bắt buộc có đường link công khai tới chính sách quyền riêng tư.
#   python3 tools/dung_chinh_sach.py          ghi lại file      ·      python3 tools/dung_chinh_sach.py --in   chỉ in ra
import html, os, sys
GOC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(GOC, "app/src/main/python"))


def trang():
    import camlink_core as K
    dong = K.chinh_sach().split("\n")
    than = []
    for i, d in enumerate(dong):
        d = d.strip()
        if not d:
            continue
        e = html.escape(d)
        if i == 0:
            than.append(f"<h1>{e}</h1>")
        elif d[:1].isdigit() and d[1:3] in (". ", ") "):
            than.append(f"<h2>{e}</h2>")
        else:
            than.append(f"<p>{e}</p>")
    return ("<!doctype html>\n<html lang=\"vi\"><head><meta charset=\"utf-8\">\n<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n"
            "<title>Chính sách quyền riêng tư — CamLink</title>\n"
            "<style>body{font-family:system-ui,Roboto,Arial,sans-serif;max-width:720px;margin:0 auto;padding:20px 16px 48px;line-height:1.6;color:#1b1f24}"
            "h1{font-size:22px}h2{font-size:17px;margin-top:26px}p{margin:8px 0}</style></head>\n<body>\n" + "\n".join(than) + "\n</body></html>\n")


if __name__ == "__main__":
    if "--in" in sys.argv:
        print(trang())
    else:
        with open(os.path.join(GOC, "web", "chinh-sach.html"), "w", encoding="utf-8") as fh:
            fh.write(trang())
        print("đã ghi web/chinh-sach.html")
