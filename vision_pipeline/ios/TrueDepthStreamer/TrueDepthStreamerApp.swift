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
    let overlay: CGImage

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
                    .scaledToFit()
                    .overlay {
                        Image(decorative: preview.overlay, scale: 1)
                            .resizable()
                            .opacity(0.5)
                    }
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
                Text("Tap the image to measure depth.").font(.footnote)
            } else {
                Text(camera.status)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .foregroundColor(.white)
        .background(Color.black.ignoresSafeArea())
    }
}
