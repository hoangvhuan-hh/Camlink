package vn.vinalite.camlink

import android.content.Context
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.view.View
import org.json.JSONArray
import org.json.JSONObject

/**
 * Lớp vẽ cam AI nằm TRÊN video đang phát (2.29.0): viền vùng canh, khung bám người/xe, đồng hồ đếm.
 * Dữ liệu từ camlink_core.ai_khung_ve_json (toạ độ 0..1 theo khung hình). oHinh = ô hình thật của video trong view này (null = chưa có hình).
 */
class LopVeAI(ctx: Context, private val oHinh: () -> RectF?) : View(ctx) {
    private var k: JSONObject? = null
    private var luc = 0L

    init { isClickable = false; isFocusable = false }

    // ---- 2.32.0: hình và khung đi CÙNG NHAU. Lớp này giữ các khung hình vừa tới, chiếu chậm một nhịp kèm đúng khung bám của hình đó (DongBo). Chỉ gọi trên luồng giao diện.
    private val db = DongBo()
    private val anh = java.util.TreeMap<Int, BoPhat.Anh>()      // số khung hình → ảnh
    private val kho = java.util.ArrayDeque<android.graphics.Bitmap>()      // ảnh chiếu xong, dùng lại
    private val kq = java.util.TreeMap<Int, JSONObject>()      // số khung hình → kết quả quét
    private var giu = -1      // khung đang đưa vào model: chưa được dùng lại ảnh
    private val co = android.graphics.Paint(android.graphics.Paint.FILTER_BITMAP_FLAG)
    private var ton = 0.0; private var chupXong = 0L

    /** Có khung hình mới: [chup] chụp nó vào ảnh lấy từ kho. Máy không kham nổi thì bỏ bớt khung hình, không để giao diện đơ. */
    fun hinhMoi(chup: ((Int, Int) -> android.graphics.Bitmap?) -> BoPhat.Anh?) {
        val nay = System.currentTimeMillis()
        if (nay - chupXong < ton || anh.size >= 4 && anh.values.sumOf { it.bmp.allocationByteCount.toLong() } > GIU_TOI_DA) return
        val a = chup { w, h -> kho.firstOrNull { it.width == w && it.height == h }?.also { kho.remove(it) } } ?: return
        chupXong = System.currentTimeMillis(); ton = .9 * ton + .1 * (chupXong - nay)
        anh[db.khungMoi(nay)] = a
        postInvalidateOnAnimation()
    }

    /** Khung hình nên quét lúc này: (số, ảnh, giờ phim mili giây). Phải gọi quetXong sau khi đã lấy xong ảnh. */
    fun canQuet(): Triple<Int, BoPhat.Anh, Double>? {
        val s = db.canQuet(); val a = anh[s] ?: return null
        giu = s; return Triple(s, a, db.phim(s))
    }

    fun layAnhXong() { giu = -1 }

    /** Kết quả quét của khung hình số [so]. */
    fun dat(moi: JSONObject, so: Int) {
        val nay = System.currentTimeMillis()
        db.batDau(so, nay)
        val ds = moi.optJSONArray("ds")
        if (ds != null) for (i in 0 until ds.length()) {
            val t = ds.getJSONObject(i); val h = t.getJSONArray("hop"); val v = t.getJSONArray("v")
            db.dat(t.getInt("id"), t.optDouble("cu") < .0005, FloatArray(4) { q -> h.getDouble(q).toFloat() }, FloatArray(4) { q -> v.getDouble(q).toFloat() })
        }
        db.ketThuc()
        kq[so] = moi; while (kq.size > 60) kq.pollFirstEntry()
        k = moi; luc = nay; postInvalidateOnAnimation()
    }

    private var soVe = 0; private var moc = 0L
    /** Số khung hình thật sự chiếu ra mỗi giây (5 giây gần nhất); 0 = chưa đo. */
    var hinhGiay = 0; private set
    private fun ghiNhip(nay: Long) {      // 5 giây một dòng nhật ký để đo: bao nhiêu khung hình/giây, hình chậm thêm bao nhiêu, chụp một khung tốn bao lâu
        soVe++; if (nay - moc < 5000) return
        hinhGiay = if (moc > 0 && nay - moc < 8000) Math.round(soVe * 1000f / (nay - moc)) else 0
        if (moc > 0) android.util.Log.i("CamAI", "DONGBO ${"%.1f".format(soVe * 1000.0 / (nay - moc))} hinh/giay, cham them ${db.chamThem()}ms, chup ${ton.toInt()}ms, giu ${anh.size} hinh")
        moc = nay; soVe = 0
    }

    /** Vùng đã lưu, hiện ngay khi có hình, chưa cần chờ model quét xong khung đầu. */
    fun datVung(vung: JSONArray?, vach: JSONObject?, lan: JSONArray? = null) {
        k = JSONObject().put("vung", vung ?: JSONObject.NULL).put("lan", lan ?: JSONObject.NULL).put("vach", vach ?: JSONObject.NULL).put("muc", "xanh").put("ds", JSONArray())
        invalidate()
    }

    private var dangVe = -1
    override fun onDraw(c: Canvas) {
        val o = oHinh() ?: return
        val nay = System.currentTimeMillis()
        val s = db.chieu(nay)
        while (anh.isNotEmpty() && anh.firstKey() < s && anh.firstKey() != giu) { val b = anh.pollFirstEntry()!!.value.bmp; if (kho.size < 4) kho.add(b) }
        anh[s]?.let { a -> c.drawBitmap(a.bmp, a.o, o, co); if (s != dangVe) { dangVe = s; ghiNhip(nay) } }
        val d = (if (s >= 0) kq[db.ketQuaCua(s)] else null) ?: k ?: return
        ve(c, o, d, resources.displayMetrics.density, s >= 0 && nay - luc < CU_QUA_MS) { id -> db.hop(id, s) }
        if (anh.size > 1 || nay - luc < CU_QUA_MS) postInvalidateOnAnimation()      // còn khung hình chờ chiếu thì vẽ tiếp theo nhịp màn hình
    }

    companion object {
        const val GIU_TOI_DA = 64_000_000L      // ảnh giữ chờ chiếu, tính bằng byte cho mỗi cam
        const val CU_QUA_MS = 3000L      // hình quét cũ hơn mức này thì bỏ khung đối tượng, chỉ giữ viền vùng

        private fun mau(muc: String) = Color.parseColor(when (muc) { "do" -> "#E24B4A"; "vang" -> "#F5B942"; "xanh" -> "#36D399"; else -> "#C4CCD3" })

        /** Đường có đầu mũi tên; nét lấy theo [b]. */
        fun muiTen(c: Canvas, x0: Float, y0: Float, x1: Float, y1: Float, b: Paint) {
            val g = Math.atan2((y1 - y0).toDouble(), (x1 - x0).toDouble()); val r = b.strokeWidth * 4f
            c.drawLine(x0, y0, x1, y1, b)
            for (s in doubleArrayOf(-2.6, 2.6)) c.drawLine(x1, y1, x1 + (r * Math.cos(g + s)).toFloat(), y1 + (r * Math.sin(g + s)).toFloat(), b)
        }

        /** Vạch một chiều: vạch + mũi tên ngắn chỉ chiều vượt sẽ báo. [ab] = đi từ bên trái sang bên phải của hướng a→b (khớp dấu trong camlink_ai._canh). */
        fun muiTenNgang(c: Canvas, x0: Float, y0: Float, x1: Float, y1: Float, ab: Boolean, b: Paint) {
            c.drawLine(x0, y0, x1, y1, b)
            val mx = (x0 + x1) / 2; val my = (y0 + y1) / 2; val d = Math.hypot((x1 - x0).toDouble(), (y1 - y0).toDouble()).toFloat().coerceAtLeast(1f); val s = (if (ab) 1 else -1) * b.strokeWidth * 9f / d
            muiTen(c, mx, my, mx + (y1 - y0) * s, my - (x1 - x0) * s, b)
        }

        /** Vẽ một khung; dùng chung cho lớp trên video và ảnh lưu kèm cảnh báo. */
        fun ve(c: Canvas, o: RectF, d: JSONObject, dp: Float, coDoiTuong: Boolean, hopLuc: ((Int) -> FloatArray?)? = null) {
            fun x(v: Double) = o.left + v.toFloat() * o.width()
            fun y(v: Double) = o.top + v.toFloat() * o.height()
            val net = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
            val to = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
            val chu = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 11f * dp; isFakeBoldText = true }
            val daCoNhan = ArrayList<RectF>()
            fun nhan(t: String, trai: Float, tren: Float, nen: Int, mauChu: Int) {
                val cao = 16f * dp; val rong = chu.measureText(t) + 8f * dp
                val l = trai.coerceIn(o.left, maxOf(o.left, o.right - rong)); var tr = tren.coerceIn(o.top, maxOf(o.top, o.bottom - cao))
                // sát nhau thì dời nhãn lên từng nấc; hết chỗ thì bỏ nhãn, khung vẫn còn
                var lan = 0
                while (daCoNhan.any { RectF.intersects(it, RectF(l, tr, l + rong, tr + cao)) }) { tr -= cao; if (++lan > 3 || tr < o.top) return }
                daCoNhan.add(RectF(l, tr, l + rong, tr + cao))
                to.color = nen; c.drawRect(l, tr, l + rong, tr + cao, to)
                chu.color = mauChu; c.drawText(t, l + 4f * dp, tr + 12f * dp, chu)
            }
            c.save(); c.clipRect(o)
            // 1) vùng canh (không vẽ vùng = cả khung hình)
            val m = mau(d.optString("muc", "xanh"))
            net.color = m; net.strokeWidth = 2.5f * dp
            val v = d.optJSONArray("vung"); val lan = d.optJSONArray("lan")
            if (lan != null) for (i in 0 until lan.length()) {      // làn xe + mũi tên chiều chạy
                val l = lan.getJSONObject(i).getJSONArray("vung"); val p = Path()
                for (j in 0 until l.length()) { val q = l.getJSONArray(j); if (j == 0) p.moveTo(x(q.getDouble(0)), y(q.getDouble(1))) else p.lineTo(x(q.getDouble(0)), y(q.getDouble(1))) }
                p.close(); to.color = m; to.alpha = 28; c.drawPath(p, to); to.alpha = 255; net.strokeWidth = 1.8f * dp; c.drawPath(p, net)
                lan.getJSONObject(i).optJSONArray("huong")?.let { h -> val a = h.getJSONArray(0); val b = h.getJSONArray(1)
                    muiTen(c, x(a.getDouble(0)), y(a.getDouble(1)), x(b.getDouble(0)), y(b.getDouble(1)), Paint(net).apply { color = Color.WHITE; alpha = 190; strokeWidth = 2.5f * dp }) }
            }
            net.strokeWidth = 2.5f * dp
            if (v != null && v.length() >= 3) {
                val p = Path(); var minX = 1.0; var minY = 1.0
                for (i in 0 until v.length()) {
                    val q = v.getJSONArray(i); val qx = q.getDouble(0); val qy = q.getDouble(1)
                    if (i == 0) p.moveTo(x(qx), y(qy)) else p.lineTo(x(qx), y(qy))
                    minX = minOf(minX, qx); minY = minOf(minY, qy)
                }
                p.close()
                to.color = m; to.alpha = if (d.optString("muc") == "do") 80 else 38
                c.drawPath(p, to); to.alpha = 255; c.drawPath(p, net)
                nhan("Vùng canh", x(minX) + 3f * dp, y(minY) + 3f * dp, Color.parseColor("#CC0F161D"), Color.WHITE)
            } else if (lan == null || lan.length() == 0) {
                val le = 2f * dp
                c.drawRect(o.left + le, o.top + le, o.right - le, o.bottom - le, net)
            }
            d.optJSONObject("vach")?.let { w ->
                val a = w.optJSONArray("a"); val b = w.optJSONArray("b")
                if (a != null && b != null) c.drawLine(x(a.getDouble(0)), y(a.getDouble(1)), x(b.getDouble(0)), y(b.getDouble(1)), net)
            }
            // 2) khung bám từng đối tượng — vàng/đỏ vẽ trước để giành chỗ đặt nhãn, xám sau
            val ds = d.optJSONArray("ds")
            if (coDoiTuong && ds != null) for (luot in 0..1) for (i in 0 until ds.length()) {
                val t = ds.getJSONObject(i); val muc = t.optString("muc")
                if ((muc == "xam") != (luot == 1)) continue
                if (!t.optBoolean("hien", true)) continue
                val hj = t.getJSONArray("hop")
                val theoHinh = hopLuc?.invoke(t.optInt("id"))
                // trên hình đang chiếu không có nó thì không vẽ; riêng thứ đang ĐỖ mà đếm giây / đã báo (vàng, đỏ) thì giữ chỗ khi model hụt. Xe chạy mất rồi mà giữ là thành khung ma (phim 16/12)
                if (hopLuc != null && theoHinh == null && (muc == "xam" || t.optJSONArray("v")?.let { q -> (0 until q.length()).any { j -> q.getDouble(j) != 0.0 } } == true)) continue
                val h = theoHinh ?: FloatArray(4) { q -> hj.getDouble(q).toFloat() }
                val mt = mau(muc)
                net.color = mt; net.strokeWidth = (if (muc == "xam") 1.2f else 2.5f) * dp
                val l = x(h[0].toDouble()); val tr = y(h[1].toDouble())
                c.drawRect(l, tr, x(h[2].toDouble()), y(h[3].toDouble()), net)
                if (t.optString("nhan").isEmpty()) continue      // đúng luật: chỉ khoanh mờ, không dán chữ che hình
                if (muc == "xam") nhan(t.optString("nhan"), l, tr - 16f * dp, Color.parseColor("#990F161D"), Color.WHITE)
                else nhan(t.optString("nhan"), l, tr - 16f * dp, mt, if (muc == "do") Color.WHITE else Color.parseColor("#2A1C00"))
            }
            c.restore()
        }
    }
}
