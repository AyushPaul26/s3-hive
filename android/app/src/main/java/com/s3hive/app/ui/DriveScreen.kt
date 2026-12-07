package com.s3hive.app.ui

import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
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
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.CreateNewFolder
import androidx.compose.material.icons.filled.DeleteOutline
import androidx.compose.material.icons.filled.Description
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.PhoneAndroid
import androidx.compose.material.icons.filled.Public
import androidx.compose.material.icons.filled.Share
import androidx.compose.material.icons.filled.Sync
import androidx.compose.material.icons.filled.UploadFile
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.s3hive.app.core.ActiveUploadItem
import com.s3hive.app.core.BrowseFileItem
import com.s3hive.app.core.HiveUiState
import com.s3hive.app.core.PrivacyLane
import com.s3hive.app.core.S3HiveViewModel
import com.s3hive.app.core.formatBytes
import com.s3hive.app.ui.theme.HiveBlue
import com.s3hive.app.ui.theme.HiveBlueSoft
import com.s3hive.app.ui.theme.HiveGreen
import com.s3hive.app.ui.theme.HivePurple
import com.s3hive.app.ui.theme.HivePurpleSoft
import com.s3hive.app.ui.theme.HiveSurface
import com.s3hive.app.ui.theme.HiveTextMuted

@Composable
fun DriveScreen(
    state: HiveUiState,
    vm: S3HiveViewModel,
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    val focus = LocalFocusManager.current
    var showNewFolder by remember { mutableStateOf(false) }
    var showNewSpace by remember { mutableStateOf(false) }
    var folderName by remember { mutableStateOf("") }
    var spaceName by remember { mutableStateOf("") }

    val docPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenMultipleDocuments()
    ) { uris ->
        uris.forEach { vm.uploadUri(it) }
    }

    LazyColumn(
        modifier = modifier.fillMaxSize(),
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        // Header + Quick Actions
        item {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(modifier = Modifier.weight(1f)) {
                    Text(
                        text = "My Drive",
                        style = MaterialTheme.typography.headlineSmall,
                        fontWeight = FontWeight.Bold,
                    )
                    Text(
                        text = "${state.aliveNodes} peer(s) online · ${state.profileLabel} · ${state.deviceLabel}",
                        style = MaterialTheme.typography.bodySmall,
                        color = HiveTextMuted,
                    )
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(
                        onClick = { vm.syncAllHives() },
                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 8.dp),
                    ) {
                        Icon(Icons.Default.Sync, contentDescription = "Sync", modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text(if (state.isSyncing) "Syncing" else "Sync")
                    }
                    Button(
                        onClick = { docPicker.launch(arrayOf("*/*")) },
                        contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp),
                    ) {
                        Icon(Icons.Default.UploadFile, contentDescription = "Upload", modifier = Modifier.size(16.dp))
                        Spacer(Modifier.width(6.dp))
                        Text("Upload")
                    }
                }
            }
        }

        // Space / Bucket Chips
        item {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                state.buckets.forEach { bucket ->
                    FilterChip(
                        selected = bucket == state.selectedBucket,
                        onClick = { vm.selectBucket(bucket) },
                        label = { Text(bucket) },
                    )
                }
                OutlinedButton(
                    onClick = { showNewSpace = true },
                    contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                ) {
                    Icon(Icons.Default.Add, contentDescription = "New Space", modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("Space")
                }
            }
        }

        // 3 Privacy Lanes Switcher
        item {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                PrivacyLane.entries.forEach { lane ->
                    val icon = when (lane) {
                        PrivacyLane.COMMON -> Icons.Default.Public
                        PrivacyLane.PRIVATE_VAULT -> Icons.Default.Lock
                        PrivacyLane.LOCAL_ONLY -> Icons.Default.PhoneAndroid
                    }
                    FilterChip(
                        selected = state.activeLane == lane,
                        onClick = { vm.selectLane(lane) },
                        leadingIcon = {
                            Icon(icon, contentDescription = null, modifier = Modifier.size(16.dp))
                        },
                        label = { Text(lane.label) },
                    )
                }
            }
        }

        // Breadcrumb + New Folder Row
        item {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Row(
                    modifier = Modifier
                        .weight(1f)
                        .horizontalScroll(rememberScrollState()),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    TextButton(onClick = { vm.navigateToPrefix("") }) {
                        Text(state.selectedBucket, fontWeight = FontWeight.SemiBold)
                    }
                    val parts = state.currentPrefix.trim('/').split('/').filter { it.isNotEmpty() }
                    var acc = ""
                    parts.forEach { seg ->
                        acc += "$seg/"
                        val target = acc
                        Text("/", color = HiveTextMuted)
                        TextButton(onClick = { vm.navigateToPrefix(target) }) {
                            Text(seg)
                        }
                    }
                }
                IconButton(onClick = { showNewFolder = true }) {
                    Icon(Icons.Default.CreateNewFolder, contentDescription = "New folder", tint = HiveBlue)
                }
            }
        }

        // Live Optimistic Upload Progress Cards
        if (state.activeUploads.isNotEmpty()) {
            items(state.activeUploads, key = { it.id }) { upload ->
                UploadProgressCard(upload)
            }
        }

        // Folders
        items(state.browse.folders, key = { "dir-$it" }) { folderNameItem ->
            val clean = folderNameItem.trimEnd('/').substringAfterLast('/')
            val nextPrefix = state.currentPrefix + clean + "/"
            Card(
                modifier = Modifier
                    .fillMaxWidth()
                    .clickable { vm.navigateToPrefix(nextPrefix) },
                colors = CardDefaults.cardColors(containerColor = HiveSurface),
                shape = RoundedCornerShape(14.dp),
            ) {
                Row(
                    modifier = Modifier.padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Box(
                        modifier = Modifier
                            .size(38.dp)
                            .clip(RoundedCornerShape(10.dp))
                            .background(HiveBlueSoft),
                        contentAlignment = Alignment.Center,
                    ) {
                        Icon(Icons.Default.Folder, contentDescription = null, tint = HiveBlue)
                    }
                    Spacer(Modifier.width(12.dp))
                    Text(
                        text = clean,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.SemiBold,
                        modifier = Modifier.weight(1f),
                    )
                }
            }
        }

        // Files
        if (state.browse.files.isEmpty() && state.browse.folders.isEmpty()) {
            item {
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    colors = CardDefaults.cardColors(containerColor = HiveSurface),
                    shape = RoundedCornerShape(16.dp),
                ) {
                    Column(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(24.dp),
                        horizontalAlignment = Alignment.CenterHorizontally,
                    ) {
                        Icon(
                            Icons.Default.UploadFile,
                            contentDescription = null,
                            tint = HiveBlue,
                            modifier = Modifier.size(36.dp),
                        )
                        Spacer(Modifier.height(10.dp))
                        Text(
                            text = "No files in ${state.activeLane.label} yet",
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.SemiBold,
                        )
                        Spacer(Modifier.height(4.dp))
                        Text(
                            text = state.activeLane.subtitle,
                            style = MaterialTheme.typography.bodySmall,
                            color = HiveTextMuted,
                        )
                        Spacer(Modifier.height(14.dp))
                        Button(onClick = { docPicker.launch(arrayOf("*/*")) }) {
                            Text("Choose Photos or Files")
                        }
                    }
                }
            }
        } else {
            items(state.browse.files, key = { it.key }) { file ->
                FileRowCard(
                    file = file,
                    onShare = {
                        vm.shareFile(file) { intent ->
                            context.startActivity(Intent.createChooser(intent, "Share ${file.name}"))
                        }
                    },
                    onDelete = { vm.deleteFile(file.key) },
                )
            }
        }
    }

    if (showNewFolder) {
        AlertDialog(
            onDismissRequest = { showNewFolder = false },
            title = { Text("New Folder") },
            text = {
                OutlinedTextField(
                    value = folderName,
                    onValueChange = { folderName = it },
                    label = { Text("Folder name") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                    keyboardActions = KeyboardActions(onDone = {
                        focus.clearFocus()
                        vm.createFolder(folderName)
                        folderName = ""
                        showNewFolder = false
                    }),
                )
            },
            confirmButton = {
                Button(onClick = {
                    focus.clearFocus()
                    vm.createFolder(folderName)
                    folderName = ""
                    showNewFolder = false
                }) { Text("Create") }
            },
            dismissButton = {
                TextButton(onClick = { showNewFolder = false }) { Text("Cancel") }
            },
        )
    }

    if (showNewSpace) {
        AlertDialog(
            onDismissRequest = { showNewSpace = false },
            title = { Text("New Space") },
            text = {
                OutlinedTextField(
                    value = spaceName,
                    onValueChange = { spaceName = it },
                    label = { Text("Space name (e.g. family-photos)") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                    keyboardActions = KeyboardActions(onDone = {
                        focus.clearFocus()
                        vm.createSpace(spaceName, state.groups.firstOrNull()?.id)
                        spaceName = ""
                        showNewSpace = false
                    }),
                )
            },
            confirmButton = {
                Button(onClick = {
                    focus.clearFocus()
                    vm.createSpace(spaceName, state.groups.firstOrNull()?.id)
                    spaceName = ""
                    showNewSpace = false
                }) { Text("Create") }
            },
            dismissButton = {
                TextButton(onClick = { showNewSpace = false }) { Text("Cancel") }
            },
        )
    }
}

@Composable
private fun UploadProgressCard(upload: ActiveUploadItem) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = HiveBlueSoft),
        shape = RoundedCornerShape(14.dp),
    ) {
        Column(modifier = Modifier.padding(14.dp)) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(
                    text = upload.fileName,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f),
                )
                Text(
                    text = upload.stageLabel,
                    style = MaterialTheme.typography.labelSmall,
                    color = if (upload.isComplete) HiveGreen else HiveBlue,
                    fontWeight = FontWeight.Medium,
                )
            }
            Spacer(Modifier.height(8.dp))
            LinearProgressIndicator(
                progress = { upload.progress },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(6.dp)
                    .clip(RoundedCornerShape(3.dp)),
                color = if (upload.isComplete) HiveGreen else HiveBlue,
            )
        }
    }
}

@Composable
private fun FileRowCard(
    file: BrowseFileItem,
    onShare: () -> Unit,
    onDelete: () -> Unit,
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        colors = CardDefaults.cardColors(containerColor = HiveSurface),
        shape = RoundedCornerShape(14.dp),
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 14.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                modifier = Modifier
                    .size(40.dp)
                    .clip(RoundedCornerShape(10.dp))
                    .background(if (file.scope == "private_vault") HivePurpleSoft else HiveBlueSoft),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    imageVector = if (file.scope == "private_vault") Icons.Default.Lock else Icons.Default.Description,
                    contentDescription = null,
                    tint = if (file.scope == "private_vault") HivePurple else HiveBlue,
                )
            }
            Spacer(Modifier.width(12.dp))
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = file.name,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Spacer(Modifier.height(2.dp))
                Row(
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = formatBytes(file.size),
                        style = MaterialTheme.typography.bodySmall,
                        color = HiveTextMuted,
                    )
                    if (file.uploadedFromDevice.isNotBlank()) {
                        Surface(
                            color = HiveBlueSoft,
                            shape = RoundedCornerShape(6.dp),
                        ) {
                            Text(
                                text = "from ${file.uploadedFromDevice}",
                                style = MaterialTheme.typography.labelSmall,
                                color = HiveBlue,
                                modifier = Modifier.padding(horizontal = 6.dp, vertical = 2.dp),
                            )
                        }
                    }
                }
            }
            IconButton(onClick = onShare) {
                Icon(Icons.Default.Share, contentDescription = "Share", tint = HiveBlue)
            }
            IconButton(onClick = onDelete) {
                Icon(Icons.Default.DeleteOutline, contentDescription = "Delete", tint = Color(0xFFDC2626))
            }
        }
    }
}
