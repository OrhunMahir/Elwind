// Elwind vault reveal gate: asks the Mac owner for Touch ID (or the login password as fallback).
// Exit 0 = confirmed, 1 = denied or cancelled, 2 = no owner authentication available on this Mac.
// It never sees a secret: the caller passes only a reason text and reads the exit code.
// Built on first use by demo/elwind_view.py:  swiftc -O elwind_auth.swift -o ~/.elwind/bin/elwind-auth
import Foundation
import LocalAuthentication

let reason = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "reveal a value from the Elwind vault"
let context = LAContext()
var error: NSError?
guard context.canEvaluatePolicy(.deviceOwnerAuthentication, error: &error) else { exit(2) }
let done = DispatchSemaphore(value: 0)
var ok = false
context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason) { success, _ in
    ok = success
    done.signal()
}
done.wait()
exit(ok ? 0 : 1)
