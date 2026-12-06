import SwiftUI

struct MobilePeerView: View {
    @EnvironmentObject var engine: HiveEngine
    @State private var overnightEnabled = true
    @State private var selectedRole: MobilePeerRole = .mobile
    @State private var quotaGB: Double = 16.0

    private var quotaFraction: Double {
        let cap = max(quotaGB * 1024.0 * 1024.0 * 1024.0, 1.0)
        return min(1.0, Double(engine.localBytesHosted) / cap)
    }

    var body: some View {
        NavigationStack {
            Form {
                // Live Hardware & Charging Card
                Section("Live iPhone Storage Peer") {
                    HStack(spacing: 14) {
                        ZStack {
                            RoundedRectangle(cornerRadius: 12, style: .continuous)
                                .fill((engine.isCharging ? Color.green : Color.blue).opacity(0.14))
                                .frame(width: 48, height: 48)
                            Image(systemName: engine.isCharging ? "battery.100.bolt" : "iphone")
                                .font(.title2.weight(.semibold))
                                .foregroundStyle(engine.isCharging ? .green : .blue)
                        }
                        VStack(alignment: .leading, spacing: 3) {
                            HStack(spacing: 6) {
                                Text(engine.mobileRole.label)
                                    .font(.subheadline.weight(.bold))
                                Spacer()
                                Text("\(engine.batteryPercent)%")
                                    .font(.caption.weight(.bold).monospacedDigit())
                                    .padding(.horizontal, 8)
                                    .padding(.vertical, 3)
                                    .background((engine.isCharging ? Color.green : Color.secondary).opacity(0.14))
                                    .foregroundStyle(engine.isCharging ? .green : .secondary)
                                    .clipShape(Capsule())
                            }
                            Text(engine.isCharging
                                 ? "Plugged in · Accepting encrypted swarm shards"
                                 : "On battery · Conserving power & deferring repairs")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                    }
                    .padding(.vertical, 4)

                    VStack(alignment: .leading, spacing: 6) {
                        HStack {
                            Text("Hosted Encrypted Shards")
                                .font(.caption.weight(.semibold))
                                .foregroundStyle(.secondary)
                            Spacer()
                            Text("\(formatByteSize(engine.localBytesHosted)) / \(Int(quotaGB)) GB")
                                .font(.caption.weight(.semibold).monospacedDigit())
                        }
                        GeometryReader { geo in
                            ZStack(alignment: .leading) {
                                Capsule().fill(Color.secondary.opacity(0.16))
                                Capsule()
                                    .fill(Color.blue)
                                    .frame(width: max(4, geo.size.width * quotaFraction))
                            }
                        }
                        .frame(height: 6)
                    }
                    .padding(.vertical, 2)

                    LabeledContent("Node ID", value: engine.localNodeID)
                    LabeledContent("Encrypted Shards", value: "\(engine.localShardsHosted)")
                    LabeledContent("Lazy Repairs Deferred", value: "\(engine.lazyRepairsDeferred)")
                }

                // Dynamic Role & Quota Controls
                Section {
                    Picker("Participation Role", selection: $selectedRole) {
                        ForEach(MobilePeerRole.allCases) { role in
                            Text(role.label).tag(role)
                        }
                    }
                    Text(selectedRole.subtitle)
                        .font(.caption)
                        .foregroundStyle(.secondary)

                    VStack(alignment: .leading) {
                        HStack {
                            Text("Total iPhone Storage Cap")
                            Spacer()
                            Text("\(Int(quotaGB)) GB")
                                .font(.subheadline.weight(.semibold).monospacedDigit())
                                .foregroundStyle(.blue)
                        }
                        Slider(value: $quotaGB, in: 2...64, step: 2)
                    }

                    Toggle("Overnight Charging Sync", isOn: $overnightEnabled)
                        .onChange(of: overnightEnabled) { _, on in
                            if on {
                                S3HiveApp.scheduleOvernightChargingMaintenance()
                            }
                        }

                    Button {
                        Task {
                            await engine.applyStorageRole(selectedRole, quotaGB: quotaGB)
                        }
                    } label: {
                        Label("Save Mobile Peer Policy", systemImage: "checkmark.circle.fill")
                            .font(.body.weight(.semibold))
                    }
                } header: {
                    Text("Opportunistic Mobile Storage Policy")
                } footer: {
                    Text("Your iPhone contributes encrypted shards while plugged in overnight and switches smoothly to Dormant on battery so your Mac never wastes bandwidth rebuilding shards.")
                }

                // Integrity & Maintenance
                Section("Integrity & Maintenance") {
                    Button {
                        Task { await engine.runMaintenanceAndPoR() }
                    } label: {
                        Label("Run Proof of Retrievability & GC Now", systemImage: "checkmark.shield.fill")
                    }
                    LabeledContent("PoR Proofs Verified", value: "\(engine.porPassed)")
                    LabeledContent("FastCDC + Compression Saved", value: String(format: "%.1f%%", engine.dedupSavingsPercent))
                    LabeledContent("Quorum Epoch", value: "#\(engine.quorumEpoch)")
                }
            }
            .navigationTitle("Mobile Peer")
            .onAppear {
                selectedRole = engine.mobileRole
                quotaGB = engine.storageQuotaGB
            }
        }
    }
}
