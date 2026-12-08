package com.s3hive.app.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.BatteryChargingFull
import androidx.compose.material.icons.filled.BatteryStd
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.PhoneAndroid
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.s3hive.app.core.HiveUiState
import com.s3hive.app.core.S3HiveViewModel
import com.s3hive.app.core.formatBytes
import com.s3hive.app.ui.components.HiveCard
import com.s3hive.app.ui.components.LivenessPill
import com.s3hive.app.ui.components.withTapFeedback
import com.s3hive.app.ui.theme.HiveMonoStyle
import com.s3hive.app.ui.theme.HiveTheme

@Composable
fun MobilePeerScreen(
    state: HiveUiState,
    vm: S3HiveViewModel,
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    val colors = HiveTheme.colors
    val density = HiveTheme.density

    LazyColumn(
        modifier = modifier.fillMaxSize(),
        contentPadding = PaddingValues(
            start = density.gutter,
            end = density.gutter,
            top = 6.dp,
            bottom = 28.dp,
        ),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item {
            Text(
                text = "Local Node Telemetry",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                color = colors.inkPrimary,
            )
            Text(
                text = "Battery-aware opportunistic storage & NAT-traversing iroh QUIC node",
                style = MaterialTheme.typography.bodySmall,
                color = colors.inkSecondary,
            )
        }

        // Live Power & Role Card
        item {
            HiveCard {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.weight(1f)) {
                        Icon(
                            imageVector = if (state.isCharging) Icons.Default.BatteryChargingFull else Icons.Default.BatteryStd,
                            contentDescription = null,
                            tint = if (state.isCharging) colors.statusOnline else colors.laneShared,
                            modifier = Modifier.size(28.dp),
                        )
                        Spacer(Modifier.width(10.dp))
                        Column {
                            Text(
                                text = "Role: ${state.storageRole.uppercase()}",
                                style = HiveMonoStyle.copy(fontSize = 15.sp, fontWeight = FontWeight.Bold),
                                color = colors.inkPrimary,
                            )
                            Text(
                                text = "${if (state.isCharging) "Charging" else "Battery"} ${state.batteryPercent}% · ${state.localShardCount} shards (${formatBytes(state.localBytesStored)})",
                                style = HiveMonoStyle.copy(fontSize = 11.sp),
                                color = colors.inkSecondary,
                            )
                        }
                    }
                    LivenessPill(online = state.p2pOnline)
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    listOf(
                        "mobile" to "Opportunistic",
                        "client_only" to "Client Only",
                        "dormant" to "Dormant",
                    ).forEach { (wire, label) ->
                        FilterChip(
                            selected = state.storageRole.equals(wire, ignoreCase = true),
                            onClick = withTapFeedback { vm.setStorageRoleAndQuota(wire, state.quotaMb) },
                            label = { Text(label) },
                        )
                    }
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            "Overnight Charging Sync (WorkManager)",
                            fontWeight = FontWeight.SemiBold,
                            style = MaterialTheme.typography.bodyMedium,
                            color = colors.inkPrimary,
                        )
                        Text(
                            text = "Syncs Hive shards and verifies PoR integrity only while plugged in",
                            style = MaterialTheme.typography.bodySmall,
                            color = colors.inkSecondary,
                        )
                    }
                    Switch(
                        checked = state.overnightSyncEnabled,
                        onCheckedChange = { vm.setOvernightSync(it) },
                    )
                }
            }
        }

        // Device Quota Selector
        item {
            HiveCard {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Icon(Icons.Default.PhoneAndroid, contentDescription = null, tint = colors.laneShared)
                    Text(
                        text = "Phone Storage Budget",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                        color = colors.inkPrimary,
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    listOf(
                        4_096L to "4 GB",
                        16_384L to "16 GB",
                        65_536L to "64 GB",
                    ).forEach { (mb, label) ->
                        FilterChip(
                            selected = state.quotaMb == mb,
                            onClick = withTapFeedback { vm.setStorageRoleAndQuota(state.storageRole, mb) },
                            label = { Text(label) },
                        )
                    }
                }
            }
        }

        // iroh QUIC P2P Endpoint Card
        item {
            HiveCard {
                Text(
                    text = "Global P2P Identity (iroh QUIC)",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                    color = colors.inkPrimary,
                )
                Text(
                    text = if (state.p2pOnline) "Online on Wi-Fi & 5G+ (zero port-forwarding needed)" else "Local mode (connect network to bring iroh online)",
                    style = MaterialTheme.typography.bodySmall,
                    color = if (state.p2pOnline) colors.statusOnline else colors.inkSecondary,
                )
                val ep = state.irohNodeId ?: "Starting iroh endpoint..."
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(colors.surfaceWell)
                        .padding(10.dp),
                ) {
                    Text(
                        text = ep,
                        style = HiveMonoStyle.copy(fontSize = 11.sp),
                        color = colors.inkPrimary,
                    )
                }
                if (state.irohNodeId != null) {
                    OutlinedButton(
                        onClick = withTapFeedback {
                            val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                            cm.setPrimaryClip(ClipData.newPlainText("S3-Hive iroh EndpointId", state.irohNodeId))
                        },
                        shape = CircleShape,
                        border = BorderStroke(1.dp, colors.rimSubtle),
                        modifier = Modifier
                            .fillMaxWidth()
                            .defaultMinSize(minHeight = 46.dp),
                    ) {
                        Icon(Icons.Default.ContentCopy, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Copy EndpointId")
                    }
                }
            }
        }
    }
}
