import Foundation
import Vision
import ImageIO
let file=URL(fileURLWithPath:CommandLine.arguments[1])
guard let source=CGImageSourceCreateWithURL(file as CFURL,nil),
      let bitmap=CGImageSourceCreateImageAtIndex(source,0,nil) else {exit(1)}
let request=VNDetectBarcodesRequest()
request.symbologies=[.qr]
try VNImageRequestHandler(cgImage:bitmap,options:[:]).perform([request])
let values=request.results?.compactMap{$0.payloadStringValue} ?? []
FileHandle.standardOutput.write(try JSONEncoder().encode(values))

