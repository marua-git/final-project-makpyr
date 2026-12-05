// Prints macOS thermal state (0 nominal, 1 fair, 2 serious, 3 critical) and Low Power Mode (0/1).
// Compiled once by src/bench_env.py into .cache/; pmset -g therm is usually empty on Apple Silicon.
import Foundation
let p = ProcessInfo.processInfo
print(p.thermalState.rawValue, p.isLowPowerModeEnabled ? 1 : 0)
