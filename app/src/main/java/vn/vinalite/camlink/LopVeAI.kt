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

    /** Dữ liệu của khung vừa quét xong. */
    fun dat(moi: JSONObject) { k = moi; luc = System.currentTimeMillis(); invalidate() }

    /** Vùng đã lưu, hiện ngay khi có hình, chưa cần chờ model quét xong khung đầu. */
    fun datVung(vung: JSONArray?, vach: JSONObject?) {
        k = JSONObject().put("vung", vung ?: JSONObject.NULL).put("vach", vach ?: JSONObject.NULL).put("muc", "xanh").put("ds", JSONArray())
        invalidate()
    }

    override fun onDraw(c: Canvas) {
        val o = oHinh() ?: return
        val d = k ?: return
        ve(c, o, d, resources.displayMetrics.density, System.currentTimeMillis() - luc < CU_QUA_MS)
    }

    companion object {
        const val CU_QUA_MS = 3000L      // hình quét cũ hơn mức này thì bỏ khung đối tượng, chỉ giữ viền vùng

        private fun mau(muc: String) = Color.parseColor(when (muc) { "do" -> "#E24B4A"; "vang" -> "#F5B942"; "xanh" -> "#36D399"; else -> "#C4CCD3" })

        /** Vẽ một khung; dùng chung cho lớp trên video và ảnh lưu kèm cảnh báo. */
        fun ve(c: Canvas, o: RectF, d: JSONObject, dp: Float, coDoiTuong: Boolean) {
            fun x(v: Double) = o.left + v.toFloat() * o.width()
            fun y(v: Double) = o.top + v.toFloat() * o.height()
            val net = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE }
            val to = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL }
            val chu = Paint(Paint.ANTI_ALIAS_FLAG).apply { textSize = 11f * dp; isFakeBoldText = true }
            fun nhan(t: String, trai: Float, tren: Float, nen: Int, mauChu: Int) {
                val cao = 16f * dp; val rong = chu.measureText(t) + 8f * dp
                val l = trai.coerceIn(o.left, maxOf(o.left, o.right - rong)); val tr = tren.coerceIn(o.top, maxOf(o.top, o.bottom - cao))
                to.color = nen; c.drawRect(l, tr, l + rong, tr + cao, to)
                chu.color = mauChu; c.drawText(t, l + 4f * dp, tr + 12f * dp, chu)
            }
            c.save(); c.clipRect(o)
            // 1) vùng canh (không vẽ vùng = cả khung hình)
            val m = mau(d.optString("muc", "xanh"))
            net.color = m; net.strokeWidth = 2.5f * dp
            val v = d.optJSONArray("vung")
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
            } else {
                val le = 2f * dp
                c.drawRect(o.left + le, o.top + le, o.right - le, o.bottom - le, net)
            }
            d.optJSONObject("vach")?.let { w ->
                val a = w.optJSONArray("a"); val b = w.optJSONArray("b")
                if (a != null && b != null) c.drawLine(x(a.getDouble(0)), y(a.getDouble(1)), x(b.getDouble(0)), y(b.getDouble(1)), net)
            }
            // 2) khung bám từng đối tượng — xám vẽ trước, vàng/đỏ đè lên trên
            val ds = d.optJSONArray("ds")
            if (coDoiTuong && ds != null) for (luot in 0..1) for (i in 0 until ds.length()) {
                val t = ds.getJSONObject(i); val muc = t.optString("muc")
                if ((muc == "xam") != (luot == 0)) continue
                if (muc == "xam" && t.optBoolean("hut")) continue      // model vừa hụt: chỉ giữ khung cho thứ đang đếm giờ
                val h = t.getJSONArray("hop"); val mt = mau(muc)
                net.color = mt; net.strokeWidth = (if (muc == "xam") 1.2f else 2.5f) * dp
                val l = x(h.getDouble(0)); val tr = y(h.getDouble(1))
                c.drawRect(l, tr, x(h.getDouble(2)), y(h.getDouble(3)), net)
                if (muc == "xam") nhan(t.optString("nhan"), l, tr - 16f * dp, Color.parseColor("#990F161D"), Color.WHITE)
                else nhan(t.optString("nhan"), l, tr - 16f * dp, mt, if (muc == "do") Color.WHITE else Color.parseColor("#2A1C00"))
            }
            c.restore()
        }
    }
}
