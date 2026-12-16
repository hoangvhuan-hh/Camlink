package vn.vinalite.camlink;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;

/**
 * Hình và khung bám đi CÙNG NHAU (2.32.0). Java thuần → bài thử tools/thu_ai_dinh.py chạy đúng mã này.
 * Trước đây khung được đoán trước theo đồng hồ; hình khựng hay tới dồn là khung vọt khỏi xe (ảnh TT22 16/12).
 * Nay hình chiếu chậm một nhịp đủ để lần quét kế xong: khung hình nào đã quét thì hộp là đúng chỗ model thấy, khung hình nằm giữa hai lần quét thì lấy điểm giữa.
 * "Giờ phim" = giờ tính theo khung hình: hình đứng thì giờ phim đứng, hình tới dồn thì vẫn cách đều → vận tốc xe không bị méo.
 */
public class DongBo {
    static final int CHAM_TOI_DA = 1800;      // hình chậm thêm nhiều nhất chừng này; máy yếu hơn nữa thì đành đoán phần còn lại
    static final int CHO_THEM = 420;          // quét nhanh tới mức chờ được hai lần quét mà hình chậm thêm chưa quá chừng này
    static final double DOAN_TOI_DA = 450;    // hụt dấu: đoán tiếp tối đa (giờ phim)

    private static class Hinh { int so; long den; double phim; }
    private static class Moc { int so; double phim; float[] h, v; }
    private static class Vet { final ArrayList<Moc> moc = new ArrayList<>(); Moc ve; boolean doan; float[] lech; double lechTu; }

    private final ArrayDeque<Hinh> hinh = new ArrayDeque<>();
    private final ArrayDeque<int[]> quet = new ArrayDeque<>();      // các khung đã quét xong: [số khung]
    private final HashMap<Integer, Vet> vet = new HashMap<>();
    private final HashSet<Integer> con = new HashSet<>();
    private final ArrayDeque<Double> nhip = new ArrayDeque<>(), canCho = new ArrayDeque<>();
    private int so = -1, dangChieu = -1, dangQuet = -1;
    private int daChon = -1; private double buoc;
    private double cham = -1; private long chinh;

    /** Một khung hình mới vừa tới lúc [den] (mili giây) → số của nó. */
    public int khungMoi(long den) {
        Hinh c = hinh.peekLast(), h = new Hinh(); h.so = ++so; h.den = den; h.phim = den;
        if (c != null) {
            double d = den - c.den;
            if (d < 1000) { nhip.addLast(d); if (nhip.size() > 41) nhip.removeFirst(); }
            double[] x = new double[nhip.size()]; int i = 0; for (double q : nhip) x[i++] = q; Arrays.sort(x);
            double p = x.length < 4 ? d : x[x.length / 2], no = den - c.phim - d;      // no: giờ phim đang chậm hơn giờ thật bao nhiêu
            double b = Math.max(.7 * p, Math.min(d, 1.4 * p));
            b += Math.max(-.1 * p, Math.min(.1 * p, no));      // trả dần về giờ thật để "đỗ 60 giây" vẫn là 60 giây thật
            h.phim = den - c.phim - b > 3000 ? den : c.phim + b;
        }
        hinh.addLast(h);
        while (hinh.size() > 400) hinh.removeFirst();
        return so;
    }

    private Hinh tim(int s) { for (Hinh h : hinh) if (h.so == s) return h; return null; }

    public double phim(int s) { Hinh h = tim(s); return h == null ? -1 : h.phim; }

    /** Kết quả quét của khung hình số [s], xong lúc [den]. */
    public void batDau(int s, long den) {
        con.clear(); dangQuet = s;
        // chờ đủ lần quét kế; máy quét nhanh thì chờ thêm một lần nữa → model hụt một nhịp vẫn có hai đầu để nối, không phải đoán
        int[] q1 = quet.peekLast(), q2 = null; for (int[] q : quet) if (q != q1) q2 = q;
        Hinh h = q1 == null ? tim(s) : tim(q1[0] + 1), h2 = q2 == null ? null : tim(q2[0] + 1);
        if (h2 != null && den - h2.den <= CHO_THEM) h = h2;
        if (h != null) { canCho.addLast((double) (den - h.den)); if (canCho.size() > 12) canCho.removeFirst(); }
        quet.addLast(new int[]{s}); if (quet.size() > 60) quet.removeFirst();
    }

    /** Khung hình nên quét lúc này; -1 = chưa có khung mới. Bình thường là khung mới nhất; hình vừa khựng rồi dồn tới thì quét khung nằm giữa trước, đừng để xe nhảy một quãng dài giữa hai lần quét. */
    public int canQuet() {
        if (so < 0 || so == daChon) return -1;
        if (daChon < dangChieu) daChon = Math.max(daChon, Math.min(dangChieu, so - 1));      // khung đã chiếu qua rồi thì khỏi quét
        int no = so - daChon;
        if (daChon < 0 || buoc <= 0) { buoc = daChon < 0 ? 0 : no; daChon = so; return so; }
        if (no > 1.6 * buoc + 1 && so - dangChieu <= 40) { daChon += (int) Math.ceil(no / 2.0); return daChon; }
        buoc = .85 * buoc + .15 * no; return daChon = so;
    }

    /** thay = lần quét này model CÓ thấy nó; không thì chỉ là vết đang giữ, không phải chỗ thật. */
    public void dat(int id, boolean thay, float[] hop, float[] v) {
        con.add(id); Vet t = vet.get(id);
        if (!thay) return;
        if (t == null) vet.put(id, t = new Vet());
        Hinh k = tim(dangQuet); if (k == null) return;
        Moc m = new Moc(); m.so = dangQuet; m.phim = k.phim; m.v = v.clone(); m.h = hop.clone();
        if (!t.moc.isEmpty()) {      // hộp model rung vài phần trăm mỗi lần: làm êm CỠ hộp, còn chỗ đứng thì giữ đúng chỗ model thấy (xe đứng yên thì êm cả chỗ)
            Moc c = t.moc.get(t.moc.size() - 1); boolean yen = v[0] == 0 && v[1] == 0 && v[2] == 0 && v[3] == 0;
            for (int i = 0; i < 2; i++) {
                float r = hop[i + 2] - hop[i], rc = c.h[i + 2] - c.h[i], g = (hop[i] + hop[i + 2]) / 2, gc = (c.h[i] + c.h[i + 2]) / 2;
                r = .6f * r + .4f * rc; if (yen) g = .3f * g + .7f * gc;
                m.h[i] = g - r / 2; m.h[i + 2] = g + r / 2;
            }
        }
        if (t.ve != null && t.doan) {
            if (t.ve.so < m.so) t.moc.add(t.ve);      // đã lỡ vẽ bằng số đoán: từ đúng chỗ đang vẽ đi dần tới chỗ thật, không giật
            else { float[] d = doan(m, t.ve.phim); t.lech = new float[4]; for (int i = 0; i < 4; i++) t.lech[i] = t.ve.h[i] - d[i]; t.lechTu = t.ve.phim; }
        }
        t.ve = null; t.doan = false;
        t.moc.add(m); while (t.moc.size() > 30) t.moc.remove(0);
    }

    public void ketThuc() { int cu = dangChieu; vet.entrySet().removeIf(e -> { ArrayList<Moc> m = e.getValue().moc; return !con.contains(e.getKey()) && (m.isEmpty() || m.get(m.size() - 1).so < cu); }); }

    private static float[] doan(Moc m, double phim) {
        float dt = (float) (Math.max(0, Math.min(phim - m.phim, DOAN_TOI_DA)) / 1000); float[] h = new float[4];
        for (int i = 0; i < 4; i++) h[i] = m.h[i] + m.v[i] * dt;
        return h;
    }

    /** Lúc này phải chiếu khung hình số mấy (không bao giờ lùi). -1 = chưa tới lượt khung nào. */
    public int chieu(long nay) {
        double can = 0; for (double d : canCho) can = Math.max(can, d);
        can = canCho.isEmpty() ? 0 : Math.min(can + 12, CHAM_TOI_DA);
        double qua = Math.max(0, nay - chinh); chinh = nay;
        if (cham < 0) cham = can; else cham = can > cham ? Math.min(can, cham + .5 * qua) : Math.max(can, cham - .05 * qua);      // đổi độ chậm từ từ: hình không khựng, không tua
        for (Hinh h : hinh) if (h.so > dangChieu && h.den + cham <= nay) dangChieu = h.so;
        return dangChieu;
    }

    public int dangChieu() { return dangChieu; }
    public int chamThem() { return (int) Math.max(0, cham); }

    /** Lần quét ứng với khung hình [s]: lần quét đầu tiên từ [s] trở đi, chưa có thì lần mới nhất. -1 = chưa quét lần nào. */
    public int ketQuaCua(int s) { int m = -1; for (int[] q : quet) { m = q[0]; if (m >= s) break; } return m; }

    /** Hộp của đối tượng trên khung hình [s] (0..1) [trái, trên, phải, dưới]; null = lúc đó chưa thấy nó, hoặc mất dấu quá lâu. */
    public float[] hop(int id, int s) {
        Vet t = vet.get(id); Hinh k = tim(s); if (t == null || k == null || t.moc.isEmpty()) return null;
        Moc a = null, b = null;
        for (Moc m : t.moc) if (m.so <= s) a = m; else { b = m; break; }
        if (a == null) {      // khung hình nằm giữa lần quét trước (chưa có nó) và lần đầu thấy nó: đã biết hai chỗ sau đó nên lùi lại được
            if (b == null || t.moc.size() < 2 || b.phim - k.phim > DOAN_TOI_DA) return null;
            for (int[] q : quet) if (q[0] >= s && q[0] < b.so) return null;
            Moc c = t.moc.get(1); float u = (float) ((k.phim - b.phim) / Math.max(1e-6, c.phim - b.phim)); float[] h = new float[4];
            for (int i = 0; i < 4; i++) h[i] = b.h[i] + (c.h[i] - b.h[i]) * u;
            return h[2] - h[0] > .3f * (b.h[2] - b.h[0]) && h[3] - h[1] > .3f * (b.h[3] - b.h[1]) ? h : null;
        }
        float[] h;
        if (b != null) {
            float u = (float) ((k.phim - a.phim) / Math.max(1e-6, b.phim - a.phim)); h = new float[4];
            for (int i = 0; i < 4; i++) h[i] = a.h[i] + (b.h[i] - a.h[i]) * u;
            t.ve = null; t.doan = false;
        } else {
            if (k.phim - a.phim > DOAN_TOI_DA + 50) return null;
            h = doan(a, k.phim);
            int truot = 0; for (int[] q : quet) if (q[0] > a.so) truot++;      // đã quét lại mấy lần mà không thấy
            boolean ria = h[0] < .02f || h[1] < .02f || h[2] > .98f || h[3] > .98f;
            if (s > a.so && (truot >= 3 || truot >= 1 && ria)) return null;      // xe ra khỏi hình: tắt ngay, không để khung ma
            if (t.lech != null) { float c = (float) Math.exp(-Math.max(0, k.phim - t.lechTu) / 100); for (int i = 0; i < 4; i++) h[i] += t.lech[i] * c; }
            if (s > a.so) { t.ve = new Moc(); t.ve.so = s; t.ve.phim = k.phim; t.ve.h = h.clone(); t.ve.v = a.v; t.doan = true; }
        }
        return h;
    }
}
