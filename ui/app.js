// Platform-independent UI. The host is reached only through send() and spotibunny.receive().
const $ = (id) => document.getElementById(id);
const send = (message) => window.webkit?.messageHandlers?.host?.postMessage(message);

function load(key, fallback) {
  try { return JSON.parse(localStorage.getItem(key)) ?? fallback; } catch { return fallback; }
}
const save = (key, value) => localStorage.setItem(key, JSON.stringify(value));

const STATUS = {
  closed: ['Spotify is closed', 'Open it to start'],
  denied: ['No Spotify access', 'Allow it in Privacy > Automation'],
  stopped: ['Nothing playing', ''],
  unavailable: ['Waiting for Spotify', ''],
};
const FALLBACK_BPM = 70; // while no beat is known
// Above this the bunny moves on every other beat; slow moods should stay slow.
const FASTEST_BPM = { chill: 100, groove: 140, bouncy: 150, headbang: 150 };
const IDLE_BPM = 60;

let playback = { state: 'unavailable' };
const music = new Music();
const memory = new SongMemory(load('songs', {}), (songs) => save('songs', songs));
let rememberedAt = 0;
let pickedMood = null; // chosen by hand; null follows the music
let receivedAt = 0;
let volumeChangedAt = -Infinity;

// Seconds into the song at a moment (from performance.now()).
function positionAt(now) {
  return (playback.position ?? 0) + (playback.state === 'playing' ? (now - receivedAt) / 1000 : 0);
}

function hear({ rate, frames }) {
  const now = performance.now();
  music.push(now / 1000, rate, frames);
  if (playback.state === 'playing') memory.hear(positionAt(now), music.latest);
}

// Only a tempo that held up for a while is worth remembering.
const storeSong = () => memory.store(music.agreed >= 20 ? music.bpm : 0);

function forgetLevels() {
  storeSong();
  music.forgetLoudness();
  memory.forgetLevels();
}

// Compares a new playback report with the last one, before it takes over.
function followSong(message) {
  const now = performance.now();
  memory.confirm(playback.state === 'playing' && Math.abs(message.position - positionAt(now)) < 0.7);
  const restarted = message.position < 3 && playback.position > message.position + 3;
  if (message.title !== playback.title || message.artist !== playback.artist || restarted) {
    storeSong();
    music.reset();
    memory.start(message.title ? [message.artist, message.title, Math.round(message.duration)].join('\n') : null);
    if (memory.known?.bpm) music.expectTempo(memory.known.bpm);
  } else if (message.volume !== playback.volume) {
    forgetLevels();
  } else if (message.state !== playback.state || now - rememberedAt > 15000) {
    storeSong();
    rememberedAt = now;
  }
}

window.spotibunny = {
  receive(message) {
    if (message.type === 'mood') pickedMood = message.name in SPRITES.loops ? message.name : null;
    if (message.type === 'audio') hear(message);
    if (message.type === 'playlist') receivePlaylist(message);
    if (message.type !== 'playback') return;
    followSong(message);
    playback = message;
    receivedAt = performance.now();
    const [title, artist] = STATUS[message.state] ?? [message.title, message.artist];
    $('title').textContent = $('title').title = title;
    $('artist').textContent = artist;
    document.body.classList.toggle('playing', message.state === 'playing');
    $('shuffle').setAttribute('aria-pressed', message.shuffling === true);
    $('volume').disabled = message.volume === undefined;
    // Don't let an update that is already on its way pull the slider back mid-drag.
    if (message.volume !== undefined && receivedAt - volumeChangedAt > 1500) $('volume').value = message.volume;
  },
};

for (const button of document.querySelectorAll('[data-command]')) {
  button.addEventListener('click', () => send({ type: 'command', name: button.dataset.command }));
}

$('volume').addEventListener('input', () => {
  volumeChangedAt = performance.now();
  send({ type: 'volume', value: Number($('volume').value) });
});

// A click on the bunny toggles the volume slider and buttons; moving further than this is a drag.
const CLICK_DISTANCE = 4;
let press = null;

document.addEventListener('pointerdown', (event) => {
  if (event.button !== 0 || event.target.closest('button, label, #menu')) return;
  press = { x: event.screenX, y: event.screenY, isClick: event.target === $('bunny') };
  document.body.setPointerCapture(event.pointerId);
  document.body.classList.add('dragging');
  send({ type: 'dragStart' });
});
document.addEventListener('pointermove', (event) => {
  if (!press) return;
  if (Math.hypot(event.screenX - press.x, event.screenY - press.y) > CLICK_DISTANCE) press.isClick = false;
  send({ type: 'dragMove' });
});
for (const name of ['pointerup', 'pointercancel']) {
  document.addEventListener(name, () => {
    if (!press) return;
    if (name === 'pointerup' && press.isClick) toggleTools();
    press = null;
    document.body.classList.remove('dragging');
    send({ type: 'dragEnd' });
  });
}

function formatTime(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

setUpBunny($('bunny'));
const ctx = $('bunny').getContext('2d');
let dance = { loop: 'idle', beat: 0, time: 0 };

const paceOf = (loop) => (music.bpm > (FASTEST_BPM[loop] ?? 150) ? 0.5 : 1);

// Moves the dance on by one screen frame, easing towards the music's beat so it never jumps.
function stepDance(now, playing, position) {
  const elapsed = Math.min((now - dance.time) / 1000, 0.1);
  const heard = playing ? music.beatAt(now / 1000) : null;
  const pace = paceOf(dance.loop);
  const bpm = !playing ? IDLE_BPM : music.bpm ? music.bpm * pace : FALLBACK_BPM;
  let beat = dance.beat + (elapsed * bpm) / 60;
  if (heard !== null) {
    const error = heard * pace - beat;
    const limit = (elapsed * bpm * 0.25) / 60;
    beat += Math.min(Math.max(error - Math.round(error), -limit), limit);
  }
  // A mood remembered from an earlier listen knows what is coming; otherwise go by ear.
  const wanted = playing ? pickedMood ?? memory.moodAt(position) ?? music.mood ?? 'chill' : 'idle';
  let { loop } = dance;
  if (wanted !== loop) {
    // Change on a beat or half beat, unless there is nothing to wait for.
    const onBeat = Math.floor(beat * 2) !== Math.floor(dance.beat * 2);
    if (onBeat || heard === null || pickedMood || loop === 'idle' || wanted === 'idle') {
      loop = wanted;
      // Moods can move at different speeds: join the new one right on the beat.
      if (heard !== null) beat = heard * paceOf(loop);
    }
  }
  dance = { loop, beat, time: now };
}

function frame(now) {
  const playing = playback.state === 'playing';
  const position = positionAt(now);
  const progress = playback.duration ? Math.min(Math.max(position / playback.duration, 0), 1) : 0;
  $('fill').style.width = `${progress * 100}%`;
  const { duration } = playback;
  const played = Math.floor(progress * (duration ?? 0));
  $('played').textContent = duration ? formatTime(played) : '';
  $('remaining').textContent = duration ? `-${formatTime(Math.floor(duration) - played)}` : '';
  stepDance(now, playing, position);
  drawBunny(ctx, dance.loop, dance.beat);
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
