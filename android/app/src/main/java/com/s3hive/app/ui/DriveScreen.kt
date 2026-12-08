package com.s3hive.app.ui

import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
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
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.CreateNewFolder
import androidx.compose.material.icons.filled.DeleteOutline
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.GridView
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.OpenInNew
import androidx.compose.material.icons.filled.PhoneAndroid
import androidx.compose.material.icons.filled.Public
import androidx.compose.material.icons.filled.Share
import androidx.compose.material.icons.filled.Sync
import androidx.compose.material.icons.filled.UploadFile
import androidx.compose.material.icons.filled.ViewList
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.s3hive.app.core.ActiveUploadItem
import com.s3hive.app.core.BrowseFileItem
import com.s3hive.app.core.HiveUiState
import com.s3hive.app.core.PrivacyLane
import com.s3hive.app.core.S3HiveViewModel
import com.s3hive.app.core.formatBytes
import com.s3hive.app.core.humanizeSpaceName
import com.s3hive.app.ui.components.ConfirmDeleteSheet
import com.s3hive.app.ui.components.FileMonogramTile
import com.s3hive.app.ui.components.HiveCard
import com.s3hive.app.ui.components.HiveEmptyState
import com.s3hive.app.ui.components.LivenessPill
import com.s3hive.app.ui.components.PrivacyLaneBadge
import com.s3hive.app.ui.components.feedbackClickable
import com.s3hive.app.ui.components.withTapFeedback
import com.s3hive.app.ui.theme.HiveMonoStyle
import com.s3hive.app.ui.theme.HiveTheme
import java.util.Locale

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DriveScreen(
    state: HiveUiState,
    vm: S3HiveViewModel,
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    val focus = LocalFocusManager.current
    val colors = HiveTheme.colors
    val density = HiveTheme.density
    val tech = HiveTheme.isTech

    var showAddSheet by remember { mutableStateOf(false) }
    var showNewFolder by remember { mutableStateOf(false) }
    var showNewSpace by remember { mutableStateOf(false) }
    var folderName by remember { mutableStateOf("") }
    var spaceName by remember { mutableStateOf("") }
    var actionTargetFile by remember { mutableStateOf<BrowseFileItem?>(null) }
    var deleteConfirmFile by remember { mutableStateOf<BrowseFileItem?>(null) }

    val docPicker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenMultipleDocuments()
    ) { uris ->
        uris.forEach { vm.uploadUri(it) }
    }

    val activeGroup = state.groups.firstOrNull { it.id == state.selectedGroupId } ?: state.groups.firstOrNull()
    val scopedBuckets = remember(state.buckets, activeGroup) {
        val groupBuckets = activeGroup?.buckets?.filter { state.buckets.contains(it) }.orEmpty()
        if (groupBuckets.isNotEmpty()) groupBuckets else state.buckets
    }
    val onlineDevices = activeGroup?.onlineDevices ?: state.aliveNodes
    val totalDevices = activeGroup?.totalDevices ?: state.totalNodes

    val openOrShareFile: (BrowseFileItem) -> Unit = { file ->
        vm.openFile(file) { viewIntent ->
            runCatching {
                context.startActivity(Intent.createChooser(viewIntent, "Open ${file.name}"))
            }.onFailure {
                vm.shareFile(file) { shareIntent ->
                    context.startActivity(Intent.createChooser(shareIntent, "Share ${file.name}"))
                }
            }
        }
    }

    Box(modifier = modifier.fillMaxSize()) {
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            contentPadding = PaddingValues(
                start = density.gutter,
                end = density.gutter,
                top = 6.dp,
                bottom = 96.dp,
            ),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            // Trust-at-a-Glance Hero Card (Everyday) / Compact Swarm Summary (Tech)
            item {
                HiveCard {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                            Text(
                                text = when {
                                    state.activeUploads.isNotEmpty() || state.isSyncing -> "Syncing your files..."
                                    totalDevices > 1 && onlineDevices > 1 -> "Backed up across $onlineDevices devices"
                                    state.browse.files.isEmpty() -> "Ready for your first backup"
                                    else -> "Saved safely on this phone"
                                },
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.Bold,
                                color = colors.inkPrimary,
                            )
                            Text(
                                text = when (state.activeLane) {
                                    PrivacyLane.COMMON -> "Visible to members in this ${if (tech) "Hive" else "Circle"}."
                                    PrivacyLane.PRIVATE_VAULT -> "Encrypted for you only across your linked devices."
                                    PrivacyLane.LOCAL_ONLY -> "Kept only on this phone and never synced to peers."
                                },
                                style = MaterialTheme.typography.bodySmall,
                                color = colors.inkSecondary,
                            )
                        }
                        Spacer(Modifier.width(8.dp))
                        LivenessPill(
                            online = onlineDevices > 0 || state.p2pOnline,
                            labelOverride = if (state.isSyncing) "Syncing" else null,
                        )
                    }

                    if (tech) {
                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = colors.surfaceWell,
                            modifier = Modifier.fillMaxWidth(),
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 8.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically,
                            ) {
                                Text(
                                    text = "${state.profileLabel} · ${String.format(Locale.US, "%.1f", state.durabilityNines)} nines · ${state.localShardCount} shards (${formatBytes(state.localBytesStored)})",
                                    style = HiveMonoStyle.copy(fontSize = 11.sp),
                                    color = colors.inkSecondary,
                                    modifier = Modifier.weight(1f),
                                )
                                IconButton(
                                    onClick = withTapFeedback { vm.syncAllHives() },
                                    modifier = Modifier.size(32.dp),
                                ) {
                                    Icon(
                                        Icons.Default.Sync,
                                        contentDescription = "Sync",
                                        tint = colors.accentPrimary,
                                        modifier = Modifier.size(16.dp),
                                    )
                                }
                            }
                        }
                    }
                }
            }

            // Spaces / Folders Row (scoped to Active Circle / Hive)
            if (scopedBuckets.size > 1 || tech) {
                item {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        scopedBuckets.forEach { b ->
                            val selected = state.selectedBucket == b
                            FilterChip(
                                selected = selected,
                                onClick = withTapFeedback { vm.selectBucket(b) },
                                label = { Text(if (tech) b else humanizeSpaceName(b)) },
                            )
                        }
                        if (tech) {
                            OutlinedButton(
                                onClick = withTapFeedback { showNewSpace = true },
                                contentPadding = PaddingValues(horizontal = 10.dp, vertical = 6.dp),
                                shape = CircleShape,
                                border = BorderStroke(1.dp, colors.rimSubtle),
                            ) {
                                Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(14.dp))
                                Spacer(Modifier.width(4.dp))
                                Text("Space", style = MaterialTheme.typography.labelMedium)
                            }
                        }
                    }
                }
            }

            // Privacy Lane Switcher
            item {
                if (tech) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        PrivacyLane.entries.forEach { lane ->
                            val selected = state.activeLane == lane
                            FilterChip(
                                selected = selected,
                                onClick = withTapFeedback { vm.selectLane(lane) },
                                leadingIcon = {
                                    Icon(
                                        imageVector = when (lane) {
                                            PrivacyLane.COMMON -> Icons.Default.Public
                                            PrivacyLane.PRIVATE_VAULT -> Icons.Default.Lock
                                            PrivacyLane.LOCAL_ONLY -> Icons.Default.PhoneAndroid
                                        },
                                        contentDescription = null,
                                        modifier = Modifier.size(15.dp),
                                    )
                                },
                                label = { Text(lane.label) },
                            )
                        }
                    }
                } else {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .clip(CircleShape)
                                .background(colors.surfaceWell)
                                .border(1.dp, colors.rimSubtle, CircleShape)
                                .padding(4.dp),
                            horizontalArrangement = Arrangement.spacedBy(4.dp),
                        ) {
                            listOf(
                                PrivacyLane.COMMON to "Shared",
                                PrivacyLane.PRIVATE_VAULT to "Private (Just Me)",
                            ).forEach { (lane, label) ->
                                val selected = state.activeLane == lane
                                Surface(
                                    modifier = Modifier
                                        .weight(1f)
                                        .defaultMinSize(minHeight = 40.dp)
                                        .clip(CircleShape)
                                        .feedbackClickable { vm.selectLane(lane) },
                                    shape = CircleShape,
                                    color = if (selected) colors.accentPrimary else colors.surfaceWell,
                                ) {
                                    Row(
                                        modifier = Modifier.padding(vertical = 8.dp, horizontal = 10.dp),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.Center,
                                    ) {
                                        Icon(
                                            imageVector = if (lane == PrivacyLane.COMMON) Icons.Default.Public else Icons.Default.Lock,
                                            contentDescription = null,
                                            tint = if (selected) colors.onAccentPrimary else colors.inkSecondary,
                                            modifier = Modifier.size(15.dp),
                                        )
                                        Spacer(Modifier.width(6.dp))
                                        Text(
                                            text = label,
                                            style = MaterialTheme.typography.labelLarge,
                                            fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                                            color = if (selected) colors.onAccentPrimary else colors.inkSecondary,
                                            maxLines = 1,
                                        )
                                    }
                                }
                            }
                        }

                        if (state.activeLane == PrivacyLane.LOCAL_ONLY) {
                            Surface(
                                shape = CircleShape,
                                color = colors.laneLocalTint,
                                modifier = Modifier
                                    .clip(CircleShape)
                                    .feedbackClickable { vm.selectLane(PrivacyLane.COMMON) },
                            ) {
                                Text(
                                    text = "Viewing: This Phone Only (tap to return to Shared)",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = colors.laneLocal,
                                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                                )
                            }
                        }
                    }
                }
            }

            // Active Upload Progress Cards
            if (state.activeUploads.isNotEmpty()) {
                items(state.activeUploads, key = { it.id }) { up ->
                    UploadProgressCard(up)
                }
            }

            // Breadcrumb Trail + List / Photo Grid Toggle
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
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Surface(
                            shape = CircleShape,
                            color = if (state.currentPrefix.isEmpty()) colors.surfaceWell else colors.surface,
                            border = BorderStroke(1.dp, colors.rimSubtle),
                            modifier = Modifier
                                .clip(CircleShape)
                                .feedbackClickable { vm.navigateToPrefix("") },
                        ) {
                            Text(
                                text = if (tech) state.selectedBucket else humanizeSpaceName(state.selectedBucket),
                                style = MaterialTheme.typography.labelMedium,
                                fontWeight = FontWeight.SemiBold,
                                color = colors.inkPrimary,
                                modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                            )
                        }
                        if (state.currentPrefix.isNotEmpty()) {
                            val parts = state.currentPrefix.trimEnd('/').split('/')
                            var acc = ""
                            parts.forEach { part ->
                                acc += "$part/"
                                val target = acc
                                Text("/", color = colors.inkSecondary)
                                Surface(
                                    shape = CircleShape,
                                    color = colors.surfaceWell,
                                    modifier = Modifier
                                        .clip(CircleShape)
                                        .feedbackClickable { vm.navigateToPrefix(target) },
                                ) {
                                    Text(
                                        text = part,
                                        style = MaterialTheme.typography.labelMedium,
                                        fontWeight = FontWeight.Medium,
                                        color = colors.inkPrimary,
                                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                                    )
                                }
                            }
                        }
                    }

                    Row(verticalAlignment = Alignment.CenterVertically) {
                        if (!tech) {
                            TextButton(
                                onClick = withTapFeedback {
                                    vm.selectLane(
                                        if (state.activeLane == PrivacyLane.LOCAL_ONLY) PrivacyLane.COMMON
                                        else PrivacyLane.LOCAL_ONLY,
                                    )
                                },
                            ) {
                                Text(
                                    text = if (state.activeLane == PrivacyLane.LOCAL_ONLY) "Shared" else "This Phone",
                                    style = MaterialTheme.typography.labelSmall,
                                    color = colors.inkSecondary,
                                )
                            }
                        }
                        IconButton(
                            onClick = withTapFeedback { vm.setGridView(!state.isGridView) },
                            modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp),
                        ) {
                            Icon(
                                imageVector = if (state.isGridView) Icons.Default.ViewList else Icons.Default.GridView,
                                contentDescription = if (state.isGridView) "Switch to List" else "Switch to Grid",
                                tint = colors.inkPrimary,
                            )
                        }
                    }
                }
            }

            // Empty State
            if (state.browse.folders.isEmpty() && state.browse.files.isEmpty()) {
                item {
                    HiveEmptyState(
                        title = when (state.activeLane) {
                            PrivacyLane.PRIVATE_VAULT -> "Your private vault is empty"
                            PrivacyLane.LOCAL_ONLY -> "Nothing stored only on this phone"
                            PrivacyLane.COMMON -> "No shared files yet"
                        },
                        subtitle = when (state.activeLane) {
                            PrivacyLane.PRIVATE_VAULT -> "Photos or documents you add here are locked exclusively to your own linked devices."
                            PrivacyLane.LOCAL_ONLY -> "Files added here stay offline on this phone without syncing to any Circle."
                            PrivacyLane.COMMON -> "Tap + below to add photos or files and sync them across your online devices."
                        },
                        ctaLabel = "Add Photos or Files",
                        onCta = { docPicker.launch(arrayOf("*/*")) },
                    )
                }
            }

            // Folders
            items(state.browse.folders, key = { "dir:$it" }) { folder ->
                val clean = folder.trimEnd('/').substringAfterLast('/')
                HiveCard(
                    onClick = {
                        val next = if (folder.endsWith('/')) folder else "$folder/"
                        vm.navigateToPrefix(next)
                    },
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        Box(
                            modifier = Modifier
                                .size(42.dp)
                                .clip(RoundedCornerShape(10.dp))
                                .background(colors.laneSharedTint),
                            contentAlignment = Alignment.Center,
                        ) {
                            Icon(Icons.Default.Folder, contentDescription = null, tint = colors.laneShared)
                        }
                        Column(modifier = Modifier.weight(1f)) {
                            Text(
                                text = clean,
                                style = MaterialTheme.typography.bodyMedium,
                                fontWeight = FontWeight.SemiBold,
                                color = colors.inkPrimary,
                            )
                            Text(
                                text = "Folder",
                                style = MaterialTheme.typography.labelSmall,
                                color = colors.inkSecondary,
                            )
                        }
                    }
                }
            }

            // Files: 3-Column Photo/File Grid OR Clean List Rows
            if (state.isGridView) {
                val rows = state.browse.files.chunked(3)
                items(rows.size) { rowIdx ->
                    val chunk = rows[rowIdx]
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        chunk.forEach { file ->
                            FileGridTile(
                                file = file,
                                techMode = tech,
                                modifier = Modifier.weight(1f),
                                onOpen = { openOrShareFile(file) },
                                onMore = { actionTargetFile = file },
                            )
                        }
                        repeat(3 - chunk.size) {
                            Spacer(Modifier.weight(1f))
                        }
                    }
                }
            } else {
                items(state.browse.files, key = { "file:${it.key}" }) { file ->
                    FileRowCard(
                        file = file,
                        techMode = tech,
                        onOpen = { openOrShareFile(file) },
                        onMore = { actionTargetFile = file },
                    )
                }
            }
        }

        // Thumb-friendly primary "+" CTA
        ExtendedFloatingActionButton(
            onClick = withTapFeedback { showAddSheet = true },
            containerColor = colors.accentPrimary,
            contentColor = colors.onAccentPrimary,
            shape = CircleShape,
            modifier = Modifier
                .align(Alignment.BottomEnd)
                .padding(end = density.gutter, bottom = 16.dp),
        ) {
            Icon(Icons.Default.Add, contentDescription = "Add")
            Spacer(Modifier.width(8.dp))
            Text("Add", fontWeight = FontWeight.Bold)
        }
    }

    // Add Sheet (Upload / New Folder / New Space)
    if (showAddSheet) {
        ModalBottomSheet(
            onDismissRequest = { showAddSheet = false },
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
                    text = "Add to ${if (tech) state.selectedBucket else humanizeSpaceName(state.selectedBucket)}",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                )
                Button(
                    onClick = withTapFeedback {
                        showAddSheet = false
                        docPicker.launch(arrayOf("*/*"))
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
                    Icon(Icons.Default.UploadFile, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Upload Photos or Files", fontWeight = FontWeight.SemiBold)
                }
                OutlinedButton(
                    onClick = withTapFeedback {
                        showAddSheet = false
                        showNewFolder = true
                    },
                    shape = CircleShape,
                    border = BorderStroke(1.dp, colors.rimSubtle),
                    modifier = Modifier
                        .fillMaxWidth()
                        .defaultMinSize(minHeight = 48.dp),
                ) {
                    Icon(Icons.Default.CreateNewFolder, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("New Folder")
                }
                if (tech) {
                    OutlinedButton(
                        onClick = withTapFeedback {
                            showAddSheet = false
                            showNewSpace = true
                        },
                        shape = CircleShape,
                        border = BorderStroke(1.dp, colors.rimSubtle),
                        modifier = Modifier
                            .fillMaxWidth()
                            .defaultMinSize(minHeight = 48.dp),
                    ) {
                        Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(18.dp))
                        Spacer(Modifier.width(8.dp))
                        Text("New Space (Bucket)")
                    }
                }
            }
        }
    }

    // File Overflow Actions Sheet (Open / Share / Delete with confirm)
    actionTargetFile?.let { file ->
        ModalBottomSheet(
            onDismissRequest = { actionTargetFile = null },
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
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    FileMonogramTile(fileName = file.name, contentType = file.contentType)
                    Column(modifier = Modifier.weight(1f)) {
                        Text(
                            text = file.name,
                            style = MaterialTheme.typography.titleSmall,
                            fontWeight = FontWeight.Bold,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                        )
                        Text(
                            text = formatBytes(file.size),
                            style = HiveMonoStyle.copy(fontSize = 12.sp),
                            color = colors.inkSecondary,
                        )
                    }
                    PrivacyLaneBadge(scope = file.scope, techMode = tech)
                }

                Button(
                    onClick = withTapFeedback {
                        actionTargetFile = null
                        openOrShareFile(file)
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
                    Icon(Icons.Default.OpenInNew, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Open Preview", fontWeight = FontWeight.SemiBold)
                }

                OutlinedButton(
                    onClick = withTapFeedback {
                        actionTargetFile = null
                        vm.shareFile(file) { shareIntent ->
                            context.startActivity(Intent.createChooser(shareIntent, "Share ${file.name}"))
                        }
                    },
                    shape = CircleShape,
                    border = BorderStroke(1.dp, colors.rimSubtle),
                    modifier = Modifier
                        .fillMaxWidth()
                        .defaultMinSize(minHeight = 48.dp),
                ) {
                    Icon(Icons.Default.Share, contentDescription = null, modifier = Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Share File")
                }

                OutlinedButton(
                    onClick = withTapFeedback {
                        actionTargetFile = null
                        deleteConfirmFile = file
                    },
                    shape = CircleShape,
                    border = BorderStroke(1.dp, colors.statusOffline.copy(alpha = 0.4f)),
                    modifier = Modifier
                        .fillMaxWidth()
                        .defaultMinSize(minHeight = 48.dp),
                ) {
                    Icon(
                        Icons.Default.DeleteOutline,
                        contentDescription = null,
                        tint = colors.statusOffline,
                        modifier = Modifier.size(18.dp),
                    )
                    Spacer(Modifier.width(8.dp))
                    Text("Delete", color = colors.statusOffline, fontWeight = FontWeight.SemiBold)
                }
            }
        }
    }

    deleteConfirmFile?.let { target ->
        ConfirmDeleteSheet(
            fileName = target.name,
            onConfirm = { vm.deleteFile(target.key) },
            onDismiss = { deleteConfirmFile = null },
        )
    }

    if (showNewFolder) {
        AlertDialog(
            onDismissRequest = { showNewFolder = false },
            title = { Text("Create Folder") },
            text = {
                OutlinedTextField(
                    value = folderName,
                    onValueChange = { folderName = it },
                    label = { Text("Folder name") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                    keyboardActions = KeyboardActions(onDone = { focus.clearFocus() }),
                )
            },
            confirmButton = {
                Button(
                    onClick = withTapFeedback {
                        vm.createFolder(folderName)
                        folderName = ""
                        showNewFolder = false
                    },
                ) { Text("Create") }
            },
            dismissButton = {
                TextButton(onClick = withTapFeedback { showNewFolder = false }) { Text("Cancel") }
            },
        )
    }

    if (showNewSpace) {
        AlertDialog(
            onDismissRequest = { showNewSpace = false },
            title = { Text("Create Space (Bucket)") },
            text = {
                OutlinedTextField(
                    value = spaceName,
                    onValueChange = { spaceName = it },
                    label = { Text("Space name (e.g. family-photos)") },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                    keyboardActions = KeyboardActions(onDone = { focus.clearFocus() }),
                )
            },
            confirmButton = {
                Button(
                    onClick = withTapFeedback {
                        vm.createSpace(spaceName, state.selectedGroupId)
                        spaceName = ""
                        showNewSpace = false
                    },
                ) { Text("Create") }
            },
            dismissButton = {
                TextButton(onClick = withTapFeedback { showNewSpace = false }) { Text("Cancel") }
            },
        )
    }
}

@Composable
private fun UploadProgressCard(item: ActiveUploadItem) {
    val colors = HiveTheme.colors
    HiveCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = item.fileName,
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.SemiBold,
                color = colors.inkPrimary,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                modifier = Modifier.weight(1f),
            )
            Text(
                text = item.stageLabel,
                style = MaterialTheme.typography.labelSmall,
                color = if (item.isComplete) colors.statusOnline else colors.inkSecondary,
            )
        }
        LinearProgressIndicator(
            progress = { item.progress },
            color = colors.accentPrimary,
            trackColor = colors.surfaceWell,
            modifier = Modifier
                .fillMaxWidth()
                .height(6.dp)
                .clip(CircleShape),
        )
    }
}

@Composable
private fun FileRowCard(
    file: BrowseFileItem,
    techMode: Boolean,
    onOpen: () -> Unit,
    onMore: () -> Unit,
) {
    val colors = HiveTheme.colors
    val density = HiveTheme.density
    val shape = RoundedCornerShape(density.cardRadius)
    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = density.rowMinHeight)
            .clip(shape)
            .feedbackClickable(onOpen),
        shape = shape,
        color = colors.surface,
        border = BorderStroke(1.dp, colors.rimSubtle),
    ) {
        Row(
            modifier = Modifier.padding(start = 12.dp, end = 4.dp, top = 10.dp, bottom = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            FileMonogramTile(fileName = file.name, contentType = file.contentType)
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                Text(
                    text = file.name,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold,
                    color = colors.inkPrimary,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Text(
                        text = if (techMode && file.uploadedFromDevice.isNotBlank()) {
                            "${formatBytes(file.size)} · ${file.uploadedFromDevice}"
                        } else {
                            formatBytes(file.size)
                        },
                        style = HiveMonoStyle.copy(fontSize = 11.sp),
                        color = colors.inkSecondary,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    PrivacyLaneBadge(scope = file.scope, techMode = techMode)
                }
            }
            IconButton(
                onClick = withTapFeedback(onMore),
                modifier = Modifier.defaultMinSize(minWidth = 48.dp, minHeight = 48.dp),
            ) {
                Icon(
                    Icons.Default.MoreVert,
                    contentDescription = "File options",
                    tint = colors.inkSecondary,
                )
            }
        }
    }
}

@Composable
private fun FileGridTile(
    file: BrowseFileItem,
    techMode: Boolean,
    modifier: Modifier = Modifier,
    onOpen: () -> Unit,
    onMore: () -> Unit,
) {
    val colors = HiveTheme.colors
    val shape = RoundedCornerShape(14.dp)
    Surface(
        modifier = modifier
            .aspectRatio(0.92f)
            .clip(shape)
            .feedbackClickable(onOpen),
        shape = shape,
        color = colors.surface,
        border = BorderStroke(1.dp, colors.rimSubtle),
    ) {
        Box(modifier = Modifier.fillMaxSize().padding(8.dp)) {
            Column(
                modifier = Modifier.fillMaxSize(),
                verticalArrangement = Arrangement.SpaceBetween,
                horizontalAlignment = Alignment.CenterHorizontally,
            ) {
                Spacer(Modifier.height(10.dp))
                FileMonogramTile(fileName = file.name, contentType = file.contentType, size = 46.dp)
                Column(modifier = Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(
                        text = file.name,
                        style = MaterialTheme.typography.labelSmall,
                        fontWeight = FontWeight.SemiBold,
                        color = colors.inkPrimary,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis,
                    )
                    Text(
                        text = formatBytes(file.size),
                        style = HiveMonoStyle.copy(fontSize = 10.sp),
                        color = colors.inkSecondary,
                    )
                }
            }
            Box(
                modifier = Modifier
                    .align(Alignment.TopEnd)
                    .size(28.dp)
                    .clip(CircleShape)
                    .feedbackClickable(onMore),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    Icons.Default.MoreVert,
                    contentDescription = "File options",
                    tint = colors.inkSecondary,
                    modifier = Modifier.size(16.dp),
                )
            }
            if (file.scope == "private_vault") {
                Box(
                    modifier = Modifier
                        .align(Alignment.TopStart)
                        .clip(CircleShape)
                        .background(colors.laneLockboxTint)
                        .padding(4.dp),
                ) {
                    Icon(
                        Icons.Default.Lock,
                        contentDescription = if (techMode) "Private Lockbox" else "Private",
                        tint = colors.laneLockbox,
                        modifier = Modifier.size(11.dp),
                    )
                }
            }
        }
    }
}
