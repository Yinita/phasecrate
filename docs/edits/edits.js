'use strict';

const $=(selector,parent=document)=>parent.querySelector(selector);
const pageURL='https://yinita.github.io/phasecrate/edits/';
const fmt=t=>{
  const seconds=Math.max(0,Math.floor(t));
  return Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');
};
const sets=new Map([
  ['all','全部'],['piano','纯钢琴'],['hall','人声小品'],['dance','电音样片'],['club','长版混音']
]);
const search=new URLSearchParams(location.search);
const focusMix=search.get('mix')?.toLowerCase();
const chosen=tracks.find(t=>t.bed.toLowerCase()===focusMix);
const focusDrop=Number(search.get('drop'));
const vol=$('#volume');
const players=[];
let active=null,previousVolume=Number(vol.value),continuous=false;
let currentGroup=chosen?.category || (sets.has(search.get('set'))?search.get('set'):'all');

function applyVolume(){
  // Attenuate only. The underlying masters and their dynamics stay intact.
  for(const p of players){
    const trim=$('#balance').checked ? Math.min(0,-15.5-p.version.lufs) : 0;
    p.audio.volume=Number(vol.value)/100*Math.pow(10,trim/20);
    p.audio.muted=Number(vol.value)===0;
  }
  $('#percent').value=vol.value+'%';
  const quiet=Number(vol.value)===0;
  $('#mute use').setAttribute('href',quiet?'#volume-off':'#volume-on');
  $('#mute').setAttribute('aria-label',quiet?'恢复音量':'静音');
}
vol.addEventListener('input',applyVolume);
$('#balance').addEventListener('change',applyVolume);
$('#mute').onclick=()=>{
  if(Number(vol.value)>0){previousVolume=vol.value;vol.value='0'}else vol.value=previousVolume;
  applyVolume();
};
function visible(){return players.filter(p=>!p.el.hidden)}
function setQueue(value){
  continuous=value;
  $('#queue').setAttribute('aria-pressed',String(value));
  $('#queue span').textContent=value?'停止连播':'顺序播放';
}
function advance(item){
  if(!continuous || active!==item)return;
  const nextIndex=item.index+1;
  if(nextIndex<item.pair.length){item.load(nextIndex,0,true);return}
  const list=visible();
  const next=list[list.indexOf(item)+1];
  if(!next){setQueue(false);return}
  next.load(0,0,true);
  if(document.visibilityState==='visible')next.el.scrollIntoView({block:'nearest'});
}
$('#queue').onclick=()=>{
  if(continuous){setQueue(false);active?.audio.pause();return}
  setQueue(true);
  const first=visible()[0];
  first.load(0,0,true);
  first.el.scrollIntoView({block:'nearest'});
};
function group(key,writeURL=false){
  if(writeURL)setQueue(false);
  currentGroup=key;
  for(const p of players){
    const selected=key==='all'||p.version.category===key;
    if(!selected&&!p.audio.paused)p.audio.pause();
    p.el.hidden=!selected;
    if(selected)p.paint();
  }
  if(!active || active.el.hidden || (writeURL && active.audio.paused))active=visible()[0];
  for(const b of $('#sets').children)b.setAttribute('aria-pressed',String(b.dataset.set===key));
  $('#notice').textContent=sets.get(key)+'，共 '+visible().reduce((n,p)=>n+p.pair.length,0)+' 版';
  if(writeURL && /https?:/.test(location.protocol)){
    const u=new URL(location.href);u.hash='';u.search='';
    if(key!=='all')u.searchParams.set('set',key);
    history.replaceState(null,'',u);
  }
}
function marks(x){return [0,...x.drops,x.duration]}
function jumpTime(t,x,y){
  if(t===0)return 0;
  const a=marks(x),b=marks(y);
  const ix=Math.min(2,Math.max(0,a.filter(v=>v<=t+.018).length-1));
  const bars=(t-a[ix])*x.bpm/240;
  if(ix<2 && a[ix+1]-t<=240/x.bpm*2.25)return Math.max(b[ix],b[ix+1]+(t-a[ix+1])*x.bpm/y.bpm);
  return Math.max(b[ix],Math.min(b[ix+1]-.05,b[ix]+bars*240/y.bpm));
}
function creditLines(container,v){
  container.replaceChildren();
  for(const row of v.record){
    const p=document.createElement('p');p.textContent=row;container.append(p);
  }
  const links=document.createElement('p');links.className='sources';
  for(const [label,url] of v.links){
    const a=document.createElement('a');
    a.target='_blank';a.rel='noopener noreferrer';a.href=url;
    a.textContent=label+' ↗';links.append(a);
  }
  container.append(links);
}

function build(pair,num){
  const el=$('#deck').content.firstElementChild.cloneNode(true);
  const find=q=>$(q,el);
  const single=pair.length===1;
  el.className=single?'sample':'club';
  el.dataset.set=pair[0].category;
  $('#decks').append(el);
  const play=find('.play'),canvas=find('canvas'),ctx=canvas.getContext('2d'),seek=find('.seek');
  const audio=new Audio();
  // Defer every media request until a listener selects the cut.
  audio.preload='none';audio.setAttribute('playsinline','');
  let selected=0,version=pair[0],frame=0,pending=null,reset;
  const item={
    el,audio,pair,load,paint,
    get version(){return version},
    get index(){return selected},
    toggle(){if(audio.paused){start()}else{audio.pause()}},
    move(seconds){jump((pending??audio.currentTime)+seconds,!audio.paused)}
  };
  players.push(item);
  find('.cover-num').textContent=String(num).padStart(2,'0');
  find('h2').textContent=pair[0].title;
  find('.artist').textContent=pair[0].artist;
  find('.note').textContent=pair[0].note;
  find('.note').hidden=!pair[0].note;
  find('.switch').hidden=single;
  const share=find('.share');
  share.onclick=async()=>{
    const url=new URL(pageURL);
    url.searchParams.set('mix',version.bed.toLowerCase());
    const message=find('.feedback');
    try{
      await navigator.clipboard.writeText(url.href);
      message.textContent='已复制';
      $('use',share).setAttribute('href','#check');
      clearTimeout(reset);
      reset=setTimeout(()=>{message.textContent='';$('use',share).setAttribute('href','#link')},1800);
    }catch(e){window.prompt('复制此版本的链接',url.href)}
  };
  const switches=single?[]:pair.map((song,i)=>{
    const entry=document.createElement('button');
    entry.type='button';
    const tempo=document.createElement('span');
    tempo.textContent=song.bpm+' BPM';entry.append(song.bed,tempo);
    entry.title=(i?'对照版':'主版')+' · '+song.bed+' · '+song.bpm+' BPM';
    entry.setAttribute('aria-label',entry.title);
    entry.onclick=()=>{
      if(selected===i)return;
      const at=jumpTime(pending??audio.currentTime,version,song);
      load(i,at,!audio.paused);
    };
    find('.switch').append(entry);
    return entry;
  });
  const drops=[...el.querySelectorAll('button[data-drop]')];
  function paint(){
    if(el.hidden)return;
    const t=pending??audio.currentTime??0;
    const width=canvas.clientWidth,height=canvas.clientHeight,ratio=Math.min(3,window.devicePixelRatio||1);
    if(!width || !height)return;
    if(canvas.width!==Math.round(width*ratio)||canvas.height!==Math.round(height*ratio)){
      canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);
    }
    ctx.setTransform(ratio,0,0,ratio,0,0);
    ctx.clearRect(0,0,width,height);
    const count=Math.min(Math.floor(width/3.45),version.peaks.length),current=t/version.duration*width;
    for(let i=0;i<count;i++){
      const j=Math.floor(i/count*version.peaks.length),k=Math.max(j+1,Math.floor((i+1)/count*version.peaks.length));
      const snippet=version.peaks.slice(j,k);
      const lev=snippet.reduce((a,v)=>a+v,0)*.01/snippet.length;
      const x=Math.floor(i*width/count);
      const h=Math.max(2,Math.round((height-15)*Math.pow(lev,single?2.18:3.28)));
      ctx.fillStyle=x<current?'#c1fd54':'#91989e';
      ctx.fillRect(x,Math.floor((height-h)/2),Math.max(1,Math.floor((i+1)*width/count)-x-1.2),h);
    }
    const cue=marks(version);
    for(let i=1;i<=2;i++){
      const x=Math.round(width*cue[i]/version.duration);
      ctx.fillStyle=i===1?'#c1fd54':'#8bd3fc';
      ctx.fillRect(x,4,1.3,height-8);
      ctx.beginPath();ctx.moveTo(x-4,1);ctx.lineTo(x+5,1);ctx.lineTo(x+.7,7);ctx.fill();
      drops[i-1].classList.toggle('on',t>=cue[i]-.01 && t<cue[i+1]);
    }
    if(t>0){ctx.fillStyle='#f5f8f8';ctx.fillRect(Math.floor(current),2,2,height-4)}
    find('.now').textContent=fmt(t);
    seek.value=t;
    seek.setAttribute('aria-valuetext',fmt(t)+' / '+fmt(version.duration));
  }
  function update(){
    const live=!audio.paused&&!audio.ended;
    el.classList.toggle('playing',live);
    $('use',play).setAttribute('href',live?'#pause':'#play');
    play.setAttribute('aria-label',(live?'暂停':'播放')+version.title+' '+version.bed);
    cancelAnimationFrame(frame);paint();
    if(live)frame=requestAnimationFrame(loop);
  }
  function loop(){
    paint();
    if(!audio.paused&&!audio.ended)frame=requestAnimationFrame(loop);
  }
  function warn(){
    find('.error').textContent='音频加载失败，请检查网络后重试。';
    find('.error').hidden=false;
    if(active===item)setQueue(false);
    update();
  }
  function start(){
    for(const p of players)if(p!==item&&!p.audio.paused)p.audio.pause();
    active=item;
    if(audio.error)audio.load();
    find('.error').hidden=true;
    if(audio.ended&&pending===null)audio.currentTime=0;
    $('#notice').textContent='正在播放 '+version.title+' · '+version.bed;
    audio.play().catch(e=>{if(e.name!=='AbortError')warn()});
  }
  function seekTo(position){
    if(audio.readyState>=1){pending=null;audio.currentTime=position}
    else{pending=position;if(position>0)audio.currentTime=position}
  }
  function jump(at,run=true){
    const pos=Math.min(Math.max(at,0),version.duration-.012);
    seekTo(pos);
    if(run)start();else if(players.every(p=>p.audio.paused))active=item;
    paint();
  }
  function load(i,at=0,resume=false){
    audio.pause();find('.error').hidden=true;
    version=pair[i];selected=i;pending=at;
    el.dataset.mix=version.bed.toLowerCase();
    el.setAttribute('aria-label',version.title+' · '+version.bed);
    find('.art').src=version.art;
    find('.art').alt=version.bed+' 封面';
    find('.genre').textContent=version.genre+(version.bpm?'  /  '+version.bpm+' BPM':'');
    find('.total').textContent=fmt(version.duration);
    seek.max=version.duration;
    seek.setAttribute('aria-label',version.title+' '+version.bed+' 进度');
    switches.forEach((s,k)=>s.setAttribute('aria-pressed',String(k===i)));
    drops.forEach((d,k)=>{
      const time=version.drops[k];
      $('time',d).textContent=fmt(time);
      $('span',d).textContent=version.cueLabels[k];
      d.title='从 '+fmt(time)+' 试听';
      d.onclick=()=>jump(time-($('#lead').checked?(version.bpm?480/version.bpm:3):0));
    });
    creditLines(find('.record'),version);
    const source=version.mp3+'?v='+version.ver;
    if(audio.getAttribute('src')!==source){
      audio.preload=at>0?'metadata':'none';
      audio.src=source;
      audio.load();
    }
    seekTo(at);applyVolume();
    if(resume)start();
    else if(players.every(p=>p.audio.paused)&&at>0)active=item;
    update();
  }
  play.onclick=item.toggle;
  find('[data-top]').onclick=()=>jump(0);
  seek.oninput=()=>jump(Number(seek.value),!audio.paused);
  seek.onpointermove=e=>{const b=seek.getBoundingClientRect();seek.title=fmt(version.duration*Math.max(0,Math.min(1,(e.clientX-b.left)/b.width)))};
  audio.onloadedmetadata=()=>{const v=pending;pending=null;if(v!=null&&Math.abs(audio.currentTime-v)>.009)audio.currentTime=v;paint()};
  audio.onplay=audio.onpause=update;
  audio.onseeked=paint;
  audio.onended=()=>{pending=null;audio.currentTime=0;update();advance(item)};
  audio.onerror=warn;
  new ResizeObserver(paint).observe(canvas);
  const index=pair.indexOf(chosen);
  const at=index>=0&&[1,2].includes(focusDrop)?chosen.drops[focusDrop-1]:0;
  load(Math.max(0,index),at);
  if(index>=0){active=item;el.classList.add('linked')}
}
for(const [key,label] of sets){
  const btn=document.createElement('button');
  const n=tracks.filter(t=>key==='all'||t.category===key).length;
  const count=document.createElement('span');count.textContent=n;
  btn.type='button';btn.dataset.set=key;btn.append(label,count);
  btn.onclick=()=>group(key,true);
  $('#sets').append(btn);
}
const singles=tracks.filter(t=>t.category!=='club');
singles.forEach((track,i)=>build([track],i+1));
const club=tracks.filter(t=>t.category==='club');
for(let i=0;i<club.length;i+=2)build(club.slice(i,i+2),i/2+1);
group(currentGroup);
if(chosen)requestAnimationFrame(()=>active.el.scrollIntoView({block:'nearest'}));
applyVolume();setQueue(false);
document.addEventListener('keydown',e=>{
  if(!active||e.ctrlKey||e.metaKey||e.altKey||e.target.matches('input,textarea,select'))return;
  if(e.code==='Space'&&!e.target.matches('button,a,summary')){
    e.preventDefault();if(!e.repeat)active.toggle();
  }
  if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();active.move(e.key==='ArrowLeft'?-5:5)}
});
document.addEventListener('click',e=>{if(e.detail>0&&e.target.closest('button'))e.target.closest('button').blur()});
