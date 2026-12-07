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
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.QrCode2
import androidx.compose.material.icons.filled.QrCodeScanner
import androidx.compose.material.icons.filled.Restore
import androidx.compose.material.icons.filled.Shield
import androidx.compose.material.icons.filled.VerifiedUser
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import com.s3hive.app.core.HiveUiState
import com.s3hive.app.core.S3HiveViewModel
import com.s3hive.app.core.formatBytes
import com.s3hive.app.ui.theme.HiveBlue
import com.s3hive.app.ui.theme.HiveBlueSoft
import com.s3hive.app.ui.theme.HiveGreen
import com.s3hive.app.ui.theme.HivePurple
import com.s3hive.app.ui.theme.HivePurpleSoft
import com.s3hive.app.ui.theme.HiveSurface
import com.s3hive.app.ui.theme.HiveTextMuted
import java.util.Locale

@Composable
fun IdentitySafetyScreen(
    state: HiveUiState,
    vm: S3HiveViewModel,
    openScannerImmediately: Boolean,
    onScannerClosed: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    val focus = LocalFocusManager.current
    var showQrScanner by remember(openScannerImmediately) { mutableStateOf(openScannerImmediately) }
    var showMyQr by remember { mutableStateOf(false) }
    var showPhrase by remember { mutableStateOf(false) }
    var pasteInput by remember { mutableStateOf("") }
    var snapLabel by remember { mutableStateOf("Android WORM Backup") }

    // Availability Lab sliders
    var simPeers by remember { mutableFloatStateOf(6f) }
    var simK by remember { mutableFloatStateOf(3f) }
    var simAvail by remember { mutableFloatStateOf(85f) }
    var simHetero by remember { mutableStateOf(true) }

    LazyColumn(
        modifier = modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item {
            Text(
                text = "Identity & Safety",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
            )
            Text(
                text = "Zero-server cryptographic User Identity, WORM snapshots, and SLA lab",
                style = MaterialTheme.typography.bodySmall,
                color = HiveTextMuted,
            )
        }

        // Option A: Link My Devices (Same Cryptographic User Identity)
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
                        Icon(Icons.Default.VerifiedUser, contentDescription = null, tint = HivePurple)
                        Spacer(Modifier.width(8.dp))
                        Column {
                            Text(
                                text = "Link My Devices (Same User Identity)",
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold,
                            )
                            Text(
                                text = "${state.userDisplayName} · ${state.vault.ownerId.take(18)}",
                                style = MaterialTheme.typography.bodySmall,
                                color = HiveTextMuted,
                            )
                        }
                    }

                    Text(
                        text = "Scan the Pairing QR from your Mac, Linux, Windows, or iPhone so all of your own devices share one Private Lockbox and count together under My data. Existing Private files auto-migrate with zero data loss.",
                        style = MaterialTheme.typography.bodySmall,
                        color = HiveTextMuted,
                    )

                    Button(
                        onClick = { showQrScanner = true },
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Icon(Icons.Default.QrCodeScanner, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("Scan Pairing QR from Mac / PC / iPhone")
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        OutlinedButton(
                            onClick = { showMyQr = !showMyQr },
                            modifier = Modifier.weight(1f),
                        ) {
                            Icon(Icons.Default.QrCode2, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text(if (showMyQr) "Hide QR" else "Show My QR")
                        }
                        OutlinedButton(
                            onClick = {
                                val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                                cm.setPrimaryClip(ClipData.newPlainText("S3-Hive Pairing Link", state.vault.identityUri))
                            },
                            modifier = Modifier.weight(1f),
                        ) {
                            Icon(Icons.Default.ContentCopy, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Copy Link")
                        }
                    }

                    if (showMyQr && state.vault.identityUri.isNotBlank()) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(14.dp))
                                .background(HivePurpleSoft)
                                .padding(14.dp),
                            horizontalAlignment = Alignment.CenterHorizontally,
                        ) {
                            QrCodeCardImage(payload = state.vault.identityUri, size = 210.dp)
                            Spacer(Modifier.height(8.dp))
                            Text(
                                text = "Keep private: grants access to your Private Lockbox",
                                style = MaterialTheme.typography.labelSmall,
                                color = HivePurple,
                            )
                        }
                    }

                    OutlinedButton(
                        onClick = { showPhrase = !showPhrase },
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text(if (showPhrase) "Hide 16-Word Recovery Phrase" else "Reveal 16-Word Recovery Phrase")
                    }

                    if (showPhrase && state.vault.recoveryPhrase.isNotBlank()) {
                        Column(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(12.dp))
                                .background(HiveBlueSoft)
                                .padding(12.dp),
                        ) {
                            Text(
                                text = state.vault.recoveryPhrase,
                                fontFamily = FontFamily.Monospace,
                                style = MaterialTheme.typography.bodySmall,
                                fontWeight = FontWeight.Medium,
                            )
                        }
                    }

                    OutlinedTextField(
                        value = pasteInput,
                        onValueChange = { pasteInput = it },
                        label = { Text("Paste s3fly://identity?... or 16-word phrase") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                        keyboardActions = KeyboardActions(onDone = {
                            focus.clearFocus()
                            if (pasteInput.isNotBlank()) {
                                vm.linkUserIdentity(pasteInput)
                                pasteInput = ""
                            }
                        }),
                    )
                    if (pasteInput.isNotBlank()) {
                        Button(
                            onClick = {
                                focus.clearFocus()
                                vm.linkUserIdentity(pasteInput)
                                pasteInput = ""
                            },
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Text("Link & Migrate Private Lockbox")
                        }
                    }
                }
            }
        }

        // WORM Immutable Recovery Snapshots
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
                        Icon(Icons.Default.Shield, contentDescription = null, tint = HiveGreen)
                        Spacer(Modifier.width(8.dp))
                        Text(
                            text = "WORM Immutable Recovery Snapshots",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                        )
                    }
                    OutlinedTextField(
                        value = snapLabel,
                        onValueChange = { snapLabel = it },
                        label = { Text("Snapshot label") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                        keyboardActions = KeyboardActions(onDone = { focus.clearFocus() }),
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(
                            onClick = {
                                focus.clearFocus()
                                vm.createSnapshot(snapLabel, 30)
                            },
                            modifier = Modifier.weight(1f),
                        ) {
                            Text("Lock 30d Snapshot")
                        }
                        OutlinedButton(
                            onClick = { vm.runMaintenanceNow() },
                            modifier = Modifier.weight(1f),
                        ) {
                            Text("Run PoR Audit")
                        }
                    }
                    state.snapshots.forEach { snap ->
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(RoundedCornerShape(10.dp))
                                .background(HiveBlueSoft.copy(alpha = 0.5f))
                                .padding(10.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(snap.label, fontWeight = FontWeight.SemiBold, style = MaterialTheme.typography.bodyMedium)
                                Text(
                                    text = "${snap.objectCount} files · ${formatBytes(snap.totalBytes)} · ${snap.pinnedShardCount} pinned shards",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = HiveTextMuted,
                                )
                            }
                            OutlinedButton(
                                onClick = { vm.restoreSnapshot(snap.snapshotId) },
                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                            ) {
                                Icon(Icons.Default.Restore, contentDescription = null, modifier = Modifier.size(15.dp))
                                Spacer(Modifier.width(4.dp))
                                Text("Restore")
                            }
                        }
                    }
                }
            }
        }

        // Interactive Availability Lab (Exact Poisson-Binomial DP in Rust)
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
                        text = "Availability & Durability Lab",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                    )
                    val sim = state.simResult
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                    ) {
                        Column {
                            Text("Read Availability", style = MaterialTheme.typography.labelSmall, color = HiveTextMuted)
                            Text(
                                text = String.format(Locale.US, "%.3f%%", sim.readAvailabilityPercent),
                                style = MaterialTheme.typography.titleLarge,
                                fontWeight = FontWeight.Bold,
                                color = HiveBlue,
                            )
                        }
                        Column(horizontalAlignment = Alignment.End) {
                            Text("Profile · Tolerance", style = MaterialTheme.typography.labelSmall, color = HiveTextMuted)
                            Text(
                                text = "${sim.profileLabel} · ${sim.failuresTolerated} losses",
                                style = MaterialTheme.typography.titleSmall,
                                fontWeight = FontWeight.SemiBold,
                            )
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text("Home Fleet Mix (PC + Mac + Android + NAS + Cloud)", style = MaterialTheme.typography.bodySmall, modifier = Modifier.weight(1f))
                        Switch(
                            checked = simHetero,
                            onCheckedChange = {
                                simHetero = it
                                vm.runSimulation(simPeers.toInt(), simK.toInt(), simAvail.toInt(), it)
                            },
                        )
                    }

                    if (!simHetero) {
                        Text("Peers: ${simPeers.toInt()}", style = MaterialTheme.typography.labelSmall, color = HiveTextMuted)
                        Slider(
                            value = simPeers,
                            onValueChange = {
                                simPeers = it
                                if (simK >= it) simK = (it - 1f).coerceAtLeast(1f)
                                vm.runSimulation(it.toInt(), simK.toInt(), simAvail.toInt(), false)
                            },
                            valueRange = 3f..12f,
                        )
                    }

                    Text("Data shards (k): ${simK.toInt()}", style = MaterialTheme.typography.labelSmall, color = HiveTextMuted)
                    Slider(
                        value = simK,
                        onValueChange = {
                            simK = it
                            vm.runSimulation(simPeers.toInt(), it.toInt(), simAvail.toInt(), simHetero)
                        },
                        valueRange = 1f..(if (simHetero) 5f else (simPeers - 1f).coerceAtLeast(2f)),
                    )

                    Text("Average peer online: ${simAvail.toInt()}%", style = MaterialTheme.typography.labelSmall, color = HiveTextMuted)
                    Slider(
                        value = simAvail,
                        onValueChange = {
                            simAvail = it
                            vm.runSimulation(simPeers.toInt(), simK.toInt(), it.toInt(), simHetero)
                        },
                        valueRange = 30f..99f,
                    )
                }
            }
        }
    }

    if (showQrScanner) {
        QrScannerDialog(
            title = "Scan User Identity Pairing QR",
            subtitle = "Links this Android phone with your Mac, PC, or iPhone Private Lockbox",
            onScanned = { scanned -> vm.handleScannedOrDeepLink(scanned) },
            onDismiss = {
                showQrScanner = false
                onScannerClosed()
            },
        )
    }
}
