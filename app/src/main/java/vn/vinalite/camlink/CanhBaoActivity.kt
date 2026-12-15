package vn.vinalite.camlink

import android.app.Activity
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.os.Bundle
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import org.json.JSONArray

/**
 * Nhật ký cảnh báo cam AI của một dự án — kênh "app" miễn phí, mặc định.
 * Đọc camlink_core.ai_log_doc_json(ma); mỗi cảnh báo kèm ảnh lúc báo (2.29.0).
 */
class CanhBaoActivity : Activity() {
    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()
    private fun core() = com.chaquo.python.Python.getInstance().getModule("camlink_core")

    override fun onCreate(s: Bundle?) {
        super.onCreate(s)
        ve()
        Thread {      // 2.30.0: có server canh cam thì kéo cảnh báo mới của nó về rồi vẽ lại
            val moi = try { CanhServerJob.keo(this, false) } catch (_: Throwable) { 0 }
            if (moi > 0) runOnUiThread { if (!isFinishing) ve() }
        }.start()
    }

    private fun ve() {
        val ma = intent.getStringExtra("ma") ?: ""
        val sv = ScrollView(this)
        val goc = LinearLayout(this); goc.orientation = LinearLayout.VERTICAL
        goc.setBackgroundColor(Color.parseColor("#0B1118")); goc.setPadding(dp(16), dp(16), dp(16), dp(16))
        sv.addView(goc); setContentView(sv)
        goc.addView(TextView(this).apply { text = "🔔 Cảnh báo cam AI"; textSize = 18f; setTextColor(Color.WHITE); setTypeface(typeface, Typeface.BOLD) })

        val ds = try { JSONArray(core().callAttr("ai_log_doc_json", ma).toString()) } catch (_: Exception) { JSONArray() }
        if (ds.length() == 0) {
            goc.addView(TextView(this).apply {
                text = "Chưa có cảnh báo nào.\n\nBật cam AI cho một cam trong Giám sát; khi có đúng việc đã tick, cảnh báo sẽ hiện ở đây."
                textSize = 14f; setTextColor(Color.parseColor("#9AA8B5")); setPadding(0, dp(16), 0, 0)
            })
            return
        }
        for (i in 0 until ds.length()) {
            val c = ds.getJSONObject(i)
            val o = LinearLayout(this); o.orientation = LinearLayout.VERTICAL
            o.background = GradientDrawable().apply { setColor(Color.parseColor("#172029")); cornerRadius = dp(8).toFloat() }
            o.setPadding(dp(12), dp(10), dp(12), dp(10))
            o.addView(TextView(this).apply { text = "⚠ ${c.optString("ten")}"; textSize = 15f; setTextColor(Color.parseColor("#FFD27A")); setTypeface(typeface, Typeface.BOLD) })
            if (c.optString("noi_dung").isNotEmpty()) o.addView(TextView(this).apply { text = c.optString("noi_dung"); textSize = 14f; setTextColor(Color.parseColor("#E7EDF2")) })
            o.addView(TextView(this).apply {
                text = "Cam ${c.optInt("cam")} · điểm ${c.optString("stt")} · ${gio(c.optDouble("luc", 0.0))}"
                textSize = 13f; setTextColor(Color.parseColor("#9AA8B5"))
            })
            val anh = c.optString("anh")
            if (anh.isNotEmpty() && java.io.File(anh).exists()) try {
                val b = android.graphics.BitmapFactory.decodeFile(anh, android.graphics.BitmapFactory.Options().apply { inPreferredConfig = android.graphics.Bitmap.Config.RGB_565 })
                if (b != null) o.addView(android.widget.ImageView(this).apply { setImageBitmap(b); adjustViewBounds = true }, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(6) })
            } catch (_: Throwable) {}
            goc.addView(o, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(8) })
        }
    }

    private fun gio(luc: Double): String = try {
        java.text.SimpleDateFormat("HH:mm:ss dd/MM", java.util.Locale.getDefault()).format(java.util.Date((luc * 1000).toLong()))
    } catch (_: Exception) { "" }
}
