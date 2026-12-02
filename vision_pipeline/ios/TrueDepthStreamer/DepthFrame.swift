import Foundation

/// Both rasters are in portrait, unmirrored, full-image coordinates with a top-left origin.
struct DepthFrame {
    let id: Int
    let rgbWidth: Int
    let rgbHeight: Int
    let width: Int
    let height: Int
    let meters: [Float]

    func distance(in box: [Double]) -> Float? {
        guard box.count == 4, box.allSatisfy({ $0.isFinite }) else { return nil }
        func scaled(_ value: Double, from source: Int, to target: Int) -> Double {
            return max(0, min(Double(source), value)) / Double(source) * Double(target)
        }
        guard box[0] < box[2], box[1] < box[3] else { return nil }
        let left = Int(floor(scaled(box[0], from: rgbWidth, to: width)))
        let top = Int(floor(scaled(box[1], from: rgbHeight, to: height)))
        let right = Int(ceil(scaled(box[2], from: rgbWidth, to: width)))
        let bottom = Int(ceil(scaled(box[3], from: rgbHeight, to: height)))
        let w = right - left, h = bottom - top
        guard w > 0 && h > 0 else { return nil }

        func sample(_ i: Int) -> Float { meters[(top + i / w) * width + left + i % w] }
        var center = [Int]()
        for y in h / 3 ..< h - h / 3 {
            for x in w / 3 ..< w - w / 3 {
                let i = y * w + x
                let z = sample(i)
                if z.isFinite && z > 0 { center.append(i) }
            }
        }
        guard center.count >= 3 else { return nil }
        // Favor a nearer surface that has support in the middle of the detection.
        let depths = center.map(sample).sorted()
        let reference = depths[(depths.count - 1) / 4]
        let tolerance = max(0.025, reference * 0.05)
        func centerOffset(_ i: Int) -> Int {
            let dx = 2 * (i % w) + 1 - w, dy = 2 * (i / w) + 1 - h
            return dx * dx + dy * dy
        }
        let candidates = center.filter { abs(sample($0) - reference) <= tolerance }
        guard let seed = candidates.min(by: { centerOffset($0) < centerOffset($1) }) else { return nil }

        // Flood only the four-connected component containing the seed.
        var visited = [Bool](repeating: false, count: w * h)
        var pixels = [seed]
        visited[seed] = true
        func visit(_ i: Int) {
            guard !visited[i] else { return }
            visited[i] = true
            let z = sample(i)
            if z.isFinite && z > 0 && abs(z - reference) <= tolerance { pixels.append(i) }
        }
        var cursor = 0
        var sum = 0.0
        while cursor < pixels.count {
            let i = pixels[cursor]
            sum += Double(sample(i))
            if i % w > 0 { visit(i - 1) }
            if i % w + 1 < w { visit(i + 1) }
            if i >= w { visit(i - w) }
            if i + w < w * h { visit(i + w) }
            cursor += 1
        }
        guard pixels.count >= max(8, (w * h + 99) / 100) else { return nil }
        return Float(sum / Double(pixels.count))
    }
}
