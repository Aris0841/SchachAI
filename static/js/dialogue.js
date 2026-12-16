// No timers or DOM here. A single decision per server transition.
export const cadence = {
  off:null,
  rare:   {gap:18000, pairs:[6,9], special:.38},
  normal: {gap:10000, pairs:[3,5], special:.78},
  often:  {gap:6000,  pairs:[2,3], special:.95}
};
export const duration = 5000;

function resultEvent(game) {
  if (game.result === '1/2-1/2') return 'draw';
  return game.result === (game.color === 'white' ? '1-0' : '0-1') ? 'lose' : 'win';
}

function lead(game) {
  return game.advantage * (game.color === 'black' ? 1 : -1);
}

export function situation(before, game, kind, warned=new Set()) {
  if (game.result) return resultEvent(game);
  if (kind === 'start') return 'start';
  if (kind === 'time') return game.turn === game.color ? 'humanTime' : 'momoTime';
  const move = game.history.at(-1);
  if (!move || !before || before.id !== game.id || before.turn !== move.side ||
      game.ply !== before.ply+1 || game.version !== before.version+1) return null;
  const own = move.side !== game.color;
  const captured = move.captured?.toLowerCase();
  if (!own && captured === 'q') return 'queenLost';
  if (own && game.blunder) return 'blunder';
  if (own && captured && captured !== 'p') return 'capture';
  if (game.check) return own ? 'check' : 'checked';
  if (move.rook) return own ? 'castle' : 'humanCastle';
  if (game.clock?.running && game.clock[game.turn] < 10000 && !warned.has(game.turn))
    return game.turn === game.color ? 'humanTime' : 'momoTime';
  if (captured) return own ? 'pawn' : captured === 'p' ? 'pawnLost' : 'loss';
  if (lead(game) >= 4 && lead(before) < 4) return 'ahead';
  if (lead(game) <= -4 && lead(before) > -4) return 'behind';
  if (!own) return null;
  return lead(game) >= 4 ? 'ahead' : lead(game) <= -4 ? 'behind' : 'normal';
}

export class Speaker {
  constructor(rng=Math.random) {
    this.rng = rng;
    this.recent = [];
    this.reset(null);
  }

  reset(id, version=-1) {
    this.id = id;
    this.finished = false;
    this.version = version;
    this.seen = new Set();
    this.spoken = new Set();
    this.lastTime = -Infinity;
    this.lastPly = 0;
    this.nextPairs = null;
    this.lastOrdinary = false;
    this.warned = new Set();
  }

  consume(before, game, kind, lines, mode, now=performance.now()) {
    if (game.id !== this.id || this.finished || game.version < this.version) return;
    const turn = [game.id,game.version,game.ply].join('/');
    const eventId = turn+'/'+kind;
    if (this.seen.has(eventId) || this.spoken.has(turn)) return;
    this.seen.add(eventId);
    this.version = game.version;
    if (game.result) this.finished = true;
    const type = situation(before, game, kind, this.warned);
    const config = cadence[mode];
    if (!type || !config) return;
    const warning = type === 'humanTime' || type === 'momoTime';
    if (warning && this.warned.has(game.turn)) return;
    this.lastPly = Math.min(this.lastPly,game.ply);
    const forced = game.result || type === 'start';
    const ordinary = ['normal','ahead','behind'].includes(type);
    const important = ['queenLost','blunder','capture','check','checked','castle','humanCastle'].includes(type);
    const elapsed = now-this.lastTime;
    const distance = game.ply-this.lastPly;
    if (!forced) {
      // An important event can replace neutral chatter, never another
      // important line from the same quick exchange.
      const canInterrupt = important && this.lastOrdinary && elapsed >= 2500;
      if (!canInterrupt && elapsed < (ordinary ? config.gap : Math.max(duration,config.gap*.6))) return;
      const due = distance >= 2*(this.nextPairs ?? config.pairs[0]);
      if (ordinary && !due) return;
      if (!ordinary && !due && type !== 'queenLost' && this.rng() >= config.special) return;
    }
    const all = (lines[type] || []).filter(t => t !== this.recent.at(-1) &&
      (game.ply <= 20 || !/Eröffnung|Theorie/.test(t)));
    const fresh = all.filter(t => !this.recent.includes(t));
    const pool = fresh.length ? fresh : all;
    if (!pool.length) return;
    const text = pool[Math.floor(this.rng()*pool.length)];
    this.recent = [...this.recent.slice(-4), text];
    if (warning) this.warned.add(game.turn);
    this.spoken.add(turn);
    this.lastTime = now;
    this.lastPly = game.ply;
    this.lastOrdinary = ordinary;
    const [min,max] = config.pairs;
    this.nextPairs = min+Math.floor(this.rng()*(max-min+1));
    return {type,text,eventId};
  }
}
