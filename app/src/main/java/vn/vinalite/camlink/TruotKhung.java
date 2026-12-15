package vn.vinalite.camlink;

import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;

/**
 * Cho khung bám TRƯỢT cùng xe giữa hai lần quét (2.29.1). Java thuần, không dính Android → bài thử tools/thu_ai_muot.py chạy đúng mã này.
 * Model cần ~0,1 giây để quét một khung, lúc có kết quả thì xe đã đi tiếp: khung hiện ra = chỗ model thấy + vận tốc × thời gian đã trôi từ lúc CHỤP.
 * Kết quả mới lệch với chỗ đang vẽ thì trả dần độ lệch trong ~0,1 giây, không giật. Toạ độ 0..1, giờ tính bằng mili giây.
 */
public class TruotKhung {
    static final long DOAN_TOI_DA = 700;      // mất dấu thì chỉ đoán tiếp chừng này rồi đứng lại
    static final float TRA_LECH = 110f;       // mili giây để trả ~63% độ lệch

    private static class Vet {
        long chup, den;
        final float[] goc = new float[4], lech = new float[4];
        float vx, vy;

        void dich(long luc, float[] ra) {
            float dt = Math.max(0, Math.min(luc - chup, DOAN_TOI_DA)) / 1000f;
            ra[0] = goc[0] + vx * dt; ra[1] = goc[1] + vy * dt; ra[2] = goc[2] + vx * dt; ra[3] = goc[3] + vy * dt;
        }

        float[] hien(long luc) {
            float[] ra = new float[4]; dich(luc, ra);
            float con = (float) Math.exp(-Math.max(0, luc - den) / TRA_LECH);
            for (int i = 0; i < 4; i++) ra[i] += lech[i] * con;
            return ra;
        }
    }

    private final HashMap<Integer, Vet> vet = new HashMap<>();
    private final HashSet<Integer> con = new HashSet<>();

    public void batDau() { con.clear(); }

    /** Một đối tượng trong kết quả quét: lucChup = lúc khung hình có nó được chụp, den = lúc kết quả tới màn hình. */
    public void dat(int id, long lucChup, float trai, float tren, float phai, float duoi, float vx, float vy, long den) {
        con.add(id);
        Vet v = vet.get(id);
        float[] dang = v == null ? null : v.hien(den);
        if (v == null) { v = new Vet(); vet.put(id, v); }
        v.chup = lucChup; v.den = den; v.vx = vx; v.vy = vy;
        v.goc[0] = trai; v.goc[1] = tren; v.goc[2] = phai; v.goc[3] = duoi;
        float[] moi = new float[4]; v.dich(den, moi);
        boolean xa = dang != null && Math.abs(dang[0] + dang[2] - moi[0] - moi[2]) / 2 > 1.5f * (phai - trai);      // lệch quá xa: nhảy hẳn, đừng kéo lê
        for (int i = 0; i < 4; i++) v.lech[i] = dang == null || xa ? 0 : dang[i] - moi[i];
    }

    /** Đối tượng không còn trong kết quả thì bỏ. */
    public void ketThuc() {
        Iterator<Integer> i = vet.keySet().iterator();
        while (i.hasNext()) if (!con.contains(i.next())) i.remove();
    }

    /** Bao nhiêu mili giây rồi chưa thấy lại đối tượng (tính từ lúc chụp khung cuối có nó). */
    public long tuoi(int id, long luc) { Vet v = vet.get(id); return v == null ? Long.MAX_VALUE : luc - v.chup; }

    /** Hộp cần vẽ lúc này [trái, trên, phải, dưới]; null = không có. */
    public float[] hop(int id, long luc) { Vet v = vet.get(id); return v == null ? null : v.hien(luc); }
}
