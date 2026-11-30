// Ask-bar avatar eyes: glance around and blink at random intervals, follow the finger/pointer,
// and read along while you type. State lives on <html> so it survives render() replacing the DOM.
const root = document.documentElement;
const rand = (a: number, b: number) => a + Math.random() * (b - a);
let followUntil = 0;

function look(x: number, y: number) {
 root.style.setProperty('--ex', x.toFixed(1) + 'px');
 root.style.setProperty('--ey', y.toFixed(1) + 'px');
}
function blink() { root.dataset.blink = ''; setTimeout(() => delete root.dataset.blink, 120); }
const typing = () => !!document.activeElement?.closest('.ask-bar');

function glance() {
 if (!typing() && Date.now() > followUntil) {
  const spots = [[0, 0], [0, 0], [3, -1], [-3, -1], [2.5, 2], [-2, 1.5], [0, -2]]; // centre twice as likely
  const [x, y] = spots[Math.floor(Math.random() * spots.length)];
  look(x, y);
 }
 setTimeout(glance, rand(900, 3400));
}
function blinker() {
 blink();
 if (Math.random() < .22) setTimeout(blink, 240); // occasional double blink
 setTimeout(blinker, rand(2200, 6000));
}
function towards(x: number, y: number) {
 const orb = document.querySelector('.ask-orb');
 if (!orb) return;
 const r = orb.getBoundingClientRect(), dx = x - (r.left + r.width / 2), dy = y - (r.top + r.height / 2), d = Math.hypot(dx, dy) || 1, k = Math.min(1, d / 120);
 look(3.2 * k * dx / d, 2.4 * k * dy / d);
 followUntil = Date.now() + 1600;
}

export function startEyes() {
 if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
 addEventListener('pointermove', e => towards(e.clientX, e.clientY), { passive: true });
 addEventListener('pointerdown', e => towards(e.clientX, e.clientY), { passive: true });
 addEventListener('focusin', e => { if ((e.target as Element).closest?.('.ask-bar')) look(2.5, 1); });
 addEventListener('input', e => { // eyes drift right as the text grows, like reading along
  const t = e.target as HTMLInputElement;
  if (t.closest?.('.ask-bar')) look(Math.min(3.5, -1.5 + t.value.length * .15), 1);
 });
 glance();
 blinker();
}
