import AVFoundation
import CoreImage
import SwiftUI

final class Camera: NSObject, ObservableObject, AVCaptureDataOutputSynchronizerDelegate {
    @Published private(set) var preview: DepthPreview?
    @Published private(set) var status = "Starting TrueDepth camera…"

    // Session control, synchronized capture callbacks and USB requests use one serial queue.
    private let queue = DispatchQueue(label: "TrueDepth.capture", qos: .userInitiated)
    private let imageContext = CIContext()
    private lazy var usb = USBPreview(queue: queue, context: imageContext)
    private let video = AVCaptureVideoDataOutput()
    private let depth = AVCaptureDepthDataOutput()
    private var session: AVCaptureSession?
    private var synchronizer: AVCaptureDataOutputSynchronizer?
    private var active = false
    private var frameID = 0
    private var lastPreviewTime = -Double.infinity

    func setActive(_ active: Bool) {
        queue.async {
            self.active = active
            if active {
                self.start()
            } else {
                self.usb.stop()
                self.session?.stopRunning()
                DispatchQueue.main.async { self.preview = nil }
            }
        }
    }

    private func report(_ text: String) {
        DispatchQueue.main.async { self.status = text }
    }

    private func start() {
        guard active else { return }
        switch AVCaptureDevice.authorizationStatus(for: .video) {
        case .authorized:
            do {
                if session == nil { session = try configure() }
                if let session = session, !session.isRunning { session.startRunning() }
                usb.start()
            } catch {
                report(error.localizedDescription)
            }
        case .notDetermined:
            AVCaptureDevice.requestAccess(for: .video) { _ in self.queue.async { self.start() } }
        default:
            report("Allow camera access in Settings to preview depth.")
        }
    }

    private func configure() throws -> AVCaptureSession {
        guard let device = AVCaptureDevice.default(.builtInTrueDepthCamera, for: .video, position: .front) else {
            throw CaptureError.unavailable
        }
        let session = AVCaptureSession()
        session.beginConfiguration()
        defer { session.commitConfiguration() }
        session.sessionPreset = .vga640x480
        let input = try AVCaptureDeviceInput(device: device)
        guard session.canAddInput(input) else { throw CaptureError.unavailable }
        session.addInput(input)
        guard session.canAddOutput(video) else { throw CaptureError.unavailable }
        session.addOutput(video)
        video.videoSettings = [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA]
        video.alwaysDiscardsLateVideoFrames = true
        guard session.canAddOutput(depth) else { throw CaptureError.unavailable }
        session.addOutput(depth)
        depth.isFilteringEnabled = true

        let formats = device.activeFormat.supportedDepthDataFormats.filter {
            CMFormatDescriptionGetMediaSubType($0.formatDescription) == kCVPixelFormatType_DepthFloat16
        }
        guard let format = formats.max(by: {
            CMVideoFormatDescriptionGetDimensions($0.formatDescription).width <
            CMVideoFormatDescriptionGetDimensions($1.formatDescription).width
        }) else { throw CaptureError.unavailable }
        try device.lockForConfiguration()
        device.activeDepthDataFormat = format
        device.unlockForConfiguration()

        let sync = AVCaptureDataOutputSynchronizer(dataOutputs: [video, depth])
        sync.setDelegate(self, queue: queue)
        synchronizer = sync
        return session
    }

    // Undo each front-camera connection's mirroring and rotate to a common portrait raster.
    private func portrait(_ connection: AVCaptureConnection) -> CGImagePropertyOrientation {
        let mirror = connection.isVideoMirrored
        switch connection.videoOrientation {
        case .portrait: return mirror ? .upMirrored : .up
        case .portraitUpsideDown: return mirror ? .downMirrored : .down
        case .landscapeLeft: return mirror ? .rightMirrored : .right
        case .landscapeRight: return mirror ? .leftMirrored : .left
        @unknown default: return .up
        }
    }

    func dataOutputSynchronizer(_ synchronizer: AVCaptureDataOutputSynchronizer,
                                didOutput collection: AVCaptureSynchronizedDataCollection) {
        guard active,
              let rgb = collection.synchronizedData(for: video) as? AVCaptureSynchronizedSampleBufferData,
              let pair = collection.synchronizedData(for: depth) as? AVCaptureSynchronizedDepthData,
              !rgb.sampleBufferWasDropped, !pair.depthDataWasDropped,
              let pixels = CMSampleBufferGetImageBuffer(rgb.sampleBuffer),
              let videoConnection = video.connection(with: .video),
              let depthConnection = depth.connection(with: .depthData) else { return }
        frameID += 1
        let now = ProcessInfo.processInfo.systemUptime
        let display = now - lastPreviewTime >= 0.10
        guard display || usb.wantsFrame else { return }
        let image = CIImage(cvPixelBuffer: pixels).oriented(portrait(videoConnection))
        let buffer = pair.depthData.applyingExifOrientation(portrait(depthConnection))
            .converting(toDepthDataType: kCVPixelFormatType_DepthFloat32).depthDataMap
        guard CVPixelBufferLockBaseAddress(buffer, .readOnly) == kCVReturnSuccess else { return }
        defer { CVPixelBufferUnlockBaseAddress(buffer, .readOnly) }
        guard let base = CVPixelBufferGetBaseAddress(buffer) else { return }
        let w = CVPixelBufferGetWidth(buffer), h = CVPixelBufferGetHeight(buffer)
        let stride = CVPixelBufferGetBytesPerRow(buffer)
        var meters = [Float]()
        meters.reserveCapacity(w * h)
        for y in 0..<h {
            let row = base.advanced(by: y * stride).assumingMemoryBound(to: Float.self)
            meters.append(contentsOf: UnsafeBufferPointer(start: row, count: w))
        }
        let frame = DepthFrame(id: frameID, rgbWidth: Int(image.extent.width), rgbHeight: Int(image.extent.height),
                               width: w, height: h, meters: meters)
        usb.offer(image: image, frame: frame)
        if display, let rgbPreview = imageContext.createCGImage(image, from: image.extent),
           let overlay = CreateDepthOverlay(frame.meters, w, h) {
            let next = DepthPreview(frame: frame, image: rgbPreview, overlay: overlay)
            lastPreviewTime = now
            DispatchQueue.main.async { self.preview = next }
        }
    }

    private enum CaptureError: LocalizedError {
        case unavailable
        var errorDescription: String? { "The front TrueDepth camera is unavailable." }
    }
}
