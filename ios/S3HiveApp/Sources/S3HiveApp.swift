import SwiftUI
import BackgroundTasks

@main
struct S3HiveApp: App {
    nonisolated static let overnightSyncTaskID = "com.s3hive.app.overnight-peer-sync"

    @StateObject private var engine = HiveEngine()
    @Environment(\.scenePhase) private var scenePhase

    init() {
        registerBackgroundTasks()
    }

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(engine)
                .task {
                    await engine.bootIfNeeded()
                }
                .onOpenURL { url in
                    Task {
                        await engine.handleScannedOrDeepLink(url.absoluteString)
                    }
                }
                .onChange(of: scenePhase) { _, newPhase in
                    switch newPhase {
                    case .active:
                        engine.handleForegroundChange(isActive: true)
                    case .background:
                        engine.handleForegroundChange(isActive: false)
                        Self.scheduleOvernightChargingMaintenance()
                    case .inactive:
                        break
                    @unknown default:
                        break
                    }
                }
        }
    }

    /// Registers an official Apple `BGProcessingTask` so iOS wakes the embedded Rust S3-Hive node
    /// ONLY while the iPhone is plugged into external power on Wi-Fi overnight (respecting iOS
    /// background execution limits without pretending a 24/7 daemon can run on battery).
    private func registerBackgroundTasks() {
        BGTaskScheduler.shared.register(
            forTaskWithIdentifier: Self.overnightSyncTaskID,
            using: nil
        ) { task in
            guard let processingTask = task as? BGProcessingTask else {
                task.setTaskCompleted(success: false)
                return
            }
            Self.scheduleOvernightChargingMaintenance()
            Task { @MainActor in
                let ok = await HiveEngine.runSharedBackgroundMaintenance()
                processingTask.setTaskCompleted(success: ok)
            }
            processingTask.expirationHandler = {
                processingTask.setTaskCompleted(success: false)
            }
        }
    }

    nonisolated static func scheduleOvernightChargingMaintenance() {
        let req = BGProcessingTaskRequest(identifier: overnightSyncTaskID)
        req.requiresExternalPower = true
        req.requiresNetworkConnectivity = true
        req.earliestBeginDate = Date(timeIntervalSinceNow: 30 * 60) // >= 30 min window
        try? BGTaskScheduler.shared.submit(req)
    }
}
