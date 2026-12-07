package com.s3hive.app.ui.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val HiveBg = Color(0xFFF5F6F8)
val HiveSurface = Color(0xFFFFFFFF)
val HiveBlue = Color(0xFF0A84FF)
val HiveBlueSoft = Color(0xFFEAF3FF)
val HiveGreen = Color(0xFF16A34A)
val HiveGreenSoft = Color(0xFFEAFBF0)
val HivePurple = Color(0xFF7C3AED)
val HivePurpleSoft = Color(0xFFF3ECFF)
val HiveAmber = Color(0xFFD97706)
val HiveAmberSoft = Color(0xFFFEF3C7)
val HiveRed = Color(0xFFDC2626)
val HiveTextPrimary = Color(0xFF111827)
val HiveTextMuted = Color(0xFF6B7280)
val HiveDivider = Color(0xFFE5E7EB)

private val DaylightScheme = lightColorScheme(
    primary = HiveBlue,
    onPrimary = Color.White,
    primaryContainer = HiveBlueSoft,
    onPrimaryContainer = HiveBlue,
    secondary = HivePurple,
    onSecondary = Color.White,
    secondaryContainer = HivePurpleSoft,
    onSecondaryContainer = HivePurple,
    tertiary = HiveGreen,
    background = HiveBg,
    onBackground = HiveTextPrimary,
    surface = HiveSurface,
    onSurface = HiveTextPrimary,
    surfaceVariant = Color(0xFFECEFF4),
    onSurfaceVariant = HiveTextMuted,
    error = HiveRed,
    outline = HiveDivider,
)

@Composable
fun S3HiveTheme(content: @Composable () -> Unit) {
    MaterialTheme(
        colorScheme = DaylightScheme,
        content = content,
    )
}
