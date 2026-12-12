// Phiên bản các plugin đặt ở settings.gradle.kts (lấy từ gradle.properties, kênh chợ ghi đè bằng -P).
plugins {
    id("com.android.application") apply false
    id("org.jetbrains.kotlin.android") apply false
    id("com.chaquo.python") apply false
}
