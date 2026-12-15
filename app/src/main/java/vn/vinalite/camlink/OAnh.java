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

    /** rong × cao của video, sar = tỉ lệ điểm ảnh, khung phát kr × kc → [trái, trên, phải, dưới]. Chưa biết cỡ video thì coi như đầy khung. */
    public static float[] tinh(int rong, int cao, int sarTu, int sarMau, float kr, float kc) {
        if (rong <= 0 || cao <= 0 || kr <= 0 || kc <= 0) return new float[]{0, 0, kr, kc};
        float ti = (float) rong / cao * (sarTu > 0 && sarMau > 0 ? (float) sarTu / sarMau : 1f);
        if (ti > kr / kc) { float h = kr / ti; return new float[]{0, (kc - h) / 2, kr, (kc + h) / 2}; }
        float w = kc * ti;
        return new float[]{(kr - w) / 2, 0, (kr + w) / 2, kc};
    }
}
