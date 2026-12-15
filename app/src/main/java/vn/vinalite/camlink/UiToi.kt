package vn.vinalite.camlink

import android.app.Activity
import android.content.res.ColorStateList
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.ViewGroup
import android.widget.Button
import android.widget.CheckBox
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONObject

/** Các mảnh giao diện nền tối dùng chung cho những màn cam AI (2.30.0). */
class UiToi(private val act: Activity) {
    fun dp(v: Int) = (v * act.resources.displayMetrics.density).toInt()

    fun khung(tieuDe: String): LinearLayout {
        val goc = LinearLayout(act); goc.orientation = LinearLayout.VERTICAL
        goc.setPadding(dp(16), dp(16), dp(16), dp(24))
        act.setContentView(ScrollView(act).apply { setBackgroundColor(Color.parseColor(NEN)); isFillViewport = true; addView(goc) })
        goc.addView(chu(tieuDe, 18f, true))
        return goc
    }

    fun chu(t: String, co: Float = 14f, dam: Boolean = false, mau: String = SANG) = TextView(act).apply {
        text = t; textSize = co; setTextColor(Color.parseColor(mau)); if (dam) setTypeface(typeface, Typeface.BOLD); setPadding(0, dp(6), 0, dp(2))
    }

    fun muc(t: String) = chu(t, 15f, true).apply { setPadding(0, dp(18), 0, dp(2)) }

    fun nut(t: String, chinh: Boolean = false, bam: () -> Unit) = Button(act).apply {
        text = t; isAllCaps = false; textSize = 14f; minHeight = dp(48); setTextColor(Color.WHITE); stateListAnimator = null
        background = nen(if (chinh) XANH else "#2A3642", 10); setOnClickListener { bam() }
    }

    fun nutNguy(t: String, bam: () -> Unit) = nut(t) { bam() }.apply {
        setTextColor(Color.parseColor("#FF8A80")); background = GradientDrawable().apply { setStroke(dp(1), Color.parseColor("#FF8A80")); cornerRadius = dp(10).toFloat() }
    }

    fun to(b: Button, chon: Boolean) { b.background = nen(if (chon) XANH else "#1A2531", 8); b.setTextColor(Color.parseColor(if (chon) "#FFFFFF" else MO)) }

    fun nen(mau: String, bo: Int = 8) = GradientDrawable().apply { setColor(Color.parseColor(mau)); cornerRadius = dp(bo).toFloat() }

    fun o(t: String, chon: Boolean, doi: (Boolean) -> Unit) = CheckBox(act).apply {
        text = t; textSize = 15f; isChecked = chon; setTextColor(Color.parseColor(SANG)); minHeight = dp(44)
        buttonTintList = ColorStateList(arrayOf(intArrayOf(android.R.attr.state_checked), intArrayOf()), intArrayOf(Color.parseColor("#36D399"), Color.parseColor(MO)))
        setOnCheckedChangeListener { _, c -> doi(c) }
    }

    fun oNhap(goiY: String, gt: String = "") = EditText(act).apply {
        hint = goiY; setText(gt); setTextColor(Color.WHITE); setHintTextColor(Color.parseColor("#7C8894")); textSize = 14f
        backgroundTintList = ColorStateList.valueOf(Color.parseColor("#36D399"))
    }

    /** Hàng nút chọn MỘT. */
    fun chonMot(lua: List<Pair<String, String>>, dang: String, chon: (String) -> Unit): LinearLayout {
        val hang = LinearLayout(act); val ds = ArrayList<Pair<String, Button>>()
        for ((ma, ten) in lua) {
            val b = Button(act).apply { text = ten; isAllCaps = false; textSize = 12f; stateListAnimator = null; setPadding(dp(4), 0, dp(4), 0)
                setOnClickListener { chon(ma); ds.forEach { (m, n) -> to(n, m == ma) } } }
            to(b, ma == dang); ds.add(ma to b)
            hang.addView(b, LinearLayout.LayoutParams(0, dp(46), 1f).apply { setMargins(dp(2), dp(2), dp(2), dp(2)) })
        }
        return hang
    }

    fun hop(): LinearLayout = LinearLayout(act).apply { orientation = LinearLayout.VERTICAL; background = nen("#172029", 10); setPadding(dp(12), dp(8), dp(12), dp(10)) }

    fun them(goc: ViewGroup, v: android.view.View, tren: Int = 8) = goc.addView(v, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(tren) })

    /** Gọi lõi ở luồng phụ, trả kết quả JSON trên luồng giao diện. Lỗi nào cũng thành {"ok":false,"loi":…}. */
    fun goi(modun: String, ham: String, vararg a: Any?, xong: (JSONObject) -> Unit) {
        Thread {
            val r = try { JSONObject(com.chaquo.python.Python.getInstance().getModule(modun).callAttr(ham, *a).toString()) }
            catch (e: Throwable) { JSONObject().put("ok", false).put("loi", "Lỗi trong app: ${e.message?.take(160)}") }
            act.runOnUiThread { if (!act.isFinishing && !act.isDestroyed) xong(r) }
        }.start()
    }

    fun bao(tieuDe: String, noi: String, xong: (() -> Unit)? = null) {
        android.app.AlertDialog.Builder(act).setTitle(tieuDe).setMessage(noi).setPositiveButton("Đã rõ") { _, _ -> xong?.invoke() }.setOnCancelListener { xong?.invoke() }.show()
    }

    companion object { const val NEN = "#0B1118"; const val SANG = "#E7EDF2"; const val MO = "#9AA8B5"; const val XANH = "#1D7A46" }
}
