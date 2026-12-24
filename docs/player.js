export const $ = id => document.getElementById(id)
export const $$ = selector => Array.from(document.querySelectorAll(selector))
export const icon = name => '<svg aria-hidden="true"><use href="#'+name+'"/></svg>'
export const clamp = (n,lo,hi) => Math.min(hi,Math.max(lo,n))
export const format = sec => {
  sec=Math.max(0,Math.floor(sec||0))
  return String(Math.floor(sec/60)).padStart(2,'0')+':'+String(sec%60).padStart(2,'0')
}
const media=['deckAudio','bedAudio','preview','srcAudio','sampleAudio'].map($)
let toastTimer
export function notice(message,error=false){
  const t=$('toast')
  clearTimeout(toastTimer)
  t.textContent=message
  t.classList.toggle('error',error)
  t.hidden=false
  toastTimer=setTimeout(()=>t.hidden=true, error?5600:3100)
}
export function fillRange(el){
  const pct=100*(Number(el.value)-Number(el.min))/(Number(el.max)-Number(el.min))
  el.style.setProperty('--pos',pct+'%')
}
export function stopAll(except){
  media.forEach(a=>{if(a!==except)a.pause()})
}
export async function play(a){
  stopAll(a)
  try{await a.play()}
  catch(e){
    if(e.name!=='AbortError')notice('播放失败，请检查网络或音频格式。',true)
  }
}
export function setButton(b,isPlaying,label){
  if(!b)return
  b.innerHTML=icon(isPlaying?'pause':'play')
  b.classList.toggle('playing',isPlaying)
  b.setAttribute('aria-label',(isPlaying?'暂停':'播放')+label)
}
export function release(a){
  a.pause()
  if(a.src?.startsWith('blob:'))URL.revokeObjectURL(a.src)
  a.removeAttribute('src')
  a.load()
}
function volume(){
  const v=Number($('volume').value)/100
  media.forEach(m=>m.volume=v)
  document.querySelector('[for=volume]').textContent=Math.round(v*100)+'%'
  fillRange($('volume'))
}
$('volume').addEventListener('input',volume)
volume()
media.forEach(a=>{
  a.addEventListener('play',()=>stopAll(a))
  a.addEventListener('error',()=>{if(a.getAttribute('src'))notice('音频加载失败，请检查连接后重试。',true)})
})

export function draw(canvas,points,color,progress=0,base='#50565f',density=3) {
  if(!canvas||!points?.length)return
  const box=canvas.getBoundingClientRect()
  if(!box.width||!box.height)return
  const width=Math.round(box.width),height=Math.round(box.height)
  const scale=Math.min(2,window.devicePixelRatio||1)
  const ctx=canvas.getContext('2d')
  if(canvas.width!==Math.floor(width*scale)||canvas.height!==Math.floor(height*scale)){
    canvas.width=Math.floor(width*scale);canvas.height=Math.floor(height*scale)
  }
  ctx.setTransform(scale,0,0,scale,0,0)
  ctx.clearRect(0,0,width,height)
  const n=Math.max(1,Math.floor(width/density)),step=width/n
  for(let i=0;i<n;i++) {
    const s=Math.floor(i*points.length/n),e=Math.min(points.length,Math.ceil((i+1)*points.length/n))
    let peak=0,mean=0
    for(let k=s;k<e;k++){peak=Math.max(peak,points[k]);mean+=points[k]}
    mean/=Math.max(1,e-s)
    const bar=Math.max(2,Math.round((height-3)*(.54*peak+.46*mean)/100))
    const x=Math.floor(i*step)
    ctx.fillStyle=i/n<progress ? color : base
    ctx.fillRect(x,Math.round((height-bar)*.5),Math.max(1,Math.floor((i+1)*step)-x-1),bar)
  }
}

export function ratioAt(e){
  const r=e.currentTarget.getBoundingClientRect()
  return clamp((e.clientX-r.left)/Math.max(1,r.width),0,1)
}
export function seekKeys(el,get,set){
  el.addEventListener('keydown',e=>{
    const step=e.shiftKey?.1:.018
    const v={ArrowLeft:get()-step,ArrowRight:get()+step,Home:0,End:.999}[e.key]
    if(v!=null){e.preventDefault();set(clamp(v,0,.999))}
  })
}
export function download(blob,filename){
  const a=document.createElement('a')
  const url=URL.createObjectURL(blob)
  a.href=url
  a.download=filename
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(()=>URL.revokeObjectURL(url),60000)
}
export async function fetchOk(url,opts){
  const response=await fetch(url,opts)
  if(!response.ok)throw Error('无法载入 '+url+'（'+response.status+'）')
  return response
}
export function decks(tracks,choose) {
  const a=$('deckAudio')
  let current=null
  function seek(t,sec) {
    if(current!==t){
      a.pause()
      current=t
      a.src=t.url
    }
    if(sec!=null) a.currentTime=clamp(sec,0,t.stats.seconds-.02)
    choose(t)
    play(a)
    repaint()
  }
  function toggle(t){
    if(current===t&&!a.paused)a.pause()
    else seek(t,current===t&&!a.ended?null:0)
  }
  function paint(t) {
    const panel=$('deck-'+t.id), wave=panel.querySelector('.wave')
    const sec=current===t?a.currentTime:0
    const ratio=clamp(sec/t.stats.seconds,0,1)
    const active=panel.classList.contains('active')
    wave.style.setProperty('--cursor',(ratio*100)+'%')
    wave.style.setProperty('--vis',ratio>0?'1':'0')
    wave.setAttribute('aria-valuenow',sec.toFixed(1))
    wave.setAttribute('aria-valuetext',format(sec))
    panel.querySelector('.clock b').textContent=format(sec)
    draw(wave.querySelector('canvas'),t.wave,'#bdfa54',ratio,active?'#90989e':'#747d85')
  }
  function repaint(){
    for(const t of tracks) {
      const panel=$('deck-'+t.id)
      const on=current===t&&!a.paused
      setButton(panel.querySelector('.play'),on,t.title)
      panel.querySelector('.cover').setAttribute('aria-label',(on?'暂停':'播放')+t.title)
      paint(t)
    }
  }
  const families=[...new Set(tracks.map(t=>t.family))]
  // Keep the same section and beat offset when auditioning another arrangement.
  function swap(t,next) {
    if(current===t&&t!==next&&!a.paused) {
      const mark=t.markers.filter(m=>m.sec<=a.currentTime&&next.markers.some(n=>n.label===m.label)).at(-1)
      const start=next.markers.find(n=>n.label===mark.label).sec
      const end=next.markers.find(n=>n.sec>start)?.sec??next.stats.seconds
      const offset=(a.currentTime-mark.sec)*t.bpm/next.bpm
      seek(next,start+(offset%(end-start)))
    } else choose(next)
    $('deck-'+next.id).querySelector('[data-version="'+next.id+'"]').focus({preventScroll:true})
  }
  for(const t of tracks.slice().sort((a,b)=>families.indexOf(a.family)-families.indexOf(b.family))){
    const i=families.indexOf(t.family)
    const versions=tracks.filter(v=>v.family===t.family)
    const panel=document.createElement('article')
    panel.className='deck'
    panel.hidden=t!==versions[0]
    panel.id='deck-'+t.id
    panel.style.setProperty('--tint',t.color)
    const cues=t.markers.filter(m=>m.label.startsWith('Drop'))
    const release='https://github.com/Yinita/phasecrate/releases/download/kit-01/'
    panel.innerHTML='<div class="deck-top">'+
      '<button class="cover"><img src="'+t.art+'" width="640" height="640" alt="'+t.title+' / '+t.name+'"></button>'+
      '<div class="deck-info"><div class="row-line"><span class="deck-id">0'+(i+1)+' / '+t.title.toUpperCase()+'</span><button class="choose" aria-pressed="false">选用</button></div>'+
      '<button class="track-title" aria-label="选择 '+t.genre+'">'+t.genre.toUpperCase()+'</button>'+
      '<div class="meta"><span>'+t.bpm+' BPM</span><i></i><span>'+format(t.stats.seconds)+'</span><i></i><span class="orig">原创伴奏</span></div>'+
      '<div class="action-line"><button class="play" aria-label="播放 '+t.title+'">'+icon('play')+'</button>'+
      cues.map(m=>'<button class="drop" title="从 '+format(m.sec-240/t.bpm)+' 开始试听">'+icon('skip')+m.label+'</button>').join('')+'</div></div></div>'+
      '<div role="slider" tabindex="0" class="wave" aria-label="'+t.title+' 播放进度" aria-valuemin="0" aria-valuemax="'+t.stats.seconds+'" aria-valuenow="0"><canvas></canvas>'+
      cues.map(m=>'<i class="flag" style="left:'+100*m.sec/t.stats.seconds+'%"></i>').join('')+'</div>'+
      '<div class="deck-footer"><span class="clock"><b>00:00</b> / '+format(t.stats.seconds)+'</span>'+
      '<div class="versions" role="group" aria-label="'+t.genre+' 伴奏版本">'+
      versions.map(v=>'<button data-version="'+v.id+'" aria-label="'+v.version+' 版 '+v.title+' '+v.bpm+' BPM" aria-pressed="'+(t===v)+'" title="'+v.title+' · '+v.bpm+' BPM · '+v.description+'">'+v.version+'</button>').join('')+'</div>'+
      '<div class="links"><a href="'+t.url+'" download="'+t.title+'.mp3" aria-label="下载 '+t.title+' MP3">'+icon('download')+'MP3</a>'+
      '<a href="'+release+t.id+'.wav" aria-label="下载 '+t.title+' WAV">'+icon('download')+'WAV</a></div></div>'
    $('decks').append(panel)
    panel.querySelectorAll('[data-version]').forEach((button,n)=>button.onclick=()=>swap(t,versions[n]))
    const wave=panel.querySelector('.wave')
    panel.addEventListener('click',e=>{
      if(e.target.closest('a,.wave,.play,.cover,.drop,.versions'))return
      if(t!==current) a.pause()
      choose(t)
    })
    panel.querySelector('.play').onclick=panel.querySelector('.cover').onclick=()=>toggle(t)
    panel.querySelectorAll('.drop').forEach((button,i)=>button.onclick=()=>seek(t,cues[i].sec-240/t.bpm))
    wave.addEventListener('click',e=>seek(t,ratioAt(e)*t.stats.seconds))
    seekKeys(wave,()=>current===t?a.currentTime/t.stats.seconds:0,v=>seek(t,v*t.stats.seconds))
  }
  a.ontimeupdate=()=>{if(current)paint(current)}
  a.onplay=a.onpause=a.onended=repaint
  return {repaint,toggle,select(t){
    for(const row of tracks){
      const p=$('deck-'+row.id)
      if(t&&row.family===t.family)p.hidden=row!==t
      p.classList.toggle('active',row===t)
      const b=p.querySelector('.choose')
      b.setAttribute('aria-pressed',String(row===t))
      b.innerHTML=row===t?icon('check')+'已选用':'选用'+icon('plus')
    }
    if(t!==current)a.pause()
    repaint()
  }}
}
