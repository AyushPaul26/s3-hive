import SwiftUI
import UIKit

struct SharingView: View {
    @EnvironmentObject var engine: HiveEngine
    @State private var groupName: String = ""
    @State private var groupPassphrase: String = ""
    @State private var inviteLink: String = ""
    @State private var showAdvancedManual: Bool = false
    @State private var macPeerName: String = "mac-anchor"
    @State private var macEndpoint: String = ""

    var body: some View {
        NavigationStack {
            Form {
                // Live 5G+ / Wi-Fi P2P Status & Feedback Banner
                Section {
                    HStack(spacing: 12) {
                        Image(systemName: engine.isP2POnline ? "antenna.radiowaves.left.and.right" : "wifi")
                            .font(.title3)
                            .foregroundStyle(engine.isP2POnline ? .green : .orange)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(engine.isP2POnline ? "5G+ & Wi-Fi P2P Online (iroh QUIC)" : "Local Wi-Fi Mode")
                                .font(.subheadline.weight(.semibold))
                            Text(engine.statusBanner)
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                        Spacer()
                        if engine.isSyncing {
                            ProgressView()
                        }
                    }

                    if let err = engine.errorBanner, !err.isEmpty {
                        HStack(alignment: .top, spacing: 8) {
                            Image(systemName: "exclamationmark.triangle.fill")
                                .foregroundStyle(.red)
                            Text(err)
                                .font(.caption)
                                .foregroundStyle(.red)
                        }
                    }
                }

                // 1. Primary Zero-Config BitTorrent Mainline DHT + Wi-Fi Join
                Section {
                    TextField("Hive Name (e.g. my-hive)", text: $groupName)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    SecureField("Shared Passphrase", text: $groupPassphrase)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    Button {
                        Task {
                            await engine.joinSwarmGroup(
                                name: groupName,
                                passphrase: groupPassphrase
                            )
                        }
                    } label: {
                        HStack {
                            Label("Join or Create Hive (Zero Config)", systemImage: "person.3.fill")
                            if engine.isSyncing {
                                Spacer()
                                ProgressView()
                            }
                        }
                    }
                    .disabled(engine.isSyncing || groupName.trimmingCharacters(in: .whitespaces).isEmpty || groupPassphrase.trimmingCharacters(in: .whitespaces).isEmpty)
                } header: {
                    Text("Join Hive (No IP or Account Needed)")
                } footer: {
                    Text("Enter the same Hive Name and Passphrase on your Mac and iPhone. S3-Hive finds your devices automatically over home Wi-Fi (BEP-14 multicast) and globally over 5G+ (encrypted BitTorrent Mainline DHT + iroh QUIC).")
                }

                // 2. One-Tap Invite Link Join (`s3fly://join?...`)
                Section {
                    HStack {
                        TextField("s3fly://join?...", text: $inviteLink)
                            .textInputAutocapitalization(.never)
                            .autocorrectionDisabled()
                            .font(.caption.monospaced())
                        Button("Paste") {
                            if let clip = UIPasteboard.general.string {
                                inviteLink = clip.trimmingCharacters(in: .whitespacesAndNewlines)
                            }
                        }
                        .buttonStyle(.bordered)
                        .controlSize(.small)
                    }
                    Button {
                        Task {
                            await engine.joinByInviteLink(inviteLink)
                        }
                    } label: {
                        Label("Join from Invite Link", systemImage: "link.badge.plus")
                    }
                    .disabled(engine.isSyncing || !inviteLink.trimmingCharacters(in: .whitespaces).hasPrefix("s3fly://"))
                } header: {
                    Text("Or Join with Invite Link")
                }

                // 3. Active Joined Hives
                Section {
                    if engine.groups.isEmpty {
                        Text("No shared Hives joined yet. Enter a Hive Name and Passphrase above to link with your Mac.")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                    } else {
                        ForEach(engine.groups) { grp in
                            VStack(alignment: .leading, spacing: 4) {
                                HStack {
                                    Text(grp.name)
                                        .font(.body.weight(.semibold))
                                    Spacer()
                                    Text("\(grp.online_devices ?? 1)/\(grp.total_devices ?? 1) devices")
                                        .font(.caption.weight(.semibold))
                                        .padding(.horizontal, 8)
                                        .padding(.vertical, 3)
                                        .background(Color.green.opacity(0.14))
                                        .foregroundStyle(.green)
                                        .clipShape(Capsule())
                                }
                                if let bks = grp.buckets, !bks.isEmpty {
                                    Text("Space: \(bks.joined(separator: ", "))")
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                }
                            }
                            .padding(.vertical, 2)
                        }
                        Button {
                            Task { await engine.syncAllGroupsNow() }
                        } label: {
                            Label("Sync All Hives Now", systemImage: "arrow.triangle.2.circlepath")
                        }
                        .disabled(engine.isSyncing)
                    }
                } header: {
                    Text("Your Active Hives (\(engine.groups.count))")
                }

                // 4. Connected Real Devices
                Section("Connected Devices (\(engine.nodes.count))") {
                    if engine.nodes.isEmpty {
                        Text("Only this iPhone is online right now.")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                    } else {
                        ForEach(engine.nodes) { peer in
                            HStack {
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(peer.id)
                                        .font(.body.weight(.medium))
                                    Text("\(peer.device_profile?.model_name ?? peer.zone) · \(peer.shard_count) shards")
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                }
                                Spacer()
                                Text(peer.device_profile?.storage_role ?? "anchor")
                                    .font(.caption.weight(.semibold))
                                    .padding(.horizontal, 8)
                                    .padding(.vertical, 3)
                                    .background(Color.blue.opacity(0.12))
                                    .foregroundStyle(.blue)
                                    .clipShape(Capsule())
                            }
                        }
                    }
                }

                // 5. Optional Manual LAN / iroh Fallback (hidden by default)
                Section {
                    DisclosureGroup("Advanced: Manual Mac URL or EndpointId", isExpanded: $showAdvancedManual) {
                        TextField("Peer Name", text: $macPeerName)
                            .textInputAutocapitalization(.never)
                            .autocorrectionDisabled()
                        TextField("http://10.0.0.130:9000 or iroh ID", text: $macEndpoint)
                            .textInputAutocapitalization(.never)
                            .autocorrectionDisabled()
                            .keyboardType(.URL)
                        Button {
                            Task {
                                await engine.pairWithMacPeer(
                                    peerName: macPeerName.isEmpty ? "mac-anchor" : macPeerName,
                                    endpointOrIroh: macEndpoint
                                )
                            }
                        } label: {
                            Label("Connect Directly", systemImage: "network")
                        }
                        .disabled(engine.isSyncing || macEndpoint.trimmingCharacters(in: .whitespaces).isEmpty)
                    }
                }
            }
            .navigationTitle("Sharing & Hives")
            .refreshable {
                await engine.syncAllGroupsNow()
            }
            .onAppear {
                if macEndpoint.isEmpty && !engine.remoteMacEndpoint.hasPrefix("s3fly://") {
                    macEndpoint = engine.remoteMacEndpoint
                }
            }
        }
    }
}
