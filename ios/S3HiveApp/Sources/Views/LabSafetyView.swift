import SwiftUI
import UIKit

struct LabSafetyView: View {
    @EnvironmentObject var engine: HiveEngine

    // Link My Devices (Option A: Zero-Server Cryptographic User Identity)
    @State private var showQRScanner = false
    @State private var manualLinkInput = ""
    @State private var showCopiedPill = false
    @FocusState private var linkInputFocused: Bool

    // Interactive Erasure-Coding & Availability Simulator State
    @State private var simPeers: Double = 6
    @State private var simK: Double = 3
    @State private var simAvailPct: Double = 80
    @State private var useHomeFleetMix: Bool = false
    @State private var isRunningLab: Bool = false

    private var simResult: HiveErasureSimResult {
        engine.simulateErasure(
            peers: Int(simPeers),
            k: Int(simK),
            availPct: simAvailPct,
            heterogeneousHome: useHomeFleetMix
        )
    }

    var body: some View {
        NavigationStack {
            Form {
                // 1. Link My Devices (Option A: Zero-Server Cryptographic User = Shared 16-Word Vault Identity)
                Section {
                    HStack(spacing: 12) {
                        ZStack {
                            RoundedRectangle(cornerRadius: 11, style: .continuous)
                                .fill(Color.blue.opacity(0.14))
                                .frame(width: 40, height: 40)
                            Image(systemName: "person.crop.circle.badge.checkmark")
                                .font(.system(size: 18, weight: .semibold))
                                .foregroundStyle(.blue)
                        }
                        VStack(alignment: .leading, spacing: 2) {
                            Text(engine.userDisplayName.isEmpty ? "Your Cryptographic User" : engine.userDisplayName)
                                .font(.subheadline.weight(.bold))
                            Text(engine.vaultOwnerID.isEmpty ? "16-Word Personal Vault" : engine.vaultOwnerID)
                                .font(.caption.monospaced())
                                .foregroundStyle(.secondary)
                        }
                        Spacer()
                        if engine.isSyncing {
                            ProgressView()
                        }
                    }
                    .padding(.vertical, 2)

                    Button {
                        linkInputFocused = false
                        showQRScanner = true
                    } label: {
                        Label("Scan QR Code from Mac or iPad", systemImage: "qrcode.viewfinder")
                            .font(.body.weight(.semibold))
                    }

                    Button {
                        linkInputFocused = false
                        Task { await engine.revealVaultPhraseWithFaceID() }
                    } label: {
                        Label("Show My Pairing QR & 16 Words (Face ID)", systemImage: "faceid")
                    }

                    if let uri = engine.revealedIdentityURI, !uri.isEmpty {
                        VStack(spacing: 10) {
                            QRCodeImageView(payload: uri, size: 196)
                            HStack(spacing: 10) {
                                Button {
                                    UIPasteboard.general.string = uri
                                    withAnimation { showCopiedPill = true }
                                    Task {
                                        try? await Task.sleep(nanoseconds: 2_000_000_000)
                                        withAnimation { showCopiedPill = false }
                                    }
                                } label: {
                                    Label(showCopiedPill ? "Copied!" : "Copy Pairing Link", systemImage: "doc.on.doc")
                                        .font(.caption.weight(.semibold))
                                }
                                .buttonStyle(.borderedProminent)
                                .controlSize(.small)

                                Button("Hide") {
                                    engine.revealedVaultPhrase = nil
                                    engine.revealedIdentityURI = nil
                                }
                                .buttonStyle(.bordered)
                                .controlSize(.small)
                            }
                            if let phrase = engine.revealedVaultPhrase {
                                Text(phrase)
                                    .font(.system(.caption2, design: .monospaced))
                                    .foregroundStyle(.secondary)
                                    .multilineTextAlignment(.center)
                                    .textSelection(.enabled)
                            }
                        }
                        .frame(maxWidth: .infinity)
                        .padding(.vertical, 6)
                    } else if let phrase = engine.revealedVaultPhrase {
                        Text(phrase)
                            .font(.system(.caption, design: .monospaced))
                            .textSelection(.enabled)
                            .padding(.vertical, 4)
                    }

                    HStack(spacing: 8) {
                        TextField("Paste s3fly://identity?... or 16 words", text: $manualLinkInput)
                            .textInputAutocapitalization(.never)
                            .autocorrectionDisabled()
                            .font(.caption.monospaced())
                            .submitLabel(.done)
                            .focused($linkInputFocused)
                            .onSubmit { linkInputFocused = false }

                        Button("Paste") {
                            linkInputFocused = false
                            if let clip = UIPasteboard.general.string {
                                manualLinkInput = clip.trimmingCharacters(in: .whitespacesAndNewlines)
                            }
                        }
                        .buttonStyle(.bordered)
                        .controlSize(.small)
                    }

                    Button {
                        linkInputFocused = false
                        let input = manualLinkInput
                        manualLinkInput = ""
                        Task { await engine.linkUserIdentity(uriOrPhrase: input) }
                    } label: {
                        Label("Link This iPhone to Identity", systemImage: "link.badge.plus")
                    }
                    .disabled(engine.isSyncing || manualLinkInput.trimmingCharacters(in: .whitespacesAndNewlines).count < 8)
                } header: {
                    Text("Link My Devices (Same User Identity)")
                } footer: {
                    Text("All devices sharing the same 16-word Vault Identity can open your Private Lockbox and count together as My data (with 'from iPhone' / 'from Mac' badges). Existing Private Lockbox files migrate automatically with zero data loss.")
                }

                // 2. Shamir Threshold Key Recovery
                Section {
                    Button {
                        Task { await engine.generateShamir2of3Shares() }
                    } label: {
                        Label("Split Into 2-of-3 Shamir Recovery Shares", systemImage: "key.2.on.ring.fill")
                    }

                    ForEach(engine.shamirShares) { share in
                        VStack(alignment: .leading, spacing: 2) {
                            Text("Share #\(share.index) · \(share.holder_label)")
                                .font(.caption.weight(.semibold))
                            Text(String(share.data_hex.prefix(36)) + "...")
                                .font(.system(.caption2, design: .monospaced))
                                .foregroundStyle(.secondary)
                        }
                    }
                } header: {
                    Text("Threshold Key Recovery")
                } footer: {
                    Text("Splitting your 16-word key with Shamir GF(2^8) threshold shares lets any 2 of 3 guardians recover your Private Lockbox if you lose all your devices.")
                }

                // 3. Immutable WORM Recovery Snapshots
                Section("Immutable WORM Snapshots (\(engine.snapshots.count))") {
                    Button {
                        Task { await engine.createWormSnapshot() }
                    } label: {
                        Label("Lock 30-Day WORM Snapshot", systemImage: "clock.arrow.circlepath")
                    }

                    ForEach(engine.snapshots) { snap in
                        HStack {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(snap.label).font(.subheadline.weight(.medium))
                                Text("\(snap.object_count) files · \(snap.pinned_shard_count) pinned shards")
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                            }
                            Spacer()
                            Button("Restore") {
                                Task { await engine.restoreWormSnapshot(id: snap.snapshot_id) }
                            }
                            .buttonStyle(.bordered)
                            .controlSize(.small)
                        }
                    }
                }

                // 4. Interactive Erasure-Coding & Availability Simulator
                Section {
                    Toggle("Heterogeneous Home Fleet (PC 95%, Mac 65%, iPhone 40%, NAS 99%, Cloud 99.9%)", isOn: $useHomeFleetMix)

                    if !useHomeFleetMix {
                        VStack(alignment: .leading, spacing: 4) {
                            HStack { Text("Storage peers (n)"); Spacer(); Text("\(Int(simPeers))").bold() }
                            Slider(value: $simPeers, in: 2...16, step: 1)
                                .onChange(of: simPeers) { _, newVal in
                                    if simK >= newVal { simK = max(1, newVal - 1) }
                                }
                        }
                    }

                    VStack(alignment: .leading, spacing: 4) {
                        let maxK = Double(max(2, (useHomeFleetMix ? 6 : Int(simPeers)) - 1))
                        HStack { Text("Data shards required (k)"); Spacer(); Text("\(Int(simK))").bold() }
                        Slider(value: $simK, in: 1...maxK, step: 1)
                            .onChange(of: useHomeFleetMix) { _, isMix in
                                if isMix && simK > 5 { simK = 5 }
                            }
                    }

                    if !useHomeFleetMix {
                        VStack(alignment: .leading, spacing: 4) {
                            HStack { Text("Peer availability"); Spacer(); Text("\(Int(simAvailPct))%").bold() }
                            Slider(value: $simAvailPct, in: 35...99, step: 1)
                        }
                    }

                    ScrollView(.horizontal, showsIndicators: false) {
                        HStack(spacing: 6) {
                            ForEach(0..<simResult.data_shards_k, id: \.self) { _ in
                                shardPill("D", color: .blue)
                            }
                            ForEach(0..<simResult.local_parity_shards, id: \.self) { _ in
                                shardPill("L", color: .orange)
                            }
                            ForEach(0..<simResult.global_parity_shards, id: \.self) { _ in
                                shardPill("P", color: .green)
                            }
                        }
                        .padding(.vertical, 4)
                    }

                    LabeledContent("Read Availability") {
                        Text(String(format: "%.4f%%", simResult.read_availability_percent))
                            .font(.headline)
                            .foregroundStyle(simResult.read_availability_percent >= 99.0 ? .green : .orange)
                    }
                    LabeledContent("Storage per 100 GB", value: String(format: "%.1f GB (%.2fx)", simResult.physical_storage_per_100gb, simResult.storage_overhead_ratio))
                    LabeledContent("Encoding Profile", value: simResult.lrc_profile_label ?? simResult.profile_label)
                    LabeledContent("1 GB Repair Traffic", value: String(format: "%.1f GB LRC vs %.1f GB RS (%.0f%% saved)", simResult.lrc_repair_gb_per_1gb, simResult.rs_repair_gb_per_1gb, simResult.repair_bandwidth_savings_percent))
                } header: {
                    Text("Interactive Availability Simulator")
                } footer: {
                    Text("D = Data · L = Local XOR Parity · P = Global RS Parity. Models temporary read availability separately from permanent hardware failure.")
                }

                // 5. Constrained Cortex & 224-Node Benchmark
                Section("Constrained Cortex & 224-Node Benchmark") {
                    Text(engine.optimizerSummary)
                        .font(.footnote)
                        .foregroundStyle(.secondary)

                    Button {
                        Task {
                            isRunningLab = true
                            await engine.runDeterministic224NodeLab(seed: 42)
                            isRunningLab = false
                        }
                    } label: {
                        HStack {
                            Label("Run Seed #42 Comparison", systemImage: "chart.bar.xaxis")
                            if isRunningLab {
                                Spacer()
                                ProgressView()
                            }
                        }
                    }

                    if let lab = engine.labReport {
                        Text(lab.fleet_summary)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                        ForEach(lab.results) { row in
                            VStack(alignment: .leading, spacing: 3) {
                                Text(row.label).font(.caption.weight(.semibold))
                                Text(String(
                                    format: "Avail %.3f%% · Repair %.0f GB · Amp %.2fx · p99 %.1f ms",
                                    row.read_availability_percent,
                                    row.repair_bandwidth_gb,
                                    row.storage_amplification,
                                    row.p99_latency_ms
                                ))
                                .font(.caption2)
                                .foregroundStyle(.secondary)
                            }
                        }
                    }
                }
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("Identity & Safety")
            .toolbar {
                ToolbarItemGroup(placement: .keyboard) {
                    Spacer()
                    Button {
                        linkInputFocused = false
                    } label: {
                        Label("Done", systemImage: "keyboard.chevron.compact.down")
                            .labelStyle(.titleAndIcon)
                    }
                }
            }
            .sheet(isPresented: $showQRScanner) {
                QRScannerSheet(
                    title: "Link to Mac / iPad",
                    subtitle: "Point at your Mac's S3-Hive Pairing QR Code in Backup & Safety"
                ) { scanned in
                    Task { await engine.linkUserIdentity(uriOrPhrase: scanned) }
                }
            }
        }
    }

    private func shardPill(_ text: String, color: Color) -> some View {
        Text(text)
            .font(.caption.weight(.bold))
            .frame(width: 30, height: 30)
            .background(color.opacity(0.14))
            .foregroundStyle(color)
            .overlay(RoundedRectangle(cornerRadius: 8).stroke(color.opacity(0.35), lineWidth: 1))
            .clipShape(RoundedRectangle(cornerRadius: 8))
    }
}
