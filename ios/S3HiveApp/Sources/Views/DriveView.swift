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
    @State private var isUploading = false
    @State private var showNewSpaceSheet = false
    @State private var newSpaceName = ""
    @State private var newSpaceHiveID = ""
    @State private var newSpaceLane: StorageLane = .common
    @FocusState private var spaceNameFocused: Bool

    var body: some View {
        NavigationStack {
            List {
                // Status pill
                Section {
                    HStack(spacing: 12) {
                        Image(systemName: engine.isEmbeddedRustActive ? "cpu.fill" : "wifi")
                            .font(.title3)
                            .foregroundStyle(engine.isEmbeddedRustActive ? .green : .blue)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(engine.isEmbeddedRustActive ? "Embedded Rust Engine" : "Mac / NAS Companion")
                                .font(.subheadline.weight(.semibold))
                            Text(engine.statusBanner)
                                .font(.caption)
                                .foregroundStyle(.secondary)
                                .lineLimit(2)
                        }
                    }
                    .padding(.vertical, 2)

                    Picker("Privacy Lane", selection: $engine.activeLane) {
                        ForEach(StorageLane.allCases) { lane in
                            Text(lane.shortTitle).tag(lane)
                        }
                    }
                    .pickerStyle(.segmented)
                    .onChange(of: engine.activeLane) { _, _ in
                        Task { await engine.refreshBrowse() }
                    }
                }

                // Unified Space & Hive selector
                Section {
                    if !engine.buckets.isEmpty {
                        Picker("Active Space", selection: $engine.selectedBucket) {
                            ForEach(engine.buckets) { bucket in
                                if let hive = engine.hiveName(forBucket: bucket.name) {
                                    Text("\(bucket.name) · \(hive)").tag(bucket.name)
                                } else {
                                    Text("\(bucket.name) · This iPhone").tag(bucket.name)
                                }
                            }
                        }
                        .onChange(of: engine.selectedBucket) { _, _ in
                            engine.currentPrefix = ""
                            Task { await engine.refreshBrowse() }
                        }
                    }
                    Button {
                        newSpaceName = ""
                        newSpaceHiveID = engine.groups.first?.id ?? ""
                        newSpaceLane = engine.groups.isEmpty ? .localOnly : .common
                        showNewSpaceSheet = true
                    } label: {
                        Label("New Space in a Hive", systemImage: "folder.badge.plus")
                            .font(.subheadline)
                    }
                } header: {
                    Text("Hive & Space")
                }

                // Folders
                if !engine.folders.isEmpty {
                    Section("Folders") {
                        ForEach(engine.folders) { folder in
                            Button {
                                engine.currentPrefix = folder.prefix
                                Task { await engine.refreshBrowse() }
                            } label: {
                                HStack {
                                    Image(systemName: "folder.fill")
                                        .foregroundStyle(.blue)
                                    Text(folder.name)
                                        .foregroundStyle(.primary)
                                    Spacer()
                                    Text("\(folder.file_count)")
                                        .font(.caption)
                                        .foregroundStyle(.secondary)
                                }
                            }
                        }
                    }
                }

                // Files
                Section(engine.activeLane.title) {
                    if !engine.currentPrefix.isEmpty {
                        Button {
                            let parts = engine.currentPrefix.split(separator: "/").dropLast()
                            engine.currentPrefix = parts.isEmpty ? "" : parts.joined(separator: "/") + "/"
                            Task { await engine.refreshBrowse() }
                        } label: {
                            Label("Back to Parent Folder", systemImage: "arrow.uturn.backward")
                        }
                    }

                    if engine.files.isEmpty {
                        ContentUnavailableView(
                            "No Files in \(engine.activeLane.title)",
                            systemImage: engine.activeLane.systemImage,
                            description: Text("Tap + to upload photos or documents with AES-256-GCM encryption.")
                        )
                    } else {
                        ForEach(engine.files) { file in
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
                                    Image(systemName: iconFor(file.content_type, name: file.name))
                                        .font(.title3)
                                        .foregroundStyle(engine.activeLane.accentColor)
                                        .frame(width: 28)
                                    VStack(alignment: .leading, spacing: 2) {
                                        Text(file.name)
                                            .font(.body)
                                            .foregroundStyle(.primary)
                                            .lineLimit(1)
                                        Text("\(formatByteSize(file.size)) · Encrypted")
                                            .font(.caption)
                                            .foregroundStyle(.secondary)
                                    }
                                    Spacer()
                                    Image(systemName: "chevron.right")
                                        .font(.caption)
                                        .foregroundStyle(.tertiary)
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
                    }
                }
            }
            .navigationTitle("S3-Hive")
            .refreshable {
                await engine.syncAllGroupsNow()
            }
            .toolbar {
                ToolbarItemGroup(placement: .topBarTrailing) {
                    if isUploading {
                        ProgressView()
                    }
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
                        Image(systemName: "plus")
                    }
                }
            }
            .onChange(of: selectedPhotoItems) { _, items in
                guard !items.isEmpty else { return }
                Task {
                    isUploading = true
                    for (idx, item) in items.enumerated() {
                        if let data = try? await item.loadTransferable(type: Data.self) {
                            let stamp = Int(Date().timeIntervalSince1970)
                            let name = "photo-\(stamp)-\(idx + 1).jpg"
                            await engine.uploadFile(name: name, data: data, contentType: "image/jpeg")
                        }
                    }
                    selectedPhotoItems = []
                    isUploading = false
                }
            }
            .fileImporter(
                isPresented: $showFileImporter,
                allowedContentTypes: [.item],
                allowsMultipleSelection: true
            ) { result in
                guard case .success(let urls) = result else { return }
                Task {
                    isUploading = true
                    for url in urls {
                        let scoped = url.startAccessingSecurityScopedResource()
                        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
                        if let data = try? Data(contentsOf: url) {
                            let mime = UTType(filenameExtension: url.pathExtension)?.preferredMIMEType ?? "application/octet-stream"
                            await engine.uploadFile(name: url.lastPathComponent, data: data, contentType: mime)
                        }
                    }
                    isUploading = false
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
                            ContentUnavailableView("Binary File", systemImage: "doc.fill", description: Text("Decrypted \(formatByteSize(UInt64(previewData?.count ?? 0))) cleanly."))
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
}
