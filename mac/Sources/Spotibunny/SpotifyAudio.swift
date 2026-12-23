import Accelerate
import CoreAudio
import Foundation

/// Listens to Spotify's own output (nothing else) and reports how strong each frequency band is.
/// Audio stays in memory for one analysis window and is never stored.
final class SpotifyAudio: @unchecked Sendable {
    static let bandEdges: [Float] = [30, 60, 120, 200, 320, 500, 800, 1300, 2200, 3600, 6000, 9500, 16000] // Hz
    private static let window = 1024, hop = 512, batch = 4

    /// Called on a private queue with the analysis frame rate and a few frames of band powers.
    var onBands: ((_ rate: Double, _ frames: [[Float]]) -> Void)?

    private let queue = DispatchQueue(label: "spotibunny.audio") // guards everything below
    private var tap = AudioObjectID(kAudioObjectUnknown)
    private var device = AudioObjectID(kAudioObjectUnknown)
    private var ioProc: AudioDeviceIOProcID?
    private var processes: [AudioObjectID] = []
    private var sampleRate = 48000.0
    private var samples: [Float] = []
    private var pending: [[Float]] = []
    private var lastSound = Date()
    private let fft = vDSP.FFT(log2n: 10, radix: .radix2, ofType: DSPSplitComplex.self)!
    private let hann = vDSP.window(ofType: Float.self, usingSequence: .hanningDenormalized, count: window, isHalfWindow: false)

    /// Call about once a second. Follows Spotify starting, quitting and pausing.
    func update(playing: Bool) {
        queue.async { [self] in
            let current = playing ? Self.spotifyProcesses() : []
            if !playing { lastSound = Date() }
            // Only silence while playing: permission was just granted, or the tap went stale.
            let stale = Date().timeIntervalSince(lastSound) > 5
            guard current != processes || stale else { return }
            stop()
            lastSound = Date()
            guard !current.isEmpty else { return }
            do { try start(current) } catch { log("Spotify audio capture failed: \(error)"); stop() }
        }
    }

    private struct Failure: Error { let step: String, status: OSStatus }

    private func check(_ status: OSStatus, _ step: String) throws {
        if status != noErr { throw Failure(step: step, status: status) }
    }

    private func start(_ ids: [AudioObjectID]) throws {
        processes = ids
        let description = CATapDescription(stereoMixdownOfProcesses: ids)
        description.isPrivate = true
        description.muteBehavior = .unmuted
        try check(AudioHardwareCreateProcessTap(description, &tap), "create tap")

        var format = AudioStreamBasicDescription()
        var size = UInt32(MemoryLayout.size(ofValue: format))
        var address = Self.address(kAudioTapPropertyFormat)
        try check(AudioObjectGetPropertyData(tap, &address, 0, nil, &size, &format), "read format")
        sampleRate = format.mSampleRate

        // The tap is the only input: no microphone or other device is part of this.
        let aggregate: [String: Any] = [
            kAudioAggregateDeviceNameKey: "Spotibunny",
            kAudioAggregateDeviceUIDKey: UUID().uuidString,
            kAudioAggregateDeviceIsPrivateKey: true,
            kAudioAggregateDeviceTapAutoStartKey: true,
            kAudioAggregateDeviceTapListKey: [[kAudioSubTapUIDKey: description.uuid.uuidString]],
        ]
        try check(AudioHardwareCreateAggregateDevice(aggregate as CFDictionary, &device), "create device")
        try check(AudioDeviceCreateIOProcIDWithBlock(&ioProc, device, queue) { [weak self] _, input, _, _, _ in
            self?.receive(input)
        }, "create callback")
        try check(AudioDeviceStart(device, ioProc), "start")
    }

    private func stop() {
        if let ioProc {
            AudioDeviceStop(device, ioProc)
            AudioDeviceDestroyIOProcID(device, ioProc)
        }
        if device != kAudioObjectUnknown { AudioHardwareDestroyAggregateDevice(device) }
        if tap != kAudioObjectUnknown { AudioHardwareDestroyProcessTap(tap) }
        ioProc = nil
        device = AudioObjectID(kAudioObjectUnknown)
        tap = AudioObjectID(kAudioObjectUnknown)
        processes = []
        samples = []
        pending = []
    }

    private func receive(_ list: UnsafePointer<AudioBufferList>) {
        // Mix all channels to mono, whether interleaved or not.
        let buffers = UnsafeMutableAudioBufferListPointer(UnsafeMutablePointer(mutating: list))
        guard let first = buffers.first, first.mNumberChannels > 0 else { return }
        let count = Int(first.mDataByteSize) / 4 / Int(first.mNumberChannels)
        var mono = [Float](repeating: 0, count: count)
        for buffer in buffers {
            let channels = Int(buffer.mNumberChannels)
            guard let data = buffer.mData?.assumingMemoryBound(to: Float.self),
                  Int(buffer.mDataByteSize) / 4 == count * channels else { continue }
            for channel in 0..<channels {
                for i in 0..<count { mono[i] += data[i * channels + channel] }
            }
        }
        if mono.contains(where: { abs($0) > 1e-6 }) { lastSound = Date() }

        samples += mono
        while samples.count >= Self.window {
            pending.append(bands(Array(samples[0..<Self.window])))
            samples.removeFirst(Self.hop)
        }
        if pending.count >= Self.batch {
            onBands?(sampleRate / Double(Self.hop), pending)
            pending = []
        }
    }

    /// Mean power per band of one window.
    private func bands(_ frame: [Float]) -> [Float] {
        let half = Self.window / 2
        let windowed = vDSP.multiply(frame, hann)
        var real = [Float](repeating: 0, count: half), imag = real, power = real
        real.withUnsafeMutableBufferPointer { r in
            imag.withUnsafeMutableBufferPointer { i in
                var split = DSPSplitComplex(realp: r.baseAddress!, imagp: i.baseAddress!)
                windowed.withUnsafeBytes {
                    vDSP_ctoz($0.bindMemory(to: DSPComplex.self).baseAddress!, 2, &split, 1, vDSP_Length(half))
                }
                fft.forward(input: split, output: &split)
                split.imagp[0] = 0
                vDSP.squareMagnitudes(split, result: &power)
            }
        }
        let binWidth = Float(sampleRate) / Float(Self.window)
        return zip(Self.bandEdges, Self.bandEdges.dropFirst()).map { low, high in
            let from = min(max(1, Int((low / binWidth).rounded())), half - 1)
            let to = min(max(from + 1, Int((high / binWidth).rounded())), half)
            return vDSP.mean(power[from..<to])
        }
    }

    private static func address(_ selector: AudioObjectPropertySelector) -> AudioObjectPropertyAddress {
        AudioObjectPropertyAddress(mSelector: selector, mScope: kAudioObjectPropertyScopeGlobal,
                                   mElement: kAudioObjectPropertyElementMain)
    }

    /// Spotify plays through a helper process, so match its whole bundle ID family.
    private static func spotifyProcesses() -> [AudioObjectID] {
        var list = address(kAudioHardwarePropertyProcessObjectList)
        let system = AudioObjectID(kAudioObjectSystemObject)
        var size: UInt32 = 0
        guard AudioObjectGetPropertyDataSize(system, &list, 0, nil, &size) == noErr else { return [] }
        var ids = [AudioObjectID](repeating: 0, count: Int(size) / MemoryLayout<AudioObjectID>.size)
        guard AudioObjectGetPropertyData(system, &list, 0, nil, &size, &ids) == noErr else { return [] }
        return ids.filter { id in
            var property = address(kAudioProcessPropertyBundleID)
            var bundleID: Unmanaged<CFString>?
            var size = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
            guard AudioObjectGetPropertyData(id, &property, 0, nil, &size, &bundleID) == noErr else { return false }
            return (bundleID?.takeRetainedValue() as String?)?.hasPrefix("com.spotify.client") ?? false
        }.sorted()
    }
}
