import SwiftUI

struct MobilePeerView: View {
    @EnvironmentObject var engine: HiveEngine
    @State private var overnightEnabled = true
    @State private var selectedRole: MobilePeerRole = .mobile
    @State private var quotaGB: Double = 16.0

    var body: some View {
        NavigationStack {
            Form {
                // Live Hardware & Charging Card
                Section("Live iPhone Storage Peer") {
                    HStack(spacing: 14) {
                        Image(systemName: engine.isCharging ? "battery.100.bolt" : "iphone")
                            .font(.largeTitle)
                            .foregroundStyle(engine.isCharging ? .green : .blue)
                        VStack(alignment: .leading, spacing: 4) {
                            Text(engine.mobileRole.label)
                                .font(.headline)
                            Text(engine.isCharging
                                 ? "Plugged into power (\(engine.batteryPercent)%) · Accepting encrypted swarm shards"
                                 : "On battery (\(engine.batteryPercent)%) · Conserves battery & avoids repair churn")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                    }
                    .padding(.vertical, 4)

                    LabeledContent("Node ID", value: engine.localNodeID)
                    LabeledContent("Encrypted Shards Hosted", value: "\(engine.localShardsHosted)")
                    LabeledContent("Space Used on iPhone", value: formatByteSize(engine.localBytesHosted))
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
                            Text("Storage Quota Cap")
                            Spacer()
                            Text("\(Int(quotaGB)) GB")
                                .font(.subheadline.weight(.semibold))
                                .foregroundStyle(.blue)
                        }
                        Slider(value: $quotaGB, in: 2...64, step: 2)
                    }

                    Toggle("Overnight Charging Sync (BGProcessingTask)", isOn: $overnightEnabled)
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
                    }
                } header: {
                    Text("Opportunistic Mobile Storage Policy")
                } footer: {
                    Text("iOS suspends background apps on battery. S3-Hive works with Apple's BGProcessingTask rules: your iPhone contributes encrypted shards while plugged in overnight and transitions smoothly to Dormant when unplugged so your Mac and NAS never waste bandwidth rebuilding its shards.")
                }

                // Manual Overnight Check Trigger
                Section("Integrity & Maintenance") {
                    Button {
                        Task { await engine.runMaintenanceAndPoR() }
                    } label: {
                        Label("Run Proof of Retrievability & Causal GC Now", systemImage: "checkmark.shield.fill")
                    }
                    LabeledContent("PoR Proofs Verified", value: "\(engine.porPassed)")
                    LabeledContent("FastCDC + Compression Saved", value: String(format: "%.1f%%", engine.dedupSavingsPercent))
                    LabeledContent("Quorum Consensus Epoch", value: "#\(engine.quorumEpoch)")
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
