import SwiftUI

struct SharingView: View {
    @EnvironmentObject var engine: HiveEngine
    @State private var macEndpoint: String = ""
    @State private var macPeerName: String = "mac-studio-home"
    @State private var groupName: String = ""
    @State private var groupPassphrase: String = ""

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    TextField("Peer Name (e.g. mac-studio)", text: $macPeerName)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    TextField("Mac LAN URL or iroh EndpointId", text: $macEndpoint)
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
                        Label("Connect to Mac / NAS Swarm", systemImage: "link.badge.plus")
                    }
                    .disabled(macEndpoint.trimmingCharacters(in: .whitespaces).isEmpty)
                } header: {
                    Text("Pair with Your Mac or Home NAS")
                } footer: {
                    Text("Enter your Mac's LAN address (for example http://192.168.1.25:9000) or its global iroh QUIC EndpointId for zero-port-forwarding internet sync.")
                }

                Section {
                    TextField("Family Group Name", text: $groupName)
                        .autocorrectionDisabled()
                    SecureField("Shared Passphrase", text: $groupPassphrase)
                    Button {
                        Task {
                            await engine.joinSwarmGroup(
                                name: groupName,
                                passphrase: groupPassphrase,
                                peerHint: macEndpoint
                            )
                        }
                    } label: {
                        Label("Join Family Swarm Group", systemImage: "person.3.fill")
                    }
                    .disabled(groupName.isEmpty || groupPassphrase.isEmpty)
                } header: {
                    Text("Join Family Swarm Group")
                } footer: {
                    Text("All devices using the same Group Name and Passphrase derive the same cryptographic group ID and sync Shared Drive files automatically.")
                }

                Section("Connected Peers (\(engine.nodes.count))") {
                    if engine.nodes.isEmpty {
                        Text("Only this iPhone is active right now. Pair with your Mac or NAS above to form a multi-device swarm.")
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
            }
            .navigationTitle("Sharing & Swarm")
            .onAppear {
                if macEndpoint.isEmpty {
                    macEndpoint = engine.remoteMacEndpoint
                }
            }
        }
    }
}
