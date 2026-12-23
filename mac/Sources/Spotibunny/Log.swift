import os

private let logger = Logger(subsystem: "local.spotibunny", category: "app")

/// NSLog text is redacted in the system log, so mark it public. Don't pass anything private.
func log(_ message: String) { logger.notice("\(message, privacy: .public)") }
