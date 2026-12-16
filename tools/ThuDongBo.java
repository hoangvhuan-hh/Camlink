import java.util.*;
import vn.vinalite.camlink.DongBo;
/** Cầu dòng lệnh để bài thử Python lái lớp đồng bộ hình – khung thật của app.
 *  Mỗi lệnh trả đúng một dòng. K giờ_tới → in giờ phim của khung hình vừa tới · Q khung giờ_xong n [id thấy trái trên phải dưới vx1 vy1 vx2 vy2]... · C giờ → in: khung_đang_chiếu id:trái,trên,phải,dưới ... */
public class ThuDongBo {
    public static void main(String[] a) {
        Scanner s = new Scanner(System.in).useLocale(Locale.ROOT); DongBo k = new DongBo(); StringBuilder o = new StringBuilder(); TreeMap<Integer, int[]> ds = new TreeMap<>();
        while (s.hasNext()) {
            String l = s.next();
            if (l.equals("K")) { int so = k.khungMoi(s.nextLong()); o.append(so).append(" ").append(k.phim(so)).append("\n"); }
            else if (l.equals("S")) o.append(k.canQuet()).append("\n");      // S → số khung hình nên quét lúc này (-1 = không có khung mới)
            else if (l.equals("Q")) {
                int so = s.nextInt(); long den = s.nextLong(); int n = s.nextInt(); int[] id = new int[n]; k.batDau(so, den);
                for (int i = 0; i < n; i++) { id[i] = s.nextInt(); boolean t = s.nextInt() == 1; float[] h = new float[4], v = new float[4]; for (int j = 0; j < 4; j++) h[j] = s.nextFloat(); for (int j = 0; j < 4; j++) v[j] = s.nextFloat(); k.dat(id[i], t, h, v); }
                k.ketThuc(); ds.put(so, id); o.append("-\n");
            } else {
                int so = k.chieu(s.nextLong()); o.append(so);
                int q = k.ketQuaCua(so);
                if (q >= 0) for (int id : ds.get(q)) { float[] h = k.hop(id, so); if (h != null) o.append(" ").append(id).append(":").append(h[0]).append(",").append(h[1]).append(",").append(h[2]).append(",").append(h[3]); }
                o.append("\n");
            }
            System.out.print(o); System.out.flush(); o.setLength(0);
        }
    }
}
