pluginManagement {
    val agp: String by settings
    val kotlinV: String by settings
    val chaquopy: String by settings
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
        maven("https://chaquo.com/maven")
    }
    plugins {
        id("com.android.application") version agp
        id("org.jetbrains.kotlin.android") version kotlinV
        id("com.chaquo.python") version chaquopy
    }
}
dependencyResolutionManagement {
    repositories {
        google()
        mavenCentral()
        maven("https://chaquo.com/maven")
    }
}
rootProject.name = "CamLink"
include(":app")
