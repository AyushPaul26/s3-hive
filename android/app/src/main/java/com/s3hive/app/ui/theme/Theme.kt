package com.s3hive.app.ui.theme

import android.app.Activity
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.tween
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat

private val MorphEasing = CubicBezierEasing(0.65f, 0.05f, 0f, 1f)

@Composable
private fun animateHiveColor(target: Color): Color {
    val animated by animateColorAsState(
        targetValue = target,
        animationSpec = tween(durationMillis = 280, easing = MorphEasing),
        label = "hiveColorMorph",
    )
    return animated
}

@Composable
fun S3HiveTheme(
    mode: UiMode = UiMode.EVERYDAY,
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    val base = if (darkTheme) ObsidianDarkColors else WarmPaperLightColors
    val density = if (mode == UiMode.TECH) TechDensity else EverydayDensity

    val animatedColors = HiveColors(
        canvas = animateHiveColor(base.canvas),
        surface = animateHiveColor(base.surface),
        surfaceWell = animateHiveColor(base.surfaceWell),
        rimSubtle = base.rimSubtle,
        inkPrimary = animateHiveColor(base.inkPrimary),
        inkSecondary = animateHiveColor(base.inkSecondary),
        accentPrimary = animateHiveColor(base.accentPrimary),
        onAccentPrimary = animateHiveColor(base.onAccentPrimary),
        accentVolt = base.accentVolt,
        statusOnline = base.statusOnline,
        statusOnlineTint = base.statusOnlineTint,
        statusCharging = base.statusCharging,
        statusChargingTint = base.statusChargingTint,
        statusOffline = base.statusOffline,
        statusOfflineTint = base.statusOfflineTint,
        laneShared = base.laneShared,
        laneSharedTint = base.laneSharedTint,
        laneLockbox = base.laneLockbox,
        laneLockboxTint = base.laneLockboxTint,
        laneLocal = base.laneLocal,
        laneLocalTint = base.laneLocalTint,
    )

    val view = LocalView.current
    if (!view.isInEditMode) {
        SideEffect {
            val window = (view.context as? Activity)?.window ?: return@SideEffect
            WindowCompat.getInsetsController(window, view).isAppearanceLightStatusBars = !darkTheme
        }
    }

    val m3Scheme = if (darkTheme) {
        darkColorScheme(
            primary = animatedColors.accentPrimary,
            onPrimary = animatedColors.onAccentPrimary,
            primaryContainer = animatedColors.surfaceWell,
            onPrimaryContainer = animatedColors.inkPrimary,
            secondary = animatedColors.laneLockbox,
            onSecondary = Color.Black,
            secondaryContainer = animatedColors.laneLockboxTint,
            onSecondaryContainer = animatedColors.laneLockbox,
            tertiary = animatedColors.statusOnline,
            background = animatedColors.canvas,
            onBackground = animatedColors.inkPrimary,
            surface = animatedColors.surface,
            onSurface = animatedColors.inkPrimary,
            surfaceVariant = animatedColors.surfaceWell,
            onSurfaceVariant = animatedColors.inkSecondary,
            error = animatedColors.statusOffline,
            outline = animatedColors.rimSubtle,
        )
    } else {
        lightColorScheme(
            primary = animatedColors.accentPrimary,
            onPrimary = animatedColors.onAccentPrimary,
            primaryContainer = animatedColors.surfaceWell,
            onPrimaryContainer = animatedColors.inkPrimary,
            secondary = animatedColors.laneLockbox,
            onSecondary = Color.White,
            secondaryContainer = animatedColors.laneLockboxTint,
            onSecondaryContainer = animatedColors.laneLockbox,
            tertiary = animatedColors.statusOnline,
            background = animatedColors.canvas,
            onBackground = animatedColors.inkPrimary,
            surface = animatedColors.surface,
            onSurface = animatedColors.inkPrimary,
            surfaceVariant = animatedColors.surfaceWell,
            onSurfaceVariant = animatedColors.inkSecondary,
            error = animatedColors.statusOffline,
            outline = animatedColors.rimSubtle,
        )
    }

    CompositionLocalProvider(
        LocalHiveColors provides animatedColors,
        LocalHiveDensity provides density,
        LocalUiMode provides mode,
    ) {
        MaterialTheme(
            colorScheme = m3Scheme,
            content = content,
        )
    }
}
