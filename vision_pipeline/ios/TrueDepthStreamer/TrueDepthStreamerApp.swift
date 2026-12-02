import SwiftUI

@main
struct TrueDepthStreamerApp: App {
    @Environment(\.scenePhase) private var phase
    @StateObject private var camera = Camera()

    var body: some Scene {
        WindowGroup {
            DepthView(camera: camera)
                .onAppear { if phase == .active { camera.setActive(true) } }
                .onChange(of: phase) { phase in
                    if phase != .inactive { camera.setActive(phase == .active) }
                }
        }
    }
}

struct DepthPreview {
    let frame: DepthFrame
    let image: CGImage

    init?(frame: DepthFrame) {
        // Downsample the display only. The retained map uses every depth sample.
        let step = max(1, frame.width / 160)
        let width = (frame.width + step - 1) / step, height = (frame.height + step - 1) / step
        var shades = [UInt8]()
        shades.reserveCapacity(width * height)
        for y in stride(from: 0, to: frame.height, by: step) {
            for x in stride(from: 0, to: frame.width, by: step) {
                let z = frame.meters[y * frame.width + x]
                shades.append(z.isFinite && z > 0 ? UInt8(255 / (1 + z * z)) : 0)
            }
        }
        guard let provider = CGDataProvider(data: Data(shades) as CFData),
              let image = CGImage(width: width, height: height, bitsPerComponent: 8, bitsPerPixel: 8,
                                  bytesPerRow: width, space: CGColorSpaceCreateDeviceGray(),
                                  bitmapInfo: CGBitmapInfo(rawValue: CGImageAlphaInfo.none.rawValue),
                                  provider: provider, decode: nil, shouldInterpolate: false,
                                  intent: .defaultIntent) else { return nil }
        self.frame = frame
        self.image = image
    }

    func distance(at point: CGPoint) -> String {
        let x = min(frame.width - 1, Int(point.x * CGFloat(frame.width)))
        let y = min(frame.height - 1, Int(point.y * CGFloat(frame.height)))
        let z = frame.meters[y * frame.width + x]
        return z.isFinite && z > 0 ? String(format: "%.2f m", z) : "Depth unavailable"
    }
}

private struct DepthView: View {
    @ObservedObject var camera: Camera
    @State private var point = CGPoint(x: 0.5, y: 0.5)

    var body: some View {
        VStack(spacing: 12) {
            if let preview = camera.preview {
                Image(decorative: preview.image, scale: 1)
                    .resizable()
                    .interpolation(.none)
                    .aspectRatio(CGFloat(preview.frame.width) / CGFloat(preview.frame.height), contentMode: .fit)
                    .overlay(GeometryReader { geometry in
                        Circle().stroke(Color.orange, lineWidth: 2)
                            .frame(width: 15, height: 15)
                            .position(x: point.x * geometry.size.width, y: point.y * geometry.size.height)
                        Color.clear.contentShape(Rectangle())
                            .gesture(DragGesture(minimumDistance: 0).onChanged { tap in
                                point = CGPoint(x: min(1, max(0, tap.location.x / geometry.size.width)),
                                                y: min(1, max(0, tap.location.y / geometry.size.height)))
                            })
                    })
                Text(preview.distance(at: point)).font(.title.monospacedDigit())
                Text("Tap the depth image to measure.").font(.footnote)
            } else {
                Text(camera.status)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .foregroundColor(.white)
        .background(Color.black.ignoresSafeArea())
    }
}
