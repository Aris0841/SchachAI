export const $ = id => document.getElementById(id);
export function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

export function button(text, fn, cls) {
  const node = el('button', text, cls);
  node.onclick = fn;
  return node;
}

export async function api(path, data, method) {
  const opts = {method:method || (data ? 'POST' : 'GET')};
  if (data instanceof FormData) opts.body = data;
  else if (data) {
    opts.headers = {'Content-Type':'application/json'};
    opts.body = JSON.stringify(data);
  }
  const response = await fetch('/api/' + path, opts);
  const json = await response.json();
  if (!response.ok) throw new Error(json.error);
  return json;
}

export function dialog(title, ...nodes) {
  $('heading').textContent = title;
  $('content').replaceChildren(...nodes);
  if (!$('modal').open) $('modal').showModal();
}
export const close = () => $('modal').close();
$('close').onclick = close;
let timer;
export function notify(message) {
  if ($('modal').open) {
    $('content').querySelector('.error')?.remove();
    $('content').append(el('div',message,'error'));
    return;
  }
  clearTimeout(timer);
  $('toast').textContent = message;
  $('toast').hidden = false;
  timer = setTimeout(() => $('toast').hidden = true, 4300);
}

export function confirmAction(title, message, action) {
  dialog(title, el('p',message), button(title, () => { close(); action(); },'primary'),
    button('Abbrechen', close));
}

let context;
let sound = localStorage.getItem('sound') !== 'off';
function soundIcon() {
  $('audio').querySelector('use').setAttribute('href', sound ? '#i-sound' : '#i-mute');
  $('audio').setAttribute('aria-pressed',String(sound));
}
document.addEventListener('pointerdown', () => {
  if (window.AudioContext) context = new AudioContext();
}, {once:true});
export function tick(capture) {
  if (!sound || !context) return;
  const tone = context.createOscillator(), gain = context.createGain();
  tone.frequency.value = capture ? 300 : 500;
  const t = context.currentTime;
  tone.frequency.exponentialRampToValueAtTime(90,t+.08);
  gain.gain.setValueAtTime(.16,t);
  gain.gain.exponentialRampToValueAtTime(.001,t+.1);
  tone.connect(gain).connect(context.destination);
  tone.start(); tone.stop(t+.11);
}
$('audio').onclick = () => {
  sound = !sound;
  localStorage.setItem('sound',sound ? 'on' : 'off');
  soundIcon(); tick(false);
};
soundIcon();

$('help').onclick = () => {
  const credit = el('a','Figuren und Lizenz');
  credit.href = '/static/pieces/README.txt';
  credit.target = '_blank';
  dialog('Hilfe',el('p','Wähle Gegner, Spielstärke, Farbe und Bedenkzeit. Ziehe eine Figur oder tippe auf Start und Ziel. Ringe markieren Schlagzüge. Zur Rochade ziehst du den König auf sein Zielfeld oder den beteiligten Turm.'),
    el('p','Im Zugverlauf kannst du jede Stellung ansehen. Springe ans Ende, um weiterzuspielen. Zurücknehmen entfernt deinen letzten Zug und die Antwort.'),
    el('p','Bei einem Remisanspruch erscheint eine Schaltfläche. Die Uhr läuft auch im Zugverlauf und nach dem Schließen des Tabs weiter. Zurücknehmen entfernt die Zeitboni. Verbrauchte Zeit bleibt abgezogen.'),
    el('p','Die Notation ist international. K steht für König, Q für Dame, R für Turm, B für Läufer und N für Springer.'),credit);
};
