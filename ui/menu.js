// The menu: playlist picker and player colour themes. Choices are kept in localStorage.
const THEMES = {
  Charcoal: { panel: '#24262b', track: '#50545c', accent: '#7fc4c0' },
  Midnight: { panel: '#1b2547', track: '#46527d', accent: '#8fb4ff' },
  Forest: { panel: '#1d3a2c', track: '#4a6b5a', accent: '#8fd6a4' },
  Teal: { panel: '#14434a', track: '#3f7078', accent: '#8ee0dc' },
  Plum: { panel: '#3a2349', track: '#6b5080', accent: '#cfa3f0' },
  Wine: { panel: '#4d1a28', track: '#804656', accent: '#f59aa8' },
  Rust: { panel: '#5a2c16', track: '#8c5a42', accent: '#ffb27d' },
  Slate: { panel: '#3c4a5a', track: '#667688', accent: '#b9d4ee' },
};

let playlists = load('playlists', []); // [{ uri, name }]

function applyTheme(name) {
  const theme = THEMES[name] ?? THEMES.Charcoal;
  for (const [key, color] of Object.entries(theme)) {
    document.documentElement.style.setProperty(`--${key}`, color);
  }
  for (const swatch of $('themes').children) swatch.classList.toggle('selected', swatch.title === name);
}

function showView(name) {
  for (const view of document.querySelectorAll('#menu [data-view]')) view.hidden = view.dataset.view !== name;
  $('playlist-status').textContent = '';
}

// Shows or hides everything that a click on the bunny reveals.
function toggleTools() {
  $('tools').hidden = !$('tools').hidden;
  $('menu').hidden = true;
}

function button(label, className, onClick) {
  const element = document.createElement('button');
  element.textContent = label;
  element.className = className;
  element.addEventListener('click', onClick);
  return element;
}

function renderPlaylists() {
  $('playlists').replaceChildren(...playlists.map((playlist) => {
    const row = document.createElement('div');
    row.className = 'row';
    const play = button(playlist.name, 'item', () => {
      send({ type: 'playPlaylist', uri: playlist.uri });
      $('menu').hidden = true;
    });
    play.title = playlist.name;
    const remove = button('×', 'remove', () => {
      playlists = playlists.filter((other) => other !== playlist);
      save('playlists', playlists);
      renderPlaylists();
    });
    remove.title = 'Remove from this list';
    row.append(play, remove);
    return row;
  }));
}

function receivePlaylist({ uri, name, error }) {
  $('playlist-status').textContent = error ?? '';
  if (error) return;
  playlists = [...playlists.filter((other) => other.uri !== uri), { uri, name }];
  save('playlists', playlists);
  renderPlaylists();
}

for (const [name, theme] of Object.entries(THEMES)) {
  const swatch = button('', 'swatch', () => { save('theme', name); applyTheme(name); });
  swatch.title = name;
  swatch.style.background = theme.panel;
  $('themes').append(swatch);
}

$('quit').addEventListener('click', () => send({ type: 'quit' }));
$('menu-button').addEventListener('click', () => {
  $('menu').hidden = !$('menu').hidden;
  showView('main');
});
$('add-playlist').addEventListener('click', () => {
  $('playlist-status').textContent = 'Adding…';
  send({ type: 'addPlaylist' });
});
for (const opener of document.querySelectorAll('[data-open]')) {
  opener.addEventListener('click', () => showView(opener.dataset.open));
}

applyTheme(load('theme', 'Charcoal'));
renderPlaylists();
