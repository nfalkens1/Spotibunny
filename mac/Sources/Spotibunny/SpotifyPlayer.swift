import AppKit

/// Talks to the Spotify desktop app through its AppleScript interface.
/// NSAppleScript is main-thread only, so everything here is too.
@MainActor
final class SpotifyPlayer {
    private static let bundleID = "com.spotify.client"
    private var scripts: [String: NSAppleScript] = [:]

    private var isRunning: Bool {
        !NSRunningApplication.runningApplications(withBundleIdentifier: Self.bundleID).isEmpty
    }

    /// A "playback" message for the UI (see README for the format).
    func playback() -> [String: Any] {
        // Scripting an app that isn't running would launch it.
        guard isRunning else { return message("closed") }
        let (result, error) = run("""
            if player state is stopped then return {"stopped"}
            set s to "paused"
            if player state is playing then set s to "playing"
            return {s, name of current track, artist of current track, player position, duration of current track, sound volume, shuffling}
            """)
        if error == -1743 { return message("denied") } // Automation permission refused
        guard let result, result.numberOfItems > 0 else { return message("unavailable") }
        guard result.numberOfItems == 7 else { return message("stopped") }

        var msg = message(result.atIndex(1)?.stringValue ?? "unavailable")
        msg["title"] = result.atIndex(2)?.stringValue ?? ""
        msg["artist"] = result.atIndex(3)?.stringValue ?? ""
        msg["position"] = result.atIndex(4)?.doubleValue ?? 0
        msg["duration"] = (result.atIndex(5)?.doubleValue ?? 0) / 1000 // reported in ms
        msg["volume"] = Int(result.atIndex(6)?.int32Value ?? 0)
        msg["shuffling"] = result.atIndex(7)?.booleanValue ?? false
        return msg
    }

    func perform(_ command: String) {
        let verbs = ["toggle": "playpause", "next": "next track", "previous": "previous track",
                     "shuffle": "set shuffling to not shuffling"]
        guard isRunning, let verb = verbs[command] else { return }
        _ = run(verb)
    }

    func setVolume(_ volume: Int) {
        guard isRunning else { return }
        _ = run("set sound volume to \(min(max(volume, 0), 100))")
    }

    func play(_ playlist: Playlist) {
        guard isRunning else { return }
        _ = run("play track \"\(playlist.uri)\"")
    }

    private func message(_ state: String) -> [String: Any] {
        ["type": "playback", "state": state]
    }

    private func run(_ body: String) -> (NSAppleEventDescriptor?, Int?) {
        let script = scripts[body] ?? NSAppleScript(source: """
            with timeout of 2 seconds
            tell application id "\(Self.bundleID)"
            \(body)
            end tell
            end timeout
            """)!
        scripts[body] = script
        var error: NSDictionary?
        let result = script.executeAndReturnError(&error)
        if let error {
            log("Spotify script failed: \(error[NSAppleScript.errorNumber] ?? "?") \(error[NSAppleScript.errorBriefMessage] ?? "")")
            return (nil, error[NSAppleScript.errorNumber] as? Int)
        }
        return (result, nil)
    }
}
