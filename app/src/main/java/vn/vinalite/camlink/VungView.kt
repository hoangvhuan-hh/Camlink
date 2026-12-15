package vn.vinalite.camlink

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.view.MotionEvent
import android.view.View
import org.json.JSONArray
import org.json.JSONObject

/**
 * Vẽ trên ảnh cam: LÀN XE (đa giác + mũi tên chiều chạy, nhiều làn), VÙNG canh (một đa giác), VẠCH (2 điểm).
 * Toạ độ xuất ra 0..1 theo ảnh. Ba loại giữ riêng, đổi chế độ vẽ không mất loại kia (2.30.0).
 */
class VungView(ctx: Context) : View(ctx) {
    class Lan(val goc: ArrayList<FloatArray>, var huong: Array<FloatArray>?)

    var anh: Bitmap? = null
        set(v) { field = v; invalidate() }
    var cho = "Đang lấy ảnh cam…"
        set(v) { field = v; invalidate() }
    var cheDo = "lan"; private set
    var khiDoi: (() -> Unit)? = null
    val lan = ArrayList<Lan>()
    private val vung = ArrayList<FloatArray>()
    private val vach = ArrayList<FloatArray>()
    private var huongVach = "hai"
    private var dangVe = ArrayList<FloatArray>()      // các góc của làn đang vẽ dở
    var choMuiTen = false; private set                // làn đã đủ góc, đang chờ kéo mũi tên
    private var keo: Array<FloatArray>? = null

    private fun but(mau: String, to: Boolean, day: Float = 5f) = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = Color.parseColor(mau); style = if (to) Paint.Style.FILL else Paint.Style.STROKE; strokeWidth = day }
    private val pNen = but("#0E1620", true)
    private val pChu = but("#9AA8B5", true).apply { textSize = 34f }

    private fun oAnh(): RectF {
        val b = anh ?: return RectF(0f, 0f, width.toFloat(), height.toFloat())
        val o = OAnh.tinh(b.width, b.height, 1, 1, width.toFloat(), height.toFloat())
        return RectF(o[0], o[1], o[2], o[3])
    }

    fun doiCheDo(c: String) { cheDo = c; if (c != "lan") boDo(); doi() }
    private fun boDo() { dangVe = ArrayList(); choMuiTen = false; keo = null }
    private fun doi() { invalidate(); khiDoi?.invoke() }

    override fun onTouchEvent(e: MotionEvent): Boolean {
        val o = oAnh()
        val p = floatArrayOf(((e.x - o.left) / o.width()).coerceIn(0f, 1f), ((e.y - o.top) / o.height()).coerceIn(0f, 1f))
        if (cheDo == "lan" && choMuiTen) {
            parent?.requestDisallowInterceptTouchEvent(true)      // đang kéo mũi tên thì màn không cuộn theo
            when (e.action) {
                MotionEvent.ACTION_DOWN -> keo = arrayOf(p, p)
                MotionEvent.ACTION_MOVE -> keo = keo?.let { arrayOf(it[0], p) }
                MotionEvent.ACTION_UP -> {
                    val k = keo?.let { arrayOf(it[0], p) }; keo = null
                    if (k != null && Math.hypot((k[1][0] - k[0][0]).toDouble(), (k[1][1] - k[0][1]).toDouble()) > 0.06) { lan.add(Lan(dangVe, k)); boDo() }
                    doi()
                }
                MotionEvent.ACTION_CANCEL -> keo = null
            }
            invalidate(); return true
        }
        if (e.action != MotionEvent.ACTION_UP) return true      // nhấc tay mới tính là chấm: cuộn màn ngang qua ảnh không đẻ ra điểm lạ
        when (cheDo) {
            "lan" -> dangVe.add(p)
            "vung" -> vung.add(p)
            else -> { if (vach.size >= 2) vach.clear(); vach.add(p) }
        }
        doi(); return true
    }

    /** Làn đang vẽ đủ góc → chuyển sang kéo mũi tên. */
    fun xongLan() { if (dangVe.size >= 3) { choMuiTen = true; doi() } }
    fun daoChieu() { lan.lastOrNull()?.let { l -> l.huong = l.huong?.let { arrayOf(it[1], it[0]) } }; doi() }
    fun doiHuongVach(): String { huongVach = when (huongVach) { "hai" -> "ab"; "ab" -> "ba"; else -> "hai" }; doi(); return huongVach }

    /** Lùi một bước trong chế độ đang vẽ. */
    fun lui() {
        when (cheDo) {
            "lan" -> when { choMuiTen -> { choMuiTen = false; keo = null }; dangVe.isNotEmpty() -> dangVe.removeAt(dangVe.size - 1); lan.isNotEmpty() -> lan.removeAt(lan.size - 1) }
            "vung" -> if (vung.isNotEmpty()) vung.removeAt(vung.size - 1)
            else -> if (vach.isNotEmpty()) vach.removeAt(vach.size - 1)
        }
        doi()
    }

    fun dangDo() = dangVe.isNotEmpty()

    fun goiY(): String = when (cheDo) {
        "lan" -> when {
            choMuiTen -> "Kéo ngón tay trên ảnh theo chiều xe ĐƯỢC chạy ở làn ${lan.size + 1}."
            dangVe.size >= 3 -> "Đủ góc rồi. Bấm “Xong làn ${lan.size + 1}”, hoặc chạm thêm góc."
            dangVe.isNotEmpty() -> "Chạm tiếp các góc của làn ${lan.size + 1} (cần từ 3 góc)."
            lan.isEmpty() -> "Chạm các góc của làn xe thứ nhất."
            else -> "Đã có ${lan.size} làn. Chạm để vẽ làn nữa, hoặc kéo xuống Lưu."
        }
        "vung" -> if (vung.size < 3) "Chạm các góc của vùng cần canh. Không vẽ thì canh cả khung hình." else "Vùng có ${vung.size} góc."
        else -> if (vach.size < 2) "Chạm 2 điểm để vẽ vạch." else "Vạch báo khi vượt " + when (huongVach) { "hai" -> "cả hai chiều."; "ab" -> "theo mũi tên."; else -> "ngược mũi tên." }
    }

    // ---- nạp / xuất ----
    private fun doc(a: JSONArray) = ArrayList((0 until a.length()).map { i -> a.getJSONArray(i).let { floatArrayOf(it.getDouble(0).toFloat(), it.getDouble(1).toFloat()) } })
    private fun ghi(ds: List<FloatArray>) = JSONArray().apply { ds.forEach { put(JSONArray().put(it[0].toDouble()).put(it[1].toDouble())) } }

    fun nap(lanJ: JSONArray?, vungJ: JSONArray?, vachJ: JSONObject?) {
        if (lanJ != null) for (i in 0 until lanJ.length()) { val l = lanJ.getJSONObject(i); lan.add(Lan(doc(l.getJSONArray("vung")), l.optJSONArray("huong")?.let { doc(it).toTypedArray() })) }
        if (vungJ != null) vung.addAll(doc(vungJ))
        if (vachJ != null) { vach.add(doc(JSONArray().put(vachJ.getJSONArray("a")))[0]); vach.add(doc(JSONArray().put(vachJ.getJSONArray("b")))[0]); huongVach = vachJ.optString("huong", "hai") }
        doi()
    }

    fun lanJson() = JSONArray().apply { lan.forEach { l -> put(JSONObject().put("vung", ghi(l.goc)).put("huong", l.huong?.let { ghi(it.toList()) } ?: JSONObject.NULL)) } }.toString()
    fun vungJson() = if (vung.size >= 3) ghi(vung).toString() else ""
    fun vachJson() = if (vach.size == 2) JSONObject().put("a", ghi(vach).getJSONArray(0)).put("b", ghi(vach).getJSONArray(1)).put("huong", huongVach).toString() else ""

    override fun onDraw(c: Canvas) {
        val o = oAnh(); val b = anh
        if (b != null) c.drawBitmap(b, null, o, null) else { c.drawRect(0f, 0f, width.toFloat(), height.toFloat(), pNen); c.drawText(cho, 24f, height / 2f, pChu) }
        fun x(p: FloatArray) = o.left + p[0] * o.width()
        fun y(p: FloatArray) = o.top + p[1] * o.height()
        fun hinh(ds: List<FloatArray>, vien: String, nen: String, dong: Boolean, cham: Boolean) {
            if (ds.isEmpty()) return
            val d = Path(); ds.forEachIndexed { i, p -> if (i == 0) d.moveTo(x(p), y(p)) else d.lineTo(x(p), y(p)) }; if (dong) d.close()
            if (dong) c.drawPath(d, but(nen, true)); c.drawPath(d, but(vien, false))
            if (cham) ds.forEach { c.drawCircle(x(it), y(it), 9f, but(vien, true)) }
        }
        hinh(vung, "#F5B942", "#26F5B942", vung.size >= 3, cheDo == "vung")
        lan.forEachIndexed { i, l -> hinh(l.goc, "#36D399", "#3336D399", true, false)
            l.huong?.let { LopVeAI.muiTen(c, x(it[0]), y(it[0]), x(it[1]), y(it[1]), but("#FFFFFF", false, 7f)) }
            c.drawText("${i + 1}", l.goc.map { x(it) }.average().toFloat() - 10f, l.goc.map { y(it) }.average().toFloat() - 14f, but("#FFFFFF", true).apply { textSize = 40f; isFakeBoldText = true }) }
        hinh(dangVe, "#36D399", "#3336D399", choMuiTen, true)
        keo?.let { LopVeAI.muiTen(c, x(it[0]), y(it[0]), x(it[1]), y(it[1]), but("#FFFFFF", false, 7f)) }
        if (vach.size == 2) { if (huongVach == "hai") hinh(vach, "#E24B4A", "#00000000", false, false)
            else LopVeAI.muiTenNgang(c, x(vach[0]), y(vach[0]), x(vach[1]), y(vach[1]), huongVach == "ab", but("#E24B4A", false, 6f)) }
        if (cheDo == "vach") vach.forEach { c.drawCircle(x(it), y(it), 9f, but("#E24B4A", true)) }
    }
}
