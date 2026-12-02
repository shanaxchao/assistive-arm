import Foundation

@main
struct DepthFrameChecks {
    static func main() {
        // Asymmetric upper-right patch in a depth raster half the JPEG resolution.
        var pixels = [Float](repeating: 1.6, count: 40 * 30)
        for y in 3..<14 {
            for x in 24..<32 { pixels[y * 40 + x] = x.isMultiple(of: 2) ? 0.59 : 0.61 }
        }
        pixels[6 * 40 + 26] = .nan
        pixels[7 * 40 + 27] = .infinity
        pixels[8 * 40 + 28] = 0
        pixels[9 * 40 + 29] = -1
        // Same depth in a disconnected corner must not contribute to the mean.
        for x in 36..<40 { pixels[2 * 40 + x] = 0.58 }
        let frame = DepthFrame(id: 7, rgbWidth: 80, rgbHeight: 60, width: 40, height: 30, meters: pixels)
        let measured = frame.distance(in: [32, 0, 82, 34])!
        precondition(abs(measured - 0.60) < 0.00001)
        precondition(frame.distance(in: [0, 32, 40, 60]) == 1.6)
        precondition(frame.distance(in: [-10, 0, -1, 3]) == nil)
        precondition(frame.distance(in: [30, 20, 20, 30]) == nil)
        precondition(frame.distance(in: [0, 0, 2, 2]) == nil)
        precondition(frame.distance(in: [.nan, 0, 10, 10]) == nil)
        var invalid = [Float](repeating: .nan, count: 100)
        invalid[44] = 0.5
        let sparse = DepthFrame(id: 8, rgbWidth: 10, rgbHeight: 10, width: 10, height: 10, meters: invalid)
        precondition(sparse.distance(in: [0, 0, 10, 10]) == nil)
        print("Depth frame checks passed")
    }
}
