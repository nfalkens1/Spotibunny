// Remembers how songs went, so that from the second listen the bunny changes moods on time.
// A song is stored as its tempo and one mood digit per half second; nothing leaves this device.
const STEP = 0.5; // seconds per digit
const REMEMBERED_SONGS = 500;
const SHORTEST_PART = 3; // seconds; shorter moods are ignored

class SongMemory {
  constructor(songs, save) {
    this.songs = songs; // { key: { bpm, moods } }, oldest first
    this.save = save;
    this.start(null);
  }

  start(key) {
    this.key = key;
    this.steps = []; // per half second: sums of the measurements
    this.waiting = []; // heard, but position not yet confirmed
    this.known = (key && this.songs[key]) || null;
  }

  // Position is where in the song this was heard. rows come from Music.latest.
  hear(position, rows) {
    if (this.key) this.waiting.push({ position, rows });
  }

  // Call with each position report: true if it is where we thought, false after a seek.
  confirm(asExpected) {
    if (asExpected) for (const { position, rows } of this.waiting) this.keep(position, rows);
    this.waiting = [];
  }

  keep(position, rows) {
    const index = Math.floor(position / STEP);
    if (index < 0) return;
    const step = (this.steps[index] ??= { count: 0, treble: 0, onset: 0, loud: 0, square: 0, bass: 0 });
    for (const [treble, onset, loud, bass] of rows) {
      step.count += 1;
      step.treble += treble;
      step.onset += onset;
      step.loud += loud;
      step.square += loud * loud;
      step.bass += Math.log10(bass + 1e-12);
    }
  }

  // Levels from before and after a volume change can't be compared.
  forgetLevels() {
    this.steps = [];
    this.waiting = [];
  }

  // Unlike live listening, this looks at both sides of each moment, so changes land where they happen.
  moodsOf(bpm) {
    const around = (index, reach) => {
      const sum = { count: 0, treble: 0, onset: 0, loud: 0, square: 0, bass: 0 };
      for (let i = Math.max(0, index - reach); i <= index + reach; i++) {
        for (const name of Object.keys(sum)) sum[name] += this.steps[i]?.[name] ?? 0;
      }
      const at = (name) => sum[name] / sum.count;
      return { treble: at('treble'), onset: at('onset'), loud: at('loud'), bass: at('bass'),
        variation: Math.sqrt(Math.max(0, at('square') - at('loud') ** 2)) };
    };
    const heard = [...this.steps.keys()].filter((i) => this.steps[i]?.count > 10);
    const near = new Map(heard.map((i) => [i, around(i, 1)]));
    // As in live listening, compare with the fullest part so far, not with what is still to come.
    let [loudest, fullBass] = [-Infinity, -Infinity];
    const featuresOf = (x) => describe(x.treble, x.onset, x.variation, fullBass - x.bass, loudest - x.loud, bpm);

    const moods = [];
    for (const i of heard) {
      loudest = Math.max(loudest, near.get(i).loud);
      fullBass = Math.max(fullBass, near.get(i).bass);
      const intensity = intensityOf(featuresOf(near.get(i)));
      let mood = MOOD_LIMITS.filter((limit) => intensity > limit).length;
      if (mood === 2 && heavinessOf(featuresOf(around(i, 6))) > (HEAVY.start + HEAVY.stop) / 2) mood = 3;
      moods[i] = mood;
    }
    // Fold short parts into what came before them.
    for (let from = 0; from < moods.length;) {
      let to = from;
      while (to < moods.length && moods[to] === moods[from]) to += 1;
      const before = moods[from - 1];
      if (moods[from] !== undefined && before !== undefined && (to - from) * STEP < SHORTEST_PART) moods.fill(before, from, to);
      from = to;
    }
    return moods;
  }

  // Merges this listen into what was known. bpm is 0 if no tempo was certain.
  store(bpm) {
    if (!this.key || this.steps.filter((step) => step).length * STEP < 10) return;
    const moods = this.moodsOf(bpm || this.known?.bpm || 0);
    const old = this.known?.moods ?? '';
    const merged = Array.from({ length: Math.max(moods.length, old.length) }, (_, i) => moods[i] ?? old[i] ?? '-').join('');
    this.known = { bpm: Math.round((bpm || this.known?.bpm || 0) * 10) / 10, moods: merged };
    delete this.songs[this.key]; // re-adding moves it to the end
    this.songs[this.key] = this.known;
    for (const key of Object.keys(this.songs).slice(0, -REMEMBERED_SONGS)) delete this.songs[key];
    this.save(this.songs);
  }

  // The remembered mood at a position, or null.
  moodAt(position) {
    return MOODS[this.known?.moods[Math.floor(position / STEP)]] ?? null;
  }
}
