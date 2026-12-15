package vn.vinalite.camlink

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.view.MotionEvent
import android.view.View
import org.json.JSONArray

/** Vẽ VÙNG (đa giác) hoặc VẠCH (2 điểm) trên ảnh khung hình cam. Toạ độ xuất ra chuẩn hoá 0..1 theo khung ảnh. */
class VungView(ctx: Context) : View(ctx) {
    var anh: Bitmap? = null
        set(v) { field = v; invalidate() }
    var cho = "Đang lấy ảnh cam…"      // chữ hiện khi chưa có ảnh
        set(v) { field = v; invalidate() }
    var cheDo = "vung"   // "vung" | "vach"
    private val diem = ArrayList<FloatArray>()   // mỗi điểm [x,y] chuẩn hoá 0..1

    private val pNen = Paint().apply { color = Color.parseColor("#0E1620") }
    private val pVien = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeWidth = 5f; color = Color.parseColor("#36D399") }
    private val pTo = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL; color = Color.parseColor("#3336D399") }
    private val pCham = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.FILL; color = Color.parseColor("#36D399") }
    private val pChu = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor("#9AA8B5"); textSize = 34f }

    /** Vùng ảnh thật trên view (letterbox theo tỉ lệ ảnh). */
    private fun oAnh(): FloatArray {
        val b = anh ?: return floatArrayOf(0f, 0f, width.toFloat(), height.toFloat())
        val ar = b.width.toFloat() / b.height
        val vr = width.toFloat() / height
        return if (ar > vr) {
            val h = width / ar; floatArrayOf(0f, (height - h) / 2, width.toFloat(), (height + h) / 2)
        } else {
            val w = height * ar; floatArrayOf((width - w) / 2, 0f, (width + w) / 2, height.toFloat())
        }
    }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        if (e.action != MotionEvent.ACTION_DOWN) return true
        val o = oAnh()
        val x = ((e.x - o[0]) / (o[2] - o[0])).coerceIn(0f, 1f)
        val y = ((e.y - o[1]) / (o[3] - o[1])).coerceIn(0f, 1f)
        if (cheDo == "vach" && diem.size >= 2) diem.clear()
        diem.add(floatArrayOf(x, y))
        invalidate()
        return true
    }

    fun xoa() { diem.clear(); invalidate() }

    fun coDiem() = diem.isNotEmpty()

    /** Nạp lại vùng đã lưu (toạ độ chuẩn hoá) để khách mở lại thấy đúng. */
    fun napVung(a: JSONArray) {
        cheDo = "vung"; diem.clear()
        for (i in 0 until a.length()) { val p = a.getJSONArray(i); diem.add(floatArrayOf(p.getDouble(0).toFloat(), p.getDouble(1).toFloat())) }
        invalidate()
    }

    fun napVach(o: org.json.JSONObject) {
        cheDo = "vach"; diem.clear()
        val a = o.getJSONArray("a"); val b = o.getJSONArray("b")
        diem.add(floatArrayOf(a.getDouble(0).toFloat(), a.getDouble(1).toFloat()))
        diem.add(floatArrayOf(b.getDouble(0).toFloat(), b.getDouble(1).toFloat()))
        invalidate()
    }

    override fun onDraw(c: Canvas) {
        val o = oAnh()
        val b = anh
        if (b != null) c.drawBitmap(b, null, android.graphics.RectF(o[0], o[1], o[2], o[3]), null)
        else { c.drawRect(0f, 0f, width.toFloat(), height.toFloat(), pNen); c.drawText(cho, 24f, height / 2f, pChu) }
        if (diem.isEmpty()) return
        fun px(d: FloatArray) = floatArrayOf(o[0] + d[0] * (o[2] - o[0]), o[1] + d[1] * (o[3] - o[1]))
        if (cheDo == "vung" && diem.size >= 2) {
            val path = Path()
            val p0 = px(diem[0]); path.moveTo(p0[0], p0[1])
            for (i in 1 until diem.size) { val p = px(diem[i]); path.lineTo(p[0], p[1]) }
            path.close()
            c.drawPath(path, pTo); c.drawPath(path, pVien)
        } else if (cheDo == "vach" && diem.size == 2) {
            val a = px(diem[0]); val bb = px(diem[1]); c.drawLine(a[0], a[1], bb[0], bb[1], pVien)
        }
        for (d in diem) { val p = px(d); c.drawCircle(p[0], p[1], 10f, pCham) }
    }

    /** Vùng chuẩn hoá (đa giác ≥3 điểm) hoặc "" nếu chưa đủ. */
    fun vungJson(): String {
        if (cheDo != "vung" || diem.size < 3) return ""
        val a = JSONArray(); for (d in diem) a.put(JSONArray().put(d[0].toDouble()).put(d[1].toDouble())); return a.toString()
    }

    /** Vạch chuẩn hoá (2 điểm, hướng a→b) hoặc "" nếu chưa đủ. */
    fun vachJson(huong: String): String {
        if (cheDo != "vach" || diem.size != 2) return ""
        return org.json.JSONObject()
            .put("a", JSONArray().put(diem[0][0].toDouble()).put(diem[0][1].toDouble()))
            .put("b", JSONArray().put(diem[1][0].toDouble()).put(diem[1][1].toDouble()))
            .put("huong", huong).toString()
    }
}
