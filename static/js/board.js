export function pieceImage(piece) {
  const img = new Image();
  img.src = '/static/pieces/' + (piece === piece.toUpperCase() ? 'w' : 'b') + piece.toLowerCase() + '.svg';
  img.draggable = false;
  img.alt = '';
  return img;
}

const names = {p:'Bauer', n:'Springer', b:'Läufer', r:'Turm', q:'Dame', k:'König'};

export class Board {
  constructor(node, onMove, promote) {
    this.node = node;
    this.onMove = onMove;
    this.promote = promote;
    node.onpointerdown = e => this.down(e);
    node.onpointermove = e => this.drag(e);
    node.onpointerup = e => this.up(e);
    node.onpointercancel = () => this.reset();
    node.onclick = e => {
      if (e.detail === 0 && this.enabled) this.choose(e.target.closest('button')?.dataset.square);
    };
  }

  reset() {
    this.pointer = null;
    this.ghost?.remove();
    this.ghost = null;
    if (this.source) this.source.style.visibility = '';
    this.source = null;
  }

  draw(game, flipped, enabled, animate) {
    this.reset();
    this.selected = null;
    this.enabled = enabled;
    this.moves = enabled ? game.legal : [];
    const squares = {};
    const last = game.history[game.ply - 1]?.uci;
    const fragment = document.createDocumentFragment();
    for (let i = 0; i < 64; i++) {
      const row = Math.floor(i / 8), col = i % 8;
      const file = 'abcdefgh'[flipped ? 7 - col : col];
      const rank = String(flipped ? row + 1 : 8 - row);
      const key = file + rank, piece = game.pieces[key];
      const button = squares[key] = document.createElement('button');
      button.dataset.square = key;
      button.className = 'square' + ((row + col) % 2 ? ' dark' : '');
      button.setAttribute('aria-label', key + (piece ? ' ' + names[piece.toLowerCase()] : ''));
      if (last && [last.slice(0,2),last.slice(2,4)].includes(key)) button.classList.add('last');
      if (game.check === key) button.classList.add('check');
      if (!col) button.innerHTML = '<i class="rank">' + rank + '</i>';
      if (row === 7) button.insertAdjacentHTML('beforeend', '<i class="file">' + file + '</i>');
      if (piece) button.append(pieceImage(piece));
      if (this.moves.some(m => m.uci.startsWith(key))) button.dataset.movable = '';
      fragment.append(button);
    }
    this.squares = squares;
    this.node.replaceChildren(fragment);
    if (animate && last && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      const from = squares[last.slice(0,2)], to = squares[last.slice(2,4)];
      const img = to.querySelector('img');
      img.style.zIndex = 3;
      img.animate([{transform:'translate(' + (from.offsetLeft-to.offsetLeft) + 'px,' +
        (from.offsetTop-to.offsetTop) + 'px)'},{transform:'none'}],{duration:180,easing:'ease-out'});
    }
  }

  select(key) {
    this.selected = key;
    for (const [id, button] of Object.entries(this.squares)) {
      button.classList.toggle('selected', key === id);
      button.classList.remove('target','capture');
    }
    for (const move of this.moves) {
      if (key && move.uci.startsWith(key))
        this.squares[move.uci.slice(2,4)].classList.add(move.capture ? 'capture' : 'target');
    }
  }

  choose(key, dragged = false) {
    const choices = this.moves.filter(m => this.selected && m.uci.slice(0,4) === this.selected + key);
    if (choices.length) {
      this.select(null);
      if (choices.length > 1) this.promote(choices, this.onMove);
      else this.onMove(choices[0].uci, dragged);
    } else {
      this.select(this.selected !== key && this.squares[key]?.hasAttribute('data-movable') ? key : null);
    }
  }

  down(e) {
    if (!this.enabled || e.button !== 0 || !e.isPrimary || this.pointer) return;
    const button = e.target.closest('button');
    if (!button) return;
    const key = button.dataset.square;
    if (!button.hasAttribute('data-movable')) {
      this.choose(key);
      return;
    }
    this.pointer = {key, id:e.pointerId, x:e.clientX, y:e.clientY, toggle:key === this.selected};
    this.node.setPointerCapture(e.pointerId);
    this.select(key);
    e.preventDefault();
  }

  drag(e) {
    const p = this.pointer;
    if (!p || e.pointerId !== p.id) return;
    if (!this.ghost) {
      if (Math.hypot(e.clientX-p.x,e.clientY-p.y) < 5) return;
      this.source = this.squares[p.key].querySelector('img');
      this.ghost = this.source.cloneNode();
      this.ghost.id = 'ghost';
      this.ghost.style.width = this.node.clientWidth / 8 + 'px';
      this.source.style.visibility = 'hidden';
      document.body.append(this.ghost);
    }
    this.ghost.style.left = e.clientX + 'px';
    this.ghost.style.top = e.clientY + 'px';
  }

  up(e) {
    const p = this.pointer;
    if (!p || e.pointerId !== p.id) return;
    const dragged = !!this.ghost;
    this.reset();
    if (dragged) this.choose(document.elementFromPoint(e.clientX,e.clientY)?.closest('.square')?.dataset.square, true);
    else if (p.toggle) this.select(null);
  }
}
