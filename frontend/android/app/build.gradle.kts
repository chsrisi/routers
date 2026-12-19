plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.serialization)
}

android {
    namespace = "com.bakingholic.routers"
    compileSdk {
        version = release(37) { minorApiLevel = 2 }
    }

    defaultConfig {
        applicationId = "com.bakingholic.routers"
        minSdk = 30
        targetSdk = 37
        versionCode = providers.gradleProperty("rt.versionCode").get().toInt()
        versionName = providers.gradleProperty("rt.versionName").get()
        // Prefilled on the setup screen; -Prt.defaultServer=http://<host>:8090
        val defaultServer = providers.gradleProperty("rt.defaultServer").orElse("").get()
        buildConfigField("String", "DEFAULT_SERVER", "\"$defaultServer\"")
    }

    buildTypes {
        release {
            // PoC: the release build is signed with the debug key until a real key exists.
            signingConfig = signingConfigs.getByName("debug")
            isMinifyEnabled = false
        }
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(platform(libs.compose.bom))
    implementation(libs.compose.ui)
    implementation(libs.compose.material3)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.okhttp)

    testImplementation(libs.junit)
}
