package com.s3hive.app

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Cloud
import androidx.compose.material.icons.filled.Folder
import androidx.compose.material.icons.filled.PhoneAndroid
import androidx.compose.material.icons.filled.VerifiedUser
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import com.s3hive.app.core.S3HiveViewModel
import com.s3hive.app.ui.DriveScreen
import com.s3hive.app.ui.IdentitySafetyScreen
import com.s3hive.app.ui.MobilePeerScreen
import com.s3hive.app.ui.SharingScreen
import com.s3hive.app.ui.theme.HiveBg
import com.s3hive.app.ui.theme.HiveBlue
import com.s3hive.app.ui.theme.HiveRed
import com.s3hive.app.ui.theme.S3HiveTheme

class MainActivity : ComponentActivity() {
    private val vm: S3HiveViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        handleIncomingIntent(intent)
        setContent {
            S3HiveTheme {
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
    var selectedTab by remember { mutableIntStateOf(0) }
    var openIdentityScanner by remember { mutableStateOf(false) }

    Scaffold(
        modifier = Modifier
            .fillMaxSize()
            .background(HiveBg)
            .imePadding(),
        containerColor = HiveBg,
        bottomBar = {
            NavigationBar(containerColor = Color.White) {
                NavigationBarItem(
                    selected = selectedTab == 0,
                    onClick = { selectedTab = 0 },
                    icon = { Icon(Icons.Default.Folder, contentDescription = "Drive") },
                    label = { Text("Drive") },
                )
                NavigationBarItem(
                    selected = selectedTab == 1,
                    onClick = { selectedTab = 1 },
                    icon = { Icon(Icons.Default.Cloud, contentDescription = "Hives") },
                    label = { Text("Hives") },
                )
                NavigationBarItem(
                    selected = selectedTab == 2,
                    onClick = { selectedTab = 2 },
                    icon = { Icon(Icons.Default.VerifiedUser, contentDescription = "Identity") },
                    label = { Text("Identity") },
                )
                NavigationBarItem(
                    selected = selectedTab == 3,
                    onClick = { selectedTab = 3 },
                    icon = { Icon(Icons.Default.PhoneAndroid, contentDescription = "Peer") },
                    label = { Text("Peer") },
                )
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
                        .background(if (state.bannerIsError) HiveRed else HiveBlue)
                        .padding(horizontal = 14.dp, vertical = 8.dp),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = msg,
                        color = Color.White,
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.weight(1f),
                    )
                    TextButton(onClick = { vm.clearBanner() }) {
                        Text("Dismiss", color = Color.White)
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
                else -> MobilePeerScreen(state = state, vm = vm, modifier = Modifier.weight(1f))
            }
        }
    }
}
