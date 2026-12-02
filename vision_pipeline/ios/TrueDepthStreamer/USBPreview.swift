import AVFoundation
import CoreImage
import Network

/// All methods and callbacks run on the existing serial capture-output queue.
final class USBPreview {
    private let queue: DispatchQueue
    private let context: CIContext
    private let colorSpace = CGColorSpace(name: CGColorSpace.sRGB)!
    private var listener: NWListener?
    private var peer: NWConnection?
    private(set) var wantsFrame = false
    private var recent = [DepthFrame]()
    private var retained: DepthFrame?

    init(queue: DispatchQueue, context: CIContext) {
        self.queue = queue
        self.context = context
    }

    func start() {
        guard listener == nil else { return }
        do {
            let parameters = NWParameters.tcp
            parameters.requiredLocalEndpoint = .hostPort(host: "127.0.0.1", port: 8765)
            let server = try NWListener(using: parameters)
            listener = server
            server.stateUpdateHandler = { [weak self, weak server] state in
                guard let self = self, self.listener === server else { return }
                if case .failed(let error) = state {
                    print("USB preview listener failed: \(error)")
                    self.stop()
                }
            }
            server.newConnectionHandler = { [weak self, weak server] connection in
                guard let self = self, self.listener === server else { connection.cancel(); return }
                self.disconnect()
                self.peer = connection
                connection.stateUpdateHandler = { [weak self, weak connection] state in
                    guard let self = self, self.peer === connection else { return }
                    if case .failed = state { self.disconnect() }
                }
                connection.start(queue: self.queue)
                self.readCommand(connection)
            }
            server.start(queue: queue)
        } catch {
            print("Could not start USB preview: \(error)")
        }
    }

    func stop() {
        listener?.cancel()
        listener = nil
        disconnect()
    }

    private func disconnect() {
        peer?.cancel()
        peer = nil
        recent.removeAll()
        retained = nil
        wantsFrame = false
    }

    private struct Command: Decodable {
        let op: String
        let id: Int?
        let boxes: [[Double]]?
    }

    private func read(_ n: Int, from connection: NWConnection, then: @escaping (Data) -> Void) {
        connection.receive(minimumIncompleteLength: n, maximumLength: n) { [weak self] data, _, _, error in
            guard let self = self, self.peer === connection else { return }
            guard error == nil, let data = data, data.count == n else { self.disconnect(); return }
            then(data)
        }
    }

    private func readCommand(_ connection: NWConnection) {
        read(4, from: connection) { header in
            let length = header.reduce(0) { ($0 << 8) | Int($1) }
            guard (1 ... 131072).contains(length) else { self.disconnect(); return }
            self.read(length, from: connection) { body in
                guard let command = try? JSONDecoder().decode(Command.self, from: body) else {
                    self.disconnect()
                    return
                }
                self.handle(command)
            }
        }
    }

    private func handle(_ command: Command) {
        if command.op == "next" {
            wantsFrame = true
            return
        }
        guard let id = command.id else { disconnect(); return }
        switch command.op {
        case "retain":
            retained = recent.first { $0.id == id } ?? (retained?.id == id ? retained : nil)
            reply(["id": id, "retained": retained != nil])
        case "release":
            if retained?.id == id { retained = nil }
            reply(["id": id])
        case "measure":
            guard let boxes = command.boxes, boxes.count <= 1024 else { disconnect(); return }
            let frame = retained?.id == id ? retained : nil
            let distances: [Any] = boxes.map { box in
                if let distance = frame?.distance(in: box) { return distance }
                return NSNull()
            }
            reply(["id": id, "meters": distances])
        default:
            disconnect()
        }
    }

    private func reply(_ header: [String: Any], jpeg: Data? = nil) {
        guard let connection = peer,
              let json = try? JSONSerialization.data(withJSONObject: header) else { disconnect(); return }
        var length = UInt32(json.count).bigEndian
        var packet = withUnsafeBytes(of: &length) { Data($0) }
        packet.append(json)
        if let jpeg = jpeg { packet.append(jpeg) }
        connection.send(content: packet, completion: .contentProcessed { [weak self] error in
            guard let self = self, self.peer === connection else { return }
            if error != nil { self.disconnect(); return }
            self.readCommand(connection)
        })
    }

    func offer(image: CIImage, frame: DepthFrame) {
        guard wantsFrame,
              let jpeg = context.jpegRepresentation(of: image, colorSpace: colorSpace, options: [:]) else { return }
        recent.append(frame)
        if recent.count > 8 { recent.removeFirst() }
        wantsFrame = false
        reply(["id": frame.id, "jpeg": jpeg.count], jpeg: jpeg)
    }
}
