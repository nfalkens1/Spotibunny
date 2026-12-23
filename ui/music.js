// Turns frequency-band powers from the host into a beat count and a mood.
// Everything is relative to the song's own recent level, so the volume setting doesn't matter.
const MOODS = ['chill', 'groove', 'bouncy', 'headbang']; // rising intensity
const MOOD_LIMITS = [0.3, 0.46]; // intensity where groove and bouncy start
const HEAVY = { start: 0.5, stop: 0.4 }; // how hard the music must hit for headbang
const MOOD_MARGIN = 0.025; // how far past a limit before switching
const CLEAR_CHANGE = 0.1; // this far past a limit, switch almost at once
const SECTION = 1.5; // seconds of sound that decide the mood
const HISTORY = 8; // seconds of onsets used to find the beat

const clamp = (x, low = 0, high = 1) => Math.min(Math.max(x, low), high);
const mean = (values) => values.reduce((sum, x) => sum + x, 0) / (values.length || 1);

// Turns measurements of a stretch of music into features from 0 to 1.
// Drops are how far below the song's fullest part it is (1 = 10 dB).
function describe(treble, onset, variation, bassDrop, drop, bpm) {
  return {
    bright: clamp((treble + 2.6) / 2.0), // hiss of cymbals and distortion
    punch: clamp((onset - 0.15) / 0.3), // how much is being hit
    dense: clamp((0.75 - variation) / 0.55), // wall of sound or lots of gaps
    // Double and half tempo are easy to confuse, so fold both into 75 to 150.
    fast: clamp(((bpm > 150 ? bpm / 2 : bpm) - 75) / 75),
    thin: clamp((bassDrop - 0.4) / 0.8), // bass is missing, as in a build-up or breakdown
    quiet: clamp((drop - 0.3) / 0.8),
  };
}

function intensityOf({ bright, punch, dense, fast, thin, quiet }) {
  return 0.4 * bright + 0.25 * punch + 0.2 * dense + 0.15 * fast - 0.2 * thin - 0.15 * quiet;
}

const heavinessOf = ({ bright, punch }) => Math.sqrt(bright) * punch;

class Music {
  constructor() { this.reset(); }

  // Call when the song changes.
  reset() {
    this.frames = 0; // frames received
    this.onsets = [];
    this.previous = null;
    this.level = 0;
    this.stats = []; // recent [brightness, punch, loudness, bass power, power]
    this.loudest = null;
    this.pendingSince = null;
    this.rival = null; // a different tempo that may replace the current one
    this.agreed = 0; // how often the current tempo was confirmed
    this.partSince = 0; // start of the song or of a drop: decide quickly for a moment
    this.heaviness = null;
    this.heavy = false;
    this.bassNow = 0; // bass power over the last moment
    this.bassFast = 0;
    this.bassGone = 0; // frames since it vanished
    this.thinSince = null; // when the bass went missing
    this.bassBack = 0; // frames since it returned
    this.fullMood = null; // the mood when this song last had its full bass
    this.period = 0; // seconds per beat; 0 until a beat is found
    this.confidence = 0;
    this.anchor = { time: 0, beat: 0 };
    this.clock = null;
    this.intensity = null;
    this.mood = null;
    this.moodSince = 0;
    this.lastAudio = -Infinity;
  }

  // now is in seconds; frames is a list of band-power lists, oldest first.
  push(now, rate, frames) {
    if (now - this.lastAudio > 1) this.resume();
    this.lastAudio = now;
    this.rate = rate;
    this.latest = []; // measurements from this call, for SongMemory
    for (const bands of frames) this.addFrame(bands);
    // Messages arrive unevenly; the earliest arrivals show the true timing.
    const start = now - this.frames / rate;
    this.clock = this.clock === null ? start : Math.min(start, this.clock + 0.0005);
    if (this.frames % Math.round(rate / 2) < frames.length) this.findBeat();
    if (this.frames % Math.round(rate / 4) < frames.length) this.findMood();
  }

  // After a pause in the same song: keep the tempo and mood, listen afresh for where the beat falls.
  resume() {
    this.onsets = [];
    this.stats = [];
    this.previous = null;
    this.clock = null;
    this.pendingSince = null;
    this.moodSince = -Infinity;
  }

  addFrame(bands) {
    this.frames += 1;
    const total = mean(bands);
    const speed = this.frames < this.rate * 3 ? 1 / this.frames : 1 / (this.rate * 3);
    this.level += (total - this.level) * speed;
    const logs = bands.map((power) => Math.log1p((100 * power) / (this.level + 1e-12)));
    let onset = 0;
    if (this.previous) {
      logs.forEach((value, i) => { onset += Math.max(0, value - this.previous[i]) * (i < 3 ? 1.5 : 1); });
    }
    this.previous = logs;
    this.onsets.push(onset / bands.length);
    if (this.onsets.length > this.rate * HISTORY) this.onsets.shift();

    if (total > this.level * 1e-4 && total > 0) {
      const treble = mean(bands.slice(8));
      const body = mean(bands.slice(2, 8));
      this.watchForDrop(mean(bands.slice(0, 3)));
      const row = [Math.log10((treble + 1e-12) / (body + 1e-12)), onset / bands.length, Math.log10(total), mean(bands.slice(0, 3)), total];
      this.latest.push(row);
      this.stats.push(row);
      if (this.stats.length > this.rate * SECTION) this.stats.shift();
    }
  }

  // A drop: the bass returns after being gone for a while. Too important to wait for an average.
  watchForDrop(bass) {
    this.bassNow += (bass - this.bassNow) / (this.rate * 0.5);
    this.bassFast += (bass - this.bassFast) / (this.rate * 0.2);
    if (!this.loudest) return;
    const time = this.frames / this.rate;
    if (this.thinSince === null) {
      // The opposite: the bass suddenly stops. Wait long enough to rule out a short fill.
      const gone = Math.log10(this.bassFast + 1e-12) < this.loudest[0] - 0.9;
      this.bassGone = gone ? this.bassGone + 1 : 0;
      if (this.bassGone < this.rate * 0.7) return;
      this.bassGone = 0;
      this.thinSince = time - 0.7;
      this.partSince = time;
      this.stats = this.stats.slice(-Math.round(this.rate * 0.6));
      this.intensity = null;
      return;
    }
    const back = time - this.thinSince > 2 && Math.log10(this.bassNow + 1e-12) > this.loudest[0] - 0.25;
    this.bassBack = back ? this.bassBack + 1 : 0;
    if (this.bassBack < this.rate * 0.1) return;
    this.mood = this.fullMood ?? 'bouncy';
    this.heavy = this.mood === 'headbang';
    this.partSince = time;
    this.moodSince = -Infinity;
    this.pendingSince = null;
    this.thinSince = null;
    this.bassBack = 0;
    this.stats = []; // judge the new part on its own
    this.intensity = null;
  }

  findBeat() {
    const { rate } = this;
    const n = this.onsets.length;
    if (n < rate * 2) return;
    // Onsets that stand out from their surroundings, lightly smoothed.
    const reach = Math.round(rate * 0.25);
    const sums = [0];
    for (const x of this.onsets) sums.push(sums[sums.length - 1] + x);
    const sharp = this.onsets.map((x, i) => {
      const from = Math.max(0, i - reach);
      const to = Math.min(n, i + reach + 1);
      return Math.max(0, x - (sums[to] - sums[from]) / (to - from));
    });
    const env = sharp.map((x, i) => x + 0.5 * ((sharp[i - 1] ?? 0) + (sharp[i + 1] ?? 0)));
    const average = mean(env);
    const centred = env.map((x) => x - average);

    const correlations = new Map();
    const correlate = (lag) => {
      if (lag > n * 0.75) return 0;
      if (!correlations.has(lag)) {
        let sum = 0;
        for (let i = lag; i < n; i++) sum += centred[i] * centred[i - lag];
        correlations.set(lag, sum / (n - lag));
      }
      return correlations.get(lag);
    };
    const at = (lag) => { // between two whole lags
      const low = Math.floor(lag);
      return correlate(low) + (correlate(low + 1) - correlate(low)) * (lag - low);
    };
    const energy = correlate(0);
    if (energy <= 0) { this.confidence = 0; return; }

    const fitAt = (lag) => (at(lag) + at(2 * lag) + 0.5 * at(4 * lag)) / (2.5 * energy);
    let best = { score: -Infinity };
    for (let bpm = 60; bpm <= 190; bpm += 0.5) {
      const lag = (60 / bpm) * rate;
      const fit = fitAt(lag);
      let score = fit * Math.exp(-0.5 * (Math.log2(bpm / 115) / 0.8) ** 2);
      if (this.period && Math.abs(60 / bpm / this.period - 1) < 0.04) score *= 1.2; // prefer staying put
      if (score > best.score) best = { score, fit, lag };
    }
    this.confidence = best.fit;
    if (best.fit < 0.06) return; // no clear beat: keep the current pace

    // Quiet passages can suggest odd tempos. Songs rarely change theirs, so a different one has to
    // be clearly better, and for longer once the current one has proved itself.
    if (this.period && Math.abs(best.lag / rate / this.period - 1) > 0.04) {
      const time = this.frames / rate;
      if (!this.rival || Math.abs(best.lag / this.rival.lag - 1) > 0.04) this.rival = { lag: best.lag, since: time };
      const clearlyBetter = best.fit > 0.15 && best.fit > 1.5 * fitAt(this.period * rate);
      // A melody often moves at 2/3 or 4/3 of the beat, so those are usually not a new tempo.
      const ratio = (this.period * rate) / best.lag;
      const related = [1 / 2, 2 / 3, 3 / 4, 4 / 3, 3 / 2, 2].some((x) => Math.abs(ratio / x - 1) < 0.04);
      // Checked twice a second: the more often the current tempo was confirmed, the longer it holds.
      const needed = Math.min(1 + this.agreed / 3, related ? 25 : 4);
      if (!clearlyBetter) this.rival = null;
      if (!this.rival || time - this.rival.since < needed) return;
    }
    this.rival = null;
    this.agreed += 1;

    // Where in the period do the strongest onsets fall?
    let phase = { sum: -Infinity, offset: 0 };
    for (let offset = 0; offset < best.lag; offset++) {
      let sum = 0;
      for (let k = 0, i = n - 1 - offset; i >= 0; k++, i = Math.round(n - 1 - offset - k * best.lag)) {
        sum += env[i] * 0.93 ** k;
      }
      if (sum > phase.sum) phase = { sum, offset };
    }
    const period = best.lag / rate;
    const beatTime = (this.frames - 1 - phase.offset) / rate; // in song frames
    if (!this.period || Math.abs(period / this.period - 1) > 0.04) {
      const beat = this.period ? this.beatAtFrameTime(beatTime) : 0;
      this.period = period;
      this.agreed = 0;
      this.anchor = { time: beatTime, beat: Math.round(beat) };
      return;
    }
    const expected = this.beatAtFrameTime(beatTime);
    const error = expected - Math.round(expected);
    this.anchor = { time: beatTime, beat: expected - error * 0.5 };
    this.period += (period - this.period) * 0.3;
  }

  beatAtFrameTime(time) { return this.anchor.beat + (time - this.anchor.time) / this.period; }

  // The running beat count at a moment (seconds), or null while no beat is known.
  beatAt(now) {
    if (!this.period || now - this.lastAudio > 1) return null;
    return this.beatAtFrameTime(now - this.clock);
  }

  get bpm() { return this.period ? 60 / this.period : 0; }

  // Start with a tempo known from an earlier listen; the beat itself is still found by ear.
  expectTempo(bpm) {
    this.period = 60 / bpm;
    this.agreed = 10;
  }

  // Loudness is compared with the song's own loudest part; call this when the volume is changed.
  forgetLoudness() {
    this.loudest = null;
    this.stats = [];
  }

  findMood() {
    const time = this.frames / this.rate;
    const newPart = time - this.partSince < 6;
    if (this.stats.length < Math.floor(this.rate * (newPart ? SECTION / 3 : SECTION))) return;
    const column = (i) => this.stats.map((row) => row[i]);
    const loudness = column(2);
    const middle = mean(loudness);
    const variation = Math.sqrt(mean(loudness.map((x) => (x - middle) ** 2)));

    // How far below the song's fullest part are the bass and the whole sound? (1 = 10 dB)
    const levels = [Math.log10(mean(column(3)) + 1e-12), Math.log10(mean(column(4)) + 1e-12)];
    this.loudest = levels.map((x, i) => Math.max(x, (this.loudest?.[i] ?? -Infinity) - 0.001));
    const [bassDrop, drop] = levels.map((x, i) => this.loudest[i] - x);

    this.raw = [mean(column(0)), mean(column(1)), variation, bassDrop, drop, this.heaviness];
    this.features = describe(...this.raw.slice(0, 5), this.bpm);
    const { bright, punch, thin, quiet } = this.features;
    const target = intensityOf(this.features);
    this.intensity = this.intensity === null ? target : this.intensity + (target - this.intensity) * 0.4;

    const current = MOODS.indexOf(this.mood);
    if (thin > 0.5) this.thinSince ??= time;
    else if (bassDrop < 0.2) this.thinSince = null; // later than watchForDrop, which acts first

    // Bright and hitting hard, over a few seconds so that a single fill doesn't count.
    const heaviness = heavinessOf(this.features);
    this.heaviness = this.heaviness === null ? heaviness : this.heaviness + (heaviness - this.heaviness) * 0.13;
    this.heavy = this.heaviness > (this.heavy ? HEAVY.stop : HEAVY.start);

    let next = MOOD_LIMITS.filter((limit) => this.intensity > limit).length;
    if (next === 2 && this.heavy) next = 3;
    if (this.mood === null) {
      this.mood = MOODS[next];
      this.moodSince = time;
    }
    if (thin === 0 && quiet === 0) this.fullMood = this.mood;
    if (this.mood === MOODS[next] || current < 0) { this.pendingSince = null; return; }
    // The clearer the change, the sooner to follow it; hovering around a limit changes nothing.
    // Bouncy and headbang are told apart by heaviness, which has its own margin.
    const limit = MOOD_LIMITS[Math.min(next > current ? current : current - 1, 1)];
    const past = Math.min(next, current) === 2 ? CLEAR_CHANGE : Math.abs(this.intensity - limit);
    if (past < MOOD_MARGIN) { this.pendingSince = null; return; }
    this.pendingSince ??= time;
    const clear = past > CLEAR_CHANGE || newPart;
    if (time - this.pendingSince >= (newPart ? 0 : clear ? 0.25 : past > 0.05 ? 0.7 : 1.5) && time - this.moodSince >= (newPart ? 1 : clear ? 1.5 : 4)) {
      this.mood = MOODS[next];
      this.moodSince = time;
      this.pendingSince = null;
    }
  }
}
