package com.thingory.app.android

import android.view.WindowManager
import com.thingory.shared.domain.AppearanceConfig
import com.thingory.shared.domain.LlmConfig
import com.thingory.shared.domain.WebSearchConfig
import com.thingory.shared.repository.AppearanceRepository
import com.thingory.shared.repository.LlmConfigRepository
import com.thingory.shared.repository.LocalDataTransfer
import com.thingory.shared.repository.WebSearchConfigRepository
import java.io.File
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import org.koin.mp.KoinPlatform

// This source is included only in the separate filming APK under work/client.
fun MainActivity.prepareShoot() {
    check(packageName == "com.thingory.app.film")
    window.addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON)
    val fixture = File(filesDir, "shoot.json")
    if (!fixture.exists()) return
    val koin = KoinPlatform.getKoin()
    runBlocking(Dispatchers.IO) {
        val data = fixture.readText().replace("@COVERS@", File(filesDir, "covers").absolutePath)
        koin.get<LocalDataTransfer>().importJson(data.toByteArray()).getOrThrow()
        koin.get<AppearanceRepository>().save(
            AppearanceConfig(seedColorArgb = 0xFF22674FL, darkModeOverride = false)
        )
        // Optional local bridge for recording order recognition. The placeholder is
        // only used on loopback. Configure the provider in the bridge itself.
        intent.getStringExtra("visionModel")?.let { model ->
            koin.get<LlmConfigRepository>().save(
                LlmConfig(baseUrl = "http://127.0.0.1:19642/v1", apiKey = "local-film", model = model)
            )
            koin.get<WebSearchConfigRepository>().save(WebSearchConfig(enabled = false))
        }
        fixture.delete()
    }
}
