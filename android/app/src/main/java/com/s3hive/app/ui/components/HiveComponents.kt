package com.s3hive.app.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AddCircleOutline
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.DeleteOutline
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.Sync
import androidx.compose.material.icons.filled.Tune
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.s3hive.app.core.HiveUiState
import com.s3hive.app.core.humanizeSpaceName
import com.s3hive.app.ui.theme.HiveMonoStyle
import com.s3hive.app.ui.theme.HiveTheme
import com.s3hive.app.ui.theme.UiMode
import java.util.Locale
import kotlin.math.PI
import kotlin.math.cos
import kotlin.math.sin

@Composable
fun HiveTopBar(
    state: HiveUiState,
    onOpenHiveSwitcher: () -> Unit,
    onOpenStatusSheet: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = HiveTheme.colors
    val tech = HiveTheme.isTech
    val activeGroup = state.groups.firstOrNull { it.id == state.selectedGroupId } ?: state.groups.firstOrNull()
    val hiveLabel = activeGroup?.name ?: humanizeSpaceName(state.selectedBucket)
    val onlineCount = activeGroup?.onlineDevices ?: state.aliveNodes
    val totalCount = activeGroup?.totalDevices ?: state.totalNodes

    Surface(
        color = colors.canvas,
        modifier = modifier.fillMaxWidth(),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .statusBarsPadding()
                .padding(horizontal = HiveTheme.density.gutter, vertical = 10.dp),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Surface(
                shape = CircleShape,
                color = colors.surface,
                border = BorderStroke(1.dp, colors.rimSubtle),
                modifier = Modifier
                    .defaultMinSize(minHeight = 42.dp)
                    .weight(1f, fill = false)
                    .clip(CircleShape)
                    .feedbackClickable(onOpenHiveSwitcher),
            ) {
                Row(
                    modifier = Modifier.padding(start = 12.dp, end = 10.dp, top = 8.dp, bottom = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Box(
                        modifier = Modifier
                            .size(8.dp)
                            .clip(CircleShape)
                            .background(if (onlineCount > 0) colors.statusOnline else colors.statusOffline),
                    )
                    Text(
                        text = hiveLabel,
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.SemiBold,
                        color = colors.inkPrimary,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Icon(
                        imageVector = Icons.Default.KeyboardArrowDown,
                        contentDescription = "Switch Circle",
                        tint = colors.inkSecondary,
                        modifier = Modifier.size(16.dp),
                    )
                }
            }

            Spacer(Modifier.width(10.dp))

            Surface(
                shape = CircleShape,
                color = if (tech) colors.surfaceWell else colors.surface,
                border = BorderStroke(1.dp, colors.rimSubtle),
                modifier = Modifier
                    .defaultMinSize(minHeight = 42.dp)
                    .clip(CircleShape)
                    .feedbackClickable(onOpenStatusSheet),
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Box(
                        modifier = Modifier
                            .size(7.dp)
                            .clip(CircleShape)
                            .background(
                                if (tech) colors.accentVolt
                                else if (onlineCount > 0) colors.statusOnline
                                else colors.statusOffline,
                            ),
                    )
                    Text(
                        text = if (tech) {
                            "${state.profileLabel} · TECH"
                        } else if (totalCount > 1) {
                            "$onlineCount/$totalCount Online"
                        } else {
                            if (state.p2pOnline) "Ready" else "Local"
                        },
                        style = if (tech) {
                            HiveMonoStyle.copy(fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                        } else {
                            MaterialTheme.typography.labelMedium.copy(fontWeight = FontWeight.SemiBold)
                        },
                        color = colors.inkPrimary,
                        maxLines = 1,
                    )
                    Icon(
                        imageVector = Icons.Default.Tune,
                        contentDescription = "Status and Mode",
                        tint = colors.inkSecondary,
                        modifier = Modifier.size(14.dp),
                    )
                }
            }
        }
    }
}

@Composable
fun HiveCard(
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    val colors = HiveTheme.colors
    val density = HiveTheme.density
    val shape = RoundedCornerShape(density.cardRadius)
    Surface(
        modifier = (if (onClick != null) modifier.clip(shape).feedbackClickable(onClick) else modifier)
            .fillMaxWidth(),
        shape = shape,
        color = colors.surface,
        border = BorderStroke(1.dp, colors.rimSubtle),
    ) {
        Column(
            modifier = Modifier.padding(density.cardPadding),
            verticalArrangement = Arrangement.spacedBy(10.dp),
            content = content,
        )
    }
}

@Composable
fun ModeSegmentedToggle(
    mode: UiMode,
    onSelect: (UiMode) -> Unit,
    modifier: Modifier = Modifier,
) {
    val colors = HiveTheme.colors
    Row(
        modifier = modifier
            .fillMaxWidth()
            .clip(CircleShape)
            .background(colors.surfaceWell)
            .border(1.dp, colors.rimSubtle, CircleShape)
            .padding(4.dp),
        horizontalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        listOf(
            UiMode.EVERYDAY to "Everyday",
            UiMode.TECH to "Tech / Pro",
        ).forEach { (itemMode, label) ->
            val selected = mode == itemMode
            Surface(
                modifier = Modifier
                    .weight(1f)
                    .defaultMinSize(minHeight = 40.dp)
                    .clip(CircleShape)
                    .feedbackClickable { onSelect(itemMode) },
                shape = CircleShape,
                color = if (selected) colors.accentPrimary else colors.surfaceWell,
            ) {
                Box(contentAlignment = Alignment.Center, modifier = Modifier.padding(vertical = 8.dp)) {
                    Text(
                        text = label,
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                        color = if (selected) colors.onAccentPrimary else colors.inkSecondary,
                    )
                }
            }
        }
    }
}

@Composable
fun LivenessPill(
    online: Boolean,
    labelOverride: String? = null,
    modifier: Modifier = Modifier,
) {
    val colors = HiveTheme.colors
    val fg = if (online) colors.statusOnline else colors.statusOffline
    val bg = if (online) colors.statusOnlineTint else colors.statusOfflineTint
    Surface(
        modifier = modifier,
        shape = CircleShape,
        color = bg,
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(5.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(6.dp)
                    .clip(CircleShape)
                    .background(fg),
            )
            Text(
                text = labelOverride ?: if (online) "Online" else "Offline",
                style = MaterialTheme.typography.labelSmall,
                fontWeight = FontWeight.SemiBold,
                color = fg,
            )
        }
    }
}

@Composable
fun PrivacyLaneBadge(
    scope: String,
    techMode: Boolean,
    modifier: Modifier = Modifier,
) {
    val colors = HiveTheme.colors
    val (label, fg, bg) = when (scope) {
        "private_vault" -> Triple(
            if (techMode) "Lockbox" else "Private",
            colors.laneLockbox,
            colors.laneLockboxTint,
        )
        "local_only" -> Triple(
            if (techMode) "Local" else "Phone Only",
            colors.laneLocal,
            colors.laneLocalTint,
        )
        else -> Triple(
            if (techMode) "Common" else "Shared",
            colors.laneShared,
            colors.laneSharedTint,
        )
    }
    Surface(
        modifier = modifier,
        shape = CircleShape,
        color = bg,
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelSmall,
            fontWeight = FontWeight.SemiBold,
            color = fg,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
        )
    }
}

@Composable
fun FileMonogramTile(
    fileName: String,
    contentType: String,
    size: Dp = 42.dp,
) {
    val colors = HiveTheme.colors
    val ext = fileName.substringAfterLast('.', "").lowercase(Locale.US)
    val (tag, fg, bg) = when {
        contentType.startsWith("image/", ignoreCase = true) ||
            ext in setOf("jpg", "jpeg", "png", "webp", "gif", "heic", "heif") ->
            Triple("IMG", colors.laneLockbox, colors.laneLockboxTint)
        contentType.startsWith("video/", ignoreCase = true) ||
            ext in setOf("mp4", "mov", "mkv", "webm") ->
            Triple("VID", colors.statusCharging, colors.statusChargingTint)
        contentType.startsWith("audio/", ignoreCase = true) ||
            ext in setOf("mp3", "wav", "flac", "m4a") ->
            Triple("AUD", colors.statusOnline, colors.statusOnlineTint)
        ext == "pdf" ->
            Triple("PDF", colors.statusOffline, colors.statusOfflineTint)
        ext in setOf("zip", "tar", "gz", "7z", "rar") ->
            Triple("ZIP", colors.statusCharging, colors.statusChargingTint)
        ext in setOf("txt", "md", "csv", "json", "doc", "docx") ->
            Triple("DOC", colors.laneShared, colors.laneSharedTint)
        else ->
            Triple("FILE", colors.inkSecondary, colors.surfaceWell)
    }

    Box(
        modifier = Modifier
            .size(size)
            .clip(RoundedCornerShape(10.dp))
            .background(bg),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = tag,
            style = HiveMonoStyle.copy(fontSize = 11.sp, fontWeight = FontWeight.Bold),
            color = fg,
        )
    }
}

@Composable
fun HiveHexEmblem(
    modifier: Modifier = Modifier,
    size: Dp = 64.dp,
) {
    val colors = HiveTheme.colors
    Canvas(modifier = modifier.size(size)) {
        val cx = this.size.width / 2f
        val cy = this.size.height / 2f
        val rOuter = this.size.minDimension * 0.42f
        val rInner = rOuter * 0.48f

        fun hexPath(radius: Float): Path = Path().apply {
            for (i in 0 until 6) {
                val angle = (PI / 3.0) * i - PI / 2.0
                val px = cx + (radius * cos(angle)).toFloat()
                val py = cy + (radius * sin(angle)).toFloat()
                if (i == 0) moveTo(px, py) else lineTo(px, py)
            }
            close()
        }

        drawPath(
            path = hexPath(rOuter),
            color = colors.inkPrimary,
            style = Stroke(width = 4.5f, cap = StrokeCap.Round, join = StrokeJoin.Round),
        )
        drawPath(
            path = hexPath(rInner),
            color = colors.accentVolt,
        )
        drawCircle(
            color = colors.inkSecondary.copy(alpha = 0.25f),
            radius = rOuter * 1.16f,
            center = Offset(cx, cy),
            style = Stroke(width = 1.5f),
        )
    }
}

@Composable
fun HiveEmptyState(
    title: String,
    subtitle: String,
    ctaLabel: String? = null,
    onCta: (() -> Unit)? = null,
    modifier: Modifier = Modifier,
) {
    val colors = HiveTheme.colors
    HiveCard(modifier = modifier) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = 18.dp, horizontal = 8.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            HiveHexEmblem(size = 58.dp)
            Text(
                text = title,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold,
                color = colors.inkPrimary,
                textAlign = TextAlign.Center,
            )
            Text(
                text = subtitle,
                style = MaterialTheme.typography.bodySmall,
                color = colors.inkSecondary,
                textAlign = TextAlign.Center,
            )
            if (ctaLabel != null && onCta != null) {
                Spacer(Modifier.height(4.dp))
                Button(
                    onClick = withTapFeedback(onCta),
                    shape = CircleShape,
                    colors = ButtonDefaults.buttonColors(
                        containerColor = colors.accentPrimary,
                        contentColor = colors.onAccentPrimary,
                    ),
                    modifier = Modifier.defaultMinSize(minHeight = 46.dp),
                ) {
                    Text(ctaLabel, fontWeight = FontWeight.SemiBold)
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun HiveSwitcherSheet(
    state: HiveUiState,
    onSelectGroup: (String) -> Unit,
    onOpenCirclesTab: () -> Unit,
    onDismiss: () -> Unit,
) {
    val colors = HiveTheme.colors
    val tech = HiveTheme.isTech
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        containerColor = colors.surface,
        contentColor = colors.inkPrimary,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .padding(horizontal = 20.dp)
                .padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text(
                text = if (tech) "Switch Active Hive" else "Choose Circle",
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold,
            )
            if (state.groups.isEmpty()) {
                Text(
                    text = if (tech) {
                        "No shared Hives joined yet. Join via QR or create one under Hives."
                    } else {
                        "You haven't joined any shared circles yet. Your files are safe in your Personal Drive."
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = colors.inkSecondary,
                )
            } else {
                state.groups.forEach { group ->
                    val selected = group.id == state.selectedGroupId
                    val shape = RoundedCornerShape(12.dp)
                    Surface(
                        modifier = Modifier
                            .fillMaxWidth()
                            .defaultMinSize(minHeight = 52.dp)
                            .clip(shape)
                            .feedbackClickable {
                                onSelectGroup(group.id)
                                onDismiss()
                            },
                        shape = shape,
                        color = if (selected) colors.surfaceWell else colors.surface,
                        border = BorderStroke(
                            1.dp,
                            if (selected) colors.accentPrimary else colors.rimSubtle,
                        ),
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 14.dp, vertical = 12.dp),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween,
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = group.name,
                                    style = MaterialTheme.typography.bodyMedium,
                                    fontWeight = FontWeight.SemiBold,
                                )
                                Text(
                                    text = "${group.onlineDevices}/${group.totalDevices} online",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = colors.inkSecondary,
                                )
                            }
                            if (selected) {
                                Icon(
                                    imageVector = Icons.Default.Check,
                                    contentDescription = "Selected",
                                    tint = colors.statusOnline,
                                )
                            }
                        }
                    }
                }
            }

            OutlinedButton(
                onClick = withTapFeedback {
                    onDismiss()
                    onOpenCirclesTab()
                },
                shape = CircleShape,
                modifier = Modifier
                    .fillMaxWidth()
                    .defaultMinSize(minHeight = 48.dp),
            ) {
                Icon(Icons.Default.AddCircleOutline, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text(if (tech) "Join or Create Hive" else "Join or Create a Circle")
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun QuickStatusAndModeSheet(
    state: HiveUiState,
    onSelectMode: (UiMode) -> Unit,
    onSyncNow: () -> Unit,
    onDismiss: () -> Unit,
) {
    val colors = HiveTheme.colors
    val tech = state.uiMode == UiMode.TECH
    val activeGroup = state.groups.firstOrNull { it.id == state.selectedGroupId } ?: state.groups.firstOrNull()
    val onlineCount = activeGroup?.onlineDevices ?: state.aliveNodes
    val totalCount = activeGroup?.totalDevices ?: state.totalNodes

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        containerColor = colors.surface,
        contentColor = colors.inkPrimary,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .padding(horizontal = 20.dp)
                .padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = if (tech) "Swarm Status & Mode" else "Backup Status",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                    )
                    Text(
                        text = if (tech) {
                            "${state.profileLabel} · ${state.localShardCount} local shards · ${if (state.isCharging) "Charging" else "Battery ${state.batteryPercent}%"}"
                        } else if (onlineCount > 0) {
                            "$onlineCount of $totalCount device${if (totalCount == 1) "" else "s"} ready to sync"
                        } else {
                            "Waiting for your other devices to come online"
                        },
                        style = MaterialTheme.typography.bodySmall,
                        color = colors.inkSecondary,
                    )
                }
                LivenessPill(online = onlineCount > 0 || state.p2pOnline)
            }

            Button(
                onClick = withTapFeedback {
                    onSyncNow()
                    onDismiss()
                },
                shape = CircleShape,
                colors = ButtonDefaults.buttonColors(
                    containerColor = colors.accentPrimary,
                    contentColor = colors.onAccentPrimary,
                ),
                modifier = Modifier
                    .fillMaxWidth()
                    .defaultMinSize(minHeight = 48.dp),
            ) {
                Icon(Icons.Default.Sync, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text(if (state.isSyncing) "Syncing Now..." else "Sync Now", fontWeight = FontWeight.SemiBold)
            }

            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(
                    text = "App Mode",
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = FontWeight.SemiBold,
                )
                Text(
                    text = if (tech) {
                        "Tech Mode shows RS parity math, storage breakdown bars, WORM snapshots, and node telemetry."
                    } else {
                        "Everyday Mode keeps backups simple. Flip to Tech / Pro anytime for swarm controls."
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = colors.inkSecondary,
                )
                Spacer(Modifier.height(2.dp))
                ModeSegmentedToggle(mode = state.uiMode, onSelect = onSelectMode)
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ConfirmDeleteSheet(
    fileName: String,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
) {
    val colors = HiveTheme.colors
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        containerColor = colors.surface,
        contentColor = colors.inkPrimary,
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .padding(horizontal = 20.dp)
                .padding(bottom = 24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Row(
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Icon(Icons.Default.DeleteOutline, contentDescription = null, tint = colors.statusOffline)
                Text(
                    text = "Delete \"$fileName\"?",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            Text(
                text = "This removes the file from your synced devices. If you saved a 30-day undo backup point, you can still restore it from Settings.",
                style = MaterialTheme.typography.bodySmall,
                color = colors.inkSecondary,
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                OutlinedButton(
                    onClick = withTapFeedback(onDismiss),
                    shape = CircleShape,
                    modifier = Modifier
                        .weight(1f)
                        .defaultMinSize(minHeight = 48.dp),
                ) {
                    Text("Cancel")
                }
                Button(
                    onClick = withTapFeedback {
                        onConfirm()
                        onDismiss()
                    },
                    shape = CircleShape,
                    colors = ButtonDefaults.buttonColors(
                        containerColor = colors.statusOffline,
                        contentColor = androidx.compose.ui.graphics.Color.White,
                    ),
                    modifier = Modifier
                        .weight(1f)
                        .defaultMinSize(minHeight = 48.dp),
                ) {
                    Text("Delete", fontWeight = FontWeight.SemiBold)
                }
            }
        }
    }
}
