// Plays the sprite loops described by SPRITES (bunny/sprites.js).
const PIXEL_SCALE = 2;
const sheets = {};
for (const [name, loop] of Object.entries(SPRITES.loops)) {
  sheets[name] = new Image();
  sheets[name].src = loop.file;
}

// Sizes the canvas and tells the CSS how far the paws hang over the player.
function setUpBunny(canvas) {
  canvas.width = SPRITES.frameWidth;
  canvas.height = SPRITES.frameHeight;
  canvas.style.width = `${SPRITES.frameWidth * PIXEL_SCALE}px`;
  canvas.style.height = `${SPRITES.frameHeight * PIXEL_SCALE}px`;
  const paws = (SPRITES.frameHeight - SPRITES.seatY) * PIXEL_SCALE;
  document.documentElement.style.setProperty('--paws', `${paws}px`);
}

// beat is a running count of beats; the loop's accent frame lands on whole beats.
function frameAt(loop, beat) {
  const frame = Math.floor((beat / loop.beats) * loop.frames + 1e-6) + loop.beatFrame;
  return ((frame % loop.frames) + loop.frames) % loop.frames;
}

function drawBunny(ctx, name, beat) {
  const { frameWidth: w, frameHeight: h, loops } = SPRITES;
  ctx.clearRect(0, 0, w, h);
  ctx.drawImage(sheets[name], frameAt(loops[name], beat) * w, 0, w, h, 0, 0, w, h);
}
