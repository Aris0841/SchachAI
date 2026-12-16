import {$,el} from './ui.js';

const descriptions = [
  'Mehr Abwechslung und Nachsicht bei taktischen Risiken.',
  'Das unveränderte Modell aus Momos eigenen Partien.',
  'Achtet stärker auf direkte Drohungen und Material.',
  'Prüft gegnerische Antworten und verteidigt sorgfältiger.',
  'Berechnet wichtige Varianten tiefer und behält Momos Eröffnungen.'
];

export function optionsChanged() {
  $('customTime').hidden = $('preset').value !== 'custom';
  $('strengthHint').textContent = descriptions[+$('momoDifficulty').value-1];
}

export function restoreOptions() {
  for (const id of ['preset','minutes','increment','momoDifficulty']) {
    const field = $(id);
    const saved = localStorage.getItem('chess.'+id);
    if (saved !== null) {
      const initial = field.value;
      field.value = saved;
      if (!field.value || !field.checkValidity()) field.value = initial;
    }
  }
  optionsChanged();
}

export function options() {
  const format = $('preset').value;
  let timeControl = null;
  if (format !== 'none') {
    const [minutes,increment] = format === 'custom' ?
      [Number($('minutes').value),Number($('increment').value)] : format.split('+').map(Number);
    timeControl = {seconds:Math.round(minutes*60),increment};
  }
  return {timeControl,momoDifficulty:Number($('momoDifficulty').value)};
}

export function saveOptions() {
  for (const id of ['preset','minutes','increment','momoDifficulty'])
    localStorage.setItem('chess.'+id,$(id).value);
}

export function timeText(ms) {
  const tenths = Math.ceil(Math.max(0,ms)/100);
  if (tenths < 100) return '0:'+String(Math.floor(tenths/10)).padStart(2,'0')+'.'+tenths%10;
  const seconds = Math.ceil(ms/1000);
  return Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');
}

export function addClock(host, side, game, setup) {
  const control = setup ? options().timeControl : game.clock;
  const node = el('span',control ? timeText(setup ? control.seconds*1000 : control[side]) : '∞','clock');
  if (control) {
    node.dataset.side = side;
    node.title = control.seconds/60+' min + '+control.increment+' s';
  } else {
    node.classList.add('unlimited');
    node.title = 'Ohne Zeitlimit';
  }
  host.append(node);
}

export function remaining(clock, side, now=Date.now()) {
  const spent = clock.running === side ? Math.max(0,now-clock.since) : 0;
  return Math.max(0,clock[side]-spent);
}

export function paintClock(clock) {
  if (!clock) return;
  const now = Date.now();
  for (const node of document.querySelectorAll('.clock[data-side]')) {
    const side = node.dataset.side;
    const left = remaining(clock,side,now);
    const label = timeText(left);
    if (label !== node.textContent) node.textContent = label;
    node.classList.toggle('running',clock.running === side);
    node.classList.toggle('low',left < 30000);
    node.classList.toggle('urgent',left < 10000);
  }
}
