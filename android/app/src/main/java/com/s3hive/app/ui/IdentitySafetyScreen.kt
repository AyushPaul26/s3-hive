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
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.PhoneAndroid
import androidx.compose.material.icons.filled.QrCode2
import androidx.compose.material.icons.filled.QrCodeScanner
import androidx.compose.material.icons.filled.Restore
import androidx.compose.material.icons.filled.Science
import androidx.compose.material.icons.filled.Shield
import androidx.compose.material.icons.filled.VerifiedUser
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Slider
import androidx.compose.material3.Surface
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.s3hive.app.core.HiveUiState
import com.s3hive.app.core.S3HiveViewModel
import com.s3hive.app.core.formatBytes
import com.s3hive.app.ui.components.HiveCard
import com.s3hive.app.ui.components.ModeSegmentedToggle
import com.s3hive.app.ui.components.withTapFeedback
import com.s3hive.app.ui.theme.HiveMonoStyle
import com.s3hive.app.ui.theme.HiveTheme
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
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
    val colors = HiveTheme.colors
    val density = HiveTheme.density
    val tech = HiveTheme.isTech

    var showQrScanner by remember(openScannerImmediately) { mutableStateOf(openScannerImmediately) }
    var showMyQr by remember { mutableStateOf(false) }
    var showPhrase by remember { mutableStateOf(false) }
    var showDurabilitySheet by remember { mutableStateOf(false) }
    var pasteInput by remember { mutableStateOf("") }
    var snapLabel by remember { mutableStateOf("Undo Backup") }

    // Availability Lab sliders (shown only inside Tech Durability Calculator sheet)
    var simPeers by remember { mutableFloatStateOf(6f) }
    var simK by remember { mutableFloatStateOf(3f) }
    var simAvail by remember { mutableFloatStateOf(85f) }
    var simHetero by remember { mutableStateOf(true) }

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
                text = if (tech) "Safety & Identity" else "Settings",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                color = colors.inkPrimary,
            )
            Text(
                text = if (tech) {
                    "Cryptographic user identity, WORM snapshots, and PoR verification"
                } else {
                    "Link your computer, back up your recovery words, and manage storage"
                },
                style = MaterialTheme.typography.bodySmall,
                color = colors.inkSecondary,
            )
        }

        // App Experience / Mode Switch
        item {
            HiveCard {
                Text(
                    text = "App Mode",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                    color = colors.inkPrimary,
                )
                Text(
                    text = if (tech) {
                        "Tech Mode active: showing RS parity metrics, per-Hive storage caps, WORM snapshots, and Node telemetry."
                    } else {
                        "Everyday Mode active: calm, jargon-free backup. Switch to Tech / Pro anytime for advanced controls."
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = colors.inkSecondary,
                )
                ModeSegmentedToggle(
                    mode = state.uiMode,
                    onSelect = { vm.setUiMode(it) },
                )
            }
        }

        // Link My Devices
        item {
            HiveCard {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Icon(Icons.Default.VerifiedUser, contentDescription = null, tint = colors.laneLockbox)
                    Column {
                        Text(
                            text = if (tech) "Link My Devices (Same User Identity)" else "Link Your Computer or iPhone",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            color = colors.inkPrimary,
                        )
                        Text(
                            text = if (tech) {
                                "${state.userDisplayName} · ${state.vault.ownerId.take(18)}"
                            } else {
                                "Sync your Private files across all your own devices"
                            },
                            style = if (tech) HiveMonoStyle.copy(fontSize = 11.sp) else MaterialTheme.typography.bodySmall,
                            color = colors.inkSecondary,
                        )
                    }
                }

                Text(
                    text = if (tech) {
                        "Scan the Pairing QR from your Mac, Linux, Windows, or iPhone so your Private Lockbox and 'My data' unify with zero data loss."
                    } else {
                        "Open S3-Hive on your computer or other phone, show its Pairing QR, and scan it here so your Private files stay synced."
                    },
                    style = MaterialTheme.typography.bodySmall,
                    color = colors.inkSecondary,
                )

                Button(
                    onClick = withTapFeedback { showQrScanner = true },
                    shape = CircleShape,
                    colors = ButtonDefaults.buttonColors(
                        containerColor = colors.accentPrimary,
                        contentColor = colors.onAccentPrimary,
                    ),
                    modifier = Modifier
                        .fillMaxWidth()
                        .defaultMinSize(minHeight = 48.dp),
                ) {
                    Icon(Icons.Default.QrCodeScanner, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Scan Pairing QR", fontWeight = FontWeight.SemiBold)
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    OutlinedButton(
                        onClick = withTapFeedback { showMyQr = !showMyQr },
                        shape = CircleShape,
                        border = BorderStroke(1.dp, colors.rimSubtle),
                        modifier = Modifier
                            .weight(1f)
                            .defaultMinSize(minHeight = 44.dp),
                    ) {
                        Icon(Icons.Default.QrCode2, contentDescription = null, modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text(if (showMyQr) "Hide My QR" else "Show My QR")
                    }
                    OutlinedButton(
                        onClick = withTapFeedback {
                            val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                            cm.setPrimaryClip(ClipData.newPlainText("S3-Hive Pairing Link", state.vault.identityUri))
                        },
                        shape = CircleShape,
                        border = BorderStroke(1.dp, colors.rimSubtle),
                        modifier = Modifier
                            .weight(1f)
                            .defaultMinSize(minHeight = 44.dp),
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
                            .background(colors.laneLockboxTint)
                            .padding(14.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                    ) {
                        QrCodeCardImage(payload = state.vault.identityUri, size = 200.dp)
                        Spacer(Modifier.height(8.dp))
                        Text(
                            text = "Keep private: only scan on devices you own",
                            style = MaterialTheme.typography.labelSmall,
                            color = colors.laneLockbox,
                        )
                    }
                }

                OutlinedButton(
                    onClick = withTapFeedback { showPhrase = !showPhrase },
                    shape = CircleShape,
                    border = BorderStroke(1.dp, colors.rimSubtle),
                    modifier = Modifier
                        .fillMaxWidth()
                        .defaultMinSize(minHeight = 44.dp),
                ) {
                    Text(if (showPhrase) "Hide 16-Word Recovery Key" else "Back Up 16-Word Recovery Key")
                }

                if (showPhrase && state.vault.recoveryPhrase.isNotBlank()) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clip(RoundedCornerShape(12.dp))
                            .background(colors.surfaceWell)
                            .padding(12.dp),
                        verticalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        Text(
                            text = "Write these 16 words down somewhere safe. Nobody else has a copy.",
                            style = MaterialTheme.typography.labelSmall,
                            color = colors.inkSecondary,
                        )
                        Text(
                            text = state.vault.recoveryPhrase,
                            style = HiveMonoStyle.copy(fontSize = 12.sp, fontWeight = FontWeight.Medium),
                            color = colors.inkPrimary,
                        )
                    }
                }

                if (tech) {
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
                            onClick = withTapFeedback {
                                focus.clearFocus()
                                vm.linkUserIdentity(pasteInput)
                                pasteInput = ""
                            },
                            shape = CircleShape,
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Text("Link & Migrate Private Lockbox")
                        }
                    }
                }
            }
        }

        // Undo Backups / WORM Immutable Recovery Snapshots
        item {
            HiveCard {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Icon(Icons.Default.Shield, contentDescription = null, tint = colors.statusOnline)
                    Column {
                        Text(
                            text = if (tech) "WORM Immutable Snapshots" else "30-Day Undo Backup",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            color = colors.inkPrimary,
                        )
                        Text(
                            text = if (tech) {
                                "Write-once recovery checkpoints pinned against accidental or ransomware deletes"
                            } else {
                                "Lock a restore point so you can recover deleted files for 30 days"
                            },
                            style = MaterialTheme.typography.bodySmall,
                            color = colors.inkSecondary,
                        )
                    }
                }

                if (tech) {
                    OutlinedTextField(
                        value = snapLabel,
                        onValueChange = { snapLabel = it },
                        label = { Text("Snapshot label") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                        keyboardActions = KeyboardActions(onDone = { focus.clearFocus() }),
                    )
                }

                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(
                        onClick = withTapFeedback {
                            focus.clearFocus()
                            vm.createSnapshot(if (tech) snapLabel else "Safety Restore Point", 30)
                        },
                        shape = CircleShape,
                        colors = ButtonDefaults.buttonColors(
                            containerColor = colors.accentPrimary,
                            contentColor = colors.onAccentPrimary,
                        ),
                        modifier = Modifier
                            .weight(1f)
                            .defaultMinSize(minHeight = 46.dp),
                    ) {
                        Text(if (tech) "Lock 30d Snapshot" else "Save Restore Point", fontWeight = FontWeight.SemiBold)
                    }
                    if (tech) {
                        OutlinedButton(
                            onClick = withTapFeedback { vm.runMaintenanceNow() },
                            shape = CircleShape,
                            border = BorderStroke(1.dp, colors.rimSubtle),
                            modifier = Modifier
                                .weight(1f)
                                .defaultMinSize(minHeight = 46.dp),
                        ) {
                            Text("Run PoR Audit")
                        }
                    }
                }

                state.snapshots.forEach { snap ->
                    Surface(
                        shape = RoundedCornerShape(12.dp),
                        color = colors.surfaceWell,
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Column(modifier = Modifier.weight(1f)) {
                                Text(
                                    text = snap.label,
                                    fontWeight = FontWeight.SemiBold,
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = colors.inkPrimary,
                                )
                                Text(
                                    text = if (tech) {
                                        "${snap.objectCount} files · ${formatBytes(snap.totalBytes)} · ${snap.pinnedShardCount} pinned shards"
                                    } else {
                                        "${snap.objectCount} files · ${formatBytes(snap.totalBytes)}"
                                    },
                                    style = HiveMonoStyle.copy(fontSize = 11.sp),
                                    color = colors.inkSecondary,
                                )
                            }
                            OutlinedButton(
                                onClick = withTapFeedback { vm.restoreSnapshot(snap.snapshotId) },
                                shape = CircleShape,
                                border = BorderStroke(1.dp, colors.rimSubtle),
                                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp),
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

        // Everyday Mode puts simple Phone Storage & Overnight Charging toggle right here
        if (!tech) {
            item {
                HiveCard {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Icon(Icons.Default.PhoneAndroid, contentDescription = null, tint = colors.laneShared)
                        Text(
                            text = "Phone Storage & Battery",
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            color = colors.inkPrimary,
                        )
                    }
                    Text(
                        text = "Maximum space this phone keeps for synced backups",
                        style = MaterialTheme.typography.bodySmall,
                        color = colors.inkSecondary,
                    )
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
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = "Sync Only While Charging Overnight",
                                style = MaterialTheme.typography.bodyMedium,
                                fontWeight = FontWeight.SemiBold,
                                color = colors.inkPrimary,
                            )
                            Text(
                                text = "Saves battery during the day",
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
        }

        // Tech Mode places the Durability Calculator inside a secondary sheet trigger
        if (tech) {
            item {
                HiveCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp),
                            modifier = Modifier.weight(1f),
                        ) {
                            Icon(Icons.Default.Science, contentDescription = null, tint = colors.laneShared)
                            Column {
                                Text(
                                    text = "Availability & Durability Lab",
                                    style = MaterialTheme.typography.titleSmall,
                                    fontWeight = FontWeight.Bold,
                                    color = colors.inkPrimary,
                                )
                                Text(
                                    text = "${state.simResult.profileLabel} · ${String.format(Locale.US, "%.3f%%", state.simResult.readAvailabilityPercent)} read availability",
                                    style = HiveMonoStyle.copy(fontSize = 11.sp),
                                    color = colors.inkSecondary,
                                )
                            }
                        }
                        OutlinedButton(
                            onClick = withTapFeedback { showDurabilitySheet = true },
                            shape = CircleShape,
                            border = BorderStroke(1.dp, colors.rimSubtle),
                        ) {
                            Text("Open Lab")
                        }
                    }
                }
            }
        }
    }

    if (showDurabilitySheet) {
        val sim = state.simResult
        ModalBottomSheet(
            onDismissRequest = { showDurabilitySheet = false },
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
                    text = "Availability & Durability Lab",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Column {
                        Text("Read Availability", style = MaterialTheme.typography.labelSmall, color = colors.inkSecondary)
                        Text(
                            text = String.format(Locale.US, "%.3f%%", sim.readAvailabilityPercent),
                            style = HiveMonoStyle.copy(fontSize = 20.sp, fontWeight = FontWeight.Bold),
                            color = colors.statusOnline,
                        )
                    }
                    Column(horizontalAlignment = Alignment.End) {
                        Text("Profile · Tolerance", style = MaterialTheme.typography.labelSmall, color = colors.inkSecondary)
                        Text(
                            text = "${sim.profileLabel} · ${sim.failuresTolerated} losses",
                            style = HiveMonoStyle.copy(fontSize = 14.sp, fontWeight = FontWeight.SemiBold),
                        )
                    }
                }
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        "Home Fleet Mix (PC + Mac + Android + NAS + Cloud)",
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.weight(1f),
                    )
                    Switch(
                        checked = simHetero,
                        onCheckedChange = {
                            simHetero = it
                            vm.runSimulation(simPeers.toInt(), simK.toInt(), simAvail.toInt(), it)
                        },
                    )
                }
                if (!simHetero) {
                    Text("Peers: ${simPeers.toInt()}", style = MaterialTheme.typography.labelSmall, color = colors.inkSecondary)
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
                Text("Data shards (k): ${simK.toInt()}", style = MaterialTheme.typography.labelSmall, color = colors.inkSecondary)
                Slider(
                    value = simK,
                    onValueChange = {
                        simK = it
                        vm.runSimulation(simPeers.toInt(), it.toInt(), simAvail.toInt(), simHetero)
                    },
                    valueRange = 1f..(if (simHetero) 5f else (simPeers - 1f).coerceAtLeast(2f)),
                )
                Text("Average peer online: ${simAvail.toInt()}%", style = MaterialTheme.typography.labelSmall, color = colors.inkSecondary)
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

    if (showQrScanner) {
        QrScannerDialog(
            title = if (tech) "Scan User Identity Pairing QR" else "Scan Device Pairing QR",
            subtitle = "Links this phone with your Mac, PC, or iPhone Private files",
            onScanned = { scanned -> vm.handleScannedOrDeepLink(scanned) },
            onDismiss = {
                showQrScanner = false
                onScannerClosed()
            },
        )
    }
}
