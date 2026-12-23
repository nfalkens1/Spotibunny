import Foundation

/// Small JSON lookups. Requests carry a generic client name instead of the app's.
enum Web {
    static func json<T: Decodable>(_ type: T.Type, from url: URL) async -> T? {
        var request = URLRequest(url: url, timeoutInterval: 10)
        request.setValue("music-player/1.0", forHTTPHeaderField: "User-Agent")
        guard let (data, response) = try? await URLSession.shared.data(for: request),
              (response as? HTTPURLResponse)?.statusCode == 200 else { return nil }
        return try? JSONDecoder().decode(type, from: data)
    }
}
