package vn.vinalite.camlink

import android.app.Activity
import android.content.pm.ActivityInfo
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.view.View
import android.view.WindowManager
import android.widget.Button

/** Xem cam kín màn hình (2.31.0): xoay ngang, ẩn thanh trên / dưới của máy, giữ sáng màn. Dùng chung cho Giám sát và màn xem một cam. */
object KinMan {
    @Suppress("DEPRECATION")
    fun bat(a: Activity) {
        a.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
        a.window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        if (Build.VERSION.SDK_INT >= 28) a.window.attributes = a.window.attributes.apply { layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES }
        a.window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY or View.SYSTEM_UI_FLAG_FULLSCREEN or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION or
            View.SYSTEM_UI_FLAG_LAYOUT_STABLE or View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
    }

    @Suppress("DEPRECATION")
    fun tat(a: Activity) {
        a.requestedOrientation = ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED
        a.window.clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
        if (Build.VERSION.SDK_INT >= 28) a.window.attributes = a.window.attributes.apply { layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_DEFAULT }
        a.window.decorView.systemUiVisibility = 0
    }

    /** Nút nổi trên hình: nền đen mờ, chữ trắng, đủ to cho ngón tay. */
    fun nut(a: Activity, t: String, bam: () -> Unit) = Button(a).apply {
        val m = a.resources.displayMetrics.density
        text = t; isAllCaps = false; textSize = 14f; setTextColor(Color.WHITE); stateListAnimator = null
        minWidth = (72 * m).toInt(); minimumWidth = minWidth; minHeight = (48 * m).toInt(); setPadding((8 * m).toInt(), 0, (8 * m).toInt(), 0)
        background = GradientDrawable().apply { setColor(Color.parseColor("#B3000000")); cornerRadius = 10 * m; setStroke(m.toInt().coerceAtLeast(1), Color.parseColor("#66FFFFFF")) }
        setOnClickListener { bam() }
    }
}
