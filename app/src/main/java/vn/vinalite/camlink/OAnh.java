package vn.vinalite.camlink;

/** Ô hình thật nằm đâu trong khung phát (2.30.0): video giữ đúng tỉ lệ nên khung phát thừa dải đen hai bên hoặc trên dưới. Thuần tính, bài thử chạy thẳng lớp này. */
public final class OAnh {
    private OAnh() {}

    /** Luồng phụ 704×576, 352×288 của cam an ninh là cảnh 16:9 bị bóp ngang (cùng quy ước với camlink_viec.ti_that). */
    public static boolean bop(int rong, int cao, int sarTu, int sarMau) {
        if (rong <= 0 || cao <= 0) return false;
        float ti = (float) rong / cao * (sarTu > 0 && sarMau > 0 ? (float) sarTu / sarMau : 1f);
        return ti >= 1.2f && ti <= 1.25f;
    }

    /** Bộ giải mã báo chiều cao đã làm tròn lên bội 16 (1080 → 1088, 360 → 368): trả về chiều cao thật nếu nó cho đúng 16:9. */
    public static int caoThat(int rong, int cao) {
        for (int h = cao; h > cao - 16 && h > 0; h--) if (rong * 9 == h * 16) return h;
        return cao;
    }

    private static final int[][] TI_LE = {{16, 9}, {704, 576}, {4, 3}};

    /** Bộ phát không cho biết cỡ video → dò mép hình: dải đen do bộ phát tô đen tuyệt đối, hình cam (kể cả ban đêm) luôn có nhiễu. px = ảnh cả khung phát. null = không chắc. */
    public static int[] doMep(int[] px, int w, int h) {
        for (int[] t : TI_LE) {
            float[] o = tinh(t[0], t[1], 1, 1, w, h);
            boolean doc = o[0] >= 4;      // dải đen hai bên; không thì trên dưới
            if (!doc && o[1] < 4) continue;
            int n = 40, den = 0, sang = 0, dai = doc ? h : w;
            for (int i = 0; i < n; i++) {
                int d = Math.min(dai - 1, (i * 2 + 1) * dai / (n * 2));
                int a = Math.round(doc ? o[0] : o[1]), b = Math.round(doc ? o[2] : o[3]);
                for (int[] c : new int[][]{{a - 3, a + 3}, {b + 2, b - 4}}) {      // {điểm ngoài hình, điểm trong hình}
                    if (tong(px, w, h, doc, c[0], d) <= 3) den++;
                    if (tong(px, w, h, doc, c[1], d) > 12) sang++;
                }
            }
            if (den >= n * 2 * 0.97 && sang >= n * 2 * 0.4) return new int[]{t[0], t[1]};
        }
        return null;
    }

    private static int tong(int[] px, int w, int h, boolean doc, int ngang, int d) {
        int p = doc ? px[d * w + Math.max(0, Math.min(w - 1, ngang))] : px[Math.max(0, Math.min(h - 1, ngang)) * w + d];
        return (p >> 16 & 255) + (p >> 8 & 255) + (p & 255);
    }

    /** rong × cao của video, sar = tỉ lệ điểm ảnh, khung phát kr × kc → [trái, trên, phải, dưới]. Chưa biết cỡ video thì coi như đầy khung. */
    public static float[] tinh(int rong, int cao, int sarTu, int sarMau, float kr, float kc) {
        if (rong <= 0 || cao <= 0 || kr <= 0 || kc <= 0) return new float[]{0, 0, kr, kc};
        float ti = (float) rong / cao * (sarTu > 0 && sarMau > 0 ? (float) sarTu / sarMau : 1f);
        if (ti > kr / kc) { float h = kr / ti; return new float[]{0, (kc - h) / 2, kr, (kc + h) / 2}; }
        float w = kc * ti;
        return new float[]{(kr - w) / 2, 0, (kr + w) / 2, kc};
    }
}
