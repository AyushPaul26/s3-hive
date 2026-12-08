import SwiftUI
import UIKit

struct SharingView: View {
    @EnvironmentObject var engine: HiveEngine
    @State private var groupName: String = ""
    @State private var groupPassphrase: String = ""
    @State private var inviteLink: String = ""
    @State private var showJoinSheet: Bool = false
    @State private var showLinkQRScanner: Bool = false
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

    private var totalMyBytes: UInt64 {
        engine.groups.reduce(0) { $0 &+ ($1.storage?.my_data_bytes ?? 0) }
    }
    private var totalOthersBytes: UInt64 {
        engine.groups.reduce(0) { $0 &+ ($1.storage?.others_data_bytes ?? 0) }
    }
    private var totalParityBytes: UInt64 {
        engine.groups.reduce(0) { $0 &+ ($1.storage?.parity_and_meta_bytes ?? 0) }
    }
    private var totalLocalBytes: UInt64 {
        totalMyBytes &+ totalOthersBytes &+ totalParityBytes
    }

    var body: some View {
        NavigationStack {
            List {
                // Live 5G+ / Wi-Fi P2P Status & Total Storage Summary
                Section {
                    HStack(spacing: 12) {
                        ZStack {
                            RoundedRectangle(cornerRadius: 11, style: .continuous)
                                .fill((engine.isP2POnline ? Color.green : Color.orange).opacity(0.14))
                                .frame(width: 40, height: 40)
                            Image(systemName: engine.isP2POnline ? "antenna.radiowaves.left.and.right" : "wifi")
                                .font(.system(size: 18, weight: .semibold))
                                .foregroundStyle(engine.isP2POnline ? .green : .orange)
                        }
                        VStack(alignment: .leading, spacing: 2) {
                            Text(engine.isP2POnline ? "5G+ & Wi-Fi P2P Online" : "Local Wi-Fi Mode")
                                .font(.subheadline.weight(.bold))
                            Text(engine.statusBanner)
                                .font(.caption)
                                .foregroundStyle(.secondary)
                                .lineLimit(2)
                        }
                        Spacer()
                        if engine.isSyncing {
                            ProgressView()
                        }
                    }
                    .padding(.vertical, 2)

                    if !engine.groups.isEmpty {
                        totalStorageSummaryBar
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

                // 1. Active Joined Hives FIRST with Apple Storage Bar, Per-Hive Quotas & Share Invite
                Section {
                    if engine.groups.isEmpty {
                        VStack(alignment: .leading, spacing: 8) {
                            Text("No Hives Joined Yet")
                                .font(.subheadline.weight(.semibold))
                            Text("Tap + above to create a Hive or join your Mac's Hive with Hive Name + Passcode.")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                        .padding(.vertical, 4)
                    } else {
                        ForEach(engine.groups) { grp in
                            hiveStorageCard(grp)
                        }
                    }
                } header: {
                    HStack {
                        Text("Your Hives & Storage (\(engine.groups.count))")
                        Spacer()
                        Button {
                            Task { await engine.syncAllGroupsNow() }
                        } label: {
                            Text(engine.isSyncing ? "Syncing..." : "Sync All")
                                .font(.caption.weight(.semibold))
                        }
                        .disabled(engine.isSyncing)
                    }
                } footer: {
                    Text("Blue = your files · Purple = encrypted shards hosted for others · Orange = parity & recovery. Tap the storage cap pill to budget each Hive independently.")
                }

                // 2. Connected Real Devices (Clean Hardware Icons + Truthful Transport)
                Section("Connected Devices (\(engine.nodes.count))") {
                    if engine.nodes.isEmpty {
                        Text("Only this iPhone is online right now.")
                            .font(.footnote)
                            .foregroundStyle(.secondary)
                    } else {
                        ForEach(engine.nodes) { peer in
                            HStack(spacing: 12) {
                                ZStack {
                                    RoundedRectangle(cornerRadius: 9, style: .continuous)
                                        .fill(Color.blue.opacity(0.12))
                                        .frame(width: 34, height: 34)
                                    Image(systemName: deviceSymbol(for: peer))
                                        .font(.system(size: 15, weight: .semibold))
                                        .foregroundStyle(.blue)
                                }
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(peer.id)
                                        .font(.subheadline.weight(.semibold))
                                    Text("\(peer.device_profile?.model_name ?? "Hive Device") · \(peer.shard_count) shards")
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                }
                                Spacer()
                                Text(cleanRoleLabel(peer.device_profile?.storage_role))
                                    .font(.caption2.weight(.semibold))
                                    .padding(.horizontal, 8)
                                    .padding(.vertical, 4)
                                    .background(Color.green.opacity(0.13))
                                    .foregroundStyle(.green)
                                    .clipShape(Capsule())
                            }
                        }
                    }
                }
            }
            .listStyle(.insetGrouped)
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("Hives & Sharing")
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        showJoinSheet = true
                    } label: {
                        Label("Join / Create", systemImage: "plus.circle.fill")
                    }
                }
            }
            .refreshable {
                await engine.syncAllGroupsNow()
            }
            .sheet(isPresented: $showJoinSheet) {
                joinOrCreateSheet
            }
            .sheet(isPresented: $showLinkQRScanner) {
                QRScannerSheet(
                    title: "Link to Mac / iPad",
                    subtitle: "Point at your Mac's Pairing QR in Backup & Safety to unify your Private Lockbox & My data"
                ) { scanned in
                    Task { await engine.linkUserIdentity(uriOrPhrase: scanned) }
                }
            }
            .onAppear {
                if macEndpoint.isEmpty && !engine.remoteMacEndpoint.hasPrefix("s3fly://") {
                    macEndpoint = engine.remoteMacEndpoint
                }
            }
        }
    }

    private var totalStorageSummaryBar: some View {
        let denom = Double(max(totalLocalBytes, 1))
        let myFrac = min(1.0, Double(totalMyBytes) / denom)
        let othFrac = min(max(0.0, 1.0 - myFrac), Double(totalOthersBytes) / denom)
        let parFrac = min(max(0.0, 1.0 - myFrac - othFrac), Double(totalParityBytes) / denom)

        return VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text("iPhone Storage Used")
                    .font(.caption.weight(.semibold))
                    .foregroundStyle(.secondary)
                Spacer()
                Text(formatByteSize(totalLocalBytes))
                    .font(.caption.weight(.bold).monospacedDigit())
            }
            GeometryReader { geo in
                HStack(spacing: 1) {
                    if myFrac > 0 { Rectangle().fill(Color.blue).frame(width: max(3, geo.size.width * myFrac)) }
                    if othFrac > 0 { Rectangle().fill(Color.purple).frame(width: max(3, geo.size.width * othFrac)) }
                    if parFrac > 0 { Rectangle().fill(Color.orange).frame(width: max(3, geo.size.width * parFrac)) }
                    Spacer(minLength: 0)
                }
                .background(Color.secondary.opacity(0.16))
                .clipShape(Capsule())
            }
            .frame(height: 8)

            HStack(spacing: 12) {
                legendDot(color: .blue, label: "Mine \(formatByteSize(totalMyBytes))")
                legendDot(color: .purple, label: "Others \(formatByteSize(totalOthersBytes))")
                legendDot(color: .orange, label: "Parity \(formatByteSize(totalParityBytes))")
            }
        }
        .padding(.vertical, 4)
    }

    private func legendDot(color: Color, label: String) -> some View {
        HStack(spacing: 4) {
            Circle().fill(color).frame(width: 7, height: 7)
            Text(label)
                .font(.caption2)
                .foregroundStyle(.secondary)
        }
    }

    private var joinOrCreateSheet: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("Hive Name (e.g. My Hive)", text: $groupName)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .submitLabel(.next)
                        .focused($focusedField, equals: .hiveName)
                        .onSubmit { focusedField = .passphrase }

                    SecureField("Shared Passcode", text: $groupPassphrase)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                        .submitLabel(.done)
                        .focused($focusedField, equals: .passphrase)
                        .onSubmit { focusedField = nil }

                    Button {
                        focusedField = nil
                        let name = groupName
                        let pass = groupPassphrase
                        showJoinSheet = false
                        Task {
                            await engine.joinSwarmGroup(name: name, passphrase: pass)
                        }
                    } label: {
                        Label("Join or Create Hive (Zero Config)", systemImage: "person.3.fill")
                            .font(.body.weight(.semibold))
                    }
                    .disabled(engine.isSyncing || groupName.trimmingCharacters(in: .whitespaces).isEmpty || groupPassphrase.trimmingCharacters(in: .whitespaces).isEmpty)
                } header: {
                    Text("Join via Hive Name & Passcode")
                } footer: {
                    Text("Enter the same Hive Name and Passcode on your Mac and iPhone. S3-Hive connects automatically over home Wi-Fi and globally over 5G+.")
                }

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
                        let uri = inviteLink
                        showJoinSheet = false
                        Task { await engine.joinByInviteLink(uri) }
                    } label: {
                        Label("Join from Invite Link", systemImage: "link.badge.plus")
                    }
                    .disabled(engine.isSyncing || !inviteLink.trimmingCharacters(in: .whitespaces).hasPrefix("s3fly://"))
                } header: {
                    Text("Or Paste an s3fly:// Invite Link")
                }

                Section {
                    DisclosureGroup("Advanced: Direct Mac IP or iroh ID", isExpanded: $showAdvancedManual) {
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
                            let pname = macPeerName.isEmpty ? "mac-anchor" : macPeerName
                            let ep = macEndpoint
                            showJoinSheet = false
                            Task {
                                await engine.pairWithMacPeer(peerName: pname, endpointOrIroh: ep)
                            }
                        } label: {
                            Label("Connect Directly", systemImage: "network")
                        }
                        .disabled(engine.isSyncing || macEndpoint.trimmingCharacters(in: .whitespaces).isEmpty)
                    }
                }
            }
            .scrollDismissesKeyboard(.interactively)
            .navigationTitle("Join or Create Hive")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { showJoinSheet = false }
                }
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
        }
    }

    @ViewBuilder
    private func hiveStorageCard(_ grp: HiveGroupItem) -> some View {
        let st = grp.storage
        let myBytes = st?.my_data_bytes ?? 0
        let othBytes = st?.others_data_bytes ?? 0
        let parBytes = st?.parity_and_meta_bytes ?? 0
        let totBytes = st?.total_local_bytes ?? 0
        let myFiles = st?.my_file_count ?? 0
        let othFiles = st?.others_file_count ?? 0
        let capBytes = st?.quota_bytes
        let denom = Double(max(capBytes ?? totBytes, 1))
        let myFrac = min(1.0, Double(myBytes) / denom)
        let othFrac = min(max(0.0, 1.0 - myFrac), Double(othBytes) / denom)
        let parFrac = min(max(0.0, 1.0 - myFrac - othFrac), Double(parBytes) / denom)
        let capLabel = capBytes.map { formatByteSize($0) } ?? "Unlimited"

        VStack(alignment: .leading, spacing: 10) {
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text(grp.name)
                        .font(.body.weight(.bold))
                    if let bks = grp.buckets, !bks.isEmpty {
                        Text("Spaces: \(bks.joined(separator: ", "))")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                }
                Spacer()
                Text("\(grp.online_devices ?? 1)/\(grp.total_devices ?? 1) online")
                    .font(.caption2.weight(.semibold))
                    .padding(.horizontal, 8)
                    .padding(.vertical, 4)
                    .background(Color.green.opacity(0.14))
                    .foregroundStyle(.green)
                    .clipShape(Capsule())
            }

            // Segmented breakdown bar
            GeometryReader { geo in
                HStack(spacing: 1) {
                    if myFrac > 0 { Rectangle().fill(Color.blue).frame(width: max(3, geo.size.width * myFrac)) }
                    if othFrac > 0 { Rectangle().fill(Color.purple).frame(width: max(3, geo.size.width * othFrac)) }
                    if parFrac > 0 { Rectangle().fill(Color.orange).frame(width: max(3, geo.size.width * parFrac)) }
                    Spacer(minLength: 0)
                }
                .background(Color.secondary.opacity(0.16))
                .clipShape(Capsule())
            }
            .frame(height: 8)

            HStack {
                Text("Mine \(formatByteSize(myBytes)) (\(myFiles)) · Others \(formatByteSize(othBytes)) (\(othFiles))")
                    .font(.caption2)
                    .foregroundStyle(.secondary)
                Spacer()
                Text("\(formatByteSize(totBytes)) / \(capLabel)")
                    .font(.caption2.weight(.semibold).monospacedDigit())
            }

            if let devs = grp.devices, !devs.isEmpty {
                let hasUnlinkedPeer = devs.contains {
                    !$0.is_local && $0.owner_vault_id != nil && $0.owner_vault_id != engine.vaultOwnerID
                }
                VStack(alignment: .leading, spacing: 5) {
                    ForEach(devs) { d in
                        let isMine = d.is_local || (d.owner_vault_id != nil && d.owner_vault_id == engine.vaultOwnerID)
                        HStack(spacing: 6) {
                            Circle()
                                .fill(d.online ? Color.green : Color.red)
                                .frame(width: 6, height: 6)
                            VStack(alignment: .leading, spacing: 1) {
                                Text(d.device_name)
                                    .font(.caption.weight(.medium))
                                    .lineLimit(1)
                                if !d.online {
                                    Text("Last seen \(formatLastSeenAgo(d.last_seen))")
                                        .font(.caption2)
                                        .foregroundStyle(.secondary)
                                }
                            }
                            Spacer()
                            Text(d.online ? "Online" : "Offline")
                                .font(.caption2.weight(.semibold))
                                .padding(.horizontal, 7)
                                .padding(.vertical, 2)
                                .background((d.online ? Color.green : Color.red).opacity(0.13))
                                .foregroundStyle(d.online ? .green : .red)
                                .clipShape(Capsule())
                            Text(isMine ? "Your device" : (d.owner_name ?? "Other member"))
                                .font(.caption2.weight(.semibold))
                                .padding(.horizontal, 7)
                                .padding(.vertical, 2)
                                .background((isMine ? Color.blue : Color.purple).opacity(0.13))
                                .foregroundStyle(isMine ? .blue : .purple)
                                .clipShape(Capsule())
                        }
                    }
                    if hasUnlinkedPeer {
                        Button {
                            showLinkQRScanner = true
                        } label: {
                            Label("Own that Mac? Scan Pairing QR to Link", systemImage: "qrcode.viewfinder")
                                .font(.caption.weight(.semibold))
                                .foregroundStyle(.blue)
                        }
                        .buttonStyle(.plain)
                        .padding(.top, 2)
                    }
                }
                .padding(.vertical, 2)
            }

            HStack(spacing: 10) {
                Menu {
                    Button("2 GB") { Task { await engine.setGroupQuota(groupID: grp.id, quotaGB: 2) } }
                    Button("5 GB") { Task { await engine.setGroupQuota(groupID: grp.id, quotaGB: 5) } }
                    Button("16 GB") { Task { await engine.setGroupQuota(groupID: grp.id, quotaGB: 16) } }
                    Button("32 GB") { Task { await engine.setGroupQuota(groupID: grp.id, quotaGB: 32) } }
                    Button("Unlimited") { Task { await engine.setGroupQuota(groupID: grp.id, quotaGB: 0) } }
                } label: {
                    HStack(spacing: 4) {
                        Image(systemName: "internaldrive")
                            .font(.caption2)
                        Text("Cap: \(capLabel)")
                            .font(.caption.weight(.semibold))
                        Image(systemName: "chevron.up.chevron.down")
                            .font(.caption2)
                    }
                    .padding(.horizontal, 10)
                    .padding(.vertical, 5)
                    .background(Color.secondary.opacity(0.12))
                    .foregroundStyle(.primary)
                    .clipShape(Capsule())
                }

                Spacer()

                if let uri = grp.magnet_uri, !uri.isEmpty {
                    ShareLink(item: uri) {
                        Label("Share Invite", systemImage: "square.and.arrow.up")
                            .font(.caption.weight(.semibold))
                            .padding(.horizontal, 11)
                            .padding(.vertical, 5)
                            .background(Color.blue.opacity(0.13))
                            .foregroundStyle(.blue)
                            .clipShape(Capsule())
                    }
                    .buttonStyle(.plain)
                }
            }
        }
        .padding(.vertical, 6)
    }

    private func deviceSymbol(for peer: HivePeerSummary) -> String {
        let model = (peer.device_profile?.model_name ?? peer.id).lowercased()
        if model.contains("iphone") || model.contains("phone") { return "iphone" }
        if model.contains("ipad") { return "ipad" }
        if model.contains("nas") || model.contains("server") { return "externaldrive.fill" }
        if model.contains("mac") || model.contains("bee-queen") { return "laptopcomputer" }
        return "desktopcomputer"
    }

    private func cleanRoleLabel(_ raw: String?) -> String {
        switch (raw ?? "anchor").lowercased() {
        case "mobile": return "Mobile Peer"
        case "dormant": return "Dormant"
        case "edge_cache": return "Edge Cache"
        case "client_only": return "Client"
        default: return "Anchor"
        }
    }
}
