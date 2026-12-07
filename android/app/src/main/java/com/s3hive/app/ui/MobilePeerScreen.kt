package com.s3hive.app.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.BatteryChargingFull
import androidx.compose.material.icons.filled.BatteryStd
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.PhoneAndroid
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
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
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.s3hive.app.core.HiveUiState
import com.s3hive.app.core.S3HiveViewModel
import com.s3hive.app.core.formatBytes
import com.s3hive.app.ui.theme.HiveBlue
import com.s3hive.app.ui.theme.HiveBlueSoft
import com.s3hive.app.ui.theme.HiveGreen
import com.s3hive.app.ui.theme.HiveSurface
import com.s3hive.app.ui.theme.HiveTextMuted

@Composable
fun MobilePeerScreen(
    state: HiveUiState,
    vm: S3HiveViewModel,
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current

    LazyColumn(
        modifier = modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item {
            Text(
                text = "Mobile Peer",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
            )
            Text(
                text = "Battery-aware opportunistic storage & NAT-traversing iroh QUIC node",
                style = MaterialTheme.typography.bodySmall,
                color = HiveTextMuted,
            )
        }

        // Live Power & Role Card
        item {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = HiveSurface),
                shape = RoundedCornerShape(16.dp),
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(
                            imageVector = if (state.isCharging) Icons.Default.BatteryChargingFull else Icons.Default.BatteryStd,
                            contentDescription = null,
                            tint = if (state.isCharging) HiveGreen else HiveBlue,
                            modifier = Modifier.size(28.dp),
                        )
                        Spacer(Modifier.width(10.dp))
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = "Role: ${state.storageRole.uppercase()}",
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold,
                            )
                            Text(
                                text = "${if (state.isCharging) "Charging" else "On Battery"} · ${state.batteryPercent}% · ${state.localShardCount} local shards (${formatBytes(state.localBytesStored)})",
                                style = MaterialTheme.typography.bodySmall,
                                color = HiveTextMuted,
                            )
                        }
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
                                onClick = { vm.setStorageRoleAndQuota(wire, state.quotaMb) },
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
                            Text("Overnight Charging Sync (WorkManager)", fontWeight = FontWeight.SemiBold, style = MaterialTheme.typography.bodyMedium)
                            Text(
                                text = "Syncs Hive shards and verifies PoR integrity only while plugged in",
                                style = MaterialTheme.typography.bodySmall,
                                color = HiveTextMuted,
                            )
                        }
                        Switch(
                            checked = state.overnightSyncEnabled,
                            onCheckedChange = { vm.setOvernightSync(it) },
                        )
                    }
                }
            }
        }

        // Device Quota Selector
        item {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = HiveSurface),
                shape = RoundedCornerShape(16.dp),
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Default.PhoneAndroid, contentDescription = null, tint = HiveBlue)
                        Spacer(Modifier.width(8.dp))
                        Text(
                            text = "Phone Storage Budget",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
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
                                onClick = { vm.setStorageRoleAndQuota(state.storageRole, mb) },
                                label = { Text(label) },
                            )
                        }
                    }
                }
            }
        }

        // iroh QUIC P2P Endpoint Card
        item {
            Card(
                modifier = Modifier.fillMaxWidth(),
                colors = CardDefaults.cardColors(containerColor = HiveSurface),
                shape = RoundedCornerShape(16.dp),
            ) {
                Column(
                    modifier = Modifier.padding(16.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    Text(
                        text = "Global P2P Identity (iroh QUIC)",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                    )
                    Text(
                        text = if (state.p2pOnline) "Online on Wi-Fi & 5G+ (zero port-forwarding needed)" else "Local mode (connect network to bring iroh online)",
                        style = MaterialTheme.typography.bodySmall,
                        color = if (state.p2pOnline) HiveGreen else HiveTextMuted,
                    )
                    val ep = state.irohNodeId ?: "Starting iroh endpoint..."
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(10.dp))
                            .background(HiveBlueSoft)
                            .padding(10.dp),
                    ) {
                        Text(
                            text = ep,
                            fontFamily = FontFamily.Monospace,
                            style = MaterialTheme.typography.labelSmall,
                        )
                    }
                    if (state.irohNodeId != null) {
                        Spacer(Modifier.height(2.dp))
                        OutlinedButton(
                            onClick = {
                                val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                                cm.setPrimaryClip(ClipData.newPlainText("S3-Hive iroh EndpointId", state.irohNodeId))
                            },
                            modifier = Modifier.fillMaxWidth(),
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
}
