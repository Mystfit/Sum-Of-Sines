// Makes a film of a recording by tools/exodus.py:   swift tools/video.swift DIR OUT.mp4 STEP     (needs --frames 0-N/STEP --wav 1 --scale 1, and mix.wav in DIR)
import AVFoundation
import CoreGraphics
import ImageIO
let dir = CommandLine.arguments[1], out = URL(fileURLWithPath: CommandLine.arguments[2]), step = Int(CommandLine.arguments[3])!, Z = 3
let files = try FileManager.default.contentsOfDirectory(atPath: dir).filter { $0.hasPrefix("f") && $0.hasSuffix(".png") }.sorted()
func picture(_ f: String) -> CGImage { let s = CGImageSourceCreateWithURL(URL(fileURLWithPath: dir + "/" + f) as CFURL, nil)!; return CGImageSourceCreateImageAtIndex(s, 0, nil)! }
let first = picture(files[0]), W = first.width * Z, H = first.height * Z
try? FileManager.default.removeItem(at: out)
let writer = try AVAssetWriter(outputURL: out, fileType: .mp4)
let video = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: W, AVVideoHeightKey: H, AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 6_000_000, AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel]])
let pixels = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: video, sourcePixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA, kCVPixelBufferWidthKey as String: W, kCVPixelBufferHeightKey as String: H])
let asset = AVURLAsset(url: URL(fileURLWithPath: dir + "/mix.wav")), reader = try AVAssetReader(asset: asset)
let source = AVAssetReaderTrackOutput(track: asset.tracks(withMediaType: .audio)[0], outputSettings: [AVFormatIDKey: kAudioFormatLinearPCM, AVLinearPCMBitDepthKey: 16, AVLinearPCMIsFloatKey: false, AVLinearPCMIsBigEndianKey: false, AVLinearPCMIsNonInterleaved: false])
let sound = AVAssetWriterInput(mediaType: .audio, outputSettings: [AVFormatIDKey: kAudioFormatMPEG4AAC, AVSampleRateKey: 48000, AVNumberOfChannelsKey: 2, AVEncoderBitRateKey: 192000])
reader.add(source); reader.startReading(); writer.add(video); writer.add(sound); writer.startWriting(); writer.startSession(atSourceTime: .zero)
let group = DispatchGroup(); var n = 0
group.enter(); video.requestMediaDataWhenReady(on: DispatchQueue(label: "video")) {
    while video.isReadyForMoreMediaData {
        if n == files.count { video.markAsFinished(); group.leave(); return }
        autoreleasepool {
            var b: CVPixelBuffer?; CVPixelBufferPoolCreatePixelBuffer(nil, pixels.pixelBufferPool!, &b); CVPixelBufferLockBaseAddress(b!, [])
            let c = CGContext(data: CVPixelBufferGetBaseAddress(b!), width: W, height: H, bitsPerComponent: 8, bytesPerRow: CVPixelBufferGetBytesPerRow(b!), space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)!
            c.interpolationQuality = .none; c.draw(picture(files[n]), in: CGRect(x: 0, y: 0, width: W, height: H)); CVPixelBufferUnlockBaseAddress(b!, [])
            let frame = Int64(files[n].dropFirst().dropLast(4))!; pixels.append(b!, withPresentationTime: CMTime(value: frame * 896040, timescale: 53693175)); n += 1      // the console's own clock
        }
    }
}
group.enter(); sound.requestMediaDataWhenReady(on: DispatchQueue(label: "sound")) {
    while sound.isReadyForMoreMediaData { if let s = source.copyNextSampleBuffer() { sound.append(s) } else { sound.markAsFinished(); group.leave(); return } }
}
group.wait(); let done = DispatchSemaphore(value: 0); writer.finishWriting { done.signal() }; done.wait(); print(writer.status == .completed ? "written" : "failed: \(String(describing: writer.error))")
