import {$, api, button, dialog, el} from './ui.js';

export const avatar = '/static/avatars/momo.png';
export let momo = {available:false};
const bubble = el('div', undefined, 'speech');
bubble.setAttribute('role','status');
bubble.hidden = true;
const percent = n => (100*n).toLocaleString('de-DE',{maximumFractionDigits:1})+' %';
const frequency = {
  off:[Infinity,0,0], rare:[20000,.05,.22], normal:[9500,.16,.55], often:[4500,.38,.85]
};
let mode = localStorage.getItem('momoFrequency') || 'normal';
if (!Object.hasOwn(frequency, mode)) mode = 'normal';

export async function loadMomo() {
  momo = await api('momo');
  $('chooseMomo').disabled = !momo.available;
  $('momoStatus').textContent = momo.available ?
    'Trainiert · v'+momo.version+' · '+momo.split[0]+' Trainingspartien' : 'Kein Modell verfügbar';
  $('chooseMomo').title = $('momoStatus').textContent;
  if (!momo.available) $('chooseMomo').textContent = 'Momo · offline';
}

export function situation(game, own) {
  if (game.result) return game.result === '1/2-1/2' ? 'draw' :
    game.result === (game.color === 'white' ? '1-0' : '0-1') ? 'lose' : 'win';
  if (!game.history.length) return 'start';
  if (own && game.blunder) return 'blunder';
  if (game.check) return own ? 'check' : 'checked';
  if (game.history.at(-1).san.includes('x')) return own ? 'capture' : 'loss';
  const lead = game.advantage * (game.color === 'black' ? 1 : -1);
  return lead >= 3 ? 'ahead' : lead <= -3 ? 'behind' : 'normal';
}

export class Speaker {
  constructor() {
    this.lastTime = -Infinity;
    this.previous = '';
  }
  pick(event, lines, setting, now=Date.now(), rng=Math.random) {
    if (setting === 'off') return '';
    const [gap,ordinary,special] = frequency[setting];
    const priority = ['start','win','lose','draw'].includes(event);
    const chance = ['normal','ahead','behind'].includes(event) ? ordinary : special;
    if (!priority && (now-this.lastTime < gap || rng() >= chance)) return '';
    const choices = (lines[event] || []).filter(t => t !== this.previous);
    if (!choices.length) return '';
    this.previous = choices[Math.floor(rng()*choices.length)];
    this.lastTime = now;
    return this.previous;
  }
}

const speaker = new Speaker();
let timeout;
export function silence() {
  clearTimeout(timeout);
  bubble.hidden = true;
  bubble.remove();
}

export function speak(game, own=false, event=null) {
  if (game.level !== 'momo') return;
  const type = event || situation(game, own);
  const text = speaker.pick(type,momo.dialogues,mode);
  if (!text) return;
  silence();
  bubble.dataset.event = type;
  bubble.textContent = text;
  bubble.hidden = false;
  const host = game.result ? $('content') : document.querySelector('.momo-player');
  if (game.result) {
    const row = el('div',undefined,'farewell');
    row.append(portrait(),bubble);
    host.prepend(row);
    timeout = setTimeout(()=>{ row.remove(); silence(); },6500);
  } else {
    host?.append(bubble);
    timeout = setTimeout(silence,5500);
  }
}

export function attachSpeech(node) {
  node.classList.add('momo-player');
  if (!bubble.hidden) node.append(bubble);
}

function portrait() {
  const img = new Image();
  img.src = avatar;
  img.alt = 'Momo';
  return img;
}

function bars(title, entries) {
  const section = el('section',undefined,'chart');
  section.append(el('h2',title));
  const max = Math.max(1,...entries.map(pair=>pair[1]));
  for (const [label, value] of entries) {
    const line = el('div',undefined,'bar');
    const fill = el('i');
    fill.style.width = 100*value/max+'%';
    line.append(el('span',label),fill,el('b',value));
    section.append(line);
  }
  return section;
}

function trend(history) {
  const box = el('section',undefined,'chart');
  const select = el('select');
  select.setAttribute('aria-label','Bedenkzeit der Elo-Kurve');
  select.add(new Option('Alle Formate',''));
  for (const t of new Set(history.map(r=>r[2]))) select.add(new Option(t+' s',t));
  const svg = document.createElementNS('http://www.w3.org/2000/svg','svg');
  svg.setAttribute('viewBox','0 0 360 70');
  const line = document.createElementNS(svg.namespaceURI,'polyline');
  svg.append(line);
  const caption = el('small');
  select.onchange = () => {
    const data = history.filter(r=>!select.value || select.value===r[2]);
    const scores = data.map(r=>r[1]);
    const lo = Math.min(...scores), hi = Math.max(...scores);
    line.setAttribute('points',scores.map((v,i)=>[3+354*i/Math.max(1,scores.length-1),
      65-60*(v-lo)/Math.max(1,hi-lo)].join(',')).join(' '));
    caption.textContent = data[0][0]+' bis '+data.at(-1)[0]+' · '+lo+'–'+hi+' Elo · '+data.length+' Partien';
  };
  select.onchange();
  box.append(el('h2','Historische Elo'),select,svg,caption);
  return box;
}

export function momoProfile() {
  const settings = el('select');
  settings.id = 'frequency';
  for (const [key,label] of Object.entries({off:'Deaktiviert',rare:'Selten',normal:'Normal',often:'Häufig'}))
    settings.add(new Option(label,key));
  settings.value = mode;
  settings.onchange = () => {
    mode = settings.value;
    localStorage.setItem('momoFrequency',mode);
    if (mode === 'off') silence();
  };
  const label = el('label','Momo-Sprüche');
  label.htmlFor = 'frequency';
  const controls = el('div',undefined,'row');
  controls.append(label,settings);
  const head = el('div',undefined,'momo-head');
  head.append(portrait(),el('strong',$('momoStatus').textContent));
  const note = el('small','Avatar und Sprüche sind frei erfunden.');
  dialog('Momo',head,controls,note);
  if (!momo.available) return;
  const s = momo.style, q = momo.quality, c = s.counts;
  const cards = el('div',undefined,'cards');
  for (const [label,value] of [['Historische Partien',s.games],['Siegesquote',percent((c.results.W || 0)/s.games)],
      ['Elo im Mittel',s.avg_elo],['Rochaden bei Gelegenheit',s.castle_count+' / '+c.castling.eligible]]) {
    const card = el('div');
    card.append(el('strong',value),el('small',label));
    cards.append(card);
  }
  const mainReply = Object.entries(s.replies)[0];
  const elements = [cards,trend(s.elo),bars('Erste Züge als Weiß',Object.entries(s.first).slice(0,5))];
  if (mainReply) elements.push(bars('Antworten auf 1. '+mainReply[0],Object.entries(mainReply[1]).slice(0,5)));
  if (Object.keys(s.lines).length) elements.push(el('p','Häufige Zugfolge · '+Object.keys(s.lines)[0]));
  const mid = c.middle;
  if (mid) elements.push(el('p','Im Mittelspiel schlug Momo in '+mid.capture+' von '+mid.capture_possible+
    ' möglichen Fällen und gab '+mid.check+' Mal Schach. '+mid.repeat+' Mal zog er dieselbe Figur erneut.'));
  if (q.available) {
    const t = q.all.types;
    elements.push(bars('Historische Fehler · Stockfish',[['Ungenau',t.inaccuracy||0],['Fehler',t.mistake||0],
      ['Grob',t.blunder||0],['Matt verpasst',t.mate_missed||0]]),
      el('small',(q.all.cpl ?? '–')+' Centipawns mittlerer Verlust bei '+q.all.scored+' Zügen ohne Mattwert. '+q.engine));
  } else elements.push(el('p',q.reason));
  const a = momo.metrics.all;
  elements.push(el('h2','Vorhersage auf Testpartien'),el('p',percent(a.top1)+' Top 1 · '+percent(a.top3)+
    ' Top 3 · '+percent(a.top5)+' Top 5'),el('small',momo.split[2]+' separate Partien · '+a.n+
    ' Entscheidungen · Training am '+new Date(momo.trained).toLocaleDateString('de-DE')),
    el('small','Diese Trefferquoten messen Zugvorhersagen. Die Spielstärke des Modells wurde nicht als Elo gemessen.'));
  $('content').append(...elements);
}

$('momoProfile').onclick = momoProfile;
