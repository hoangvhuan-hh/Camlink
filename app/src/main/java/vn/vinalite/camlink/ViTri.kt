package vn.vinalite.camlink

import android.Manifest
import android.app.Activity
import android.content.Context
import android.content.pm.PackageManager
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Bundle
import android.os.Handler
import android.os.Looper

/** Lấy vị trí đang đứng để mở đúng điểm (2.32.1). */
object ViTri {
    fun coQuyen(a: Activity) = a.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED

    /** Vị trí mới nhất, sai số ≤ 200 m. Không lấy vị trí cũ quá 20 giây: đang chạy xe thì 1 phút trước đã là điểm khác. null = quá [cho] mili giây chưa có. */
    @Suppress("MissingPermission", "DEPRECATION")
    fun lay(a: Activity, cho: Long, xong: (Location?) -> Unit) {
        if (!coQuyen(a)) { xong(null); return }
        val lm = a.getSystemService(Context.LOCATION_SERVICE) as LocationManager
        val nguon = listOf(LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER)
        val tot = { l: Location -> !l.hasAccuracy() || l.accuracy <= 200f }
        nguon.mapNotNull { runCatching { lm.getLastKnownLocation(it) }.getOrNull() }
            .filter { System.currentTimeMillis() - it.time < 20_000 && tot(it) }.maxByOrNull { it.time }?.let { xong(it); return }
        var daTra = false
        val nghe = object : LocationListener {
            override fun onLocationChanged(l: Location) { if (!daTra && tot(l)) { daTra = true; lm.removeUpdates(this); if (!a.isFinishing) xong(l) } }
            @Deprecated("") override fun onStatusChanged(p: String?, s: Int, b: Bundle?) {}
            override fun onProviderEnabled(p: String) {}
            override fun onProviderDisabled(p: String) {}
        }
        for (p in nguon) runCatching { lm.requestLocationUpdates(p, 0L, 0f, nghe, Looper.getMainLooper()) }
        Handler(Looper.getMainLooper()).postDelayed({ if (!daTra) { daTra = true; lm.removeUpdates(nghe); if (!a.isFinishing) xong(null) } }, cho)
    }
}
