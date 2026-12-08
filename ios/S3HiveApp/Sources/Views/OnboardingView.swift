import SwiftUI

struct OnboardingView: View {
    @EnvironmentObject private var engine: HiveEngine
    @Environment(\.colorScheme) private var colorScheme
    @State private var showQRScanner = false

    var body: some View {
        let palette = HivePalette.forScheme(colorScheme)

        VStack(spacing: 0) {
            Spacer(minLength: 20)

            VStack(spacing: 16) {
                HiveHexEmblem(size: 86)

                Text("Your private cloud,\npowered by your own devices.")
                    .font(.title2.weight(.bold))
                    .foregroundStyle(palette.inkPrimary)
                    .multilineTextAlignment(.center)

                Text("Back up photos, share folders with friends, and keep private files locked strictly to your own devices.")
                    .font(.subheadline)
                    .foregroundStyle(palette.inkSecondary)
                    .multilineTextAlignment(.center)

                HiveCard {
                    ForEach([
                        "Encrypted on your iPhone before anything leaves it",
                        "Works over home Wi-Fi or 5G with no monthly cloud fee",
                        "Zero accounts needed, join with one QR scan",
                    ], id: \.self) { point in
                        HStack(alignment: .center, spacing: 10) {
                            Circle()
                                .fill(palette.statusOnline)
                                .frame(width: 7, height: 7)
                            Text(point)
                                .font(.footnote)
                                .foregroundStyle(palette.inkPrimary)
                        }
                    }
                }
                .padding(.top, 4)
            }

            Spacer(minLength: 24)

            VStack(spacing: 10) {
                Button {
                    showQRScanner = true
                } label: {
                    Label("Scan a QR Code", systemImage: "qrcode.viewfinder")
                        .font(.subheadline.weight(.bold))
                        .foregroundStyle(palette.onAccentPrimary)
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 15)
                        .background(palette.accentPrimary)
                        .clipShape(Capsule())
                }
                .buttonStyle(.plain)

                Button {
                    engine.completeOnboarding(startInPrivate: true)
                } label: {
                    Label("Start My Own Private Backup", systemImage: "lock.fill")
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(palette.inkPrimary)
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 15)
                        .background(palette.surface)
                        .clipShape(Capsule())
                        .overlay(Capsule().stroke(palette.rimSubtle, lineWidth: 1))
                }
                .buttonStyle(.plain)
            }
        }
        .padding(.horizontal, 24)
        .padding(.vertical, 20)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(palette.canvas.ignoresSafeArea())
        .sheet(isPresented: $showQRScanner) {
            QRScannerSheet(
                title: "Scan Circle or Pairing QR",
                subtitle: "Automatically joins a friend's Circle or links your Mac / PC"
            ) { scanned in
                Task { await engine.handleScannedOrDeepLink(scanned) }
            }
        }
    }
}
