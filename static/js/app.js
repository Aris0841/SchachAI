import {Board, pieceImage} from './board.js';
import {$, api, el, button, dialog, close, notify, confirmAction, tick} from './ui.js';
import './profiles.js';
import {avatar, momo, loadMomo, speak, silence, attachSpeech, resetSpeech, momoProfile} from './momo.js';
import {addClock, options, optionsChanged, restoreOptions, saveOptions, paintClock, remaining} from './clock.js';

const levels = {easy:'Anfänger',normal:'Normal',hard:'Fortgeschritten'};
let current, view, setup = true, archive = false, flipped = false, busy = false;
let level = 'normal', color = 'white';
let personal = false;
const matchPath = game => 'games/' + game.id;
const board = new Board($('board'), (uci,dragged) => change('move',{uci},!dragged), promote);

function promote(moves, choose) {
  const row = el('div',undefined,'row');
  const labels = {q:'Dame',r:'Turm',b:'Läufer',n:'Springer'};
  for (const {uci} of moves) {
    const piece = uci[4];
    const option = button('',() => {close(); choose(uci);});
    option.setAttribute('aria-label',labels[piece]);
    option.append(pieceImage(view.turn === 'white' ? piece.toUpperCase() : piece));
    row.append(option);
  }
  dialog('Bauernumwandlung',row);
}

function player(id,side) {
  const game = view;
  const me = side === (setup ? (color === 'black' ? 'black' : 'white') : game.color);
  const ai = !me && (setup || game.level);
  const isMomo = ai && (setup ? personal : game.level === 'momo');
  $(id).classList.remove('momo-player');
  const img = new Image();
  img.src = isMomo ? avatar : ai ? '/static/nova.svg' : '/static/you.svg';
  img.alt = '';
  if (!setup && game.live && side === game.turn) img.className = 'turn';
  const info = el('div',undefined,'name');
  info.append(el('strong', isMomo ? 'Momo' : ai ? 'Nova' : setup ? 'Du' : game[side]));
  const badge = ai ? levels[setup ? level : game.level] :
    setup && color === 'random' ? 'Zufällig' : side === 'white' ? 'Weiß' : 'Schwarz';
  info.append(el('small',isMomo ? 'Personalisierte KI' : badge));
  if (isMomo && momo.available) info.append(el('span','Ø '+momo.style.avg_elo+' Elo · historisch','rating'));
  if (!setup && (game.captures[side].length || game.advantage)) {
    const line = el('div',undefined,'captures');
    for (const piece of game.captures[side]) line.append(pieceImage(piece));
    const diff = game.advantage * (side === 'white' ? 1 : -1);
    if (diff > 0) line.append(el('span','+' + diff));
    info.append(line);
  }
  // Keep the speech node connected. Re-inserting it restarts its animation.
  const host = $(id);
  for (const child of [...host.children]) {
    if (!child.classList.contains('speech')) child.remove();
  }
  host.prepend(img,info);
  if (isMomo && !setup && !archive && !view.result && view.ply === view.history.length) attachSpeech($(id));
  addClock(host,side,game,setup);
}

function history() {
  const list = $('history');
  list.replaceChildren();
  let row, selected;
  view.history.forEach(({number,side,san},i) => {
    if (!row || side === 'white') {
      row = el('div');
      row.append(el('span',number + '.'));
      if (side === 'black') row.append(el('span'));
      list.append(row);
    }
    const move = button(san,() => seek(i+1));
    if (view.ply === i+1) {
      selected = move;
      move.classList.add('current');
    }
    row.append(move);
  });
  if (!row) list.append(el('p','Noch keine Züge'));
  if (selected) list.scrollTop = selected.offsetTop - list.offsetTop - list.clientHeight / 2;
  for (const id of ['left','first']) $(id).disabled = busy || !view.ply;
  for (const id of ['right','last']) $(id).disabled = busy || view.ply === view.history.length;
}

function render(animate=false) {
  $('setup').hidden = !setup;
  $('match').hidden = setup;
  const thinking = view.live && view.turn !== view.color;
  const enabled = view.live && !archive && !thinking && !setup && !busy;
  board.draw(view,flipped,enabled,animate);
  player('top',flipped ? 'white':'black');
  player('bottom',flipped ? 'black':'white');
  if (!setup) paintClock(view.clock);
  $('home').classList.toggle('active',!archive);
  $('archive').classList.toggle('active',archive);
  for (const id of ['home','archive','profiles','new','restart','start','cancel','back','flip','help'])
    $(id).disabled = busy;
  if (setup) {
    $('momoOptions').hidden = !personal;
    for (const id of ['preset','minutes','increment','momoDifficulty','speechMode']) $(id).disabled = busy;
    $('levels').hidden = $('novaCard').hidden = personal;
    $('momoCard').hidden = !personal;
    $('chooseMomo').disabled = busy || !momo.available;
    $('chooseNova').disabled = $('momoProfile').disabled = busy;
    $('chooseMomo').setAttribute('aria-pressed',String(personal));
    $('chooseNova').setAttribute('aria-pressed',String(!personal));
    for (const node of document.querySelectorAll('fieldset button')) {
      node.setAttribute('aria-pressed', String(node.dataset.color === color || node.dataset.level === level));
      node.disabled = busy;
    }
    $('cancel').hidden = !current.id;
    return;
  }
  $('title').textContent = archive ? 'Partie ansehen' : view.level === 'momo' ? 'Gegen Momo' : 'Gegen Computer';
  $('liveMomo').hidden = view.level !== 'momo' || archive;
  $('liveMomo').textContent = view.level === 'momo' ?
    $('momoDifficulty').options[view.momoDifficulty-1].textContent+' · Sprüche ⚙' : '';
  $('download').href = '/api/' + matchPath(view) + '/pgn';
  const past = view.ply !== view.history.length;
  const status = past ? 'Stellung ' + view.ply + ' von ' + view.history.length :
    view.result ? view.result + ' · ' + view.reason :
    thinking ? (view.level === 'momo' ? 'Momo überlegt …' : 'Nova denkt nach …') :
    busy ? 'Zug wird geprüft …' : 'Du bist am Zug';
  $('status').textContent = status + (view.check && !view.result ? ' · Schach' : '');
  $('status').classList.toggle('thinking',thinking);
  $('actions').hidden = archive || !!view.result;
  $('undo').disabled = !enabled || !view.canUndo;
  $('resign').disabled = !enabled;
  $('claim').hidden = !enabled || !view.canClaim;
  $('restart').hidden = archive;
  $('new').hidden = archive;
  $('back').hidden = !archive;
  history();
}

// Serialize navigation and mutations, including the follow-up AI request.
async function run(fn) {
  if (busy) return;
  busy = true;
  if (view) render();
  try {
    await fn();
  } catch (error) {
    try {
      load(await api('current'));
    } catch {
      notify('Lokaler Server nicht erreichbar. Bitte Verbindung prüfen.');
      return;
    }
    if (current.result && current.reason.startsWith('Zeitüberschreitung')) finish();
    else if (current.live && current.turn !== current.color)
      dialog('Computerzug ausstehend',el('p',error.message),button('Erneut versuchen',()=>{close(); sync();}));
    else notify(error.message);
  } finally {
    busy = false;
    if (view) render();
  }
}

function load(game) {
  if (current?.id !== game.id) resetSpeech(game);
  else silence();
  current = view = game;
  setup = !game.id;
  archive = false;
  flipped = game.color === 'black';
  personal = game.level === 'momo';
  if (!personal) level = game.level;
  color = game.color;
}

function finish() {
  const won = current.result === (current.color === 'white' ? '1-0' : '0-1');
  const name = current.level === 'momo' ? 'Momo' : 'Nova';
  const title = current.result === '1/2-1/2' ? 'Remis' : won ? 'Du hast gewonnen!' : name+' gewinnt';
  dialog(title,el('p',current.result + ' · ' + current.reason),
    button('Neue Partie',()=>{close(); configure();},'primary'),button('Brett ansehen',close));
  const resultId = current.id + '/' + current.version;
  if (sessionStorage.getItem('lastResult') !== resultId) {
    speak(null,current,'finish');
    sessionStorage.setItem('lastResult',resultId);
  }
}

function moved(before, animate) {
  const changed = current.ply === before.ply+1;
  if (!changed) return;
  tick(Boolean(current.history.at(-1).captured));
  render(animate);
  if (!current.result) speak(before,current,'move');
}

async function reply() {
  if (current.live && current.turn !== current.color) {
    const before = current;
    // Timed games start calculating immediately, in parallel with the animation.
    if (!before.clock) await new Promise(resolve => setTimeout(resolve,300));
    current = view = await api(matchPath(before) + '/ai',{version:before.version});
    if (current.fallback) notify('Rechenbudget erschöpft · legaler Ersatzzug');
    moved(before,true);
    if (!current.clock) await new Promise(resolve => setTimeout(resolve,190));
  }
  if (current.result) finish();
}

function sync() {
  run(async () => {
    await loadMomo();
    load(await api('current'));
    render();
    if (!current.result) await reply();
    else if (current.reason.startsWith('Zeitüberschreitung') &&
             sessionStorage.getItem('lastResult') !== current.id+'/'+current.version) finish();
  });
}

function change(action,data={},animate=false) {
  run(async () => {
    const before = current;
    current = view = await api(matchPath(before) + '/' + action,{version:before.version,...data});
    if (action === 'move') moved(before,animate);
    if (action === 'undo') silence();
    await reply();
  });
}

function start(side,difficulty,restart=false) {
  run(async () => {
    const settings = restart ? {
      timeControl:current.clock && {seconds:current.clock.seconds,increment:current.clock.increment},
      momoDifficulty:current.momoDifficulty || 2
    } : options();
    const game = await api('games',{id:current.id,version:current.version,color:side,level:difficulty,...settings});
    if (!restart) saveOptions();
    load(game);
    render();
    if ($('table').getBoundingClientRect().top < 0) $('table').scrollIntoView({block:'start'});
    speak(null,current,'start');
    await reply();
  });
}

function configure() {
  run(async () => {
    silence();
    await loadMomo();
    view = current.id ? await api(matchPath(current) + '?ply=0') : current;
    setup = true;
    archive = false;
    flipped = color === 'black';
  });
}

function seek(ply) {
  run(async () => {
    silence();
    const game = await api(matchPath(view) + '?ply=' + ply);
    if (!archive && game.version !== current.version) throw Error('Die Partie wurde geändert.');
    view = game;
    if (!archive && game.ply === game.history.length) current = game;
  });
}

$('archive').onclick = () => run(async () => {
  silence();
  const games = await api('games');
  const entries = games.map(g => {
    const entry = button(g.white + ' – ' + g.black,() => {
      close();
      run(async () => {
        view = await api(matchPath(g));
        flipped = view.color === 'black';
        archive = true;
        setup = false;
      });
    },'entry');
    entry.append(el('small',[g.result,g.reason,g.profile,g.created.slice(0,10)].filter(Boolean).join(' · ')));
    return entry;
  });
  dialog('Gespeicherte Partien',...(entries.length ? entries : [el('p','Hier erscheinen beendete und importierte Partien.')]));
});

$('cancel').onclick = $('home').onclick = $('back').onclick = sync;
$('new').onclick = configure;
$('restart').onclick = () => confirmAction('Neu starten','Die aktuelle Stellung wird durch eine neue Partie mit denselben Einstellungen ersetzt.',()=>start(current.color,current.level,true));
$('start').onclick = () => {
  if ($('preset').value === 'custom' && (!$('minutes').reportValidity() || !$('increment').reportValidity())) return;
  const difficulty = personal ? 'momo' : level;
  if (current.live && current.history.length)
    confirmAction('Partie starten','Die laufende Partie wird verworfen.',()=>start(color,difficulty));
  else start(color,difficulty);
};
$('chooseMomo').onclick = () => {personal=true; render();};
$('chooseNova').onclick = () => {personal=false; render();};
$('liveMomo').onclick = momoProfile;
restoreOptions();
for (const id of ['preset','momoDifficulty','minutes','increment']) {
  $(id).oninput = () => {optionsChanged(); if (view && setup) render();};
}
$('flip').onclick = () => {flipped = !flipped; render();};
$('undo').onclick = () => change('undo');
$('resign').onclick = () => confirmAction('Aufgeben','Die Partie zählt als Niederlage.',()=>change('resign'));
$('claim').onclick = () => change('claim');
$('first').onclick = () => seek(0);
$('left').onclick = () => seek(view.ply-1);
$('right').onclick = () => seek(view.ply+1);
$('last').onclick = () => seek(view.history.length);
for (const node of document.querySelectorAll('[data-level]'))
  node.onclick = () => {level=node.dataset.level; render();};
for (const node of document.querySelectorAll('[data-color]'))
  node.onclick = () => {color=node.dataset.color; flipped=color==='black'; render();};
// Exactly one ticker for the document. Never change a position based on a client timer.
let polling = false, nextPoll = 0, retryAt = 0;
async function updateClock() {
  const game = current;
  const timer = game?.clock;
  if (!timer?.running) return;
  if (!archive && !setup) paintClock(timer);
  const left = remaining(timer,timer.running);
  if (!archive && !setup && game === view && left > 0 && left < 10000)
    speak(game,game,'time');
  if (busy || polling || Date.now() < retryAt || (left && Date.now() < nextPoll)) return;
  polling = true;
  nextPoll = Date.now()+5000;
  try {
    const state = await api('clock');
    if (busy || game !== current) return;
    if (state.id === game.id && state.version === game.version) {
      game.clock = state.clock;
      return;
    }
    await run(async () => {
      const fresh = await api('current');
      if (archive || setup) {
        current = fresh;
        return;
      }
      close();
      load(fresh);
      if (fresh.result) finish();
      else if (fresh.id) await reply();
    });
  } catch {
    retryAt = Date.now()+1500;
  } finally { polling = false; }
}
setInterval(updateClock,80);
document.addEventListener('visibilitychange',()=>{nextPoll=0;});
sync();
