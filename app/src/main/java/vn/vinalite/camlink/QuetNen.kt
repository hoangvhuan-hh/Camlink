package vn.vinalite.camlink

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import android.os.PowerManager

/** 25/12 (anh Huan: "đang kiểm tra từ xa mà làm việc khác thì app có bị thoát không"): lượt quét trước đây chỉ là một luồng của màn hình,
 *  rời app lâu / tắt màn là Android dọn mất, mất cả lượt. Giờ lúc quét có dịch vụ nền + giữ máy thức; quét xong lõi đã tự lưu kết quả,
 *  dịch vụ tắt và báo một dòng "đã quét xong". Trạng thái để ở đây (cấp ứng dụng) nên màn hình bị dựng lại vẫn biết đang quét, không quét chồng. */
object QuetNen {
    @Volatile var dangChay = false
    @Volatile var ma = ""

    fun batDau(ctx: Context, maDuAn: String, ten: String) {
        dangChay = true; ma = maDuAn
        val a = ctx.applicationContext
        try {
            val i = Intent(a, QuetService::class.java).putExtra("ten", ten)
            if (BuildConfig.KENH == "cho") a.startService(i) else if (Build.VERSION.SDK_INT >= 26) a.startForegroundService(i) else a.startService(i)
        } catch (_: Exception) {}
    }

    /** [bao] = người dùng đang KHÔNG nhìn màn quét → báo một dòng kết quả. */
    fun xong(ctx: Context, ten: String, tom: String, bao: Boolean) {
        dangChay = false
        val a = ctx.applicationContext
        try { a.startService(Intent(a, QuetService::class.java).setAction("xong")) }      // để dịch vụ tự tắt đúng cách (đã gọi startForeground rồi mới dừng)
        catch (_: Exception) { try { a.stopService(Intent(a, QuetService::class.java)) } catch (_: Exception) {} }
        if (!bao) return
        try {
            val nm = a.getSystemService(NotificationManager::class.java)
            if (Build.VERSION.SDK_INT >= 26 && nm.getNotificationChannel("quet_xong") == null)
                nm.createNotificationChannel(NotificationChannel("quet_xong", "Kiểm tra từ xa xong", NotificationManager.IMPORTANCE_DEFAULT))
            val b = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(a, "quet_xong") else @Suppress("DEPRECATION") Notification.Builder(a)
            nm.notify(12, b.setSmallIcon(android.R.drawable.ic_menu_camera).setContentTitle("CamLink: đã kiểm tra xong $ten").setContentText(tom)
                .setAutoCancel(true).setContentIntent(QuetService.moApp(a)).build())
        } catch (_: Exception) {}
    }
}

class QuetService : Service() {
    private var khoa: PowerManager.WakeLock? = null

    companion object {
        /** Bấm thông báo = đưa app trở lại đúng màn đang mở (không dựng màn mới, không quét lại). */
        fun moApp(ctx: Context): PendingIntent = PendingIntent.getActivity(ctx, 0,
            ctx.packageManager.getLaunchIntentForPackage(ctx.packageName) ?: Intent(ctx, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    }

    override fun onBind(i: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        try {
            val nm = getSystemService(NotificationManager::class.java)
            if (Build.VERSION.SDK_INT >= 26 && nm.getNotificationChannel("quet") == null)
                nm.createNotificationChannel(NotificationChannel("quet", "Đang kiểm tra từ xa", NotificationManager.IMPORTANCE_LOW))
            val b = if (Build.VERSION.SDK_INT >= 26) Notification.Builder(this, "quet") else @Suppress("DEPRECATION") Notification.Builder(this)
            val n = b.setSmallIcon(android.R.drawable.ic_menu_camera).setContentTitle("CamLink đang kiểm tra từ xa")
                .setContentText((intent?.getStringExtra("ten") ?: "") + " — rời app vẫn chạy tiếp, xong sẽ báo").setOngoing(true).setContentIntent(moApp(this)).build()
            if (BuildConfig.KENH != "cho") {
                if (Build.VERSION.SDK_INT >= 29) startForeground(11, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC) else startForeground(11, n)
            }
        } catch (_: Exception) { stopSelf(); return START_NOT_STICKY }
        if (intent?.action == "xong" || !QuetNen.dangChay) { nha(); stopSelf(); return START_NOT_STICKY }
        if (khoa == null) khoa = (getSystemService(Context.POWER_SERVICE) as PowerManager).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "camlink:quet").apply { acquire(2 * 3600 * 1000L) }
        return START_NOT_STICKY
    }

    private fun nha() {
        try { khoa?.let { if (it.isHeld) it.release() } } catch (_: Exception) {}
        khoa = null
        try { @Suppress("DEPRECATION") stopForeground(true) } catch (_: Exception) {}
    }

    override fun onDestroy() { nha(); super.onDestroy() }
}
