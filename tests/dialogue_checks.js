async () => {
  const {Speaker, situation, cadence} = await import('/static/js/dialogue.js');
  const {timeText} = await import('/static/js/clock.js');
  const {momo} = await import('/static/js/momo.js');
  const assert = (ok, info) => {if (!ok) throw Error(info);};
  const game = (ply, side='black', fields={}) => ({
    id:'game',version:ply,ply,color:'white',turn:side==='black'?'white':'black',
    advantage:0,history:ply ? [{side}] : [],...fields
  });
  const classify = (side, move={}, fields={}) => situation(
    game(1,'black',{turn:side}),game(2,side,{history:[{side,...move}],...fields}),'move');
  assert(classify('black',{captured:'P'})==='pawn','pawn');
  assert(classify('white',{captured:'p'})==='pawnLost','pawn lost');
  assert(classify('white',{captured:'n'})==='loss','knight lost');
  assert(classify('black',{captured:'Q'},{check:'e1'})==='capture','valuable > check');
  assert(classify('white',{captured:'q'},{check:'e8'})==='queenLost','queen > check');
  assert(classify('white',{rook:'a1d1'})==='humanCastle','human castle');
  assert(classify('black',{rook:'h8f8'})==='castle','castle');
  assert(classify('black',{}, {check:'e1'})==='check','check');
  assert(classify('white',{}, {check:'e8'})==='checked','checked');
  assert(classify('black',{captured:'R'},{blunder:true})==='blunder','blunder');
  assert(classify('black',{}, {advantage:-5})==='ahead','ahead');
  assert(classify('black',{}, {advantage:5})==='behind','behind');
  assert(classify('white',{}, {result:'0-1'})==='win','win');
  assert(classify('black',{}, {result:'1-0',blunder:true})==='lose','lose');
  assert(classify('black',{}, {result:'1/2-1/2'})==='draw','draw');
  assert(situation(null,game(4),'time')==='humanTime','human time');
  assert(situation(null,game(5,'white'),'time')==='momoTime','momo time');
  const low = {clock:{running:'black',black:5000}};
  assert(classify('white',{captured:'p'},low)==='momoTime','time above pawn');
  assert(classify('white',{rook:'a1d1'},low)==='humanCastle','castle above time');
  assert(classify('white',{captured:'q'},low)==='queenLost','queen above time');
  assert(classify('white',{captured:'p'},{result:'1-0',check:'a1'})==='lose','mate priority');
  assert(timeText(30000)==='0:30' && timeText(9300)==='0:09.3' && timeText(0)==='0:00.0','clock format');

  const speaker = new Speaker(()=>0);
  const next = (ply,time,mode='normal',fields={}) =>
    speaker.consume(game(ply-1,'white'),game(ply,'black',fields),ply ? 'move' : 'start',momo.dialogues,mode,time);
  speaker.reset('game');
  assert(!next(0,0,'off') && !next(0,1000), 'off discards event');
  speaker.reset('game');
  assert(next(0,0)?.type==='start' && !next(0,100), 'start exactly once');
  assert(!next(2,8000) && !next(4,11000), 'not every move');
  assert(next(6,14000)?.type==='normal' && !next(6,30000), 'regular and deduplicated');
  assert(!speaker.consume(null,game(6),'time',momo.dialogues,'normal',30000),'one line per turn');
  assert(!next(12,15000),'cooldown');
  const past = [];
  for (let n=18; n<=90; n+=6) {
    const event=next(n,n*2000);
    assert(event && !past.slice(-5).includes(event.text),'recent five');
    past.push(event.text);
  }
  assert(next(91,180001,'normal',{result:'1-0'})?.type==='lose','result overrides cooldown');
  assert(!next(91,200000,'normal',{result:'1-0'}) && !next(92,230000),'nothing after finish');
  speaker.reset('another');
  assert(!next(93,250000),'no outdated event');
  for (const mode of Object.keys(cadence)) {
    speaker.reset('game');
    const events=[];
    for (let n=0;n<40;n+=2) if(next(n,3000*n,mode)) events.push(n);
    const expected={off:0,rare:4,normal:7,often:10};
    assert(events.length===expected[mode],mode+' cadence '+events.join(','));
  }
  return true;
}
