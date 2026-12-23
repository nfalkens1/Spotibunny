import Foundation

/// A Spotify playlist ID, parsed strictly because it ends up in scripts and URLs.
struct Playlist {
    let id: String
    var uri: String { "spotify:playlist:\(id)" }

    /// Accepts a playlist URI or an open.spotify.com link.
    init?(_ text: String) {
        let pattern = #/^(?:spotify:playlist:|https://open\.spotify\.com/(?:intl-[a-z]+/)?playlist/)([A-Za-z0-9]{22})(?:[?#].*)?$/#
        guard let match = text.trimmingCharacters(in: .whitespacesAndNewlines).firstMatch(of: pattern) else { return nil }
        id = String(match.1)
    }

    /// Looks up the name through Spotify's public link preview; nil if private or offline.
    func fetchName() async -> String? {
        struct Preview: Decodable { let title: String }
        let url = URL(string: "https://open.spotify.com/oembed?url=https://open.spotify.com/playlist/\(id)")!
        return await Web.json(Preview.self, from: url)?.title
    }
}
