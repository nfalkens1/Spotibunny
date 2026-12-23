# Singing bunny (parked)

The bunny sang into a microphone during slow, long-held lines. It was taken out of the app because
it didn't read well: vocal timing and intensity are hard to measure and to match with the animation.

- `sing.png`: the loop, 64 frames of 112x128 over 4 beats, `beatFrame` 8
- `sing.py`: draws it with the rig in `art/`
- `lyrics.js`: picks the passages to sing from time-synced lyrics
- `restore.patch`: the changes that connect it to the app, as of its removal

The lookup sends song titles, artists and lengths to [LRCLIB](https://lrclib.net).

To bring it back, copy `lyrics.js` to `ui/` and `sing.png` to `ui/bunny/`, then run
`git apply prototypes/singing/restore.patch` from the project folder. If the app has changed too
much since, use the patch as a guide. `art/build.py` rewrites `ui/bunny/sprites.js`, so add the
loop there too if you rebuild the art.
