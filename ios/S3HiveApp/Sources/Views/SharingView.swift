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

    private enum Field: Hashable {
        case hiveName
        case passphrase
        case inviteLink
        case peerName
        case endpoint
    }
    @FocusState private var focusedField: Field?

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

                // 1. Active Joined Hives with Visual Storage Breakdown Bar & Per-Hive Quotas
                if !engine.groups.isEmpty {
                    Section {
                        ForEach(engine.groups) { grp in
                            hiveStorageCard(grp)
                        }
                        Button {
                            focusedField = nil
                            Task { await engine.syncAllGroupsNow() }
                        } label: {
                            Label("Sync All Hives Now", systemImage: "arrow.triangle.2.circlepath")
                        }
                        .disabled(engine.isSyncing)
                    } header: {
                        Text("Your Hives & Storage (\(engine.groups.count))")
                    } footer: {
                        Text("Blue = your files on this iPhone · Purple = shards hosted for others · Orange = parity & recovery. Set a different storage cap per Hive above.")
                    }
                }

                // 2. Primary Zero-Config BitTorrent Mainline DHT + Wi-Fi Join
                Section {
                    TextField("Hive Name (e.g. my-hive)", text: $groupName)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .submitLabel(.next)
                        .focused($focusedField, equals: .hiveName)
                        .onSubmit { focusedField = .passphrase }

                    SecureField("Shared Passphrase", text: $groupPassphrase)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .submitLabel(.done)
                        .focused($focusedField, equals: .passphrase)
                        .onSubmit { focusedField = nil }

                    Button {
                        focusedField = nil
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
                    Text("Enter the same Hive Name and Passphrase on your Mac and iPhone. S3-Hive finds your devices automatically over home Wi-Fi and globally over 5G+.")
                }

                // 3. One-Tap Invite Link Join (`s3fly://join?...`)
                Section {
                    HStack {
                        TextField("s3fly://join?...", text: $inviteLink)
                            .textInputAutocapitalization(.never)
                            .autocorrectionDisabled()
                            .font(.caption.monospaced())
                            .submitLabel(.done)
                            .focused($focusedField, equals: .inviteLink)
                            .onSubmit { focusedField = nil }

                        Button("Paste") {
                            focusedField = nil
                            if let clip = UIPasteboard.general.string {
                                inviteLink = clip.trimmingCharacters(in: .whitespacesAndNewlines)
                            }
                        }
                        .buttonStyle(.bordered)
                        .controlSize(.small)
                    }
                    Button {
                        focusedField = nil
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
                            .submitLabel(.next)
                            .focused($focusedField, equals: .peerName)
                            .onSubmit { focusedField = .endpoint }

                        TextField("http://10.0.0.130:9000 or iroh ID", text: $macEndpoint)
                            .textInputAutocapitalization(.never)
                            .autocorrectionDisabled()
                            .keyboardType(.URL)
                            .submitLabel(.done)
                            .focused($focusedField, equals: .endpoint)
                            .onSubmit { focusedField = nil }

                        Button {
                            focusedField = nil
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
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("Sharing & Hives")
            .toolbar {
                ToolbarItemGroup(placement: .keyboard) {
                    Spacer()
                    Button {
                        focusedField = nil
                    } label: {
                        Label("Done", systemImage: "keyboard.chevron.compact.down")
                            .labelStyle(.titleAndIcon)
                            .font(.subheadline.weight(.semibold))
                    }
                }
            }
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

    @ViewBuilder
    private func hiveStorageCard(_ grp: HiveGroupItem) -> some View {
        let st = grp.storage
        let myBytes = st?.my_data_bytes ?? 0
        let othBytes = st?.others_data_bytes ?? 0
        let parBytes = st?.parity_and_meta_bytes ?? 0
        let totBytes = st?.total_local_bytes ?? 0
        let capBytes = st?.quota_bytes
        let denom = Double(max(capBytes ?? totBytes, 1))
        let myFrac = min(1.0, Double(myBytes) / denom)
        let othFrac = min(max(0.0, 1.0 - myFrac), Double(othBytes) / denom)
        let parFrac = min(max(0.0, 1.0 - myFrac - othFrac), Double(parBytes) / denom)
        let capLabel = capBytes.map { formatByteSize($0) } ?? "Unlimited"

        VStack(alignment: .leading, spacing: 8) {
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
                Text("Spaces: \(bks.joined(separator: ", "))")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }

            // Apple-Storage-style segmented breakdown bar
            GeometryReader { geo in
                HStack(spacing: 0) {
                    Rectangle().fill(Color.blue).frame(width: geo.size.width * myFrac)
                    Rectangle().fill(Color.purple).frame(width: geo.size.width * othFrac)
                    Rectangle().fill(Color.orange).frame(width: geo.size.width * parFrac)
                    Spacer(minLength: 0)
                }
                .background(Color.secondary.opacity(0.18))
                .clipShape(Capsule())
            }
            .frame(height: 8)

            HStack {
                Text("Mine \(formatByteSize(myBytes)) · Others \(formatByteSize(othBytes))")
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                Spacer()
                Text("\(formatByteSize(totBytes)) / \(capLabel)")
                    .font(.caption2.weight(.semibold))
            }

            HStack {
                Text("Storage cap:")
                    .font(.caption)
                    .foregroundStyle(.secondary)
                Spacer()
                Menu {
                    Button("2 GB") { Task { await engine.setGroupQuota(groupID: grp.id, quotaGB: 2) } }
                    Button("5 GB") { Task { await engine.setGroupQuota(groupID: grp.id, quotaGB: 5) } }
                    Button("16 GB") { Task { await engine.setGroupQuota(groupID: grp.id, quotaGB: 16) } }
                    Button("32 GB") { Task { await engine.setGroupQuota(groupID: grp.id, quotaGB: 32) } }
                    Button("Unlimited") { Task { await engine.setGroupQuota(groupID: grp.id, quotaGB: 0) } }
                } label: {
                    HStack(spacing: 4) {
                        Text(capLabel)
                            .font(.caption.weight(.semibold))
                        Image(systemName: "chevron.up.chevron.down")
                            .font(.caption2)
                    }
                    .padding(.horizontal, 10)
                    .padding(.vertical, 4)
                    .background(Color.blue.opacity(0.12))
                    .foregroundStyle(.blue)
                    .clipShape(Capsule())
                }
            }
        }
        .padding(.vertical, 4)
    }
}
