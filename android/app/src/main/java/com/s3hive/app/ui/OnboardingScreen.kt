package com.s3hive.app.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.QrCodeScanner
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.s3hive.app.core.S3HiveViewModel
import com.s3hive.app.ui.components.HiveCard
import com.s3hive.app.ui.components.HiveHexEmblem
import com.s3hive.app.ui.components.withTapFeedback
import com.s3hive.app.ui.theme.HiveTheme

@Composable
fun OnboardingScreen(
    vm: S3HiveViewModel,
    modifier: Modifier = Modifier,
) {
    val colors = HiveTheme.colors
    var showQrScanner by remember { mutableStateOf(false) }

    Column(
        modifier = modifier
            .fillMaxSize()
            .background(colors.canvas)
            .statusBarsPadding()
            .navigationBarsPadding()
            .padding(horizontal = 24.dp, vertical = 20.dp),
        verticalArrangement = Arrangement.SpaceBetween,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Spacer(Modifier.height(12.dp))

        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            HiveHexEmblem(size = 86.dp)
            Text(
                text = "Your private cloud,\npowered by your own devices.",
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.Bold,
                color = colors.inkPrimary,
                textAlign = TextAlign.Center,
            )
            Text(
                text = "Back up photos, share folders with friends, and keep private files locked strictly to your own devices.",
                style = MaterialTheme.typography.bodyMedium,
                color = colors.inkSecondary,
                textAlign = TextAlign.Center,
            )

            Spacer(Modifier.height(4.dp))

            HiveCard {
                listOf(
                    "Encrypted on your phone before anything leaves it",
                    "Works over home Wi-Fi or 5G with no monthly cloud fee",
                    "Zero accounts needed, join with one QR scan",
                ).forEach { point ->
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        Box(
                            modifier = Modifier
                                .size(7.dp)
                                .clip(CircleShape)
                                .background(colors.statusOnline),
                        )
                        Text(
                            text = point,
                            style = MaterialTheme.typography.bodySmall,
                            color = colors.inkPrimary,
                        )
                    }
                }
            }
        }

        Column(
            modifier = Modifier.fillMaxWidth(),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Button(
                onClick = withTapFeedback { showQrScanner = true },
                shape = CircleShape,
                colors = ButtonDefaults.buttonColors(
                    containerColor = colors.accentPrimary,
                    contentColor = colors.onAccentPrimary,
                ),
                modifier = Modifier
                    .fillMaxWidth()
                    .defaultMinSize(minHeight = 52.dp),
            ) {
                Icon(Icons.Default.QrCodeScanner, contentDescription = null, modifier = Modifier.size(18.dp))
                Spacer(Modifier.width(8.dp))
                Text("Scan a QR Code", fontWeight = FontWeight.Bold)
            }

            OutlinedButton(
                onClick = withTapFeedback { vm.completeOnboarding(startInPrivate = true) },
                shape = CircleShape,
                border = BorderStroke(1.dp, colors.rimSubtle),
                modifier = Modifier
                    .fillMaxWidth()
                    .defaultMinSize(minHeight = 52.dp),
            ) {
                Icon(
                    Icons.Default.Lock,
                    contentDescription = null,
                    tint = colors.inkPrimary,
                    modifier = Modifier.size(17.dp),
                )
                Spacer(Modifier.width(8.dp))
                Text(
                    "Start My Own Private Backup",
                    color = colors.inkPrimary,
                    fontWeight = FontWeight.SemiBold,
                )
            }
        }
    }

    if (showQrScanner) {
        QrScannerDialog(
            title = "Scan Circle or Pairing QR",
            subtitle = "Automatically joins a friend's Circle or links your Mac / PC",
            onScanned = { scanned ->
                vm.handleScannedOrDeepLink(scanned)
                vm.completeOnboarding(startInPrivate = false)
            },
            onDismiss = { showQrScanner = false },
        )
    }
}
