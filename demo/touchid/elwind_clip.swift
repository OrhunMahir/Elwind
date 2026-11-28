// Elwind vault copy: puts one value on the macOS clipboard the way password managers do.
// The value comes on stdin (never argv). It is marked org.nspasteboard.ConcealedType, so clipboard
// managers and history tools skip it, and it is cleared after N seconds if it is still on the clipboard.
//   echo -n VALUE | elwind-clip 30
import AppKit
import Foundation

let seconds = CommandLine.arguments.count > 1 ? (Double(CommandLine.arguments[1]) ?? 30) : 30
let data = FileHandle.standardInput.readDataToEndOfFile()
guard let value = String(data: data, encoding: .utf8), !value.isEmpty else { exit(1) }
let pb = NSPasteboard.general
pb.clearContents()
pb.declareTypes([.string, NSPasteboard.PasteboardType("org.nspasteboard.ConcealedType")], owner: nil)
pb.setString(value, forType: .string)
pb.setString("", forType: NSPasteboard.PasteboardType("org.nspasteboard.ConcealedType"))
let mark = pb.changeCount
Thread.sleep(forTimeInterval: seconds)
if pb.changeCount == mark { pb.clearContents() }  // only if nobody copied something else meanwhile
exit(0)
