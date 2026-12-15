import java.util.*;
import vn.vinalite.camlink.TruotKhung;
/** Cầu dòng lệnh để bài thử Python lái lớp trượt khung thật của app. N = có kết quả quét mới · V = màn hình vẽ một khung. */
public class ThuTruot {
    public static void main(String[] a) {
        Scanner s = new Scanner(System.in).useLocale(Locale.ROOT); TruotKhung k = new TruotKhung(); StringBuilder o = new StringBuilder();
        while (s.hasNext()) {
            String l = s.next();
            if (l.equals("N")) {      // N giờ_tới số_đối_tượng [id lúc_chụp trái trên phải dưới vx vy]...
                long den = s.nextLong(); int n = s.nextInt(); k.batDau();
                for (int i = 0; i < n; i++) k.dat(s.nextInt(), s.nextLong(), s.nextFloat(), s.nextFloat(), s.nextFloat(), s.nextFloat(), s.nextFloat(), s.nextFloat(), den);
                k.ketThuc();
            } else if (l.equals("C")) {      // như N nhưng mỗi cạnh hộp một vận tốc [trái trên phải dưới]
                long den = s.nextLong(); int n = s.nextInt(); k.batDau();
                for (int i = 0; i < n; i++) { int id = s.nextInt(); long c = s.nextLong(); float[] h = new float[4], v = new float[4]; for (int j = 0; j < 4; j++) h[j] = s.nextFloat(); for (int j = 0; j < 4; j++) v[j] = s.nextFloat(); k.dat(id, c, h, v, den); }
                k.ketThuc();
            } else if (l.equals("T")) {      // T id giờ → tuổi (mili giây từ lúc còn thấy)
                o.append(k.tuoi(s.nextInt(), s.nextLong())).append("\n");
            } else {      // V giờ id
                float[] h = k.hop(s.nextInt(), s.nextLong());
                o.append(h == null ? "-" : h[0] + " " + h[1] + " " + h[2] + " " + h[3]).append("\n");
            }
        }
        System.out.print(o);
    }
}
