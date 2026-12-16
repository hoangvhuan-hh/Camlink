# Đo trên phim quay màn hình điện thoại ảo: khung (viền trắng xám) có chạy cùng xe (vạch hồng giữa xe) không.
import subprocess, sys
import numpy as np
from PIL import Image
phim, kq = sys.argv[1:3]; ten = sys.argv[3] if len(sys.argv) > 3 else "deu"
p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", phim], capture_output=True, text=True).stdout.strip().split(",")
W, H = int(p[0]), int(p[1])
d = subprocess.run(["ffmpeg", "-v", "error", "-i", phim, "-vf", "fps=30", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
k = np.frombuffer(d, np.uint8).reshape(-1, H, W, 3)
tren, duoi = int(H * .12), int(H * .36)
ket = []; anh = []
for i, f in enumerate(k):
    v = f[tren:duoi].astype(int)
    hong = (v[..., 0] > 170) & (v[..., 2] > 170) & (v[..., 1] < 110); ch = hong.sum(0)
    # nét xám của khung có thể nằm lệch nửa điểm ảnh nên nhạt đi: so với cột cách 3 điểm ở PHÍA NGOÀI, sáng hơn nền và gần như không màu
    sang = v.sum(2) / 3; nhat = v.max(2) - v.min(2) < 34; ng = np.minimum(np.roll(sang, 3, 1), np.roll(sang, -3, 1))
    xam = nhat & (sang > 105) & (sang - ng > 30)
    # cạnh đứng của khung: cột có đoạn xám LIỀN dài nhất
    dai = np.zeros(W, int); chay = np.zeros(W, int)
    for r in xam: chay = (chay + 1) * r; dai = np.maximum(dai, chay)
    c = np.where(dai > W * .065)[0]; x = None if ch.max() < W * .023 else float((np.arange(W) * ch).sum() / ch.sum())
    ket.append((i / 30, x, (c.min() + c.max()) / 2 if len(c) and c.max() - c.min() > W * .075 else None, c.max() - c.min() if len(c) else 0))
co = [r for r in ket if r[1] is not None and r[2] is not None and W * .25 < r[1] < W * .75]
for t in np.linspace(0, len(co) - 1, 6).astype(int) if len(co) > 6 else []: anh.append(Image.fromarray(k[int(round(co[t][0] * 30))][tren - 30:duoi + 60]))
if anh:
    o = Image.new("RGB", (anh[0].width * 3, anh[0].height * 2))
    for i, a in enumerate(anh): o.paste(a, ((i % 3) * a.width, (i // 3) * a.height))
    o.save(f"{kq}/7_xe_chay_6_khung{'_khung' if ten == 'khung' else ''}.png")
thay = [r for r in ket if r[1] is not None and W * .25 < r[1] < W * .75]
if not co: sys.exit(f"ĐO TRƯỢT ({ten}): không thấy khung trong phim")
rong = np.median([r[3] for r in co]); lech = [(r[2] - r[1]) / rong for r in co]
doi = [abs(b[2] - a[2]) / rong for a, b in zip(co, co[1:]) if b[0] - a[0] < .04]; xe = [abs(b[1] - a[1]) / rong for a, b in zip(co, co[1:]) if b[0] - a[0] < .04]
s = f"ĐO TRƯỢT ({ten}): {np.mean(np.abs(lech) <= .25):.0%} số khung phim có khung nằm trên xe (lệch ≤ 25%) · {len(co)} khung phim · lệch khung–xe trung vị {np.median(np.abs(np.array(lech) - np.median(lech))):.0%}, lệch cố định {np.median(lech):+.0%} bề rộng xe · bước khung lớn nhất {max(doi):.0%} (chính video nhảy {max(xe):.0%}) · khung đứng yên {np.mean(np.array(doi) < .002):.0%} số khung phim (video đứng yên {np.mean(np.array(xe) < .002):.0%})"
print(s); open(f"{kq}/do_truot_{ten}.txt", "w").write(s)

hinh = sum(1 for a, b in zip(thay, thay[1:]) if abs(b[1] - a[1]) > 1) / (len(thay) / 30 or 1)
print(f"   xe ở giữa hình {len(thay)} khung phim, có khung bám {len(co)} ({len(co) / len(thay):.0%}) · hình đổi ~{hinh:.0f} lần/giây")
sys.exit(0 if len(co) >= 40 and len(co) >= .9 * len(thay) and np.mean(np.abs(lech) <= .25) >= .9 else 1)
