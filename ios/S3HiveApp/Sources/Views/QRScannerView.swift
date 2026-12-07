import SwiftUI
import UIKit
#if canImport(CoreImage)
import CoreImage
import CoreImage.CIFilterBuiltins
#endif
#if canImport(AVFoundation) && os(iOS)
import AVFoundation
#endif

/// Crisp native QR Code view generated locally on-device using Apple CoreImage (`CIQRCodeGenerator`).
struct QRCodeImageView: View {
    let payload: String
    var size: CGFloat = 210

    var body: some View {
        Group {
            #if canImport(CoreImage) && os(iOS)
            if let uiImage = generateQR(from: payload) {
                Image(uiImage: uiImage)
                    .interpolation(.none)
                    .resizable()
                    .scaledToFit()
            } else {
                Image(systemName: "qrcode")
                    .font(.largeTitle)
                    .foregroundStyle(.secondary)
            }
            #else
            Image(systemName: "qrcode")
                .font(.largeTitle)
                .foregroundStyle(.secondary)
            #endif
        }
        .frame(width: size, height: size)
        .padding(12)
        .background(Color.white)
        .clipShape(RoundedRectangle(cornerRadius: 14, style: .continuous))
        .overlay(
            RoundedRectangle(cornerRadius: 14, style: .continuous)
                .stroke(Color.secondary.opacity(0.2), lineWidth: 1)
        )
    }

    #if canImport(CoreImage) && os(iOS)
    private func generateQR(from text: String) -> UIImage? {
        let context = CIContext()
        let filter = CIFilter.qrCodeGenerator()
        filter.message = Data(text.utf8)
        filter.correctionLevel = "L"
        guard let output = filter.outputImage else { return nil }
        let scaled = output.transformed(by: CGAffineTransform(scaleX: 8, y: 8))
        guard let cgImg = context.createCGImage(scaled, from: scaled.extent) else { return nil }
        return UIImage(cgImage: cgImg)
    }
    #endif
}

/// Native iOS live camera QR scanner (`AVCaptureSession` + `.qr`) for 1-second Mac/iPad device linking.
struct QRScannerSheet: View {
    let title: String
    let subtitle: String
    let onScanned: (String) -> Void
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ZStack {
                #if canImport(AVFoundation) && os(iOS)
                CameraQRPreview { code in
                    onScanned(code)
                    dismiss()
                }
                .ignoresSafeArea()
                #else
                ContentUnavailableView(
                    "Camera Unavailable",
                    systemImage: "qrcode.viewfinder",
                    description: Text("Paste the s3fly://identity?... link or 16 recovery words instead.")
                )
                #endif

                VStack {
                    Spacer()
                    RoundedRectangle(cornerRadius: 20, style: .continuous)
                        .stroke(Color.white.opacity(0.9), lineWidth: 3)
                        .frame(width: 240, height: 240)
                        .shadow(color: .black.opacity(0.45), radius: 12)
                    Spacer()
                    Text(subtitle)
                        .font(.footnote.weight(.medium))
                        .foregroundStyle(.white)
                        .multilineTextAlignment(.center)
                        .padding(.horizontal, 18)
                        .padding(.vertical, 10)
                        .background(Color.black.opacity(0.68))
                        .clipShape(Capsule())
                        .padding(.bottom, 28)
                }
            }
            .navigationTitle(title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Cancel") { dismiss() }
                }
            }
        }
    }
}

#if canImport(AVFoundation) && os(iOS)
private struct CameraQRPreview: UIViewControllerRepresentable {
    let onCode: (String) -> Void

    func makeUIViewController(context: Context) -> QRScannerController {
        let vc = QRScannerController()
        vc.onCode = onCode
        return vc
    }

    func updateUIViewController(_ uiViewController: QRScannerController, context: Context) {}
}

private final class QRScannerController: UIViewController, AVCaptureMetadataOutputObjectsDelegate {
    var onCode: ((String) -> Void)?
    private let session = AVCaptureSession()
    private var previewLayer: AVCaptureVideoPreviewLayer?
    private var didDeliver = false

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black

        guard let device = AVCaptureDevice.default(for: .video),
              let input = try? AVCaptureDeviceInput(device: device),
              session.canAddInput(input) else {
            return
        }
        session.addInput(input)

        let output = AVCaptureMetadataOutput()
        guard session.canAddOutput(output) else { return }
        session.addOutput(output)
        output.setMetadataObjectsDelegate(self, queue: DispatchQueue.main)
        output.metadataObjectTypes = [.qr]

        let layer = AVCaptureVideoPreviewLayer(session: session)
        layer.videoGravity = .resizeAspectFill
        layer.frame = view.bounds
        view.layer.addSublayer(layer)
        previewLayer = layer
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        previewLayer?.frame = view.bounds
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        didDeliver = false
        let cap = session
        DispatchQueue.global(qos: .userInitiated).async {
            if !cap.isRunning {
                cap.startRunning()
            }
        }
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        let cap = session
        DispatchQueue.global(qos: .userInitiated).async {
            if cap.isRunning {
                cap.stopRunning()
            }
        }
    }

    nonisolated func metadataOutput(
        _ output: AVCaptureMetadataOutput,
        didOutput metadataObjects: [AVMetadataObject],
        from connection: AVCaptureConnection
    ) {
        guard let readable = metadataObjects.first as? AVMetadataMachineReadableCodeObject,
              let value = readable.stringValue,
              !value.isEmpty else {
            return
        }
        Task { @MainActor in
            guard !self.didDeliver else { return }
            self.didDeliver = true
            let gen = UINotificationFeedbackGenerator()
            gen.notificationOccurred(.success)
            self.onCode?(value)
        }
    }
}
#endif
