import PhotosUI
import SwiftUI
import UIKit
import UniformTypeIdentifiers

struct DriveView: View {
    @EnvironmentObject var engine: HiveEngine
    @State private var selectedPhotoItems: [PhotosPickerItem] = []
    @State private var showFileImporter = false
    @State private var previewTitle: String = ""
    @State private var previewData: Data?
    @State private var showPreviewSheet = false
    @State private var showNewSpaceSheet = false
    @State private var newSpaceName = ""
    @State private var newSpaceHiveID = ""
    @State private var newSpaceLane: StorageLane = .common
    @State private var copiedBanner: String?
    @FocusState private var spaceNameFocused: Bool

    private var activeHive: HiveGroupItem? {
        engine.groups.first { ($0.buckets ?? []).contains(engine.selectedBucket) }
    }

    private var bucketUploads: [ActiveUploadItem] {
        engine.activeUploads.filter { $0.bucket == engine.selectedBucket }
    }

    private var settledFiles: [HiveFileItem] {
        let uploadingKeys = Set(bucketUploads.map(\.key))
        return engine.files.filter { !uploadingKeys.contains($0.key) }
    }

    var body: some View {
        NavigationStack {
            List {
                // Sleek Hive Status Hero & Privacy Lane Switcher
                Section {
                    hiveHeroHeader
                    Picker("Privacy Lane", selection: $engine.activeLane) {
                        ForEach(StorageLane.allCases) { lane in
                            Text(lane.shortTitle).tag(lane)
                        }
                    }
                    .pickerStyle(.segmented)
                    .onChange(of: engine.activeLane) { _, _ in
                        Task { await engine.refreshBrowse() }
                    }
                    .listRowSeparator(.hidden)
                }

                // Compact Space & Hive Switcher
                Section {
                    HStack(spacing: 10) {
                        Image(systemName: activeHive != nil ? "hexagon.fill" : "iphone")
                            .font(.subheadline)
                            .foregroundStyle(activeHive != nil ? .orange : .teal)
                            .frame(width: 24)
                        if !engine.buckets.isEmpty {
                            Picker("Space", selection: $engine.selectedBucket) {
                                ForEach(engine.buckets) { bucket in
                                    if let hive = engine.hiveName(forBucket: bucket.name) {
                                        Text("\(bucket.name) · \(hive)").tag(bucket.name)
                                    } else {
                                        Text("\(bucket.name) · On iPhone").tag(bucket.name)
                                    }
                                }
                            }
                            .labelsHidden()
                            .onChange(of: engine.selectedBucket) { _, _ in
                                engine.currentPrefix = ""
                                Task { await engine.refreshBrowse() }
                            }
                        } else {
                            Text("No Spaces Yet")
                                .foregroundStyle(.secondary)
                        }
                        Spacer()
                        Button {
                            newSpaceName = ""
                            newSpaceHiveID = engine.groups.first?.id ?? ""
                            newSpaceLane = engine.groups.isEmpty ? .localOnly : .common
                            showNewSpaceSheet = true
                        } label: {
                            Label("New", systemImage: "plus")
                                .font(.caption.weight(.semibold))
                                .padding(.horizontal, 10)
                                .padding(.vertical, 5)
                                .background(Color.blue.opacity(0.12))
                                .foregroundStyle(.blue)
                                .clipShape(Capsule())
                        }
                        .buttonStyle(.plain)
                    }
                }

                // Folders
                if !engine.folders.isEmpty {
                    Section("Folders") {
                        ForEach(engine.folders) { folder in
                            Button {
                                engine.currentPrefix = folder.prefix
                                Task { await engine.refreshBrowse() }
                            } label: {
                                HStack(spacing: 12) {
                                    fileIconTile(symbol: "folder.fill", color: .blue)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(folder.name)
                                            .font(.subheadline.weight(.semibold))
                                            .foregroundStyle(.primary)
                                        Text("\(folder.file_count) item\(folder.file_count == 1 ? "" : "s")")
                                            .font(.caption)
                                            .foregroundStyle(.secondary)
                                    }
                                    Spacer()
                                    Image(systemName: "chevron.right")
                                        .font(.caption)
                                        .foregroundStyle(.tertiary)
                                }
                            }
                        }
                    }
                }

                // Files (with Instant Optimistic Upload Rows + Animated Sync Progress Bar!)
                Section {
                    if !engine.currentPrefix.isEmpty {
                        Button {
                            let parts = engine.currentPrefix.split(separator: "/").dropLast()
                            engine.currentPrefix = parts.isEmpty ? "" : parts.joined(separator: "/") + "/"
                            Task { await engine.refreshBrowse() }
                        } label: {
                            Label("Back to Parent Folder", systemImage: "arrow.uturn.backward")
                                .font(.subheadline)
                        }
                    }

                    // Instant uploading / burst-syncing rows at the top of the list
                    ForEach(bucketUploads) { item in
                        optimisticUploadRow(item)
                    }

                    if settledFiles.isEmpty && bucketUploads.isEmpty {
                        ContentUnavailableView(
                            "No Files in \(engine.activeLane.title)",
                            systemImage: engine.activeLane.systemImage,
                            description: Text("Tap the photo or + button above. Files appear immediately and burst-sync to your Hive in the background.")
                        )
                        .listRowBackground(Color.clear)
                    } else {
                        ForEach(settledFiles) { file in
                            settledFileRow(file)
                        }
                    }
                } header: {
                    HStack {
                        Text(engine.activeLane.title)
                        Spacer()
                        let count = settledFiles.count + bucketUploads.count
                        if count > 0 {
                            Text("\(count) file\(count == 1 ? "" : "s")")
                                .font(.caption2.weight(.semibold))
                                .foregroundStyle(.secondary)
                        }
                    }
                }
            }
            .listStyle(.insetGrouped)
            .navigationTitle("S3-Hive")
            .refreshable {
                await engine.syncAllGroupsNow()
            }
            .overlay(alignment: .bottom) {
                if let msg = copiedBanner {
                    Text(msg)
                        .font(.caption.weight(.semibold))
                        .foregroundStyle(.white)
                        .padding(.horizontal, 14)
                        .padding(.vertical, 8)
                        .background(Color.black.opacity(0.82))
                        .clipShape(Capsule())
                        .padding(.bottom, 12)
                        .transition(.move(edge: .bottom).combined(with: .opacity))
                }
            }
            .toolbar {
                ToolbarItemGroup(placement: .topBarTrailing) {
                    Button {
                        Task { await engine.syncAllGroupsNow() }
                    } label: {
                        if engine.isSyncing {
                            ProgressView()
                                .controlSize(.small)
                        } else {
                            Image(systemName: "arrow.triangle.2.circlepath")
                        }
                    }
                    .disabled(engine.isSyncing)

                    PhotosPicker(
                        selection: $selectedPhotoItems,
                        maxSelectionCount: 10,
                        matching: .any(of: [.images, .videos])
                    ) {
                        Image(systemName: "photo.badge.plus")
                    }

                    Button {
                        showFileImporter = true
                    } label: {
                        Image(systemName: "plus.circle.fill")
                    }
                }
            }
            .onChange(of: selectedPhotoItems) { _, items in
                guard !items.isEmpty else { return }
                let picked = items
                selectedPhotoItems = []
                Task {
                    let stamp = Int(Date().timeIntervalSince1970)
                    for (idx, item) in picked.enumerated() {
                        if let data = try? await item.loadTransferable(type: Data.self) {
                            let isVideo = item.supportedContentTypes.contains { $0.conforms(to: .movie) }
                            let ext = isVideo ? "mov" : "jpg"
                            let mime = isVideo ? "video/quicktime" : "image/jpeg"
                            let name = "media-\(stamp)-\(idx + 1).\(ext)"
                            await engine.uploadFile(name: name, data: data, contentType: mime)
                        }
                    }
                }
            }
            .fileImporter(
                isPresented: $showFileImporter,
                allowedContentTypes: [.item],
                allowsMultipleSelection: true
            ) { result in
                guard case .success(let urls) = result else { return }
                Task {
                    for url in urls {
                        let scoped = url.startAccessingSecurityScopedResource()
                        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
                        if let data = try? Data(contentsOf: url) {
                            let mime = UTType(filenameExtension: url.pathExtension)?.preferredMIMEType ?? "application/octet-stream"
                            await engine.uploadFile(name: url.lastPathComponent, data: data, contentType: mime)
                        }
                    }
                }
            }
            .sheet(isPresented: $showPreviewSheet) {
                NavigationStack {
                    Group {
                        if let data = previewData, let img = UIImage(data: data) {
                            Image(uiImage: img)
                                .resizable()
                                .scaledToFit()
                                .padding()
                        } else if let data = previewData, let txt = String(data: data, encoding: .utf8) {
                            ScrollView {
                                Text(txt)
                                    .font(.system(.body, design: .monospaced))
                                    .frame(maxWidth: .infinity, alignment: .leading)
                                    .padding()
                            }
                        } else {
                            ContentUnavailableView(
                                "Binary File",
                                systemImage: "doc.fill",
                                description: Text("Decrypted \(formatByteSize(UInt64(previewData?.count ?? 0))) cleanly.")
                            )
                        }
                    }
                    .navigationTitle(previewTitle)
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .confirmationAction) {
                            Button("Done") { showPreviewSheet = false }
                        }
                    }
                }
            }
            .sheet(isPresented: $showNewSpaceSheet) {
                NavigationStack {
                    Form {
                        Section("Space Name") {
                            TextField("e.g. family-photos or work-docs", text: $newSpaceName)
                                .textInputAutocapitalization(.never)
                                .autocorrectionDisabled()
                                .submitLabel(.done)
                                .focused($spaceNameFocused)
                                .onSubmit { spaceNameFocused = false }
                        }
                        Section {
                            Picker("Belongs to Hive", selection: $newSpaceHiveID) {
                                ForEach(engine.groups) { grp in
                                    Text(grp.name).tag(grp.id)
                                }
                                Text("This iPhone Only").tag("")
                            }
                            Picker("Privacy Lane", selection: $newSpaceLane) {
                                ForEach(StorageLane.allCases) { lane in
                                    Text(lane.title).tag(lane)
                                }
                            }
                        } header: {
                            Text("Where Should This Space Sync?")
                        } footer: {
                            Text("Spaces inside a Hive automatically encrypt and sync across every device in that Hive.")
                        }
                    }
                    .scrollDismissesKeyboard(.interactively)
                    .navigationTitle("New Space")
                    .navigationBarTitleDisplayMode(.inline)
                    .toolbar {
                        ToolbarItem(placement: .cancellationAction) {
                            Button("Cancel") { showNewSpaceSheet = false }
                        }
                        ToolbarItem(placement: .confirmationAction) {
                            Button("Create") {
                                spaceNameFocused = false
                                let chosenHive = newSpaceHiveID.isEmpty ? nil : newSpaceHiveID
                                let chosenLane = chosenHive == nil ? .localOnly : newSpaceLane
                                let name = newSpaceName
                                showNewSpaceSheet = false
                                Task {
                                    await engine.createSpace(name: name, lane: chosenLane, hiveID: chosenHive)
                                }
                            }
                            .disabled(newSpaceName.trimmingCharacters(in: .whitespaces).isEmpty)
                        }
                        ToolbarItemGroup(placement: .keyboard) {
                            Spacer()
                            Button {
                                spaceNameFocused = false
                            } label: {
                                Label("Done", systemImage: "keyboard.chevron.compact.down")
                                    .labelStyle(.titleAndIcon)
                            }
                        }
                    }
                }
            }
            .scrollDismissesKeyboard(.interactively)
        }
    }

    private var hiveHeroHeader: some View {
        HStack(spacing: 12) {
            ZStack {
                RoundedRectangle(cornerRadius: 11, style: .continuous)
                    .fill((engine.isP2POnline ? Color.green : Color.blue).opacity(0.14))
                    .frame(width: 40, height: 40)
                Image(systemName: engine.isP2POnline ? "antenna.radiowaves.left.and.right" : "wifi")
                    .font(.system(size: 18, weight: .semibold))
                    .foregroundStyle(engine.isP2POnline ? .green : .blue)
            }
            VStack(alignment: .leading, spacing: 3) {
                HStack(spacing: 6) {
                    Text(activeHive?.name ?? "S3-Hive Drive")
                        .font(.subheadline.weight(.bold))
                    if let grp = activeHive {
                        Text("\(grp.online_devices ?? 1)/\(grp.total_devices ?? 1) online")
                            .font(.caption2.weight(.semibold))
                            .padding(.horizontal, 7)
                            .padding(.vertical, 2)
                            .background(Color.green.opacity(0.14))
                            .foregroundStyle(.green)
                            .clipShape(Capsule())
                    }
                }
                Text(engine.isP2POnline ? "5G+ & Wi-Fi P2P · E2E Encrypted" : engine.statusBanner)
                    .font(.caption)
                    .foregroundStyle(.secondary)
                    .lineLimit(1)
            }
            Spacer(minLength: 4)
        }
        .padding(.vertical, 2)
    }

    @ViewBuilder
    private func optimisticUploadRow(_ item: ActiveUploadItem) -> some View {
        let barColor: Color = item.failedMessage != nil ? .red : (item.isComplete ? .green : .blue)
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 12) {
                fileIconTile(symbol: iconFor(item.contentType, name: item.name), color: barColor)
                VStack(alignment: .leading, spacing: 2) {
                    Text(item.name)
                        .font(.subheadline.weight(.semibold))
                        .foregroundStyle(.primary)
                        .lineLimit(1)
                    HStack(spacing: 6) {
                        Text(formatByteSize(item.size))
                            .font(.caption)
                            .foregroundStyle(.secondary)
                        Text("·")
                            .font(.caption)
                            .foregroundStyle(.tertiary)
                        Text(item.stageLabel)
                            .font(.caption.weight(.medium))
                            .foregroundStyle(barColor)
                            .lineLimit(1)
                    }
                }
                Spacer()
                if item.isComplete {
                    Image(systemName: "checkmark.circle.fill")
                        .foregroundStyle(.green)
                        .transition(.scale.combined(with: .opacity))
                } else if item.failedMessage != nil {
                    Image(systemName: "exclamationmark.triangle.fill")
                        .foregroundStyle(.red)
                } else {
                    Text("\(Int((item.progress * 100).rounded()))%")
                        .font(.caption.weight(.bold).monospacedDigit())
                        .foregroundStyle(.blue)
                }
            }

            // Smooth animated sync progress bar underneath the uploading file!
            GeometryReader { geo in
                ZStack(alignment: .leading) {
                    Capsule()
                        .fill(Color.secondary.opacity(0.16))
                    Capsule()
                        .fill(barColor)
                        .frame(width: max(6, geo.size.width * min(1.0, max(0.05, item.progress))))
                        .animation(.spring(response: 0.35, dampingFraction: 0.86), value: item.progress)
                }
            }
            .frame(height: 5)
        }
        .padding(.vertical, 4)
        .transition(.opacity.combined(with: .move(edge: .top)))
    }

    @ViewBuilder
    private func settledFileRow(_ file: HiveFileItem) -> some View {
        let tint = colorFor(file.content_type, name: file.name, fallback: engine.activeLane.accentColor)
        HStack(spacing: 12) {
            Button {
                Task {
                    if let bytes = await engine.downloadFile(key: file.key) {
                        previewTitle = file.name
                        previewData = bytes
                        showPreviewSheet = true
                    }
                }
            } label: {
                HStack(spacing: 12) {
                    fileIconTile(symbol: iconFor(file.content_type, name: file.name), color: tint)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(file.name)
                            .font(.subheadline.weight(.medium))
                            .foregroundStyle(.primary)
                            .lineLimit(1)
                        let fromDev = (file.uploaded_from_device ?? "").trimmingCharacters(in: .whitespaces)
                        let subLine = fromDev.isEmpty
                            ? "\(formatByteSize(file.size)) · Encrypted"
                            : "\(formatByteSize(file.size)) · from \(fromDev) · Encrypted"
                        Text(subLine)
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    Spacer()
                }
            }
            .buttonStyle(.plain)

            if let invite = engine.hiveInviteURI(forBucket: engine.selectedBucket), engine.activeLane == .common {
                Button {
                    UIPasteboard.general.string = invite
                    showCopiedToast("Copied Hive invite (5G+ & Wi-Fi)")
                } label: {
                    Image(systemName: "square.and.arrow.up")
                        .font(.subheadline)
                        .foregroundStyle(.blue)
                        .padding(6)
                }
                .buttonStyle(.plain)
            }
        }
        .swipeActions(edge: .trailing) {
            Button(role: .destructive) {
                Task { await engine.deleteFile(key: file.key) }
            } label: {
                Label("Delete", systemImage: "trash")
            }
        }
    }

    private func fileIconTile(symbol: String, color: Color) -> some View {
        ZStack {
            RoundedRectangle(cornerRadius: 9, style: .continuous)
                .fill(color.opacity(0.13))
                .frame(width: 36, height: 36)
            Image(systemName: symbol)
                .font(.system(size: 15, weight: .semibold))
                .foregroundStyle(color)
        }
    }

    private func showCopiedToast(_ text: String) {
        withAnimation { copiedBanner = text }
        Task {
            try? await Task.sleep(nanoseconds: 2_000_000_000)
            withAnimation { copiedBanner = nil }
        }
    }

    private func iconFor(_ contentType: String, name: String) -> String {
        let lower = name.lowercased()
        if contentType.hasPrefix("image/") || lower.hasSuffix(".jpg") || lower.hasSuffix(".heic") || lower.hasSuffix(".png") {
            return "photo.fill"
        }
        if contentType.hasPrefix("video/") || lower.hasSuffix(".mp4") || lower.hasSuffix(".mov") {
            return "film.fill"
        }
        if lower.hasSuffix(".pdf") { return "doc.richtext.fill" }
        return "doc.text.fill"
    }

    private func colorFor(_ contentType: String, name: String, fallback: Color) -> Color {
        let lower = name.lowercased()
        if contentType.hasPrefix("image/") || lower.hasSuffix(".jpg") || lower.hasSuffix(".heic") || lower.hasSuffix(".png") {
            return .purple
        }
        if contentType.hasPrefix("video/") || lower.hasSuffix(".mp4") || lower.hasSuffix(".mov") {
            return .pink
        }
        if lower.hasSuffix(".pdf") { return .blue }
        return fallback
    }
}
