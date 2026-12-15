package vn.vinalite.camlink

import android.app.job.JobInfo
import android.app.job.JobParameters
import android.app.job.JobScheduler
import android.app.job.JobService
import android.content.ComponentName
import android.content.Context
import org.json.JSONObject

/** App đóng vẫn 15 phút hỏi server một lần (mức thưa nhất Android cho phép): kéo cảnh báo mới về máy, server mất thì báo. Báo tức thì đã có Telegram. */
class CanhServerJob : JobService() {
    override fun onStartJob(p: JobParameters): Boolean {
        Thread {
            try { Loi.khoiDong(this); keo(this) } catch (e: Throwable) { android.util.Log.w("CamAI", "kéo cảnh báo hỏng: ${e.message}") }
            jobFinished(p, false)
        }.start()
        return true
    }

    override fun onStopJob(p: JobParameters) = false

    companion object {
        private const val SO = 2300

        fun dat(ctx: Context) {
            val js = ctx.getSystemService(JobScheduler::class.java)
            if (js.getPendingJob(SO) == null) js.schedule(JobInfo.Builder(SO, ComponentName(ctx, CanhServerJob::class.java)).setPeriodic(15 * 60_000L).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPersisted(true).build())
        }

        fun bo(ctx: Context) = ctx.getSystemService(JobScheduler::class.java).cancel(SO)

        /** Gọi ở luồng phụ. Trả số cảnh báo mới. */
        fun keo(ctx: Context, thongBao: Boolean = true): Int {
            val r = JSONObject(com.chaquo.python.Python.getInstance().getModule("camlink_aiserver").callAttr("keo_json").toString())
            for (k in listOf("bao_mat", "bao_lai")) if (r.optString(k).isNotEmpty()) ThongBaoAI.bao(ctx, "", "Server canh cam", r.optString(k), SO)
            val ds = r.optJSONArray("moi") ?: return 0
            if (thongBao && ds.length() > 0) { val c = ds.getJSONObject(ds.length() - 1)      // dồn một lượt: một thông báo, chi tiết nằm trong màn Cảnh báo
                ThongBaoAI.bao(ctx, c.optString("du_an"), if (ds.length() > 1) "${ds.length()} cảnh báo cam AI mới" else "Cảnh báo cam AI", "⚠ ${c.optString("ten")}: ${c.optString("diem")} · ${c.optString("cam")}", SO + 1) }
            return ds.length()
        }
    }
}
