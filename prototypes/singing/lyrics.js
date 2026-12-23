// Decides when the bunny sings: only in very vocal songs, and only during slow, long-held lines.
const VOCAL_SHARE = 0.4; // of the song that is sung
const LONG_NOTE = 0.5; // seconds per syllable
const JOIN_GAP = 3; // seconds between lines that still count as one passage
const SHORTEST_PASSAGE = 4; // seconds

// A rough count of vowel groups; good enough for comparing how fast lines are sung.
function countSyllables(text) {
  const words = text.toLowerCase().match(/[\p{L}']+/gu) ?? [];
  const vowels = /[aeiouyäöüáéíóúàèìòùâêîôûåæø]+/g;
  return words.reduce((sum, word) => sum + Math.max(1, (word.replace(/e$/, '').match(vowels) ?? []).length), 0);
}

// synced is LRC text ("[mm:ss.xx] line"). Returns [{ start, end }] in seconds.
function singingPassages(synced, duration) {
  const stamps = [...synced.matchAll(/^\[(\d+):([\d.]+)\] ?(.*)$/gm)]
    .map(([, minutes, seconds, text]) => ({ start: minutes * 60 + Number(seconds), syllables: countSyllables(text) }));
  const lines = stamps.map((line, i) => {
    const gap = (stamps[i + 1]?.start ?? line.start + 5) - line.start;
    return { ...line, gap, pace: Math.min(gap, 8) / line.syllables };
  }).filter((line) => line.syllables > 0 && line.gap > 0);
  if (!lines.length || !duration) return [];

  const sung = lines.reduce((sum, line) => sum + Math.min(line.gap, line.syllables * 0.6 + 0.5), 0);
  const pace = lines.map((line) => line.pace).sort((a, b) => a - b)[Math.floor(lines.length / 2)];
  if (sung / duration < VOCAL_SHARE || pace < LONG_NOTE) return [];

  const passages = [];
  for (const line of lines.filter((candidate) => candidate.pace >= LONG_NOTE)) {
    // Lines have no end time; don't sing on through an instrumental break.
    const end = line.start + Math.min(line.gap, line.syllables * pace * 1.3 + 0.5);
    const last = passages[passages.length - 1];
    if (last && line.start - last.end < JOIN_GAP) last.end = end;
    else passages.push({ start: line.start, end });
  }
  return passages.filter(({ start, end }) => end - start >= SHORTEST_PASSAGE);
}
