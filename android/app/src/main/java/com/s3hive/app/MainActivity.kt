package com.s3hive.app

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Cloud
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.PhoneAndroid
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.VerifiedUser
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.s3hive.app.core.S3HiveViewModel
import com.s3hive.app.ui.DriveScreen
import com.s3hive.app.ui.IdentitySafetyScreen
import com.s3hive.app.ui.MobilePeerScreen
import com.s3hive.app.ui.OnboardingScreen
import com.s3hive.app.ui.SharingScreen
import com.s3hive.app.ui.components.HiveSwitcherSheet
import com.s3hive.app.ui.components.HiveTopBar
import com.s3hive.app.ui.components.QuickStatusAndModeSheet
import com.s3hive.app.ui.components.withTapFeedback
import com.s3hive.app.ui.theme.HiveTheme
import com.s3hive.app.ui.theme.S3HiveTheme
import com.s3hive.app.ui.theme.UiMode

class MainActivity : ComponentActivity() {
    private val vm: S3HiveViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        handleIncomingIntent(intent)
        setContent {
            val state by vm.state.collectAsState()
            S3HiveTheme(mode = state.uiMode) {
                S3HiveRootApp(vm)
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleIncomingIntent(intent)
    }

    override fun onResume() {
        super.onResume()
        vm.onAppForegroundChanged(true)
        vm.refreshAll()
    }

    override fun onPause() {
        super.onPause()
        vm.onAppForegroundChanged(false)
    }

    private fun handleIncomingIntent(intent: Intent?) {
        val uri = intent?.dataString ?: return
        if (uri.startsWith("s3fly://")) {
            vm.handleScannedOrDeepLink(uri)
        }
    }
}

@Composable
private fun S3HiveRootApp(vm: S3HiveViewModel) {
    val state by vm.state.collectAsState()
    val colors = HiveTheme.colors
    val tech = state.uiMode == UiMode.TECH

    var selectedTab by remember { mutableIntStateOf(0) }
    var openIdentityScanner by remember { mutableStateOf(false) }
    var showHiveSwitcher by remember { mutableStateOf(false) }
    var showStatusSheet by remember { mutableStateOf(false) }

    val maxTabIndex = if (tech) 3 else 2
    LaunchedEffect(tech) {
        if (selectedTab > maxTabIndex) {
            selectedTab = maxTabIndex
        }
    }

    if (!state.onboardingComplete && state.groups.isEmpty() && state.browse.files.isEmpty()) {
        OnboardingScreen(vm = vm)
        return
    }

    val navItemColors = NavigationBarItemDefaults.colors(
        selectedIconColor = colors.accentPrimary,
        selectedTextColor = colors.inkPrimary,
        indicatorColor = colors.surfaceWell,
        unselectedIconColor = colors.inkSecondary,
        unselectedTextColor = colors.inkSecondary,
    )

    Scaffold(
        modifier = Modifier
            .fillMaxSize()
            .background(colors.canvas)
            .imePadding(),
        containerColor = colors.canvas,
        topBar = {
            HiveTopBar(
                state = state,
                onOpenHiveSwitcher = { showHiveSwitcher = true },
                onOpenStatusSheet = { showStatusSheet = true },
            )
        },
        bottomBar = {
            Column {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(1.dp)
                        .background(colors.rimSubtle),
                )
                NavigationBar(containerColor = colors.surface, tonalElevation = 0.dp) {
                    NavigationBarItem(
                        selected = selectedTab == 0,
                        onClick = withTapFeedback { selectedTab = 0 },
                        icon = { Icon(Icons.Default.Folder, contentDescription = "Files") },
                        label = { Text("Files") },
                        colors = navItemColors,
                    )
                    NavigationBarItem(
                        selected = selectedTab == 1,
                        onClick = withTapFeedback { selectedTab = 1 },
                        icon = { Icon(Icons.Default.Cloud, contentDescription = if (tech) "Hives" else "Circles") },
                        label = { Text(if (tech) "Hives" else "Circles") },
                        colors = navItemColors,
                    )
                    NavigationBarItem(
                        selected = selectedTab == 2,
                        onClick = withTapFeedback { selectedTab = 2 },
                        icon = {
                            Icon(
                                if (tech) Icons.Default.VerifiedUser else Icons.Default.Settings,
                                contentDescription = if (tech) "Safety" else "Settings",
                            )
                        },
                        label = { Text(if (tech) "Safety" else "Settings") },
                        colors = navItemColors,
                    )
                    if (tech) {
                        NavigationBarItem(
                            selected = selectedTab == 3,
                            onClick = withTapFeedback { selectedTab = 3 },
                            icon = { Icon(Icons.Default.PhoneAndroid, contentDescription = "Node") },
                            label = { Text("Node") },
                            colors = navItemColors,
                        )
                    }
                }
            }
        },
    ) { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
        ) {
            state.bannerMessage?.let { msg ->
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .background(if (state.bannerIsError) colors.statusOffline else colors.accentPrimary)
                        .padding(horizontal = 16.dp, vertical = 8.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    val bannerFg = if (state.bannerIsError) {
                        androidx.compose.ui.graphics.Color.White
                    } else {
                        colors.onAccentPrimary
                    }
                    Text(
                        text = msg,
                        color = bannerFg,
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.weight(1f),
                    )
                    TextButton(onClick = withTapFeedback { vm.clearBanner() }) {
                        Text("Dismiss", color = bannerFg)
                    }
                }
            }

            when (selectedTab) {
                0 -> DriveScreen(state = state, vm = vm, modifier = Modifier.weight(1f))
                1 -> SharingScreen(
                    state = state,
                    vm = vm,
                    onOpenIdentityQrScanner = {
                        openIdentityScanner = true
                        selectedTab = 2
                    },
                    modifier = Modifier.weight(1f),
                )
                2 -> IdentitySafetyScreen(
                    state = state,
                    vm = vm,
                    openScannerImmediately = openIdentityScanner,
                    onScannerClosed = { openIdentityScanner = false },
                    modifier = Modifier.weight(1f),
                )
                3 -> MobilePeerScreen(state = state, vm = vm, modifier = Modifier.weight(1f))
            }
        }
    }

    if (showHiveSwitcher) {
        HiveSwitcherSheet(
            state = state,
            onSelectGroup = { vm.selectGroup(it) },
            onOpenCirclesTab = { selectedTab = 1 },
            onDismiss = { showHiveSwitcher = false },
        )
    }

    if (showStatusSheet) {
        QuickStatusAndModeSheet(
            state = state,
            onSelectMode = { vm.setUiMode(it) },
            onSyncNow = { vm.syncAllHives() },
            onDismiss = { showStatusSheet = false },
        )
    }
}
