"""Biển số xe (2.42.0) — phần lõi thuần, dùng chung cho server canh cam và app.

Model chỉ làm một việc: đưa ra "chữ đọc được + độ chắc + bề rộng biển" cho từng khung hình. Mọi quyết định còn lại nằm ở đây:
 · thứ không đủ to / không đủ chắc / không đúng dạng biển Việt Nam thì BỎ, không đoán;
 · một lần đọc chưa là gì — phải đọc giống nhau 2 lần trong 3 giây;
 · chỉ biển trong danh sách theo dõi mới sinh tin; biển người ngoài không lưu lại ở đâu quá 3 giây.
"""
import datetime
import re

RONG_IT_NHAT = 60       # điểm ảnh bề ngang biển; mẫu thật 30/12: biển 40 điểm ảnh đọc sai, từ 45 trở lên đọc đúng
TIN_IT_NHAT = 0.85
CUA_SO = 3.0            # giây: hai lần đọc giống nhau phải nằm trong khoảng này
LAP_LAI = 60.0          # giây: cùng một biển trên cùng một cam không báo lại
NHO_TT = 600.0          # giây: tình trạng đọc biển tính trên 10 phút gần nhất
_DANG = re.compile(r"\d{2}[A-Z][A-Z0-9]?\d{4,5}")


def chuan(s):
    return re.sub(r"[^A-Z0-9]", "", str(s or "").upper().replace("Đ", "D"))


def hop_le(s):
    """Đúng dạng biển dân sự Việt Nam: 2 số tỉnh + sê-ri (1–2 ký tự) + 4–5 số."""
    return bool(_DANG.fullmatch(s or ""))


def hien(s):
    s = chuan(s)
    if not hop_le(s):
        return s
    n = 4 if (s[3].isalpha() or len(s) == 9) else 3
    so = s[n:]
    return f"{s[:n]}-{so[:3]}.{so[3:]}" if len(so) == 5 else f"{s[:n]}-{so}"


def loi_bien(s):
    c = chuan(s)
    if not c:
        return "Chưa nhập biển số."
    if not (5 <= len(c) <= 10 and any(x.isdigit() for x in c)):
        return f"Biển số “{s}” chưa đúng: cần 5–10 chữ và số, ví dụ 59U1-161.24 hoặc 30A-339.18."
    return ""


def _lech_mot(a, b):
    if abs(len(a) - len(b)) > 1 or a == b:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    if len(a) > len(b):
        a, b = b, a
    return any(b[:i] + b[i + 1:] == a for i in range(len(b)))


def so_khop(chu, ds):
    """→ ("trung" | "gan", biển trong danh sách) hoặc None."""
    ds = [chuan(x) for x in ds]
    if chu in ds:
        return ("trung", chu)
    for b in ds:
        if _lech_mot(chu, b):
            return ("gan", b)
    return None


class TheoDoi:
    """Sổ đọc biển của MỘT cam."""

    def __init__(self, ds):
        self.ds = sorted({chuan(x) for x in ds if chuan(x)})
        self.thay = {}          # chữ → các mốc vừa đọc (chỉ giữ CUA_SO giây)
        self.bao = {}           # biển theo dõi → (lúc báo, loại)
        self.so = []            # (lúc, "ok" | "nho" | "nhoe", bề rộng)

    def dang_nho(self):
        return sorted(self.thay)

    def nhan(self, ds_doc, luc):
        self.thay = {k: [t for t in v if luc - t <= CUA_SO] for k, v in self.thay.items()}
        self.thay = {k: v for k, v in self.thay.items() if v}
        self.so = [x for x in self.so if luc - x[0] <= NHO_TT][-200:]
        ra = []
        for d in ds_doc:
            chu, rong = chuan(d.get("chu")), float(d.get("rong") or 0)
            if rong < RONG_IT_NHAT:
                self.so.append((luc, "nho", rong))
                continue
            if float(d.get("tin") or 0) < TIN_IT_NHAT or not (hop_le(chu) or chu in self.ds):
                self.so.append((luc, "nhoe", rong))
                continue
            self.so.append((luc, "ok", rong))
            moc = self.thay.setdefault(chu, [])
            moc.append(luc)
            k = so_khop(chu, self.ds) if len(moc) >= 2 else None
            if not k:
                continue
            cu = self.bao.get(k[1])
            if cu and luc - cu[0] < LAP_LAI and not (k[0] == "trung" and cu[1] == "gan"):
                continue
            self.bao[k[1]] = (luc, k[0])
            ra.append({"loai": k[0], "bien": k[1], "doc": chu, "luc": luc, "tin": float(d.get("tin") or 0), "rong": int(rong), "hop": d.get("hop")})
        return ra

    def xe_nho(self, luc, rong_bien):
        """Thấy xe nhưng nhỏ tới mức biển chắc chắn dưới ngưỡng: ghi nhận để nói với người dùng, khỏi tốn công đem đi đọc."""
        self.so.append((luc, "nho", rong_bien))

    def tinh_trang(self, luc):
        so = [x for x in self.so if luc - x[0] <= NHO_TT]
        if not so:
            return {"ma": "chua_thay", "chu": "Chưa thấy biển số nào trong 10 phút qua"}
        ok = sum(x[1] == "ok" for x in so)
        if ok:
            return {"ma": "doc_duoc", "chu": f"Đang đọc được biển số ({ok} lần trong 10 phút qua)"}
        nho = sorted(x[2] for x in so if x[1] == "nho")
        if len(nho) * 2 >= len(so):
            return {"ma": "bien_nho", "chu": f"Biển quá nhỏ: đang thấy khoảng {int(nho[len(nho) // 2])} điểm ảnh, cần từ {RONG_IT_NHAT} — cam xa hoặc góc rộng"}
        return {"ma": "nhoe", "chu": "Thấy biển nhưng quá nhoè / khuất để đọc chắc"}


def soan_tin(sk, cam, diem, ban_do="", ghi_chu=""):
    gio = datetime.datetime.fromtimestamp(sk["luc"]).strftime("%H:%M:%S %d/%m")
    if sk["loai"] == "trung":
        dau = f"🚨 XE ĐANG THEO DÕI {hien(sk['bien'])}"
    else:
        dau = f"❓ GẦN GIỐNG biển đang theo dõi {hien(sk['bien'])} — cần người xem ảnh\nCam đọc ra: {hien(sk['doc'])}"
    return "\n".join(x for x in (dau, f"📝 {ghi_chu}" if ghi_chu else "", f"📍 {diem} · {cam}", f"🕒 {gio}", ban_do) if x)


def lo_trinh(nhat_ky, bien):
    b = chuan(bien)
    return sorted((x for x in nhat_ky if x.get("bien") == b), key=lambda x: x["luc"])
