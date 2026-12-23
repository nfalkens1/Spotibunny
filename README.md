# Spotibunny

A pixel-art bunny that floats on your desktop and vibes to Spotify.

    mac/build.sh && open build/Spotibunny.app

Needs macOS 14.4+ and the Spotify desktop app. Drag the bunny to move it, and click it to show
or hide the volume slider, menu and quit button.

## Privacy

Spotify's sound is analysed in memory and never stored. The moods and tempo of songs you
have played are remembered on this Mac, so the bunny can change on time. The only thing sent out is
the ID of a playlist you add, to Spotify, to look up its name.

## Structure

- `ui/`: bunny, player, and beat and mood detection (`music.js`), plain HTML/CSS/JS with no Mac-specific logic
- `mac/`: the Mac host (floating window, Spotify control)
- `art/`: scripts and source images that generate `ui/bunny/` (`python3 art/build.py`)
- `prototypes/`: parked ideas that are not part of the app

A future Raspberry Pi version can reuse `ui/` with a different host.

## Host/UI messages

Host to UI, through `spotibunny.receive(message)`:

    { type: "playback", state, title, artist, position, duration, volume, shuffling }

    { type: "audio", rate, frames }  // band powers, see SpotifyAudio.bandEdges
    { type: "mood", name: "auto" | "chill" | "groove" | "bouncy" | "headbang" }
    { type: "playlist", uri, name } or { type: "playlist", error }

`state` is `playing`, `paused`, `stopped`, `closed`, `denied` or `unavailable`. Times are in
seconds, volume is 0 to 100. Track fields are present only for `playing` and `paused`.

UI to host, through `send(message)` in `ui/app.js`:

    { type: "command", name: "toggle" | "next" | "previous" | "shuffle" }
    { type: "volume", value: 0-100 }
    { type: "playPlaylist", uri }
    { type: "addPlaylist" }   // host reads the copied link and answers with "playlist"
    { type: "quit" }
    { type: "dragStart" | "dragMove" | "dragEnd" }
