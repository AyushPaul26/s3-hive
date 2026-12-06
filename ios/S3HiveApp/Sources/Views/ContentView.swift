import SwiftUI

struct ContentView: View {
    @EnvironmentObject var engine: HiveEngine

    var body: some View {
        TabView {
            DriveView()
                .tabItem {
                    Label("My Drive", systemImage: "folder.fill")
                }

            SharingView()
                .tabItem {
                    Label("Sharing", systemImage: "person.2.fill")
                }

            MobilePeerView()
                .tabItem {
                    Label("Mobile Peer", systemImage: "bolt.batteryblock.fill")
                }

            LabSafetyView()
                .tabItem {
                    Label("Lab & Safety", systemImage: "shield.lefthalf.filled")
                }
        }
        .tint(.blue)
    }
}
