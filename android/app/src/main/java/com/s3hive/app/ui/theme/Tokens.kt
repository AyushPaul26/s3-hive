package com.s3hive.app.ui.theme

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

enum class UiMode {
    EVERYDAY,
    TECH,
}

@Immutable
data class HiveColors(
    val canvas: Color,
    val surface: Color,
    val surfaceWell: Color,
    val rimSubtle: Color,
    val inkPrimary: Color,
    val inkSecondary: Color,
    val accentPrimary: Color,
    val onAccentPrimary: Color,
    val accentVolt: Color,
    val statusOnline: Color,
    val statusOnlineTint: Color,
    val statusCharging: Color,
    val statusChargingTint: Color,
    val statusOffline: Color,
    val statusOfflineTint: Color,
    val laneShared: Color,
    val laneSharedTint: Color,
    val laneLockbox: Color,
    val laneLockboxTint: Color,
    val laneLocal: Color,
    val laneLocalTint: Color,
)

@Immutable
data class HiveDensity(
    val gutter: Dp,
    val cardRadius: Dp,
    val cardPadding: Dp,
    val rowMinHeight: Dp,
)

val EverydayDensity = HiveDensity(
    gutter = 20.dp,
    cardRadius = 16.dp,
    cardPadding = 16.dp,
    rowMinHeight = 62.dp,
)

val TechDensity = HiveDensity(
    gutter = 16.dp,
    cardRadius = 12.dp,
    cardPadding = 14.dp,
    rowMinHeight = 52.dp,
)

val WarmPaperLightColors = HiveColors(
    canvas = Color(0xFFF4F4EE),
    surface = Color(0xFFFCFCF9),
    surfaceWell = Color(0xFFEAEAE2),
    rimSubtle = Color(0x14171A14),
    inkPrimary = Color(0xFF171A14),
    inkSecondary = Color(0xFF52594B),
    accentPrimary = Color(0xFF1E231A),
    onAccentPrimary = Color(0xFFD2FF00),
    accentVolt = Color(0xFFD2FF00),
    statusOnline = Color(0xFF1E7F43),
    statusOnlineTint = Color(0xFFE4F4EA),
    statusCharging = Color(0xFFA65300),
    statusChargingTint = Color(0xFFFBF0E2),
    statusOffline = Color(0xFFC62828),
    statusOfflineTint = Color(0xFFFBE9E7),
    laneShared = Color(0xFF0E6BA8),
    laneSharedTint = Color(0xFFE5F2FA),
    laneLockbox = Color(0xFF623CEA),
    laneLockboxTint = Color(0xFFEFEAFE),
    laneLocal = Color(0xFF52594B),
    laneLocalTint = Color(0xFFE6E6DD),
)

val ObsidianDarkColors = HiveColors(
    canvas = Color(0xFF0D0F0B),
    surface = Color(0xFF141811),
    surfaceWell = Color(0xFF1E231A),
    rimSubtle = Color(0x22F4F4EE),
    inkPrimary = Color(0xFFF4F4EE),
    inkSecondary = Color(0xFFA6AE9D),
    accentPrimary = Color(0xFFD2FF00),
    onAccentPrimary = Color(0xFF0D0F0B),
    accentVolt = Color(0xFFD2FF00),
    statusOnline = Color(0xFF34D399),
    statusOnlineTint = Color(0x2434D399),
    statusCharging = Color(0xFFFBBF24),
    statusChargingTint = Color(0x24FBBF24),
    statusOffline = Color(0xFFFB7185),
    statusOfflineTint = Color(0x24FB7185),
    laneShared = Color(0xFF38BDF8),
    laneSharedTint = Color(0x2438BDF8),
    laneLockbox = Color(0xFFC084FC),
    laneLockboxTint = Color(0x24C084FC),
    laneLocal = Color(0xFFA6AE9D),
    laneLocalTint = Color(0x24A6AE9D),
)

val LocalHiveColors = staticCompositionLocalOf { WarmPaperLightColors }
val LocalHiveDensity = staticCompositionLocalOf { EverydayDensity }
val LocalUiMode = staticCompositionLocalOf { UiMode.EVERYDAY }

object HiveTheme {
    val colors: HiveColors
        @Composable get() = LocalHiveColors.current

    val density: HiveDensity
        @Composable get() = LocalHiveDensity.current

    val mode: UiMode
        @Composable get() = LocalUiMode.current

    val isTech: Boolean
        @Composable get() = mode == UiMode.TECH
}

val HiveMonoStyle = TextStyle(
    fontFamily = FontFamily.Monospace,
    fontFeatureSettings = "tnum",
)
