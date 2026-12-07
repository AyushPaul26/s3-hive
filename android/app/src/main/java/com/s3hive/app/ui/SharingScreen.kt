package com.s3hive.app.ui

import android.content.ClipData
import android.content.ClipboardManager
import android.content.Context
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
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
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ContentCopy
import androidx.compose.material.icons.filled.Link
import androidx.compose.material.icons.filled.QrCodeScanner
import androidx.compose.material.icons.filled.Sync
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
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
import com.s3hive.app.core.HiveGroupItem
import com.s3hive.app.core.HiveUiState
import com.s3hive.app.core.S3HiveViewModel
import com.s3hive.app.core.formatBytes
import com.s3hive.app.ui.theme.HiveAmber
import com.s3hive.app.ui.theme.HiveBlue
import com.s3hive.app.ui.theme.HiveBlueSoft
import com.s3hive.app.ui.theme.HiveGreen
import com.s3hive.app.ui.theme.HiveGreenSoft
import com.s3hive.app.ui.theme.HivePurple
import com.s3hive.app.ui.theme.HivePurpleSoft
import com.s3hive.app.ui.theme.HiveSurface
import com.s3hive.app.ui.theme.HiveTextMuted

@Composable
fun SharingScreen(
    state: HiveUiState,
    vm: S3HiveViewModel,
    onOpenIdentityQrScanner: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    val focus = LocalFocusManager.current
    var showHiveQrScanner by remember { mutableStateOf(false) }
    var joinName by remember { mutableStateOf("") }
    var joinPass by remember { mutableStateOf("") }
    var joinHint by remember { mutableStateOf("") }
    var inviteLink by remember { mutableStateOf("") }
    var newHiveName by remember { mutableStateOf("") }
    var newHivePass by remember { mutableStateOf("") }

    LazyColumn(
        modifier = modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = "Hives & Sharing",
                        style = MaterialTheme.typography.headlineSmall,
                        fontWeight = FontWeight.Bold,
                    )
                    Text(
                        text = "Works over Wi-Fi LAN & 5G+ via iroh QUIC P2P",
                        style = MaterialTheme.typography.bodySmall,
                        color = HiveTextMuted,
                    )
                }
                OutlinedButton(onClick = { vm.syncAllHives() }) {
                    Icon(Icons.Default.Sync, contentDescription = "Sync", modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(if (state.isSyncing) "Syncing" else "Sync All")
                }
            }
        }

        // Active Hives
        items(state.groups, key = { it.id }) { group ->
            HiveGroupCard(
                group = group,
                myVaultId = state.vaultOwnerId,
                onCopyInvite = {
                    val cm = context.getSystemService(Context.CLIPBOARD_SERVICE) as ClipboardManager
                    cm.setPrimaryClip(ClipData.newPlainText("S3-Hive Invite", group.magnetUri))
                },
                onSetQuotaMb = { mb -> vm.setGroupQuotaMb(group.id, mb) },
                onScanIdentityQr = onOpenIdentityQrScanner,
            )
        }

        // Join via QR or Invite Link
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
                    Text(
                        text = "Join a Hive",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                    )
                    Button(
                        onClick = { showHiveQrScanner = true },
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Icon(Icons.Default.QrCodeScanner, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("Scan Hive Invite or Pairing QR")
                    }
                    OutlinedTextField(
                        value = inviteLink,
                        onValueChange = { inviteLink = it },
                        label = { Text("Or paste s3fly://join?... link") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                        keyboardActions = KeyboardActions(onDone = {
                            focus.clearFocus()
                            vm.handleScannedOrDeepLink(inviteLink)
                            inviteLink = ""
                        }),
                    )
                    if (inviteLink.isNotBlank()) {
                        OutlinedButton(
                            onClick = {
                                focus.clearFocus()
                                vm.handleScannedOrDeepLink(inviteLink)
                                inviteLink = ""
                            },
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Icon(Icons.Default.Link, contentDescription = null, modifier = Modifier.size(16.dp))
                            Spacer(Modifier.width(6.dp))
                            Text("Join From Link")
                        }
                    }

                    Spacer(Modifier.height(4.dp))
                    Text(
                        text = "Or join by Hive Name + Passphrase",
                        style = MaterialTheme.typography.labelMedium,
                        color = HiveTextMuted,
                    )
                    OutlinedTextField(
                        value = joinName,
                        onValueChange = { joinName = it },
                        label = { Text("Hive Name (e.g. My Hive)") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = joinPass,
                        onValueChange = { joinPass = it },
                        label = { Text("Shared Passphrase") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = joinHint,
                        onValueChange = { joinHint = it },
                        label = { Text("Optional Mac/PC LAN URL or iroh ID") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                        keyboardActions = KeyboardActions(onDone = { focus.clearFocus() }),
                    )
                    Button(
                        onClick = {
                            focus.clearFocus()
                            vm.joinHiveByPassphrase(joinName, joinPass, joinHint)
                        },
                        enabled = joinName.isNotBlank() && joinPass.isNotBlank(),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text("Join Hive")
                    }
                }
            }
        }

        // Create New Hive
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
                    Text(
                        text = "Create New Hive",
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                    )
                    OutlinedTextField(
                        value = newHiveName,
                        onValueChange = { newHiveName = it },
                        label = { Text("Hive Name") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = newHivePass,
                        onValueChange = { newHivePass = it },
                        label = { Text("Optional Passphrase") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                        keyboardActions = KeyboardActions(onDone = { focus.clearFocus() }),
                    )
                    OutlinedButton(
                        onClick = {
                            focus.clearFocus()
                            vm.createHive(newHiveName, newHivePass)
                            newHiveName = ""
                            newHivePass = ""
                        },
                        enabled = newHiveName.isNotBlank(),
                        modifier = Modifier.fillMaxWidth(),
                    ) {
                        Text("Create Hive")
                    }
                }
            }
        }
    }

    if (showHiveQrScanner) {
        QrScannerDialog(
            title = "Scan Hive or Identity QR",
            subtitle = "Point at a Mac, Linux, Windows, or iPhone S3-Hive QR code",
            onScanned = { scanned -> vm.handleScannedOrDeepLink(scanned) },
            onDismiss = { showHiveQrScanner = false },
        )
    }
}

@Composable
private fun HiveGroupCard(
    group: HiveGroupItem,
    myVaultId: String,
    onCopyInvite: () -> Unit,
    onSetQuotaMb: (Long) -> Unit,
    onScanIdentityQr: () -> Unit,
) {
    val st = group.storage
    val totalBar = (st.myDataBytes + st.othersDataBytes + st.parityOverheadBytes).coerceAtLeast(1L)
    val myFrac = (st.myDataBytes.toFloat() / totalBar).coerceIn(0f, 1f)
    val othersFrac = (st.othersDataBytes.toFloat() / totalBar).coerceIn(0f, 1f)
    val parityFrac = (st.parityOverheadBytes.toFloat() / totalBar).coerceIn(0f, 1f)

    val hasUnlinkedOtherDevice = group.devices.any { dev ->
        !dev.isLocal && (dev.ownerVaultId == null || dev.ownerVaultId != myVaultId)
    }

    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = HiveSurface),
        shape = RoundedCornerShape(16.dp),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = group.name,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                    )
                    Text(
                        text = "${group.onlineDevices}/${group.totalDevices} devices online · ${formatBytes(st.totalLocalBytes)} local",
                        style = MaterialTheme.typography.bodySmall,
                        color = HiveTextMuted,
                    )
                }
                OutlinedButton(
                    onClick = onCopyInvite,
                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp),
                ) {
                    Icon(Icons.Default.ContentCopy, contentDescription = null, modifier = Modifier.size(15.dp))
                    Spacer(Modifier.width(5.dp))
                    Text("Invite")
                }
            }

            // Visual Storage Breakdown Bar (My Data / For Others / Parity)
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(10.dp)
                    .clip(RoundedCornerShape(5.dp))
                    .background(HiveBlueSoft),
            ) {
                if (myFrac > 0f) {
                    Box(modifier = Modifier.weight(myFrac).height(10.dp).background(HiveBlue))
                }
                if (othersFrac > 0f) {
                    Box(modifier = Modifier.weight(othersFrac).height(10.dp).background(HivePurple))
                }
                if (parityFrac > 0f) {
                    Box(modifier = Modifier.weight(parityFrac).height(10.dp).background(HiveAmber))
                }
            }
            Text(
                text = "My data: ${formatBytes(st.myDataBytes)} (${st.myFilesCount}) · For others: ${formatBytes(st.othersDataBytes)} (${st.othersFilesCount}) · Parity: ${formatBytes(st.parityOverheadBytes)}",
                style = MaterialTheme.typography.labelSmall,
                color = HiveTextMuted,
            )

            // Per-Hive Storage Cap Chips
            val caps = listOf(
                5_120L to "5 GB",
                25_600L to "25 GB",
                102_400L to "100 GB",
                0L to "Unlimited",
            )
            val currentMb = (st.quotaBytes ?: 0L) / (1024L * 1024L)
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
            ) {
                caps.forEach { (mb, label) ->
                    FilterChip(
                        selected = currentMb == mb,
                        onClick = { onSetQuotaMb(mb) },
                        label = { Text(label) },
                    )
                }
            }

            // Devices in this Hive with Your device vs Other member pills
            group.devices.forEach { dev ->
                val isYours = dev.isLocal || (dev.ownerVaultId != null && dev.ownerVaultId == myVaultId)
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clip(RoundedCornerShape(10.dp))
                        .background(if (isYours) HiveBlueSoft.copy(alpha = 0.5f) else HivePurpleSoft.copy(alpha = 0.45f))
                        .padding(horizontal = 10.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween,
                ) {
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.weight(1f)) {
                        Box(
                            modifier = Modifier
                                .size(8.dp)
                                .clip(CircleShape)
                                .background(if (dev.online) HiveGreen else HiveTextMuted),
                        )
                        Spacer(Modifier.width(8.dp))
                        Column {
                            Text(
                                text = dev.deviceName,
                                style = MaterialTheme.typography.bodyMedium,
                                fontWeight = FontWeight.SemiBold,
                            )
                            Text(
                                text = dev.transport,
                                style = MaterialTheme.typography.labelSmall,
                                color = HiveTextMuted,
                            )
                        }
                    }
                    Surface(
                        color = if (isYours) HiveGreenSoft else HivePurpleSoft,
                        shape = RoundedCornerShape(8.dp),
                    ) {
                        Text(
                            text = if (isYours) "Your device" else "Other member",
                            style = MaterialTheme.typography.labelSmall,
                            color = if (isYours) HiveGreen else HivePurple,
                            fontWeight = FontWeight.SemiBold,
                            modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                        )
                    }
                }
            }

            if (hasUnlinkedOtherDevice) {
                OutlinedButton(
                    onClick = onScanIdentityQr,
                    modifier = Modifier.fillMaxWidth(),
                ) {
                    Icon(Icons.Default.QrCodeScanner, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text("Own that computer? Scan Pairing QR to Link")
                }
            }
        }
    }
}
