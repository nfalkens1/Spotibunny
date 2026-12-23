import AppKit
import WebKit

final class BunnyWebView: WKWebView {
    // Buttons should respond to the first click even when another app is active.
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }

    override func willOpenMenu(_ menu: NSMenu, with event: NSEvent) {
        menu.removeAllItems()
        let moods = NSMenu()
        for mood in ["auto", "chill", "groove", "bouncy", "headbang"] {
            let item = moods.addItem(withTitle: mood.capitalized, action: #selector(pickMood(_:)), keyEquivalent: "")
            item.target = self
            item.representedObject = mood
        }
        menu.addItem(withTitle: "Mood", action: nil, keyEquivalent: "").submenu = moods
        menu.addItem(withTitle: "Quit Spotibunny", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "")
            .target = NSApp
    }

    @objc private func pickMood(_ item: NSMenuItem) {
        callAsyncJavaScript("spotibunny.receive({ type: 'mood', name })",
                            arguments: ["name": item.representedObject as! String], in: nil, in: .page)
    }
}

@MainActor
final class AppDelegate: NSObject, NSApplicationDelegate, WKScriptMessageHandler, WKNavigationDelegate {
    private let player = SpotifyPlayer()
    private let audio = SpotifyAudio()
    private var panel: NSPanel!
    private var webView: BunnyWebView!
    private var timer: Timer?
    private var dragOffset: NSPoint?

    func applicationDidFinishLaunching(_ notification: Notification) {
        let size = NSSize(width: 282, height: 380)
        let config = WKWebViewConfiguration()
        config.userContentController.add(self, name: "host")
        webView = BunnyWebView(frame: NSRect(origin: .zero, size: size), configuration: config)
        webView.setValue(false, forKey: "drawsBackground")
        webView.navigationDelegate = self

        panel = NSPanel(contentRect: NSRect(origin: .zero, size: size),
                        styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        panel.isOpaque = false
        panel.backgroundColor = .clear
        panel.hasShadow = false
        panel.level = .statusBar
        panel.hidesOnDeactivate = false
        panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
        panel.contentView = webView

        if let area = NSScreen.main?.visibleFrame {
            panel.setFrameOrigin(NSPoint(x: area.maxX - size.width - 24, y: area.minY + 24))
        }
        panel.setFrameAutosaveName("bunny") // restores the last position
        panel.setContentSize(size) // but not a size saved by an older version
        panel.orderFrontRegardless()

        let ui = Bundle.main.resourceURL!.appendingPathComponent("ui")
        webView.loadFileURL(ui.appendingPathComponent("index.html"), allowingReadAccessTo: ui)
    }

    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        guard timer == nil else { return }
        audio.onBands = { rate, frames in
            Task { @MainActor [weak self] in
                self?.sendToUI(["type": "audio", "rate": rate, "frames": frames])
            }
        }
        // Spotify announces track and play/pause changes; the timer corrects drift and seeks.
        DistributedNotificationCenter.default().addObserver(
            self, selector: #selector(refresh),
            name: Notification.Name("com.spotify.client.PlaybackStateChanged"), object: nil)
        timer = Timer.scheduledTimer(timeInterval: 1, target: self, selector: #selector(refresh),
                                     userInfo: nil, repeats: true)
        refresh()
    }

    @objc private func refresh() {
        let playback = player.playback()
        sendToUI(playback)
        audio.update(playing: playback["state"] as? String == "playing")
        if UserDefaults.standard.bool(forKey: "debug") { logMusic() }
    }

    /// Enable with `defaults write local.spotibunny debug -bool true`.
    private func logMusic() {
        let state = "JSON.stringify([music.bpm, music.confidence, music.intensity, music.features, music.raw, music.mood, dance.loop, memory.moodAt(positionAt(performance.now())), memory.known?.bpm, memory.known?.moods.replaceAll('-', '').length, Math.round(positionAt(performance.now()))])"
        webView.evaluateJavaScript(state) { result, _ in log("music \(result as? String ?? "-")") }
    }

    private func sendToUI(_ message: [String: Any]) {
        webView.callAsyncJavaScript("spotibunny.receive(message)", arguments: ["message": message],
                                    in: nil, in: .page)
    }

    private func addPlaylistFromClipboard() {
        guard let playlist = Playlist(NSPasteboard.general.string(forType: .string) ?? "") else {
            sendToUI(["type": "playlist", "error": "Copy a playlist link first"])
            return
        }
        Task {
            let name = await playlist.fetchName() ?? "Private playlist"
            sendToUI(["type": "playlist", "uri": playlist.uri, "name": name])
        }
    }

    func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
        guard let body = message.body as? [String: Any], let type = body["type"] as? String else { return }
        let mouse = NSEvent.mouseLocation
        switch type {
        case "command":
            player.perform(body["name"] as? String ?? "")
            refresh()
        case "volume":
            if let value = body["value"] as? Int { player.setVolume(value) }
        case "playPlaylist":
            if let playlist = Playlist(body["uri"] as? String ?? "") { player.play(playlist) }
        case "addPlaylist":
            addPlaylistFromClipboard()
        case "quit":
            NSApp.terminate(nil)
        case "dragStart":
            dragOffset = NSPoint(x: mouse.x - panel.frame.minX, y: mouse.y - panel.frame.minY)
        case "dragMove":
            guard let dragOffset else { return }
            panel.setFrameOrigin(NSPoint(x: mouse.x - dragOffset.x, y: mouse.y - dragOffset.y))
        case "dragEnd":
            dragOffset = nil
        default:
            break
        }
    }
}

let app = NSApplication.shared
let delegate = MainActor.assumeIsolated { AppDelegate() }
app.delegate = delegate
app.setActivationPolicy(.accessory)
app.run()
