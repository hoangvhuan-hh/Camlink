package vn.vinalite.camlink

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build

/** Kênh "app" (miễn phí, mặc định): cảnh báo cam AI hiện thành thông báo trên điện thoại. */
object ThongBaoAI {
    private const val KENH = "camai"
    private var daTao = false

    private fun tao(ctx: Context) {
        if (daTao) return; daTao = true
        if (Build.VERSION.SDK_INT >= 26) {
            val nm = ctx.getSystemService(NotificationManager::class.java)
            val k = NotificationChannel(KENH, "Cảnh báo cam AI", NotificationManager.IMPORTANCE_HIGH)
            k.description = "Cảnh báo khi cam AI phát hiện người/xe trong vùng đã khoanh"
            nm.createNotificationChannel(k)
        }
    }

    /** Hiện 1 thông báo. Bấm vào → mở màn Cảnh báo của dự án. */
    fun bao(ctx: Context, ma: String, tieuDe: String, noiDung: String, id: Int) {
        tao(ctx)
        val mo = PendingIntent.getActivity(ctx, id,
            Intent(ctx, if (ma.isEmpty()) ServerAiActivity::class.java else CanhBaoActivity::class.java).setAction("canhbao.$ma").putExtra("ma", ma).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
        val n = androidx.core.app.NotificationCompat.Builder(ctx, KENH)
            .setSmallIcon(android.R.drawable.ic_menu_report_image)
            .setContentTitle(tieuDe).setContentText(noiDung)
            .setStyle(androidx.core.app.NotificationCompat.BigTextStyle().bigText(noiDung))
            .setPriority(androidx.core.app.NotificationCompat.PRIORITY_HIGH)
            .setAutoCancel(true).setContentIntent(mo).build()
        try { androidx.core.app.NotificationManagerCompat.from(ctx).notify(id, n) } catch (_: SecurityException) {}
    }
}
