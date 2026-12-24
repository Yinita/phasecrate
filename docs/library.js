import {$,$$,icon,notice,play,draw,setButton,ratioAt} from './player.js'
export const categoryNames={
  'Kick':'底鼓','Snare':'军鼓','Clap':'拍手','Hat':'镲片','Perc':'打击乐','Metal':'金属',
  'Bass':'贝斯','Synth':'合成器','Vox':'人声口白','FX':'过渡音效','Glitch':'故障音',
  'Drum Loop':'鼓组循环','Mix Loop':'乐段循环'
}
const edits={Source:'原始',Drive:'失真',Down:'降调',Tight:'短尾',Reverse:'反转'}
const categories=Object.keys(categoryNames)
const PAGE=24
const assetLabel=s=>s.bpm ? s.bpm+' BPM · '+s.bars+' 小节' : categoryNames[s.category]+' · '+s.tone
const timeLabel=s=>s.length>=1?s.length.toFixed(2)+' s':Math.round(s.length*1000)+' ms'
const tagColor=s=>s.style==='Big Room'?'#84aaff':s.style==='Hard Techno'?'#ff704e':'#a3acb6'

export function buildLibrary(items,load){
  const favorites=new Set()
  const byId=new Map(items.map(s=>[s.id,s]))
  try{for(const k of JSON.parse(localStorage.getItem('phasecrate.favorites')||'[]'))if(byId.has(k))favorites.add(k)}catch{}
  let active='',page=0,onlyStars=false,view=[],current=null,loop=false
  const a=$('sampleAudio')
  const chars=s=>s.toLowerCase().replace(/\s+/g,'')
  const lookup=new Map(items.map(s=>[s.id,chars([s.name,s.category,categoryNames[s.category],s.pack,s.style,
    s.bpm||'',s.tone,edits[s.edit],s.edit,s.id,s.type,s.category==='Bass'?'低音':'',s.category==='Vox'?'干声':'',
    s.category==='Hat'?'踩镲':'',s.category==='FX'?'特效':''].join(' '))]))
  function playItem(s,at) {
    if(current===s && !a.paused && at==null){a.pause();return}
    if(current!==s||!a.src){a.pause();a.src=s.file;current=s}
    a.loop=loop
    if(at!=null)a.currentTime=Math.min(at*s.length,s.length-.001)
    else if(a.ended||s.length<=1.4)a.currentTime=0
    play(a)
    refresh()
  }
  function paint(row) {
    const s=byId.get(row.dataset.sample)
    const canvas=row.querySelector('canvas')
    const active=s===current
    const isPick=row.classList.contains('pick')
    draw(canvas,s.wave,'#c1ff55',active?a.currentTime/s.length:0,isPick?tagColor(s):'#68717b',3)
    row.classList.toggle('live',active&&!a.paused)
    setButton(row.querySelector('.mini'),active&&!a.paused,s.name)
  }
  const refresh=()=>$$('[data-sample]').forEach(paint)
  a.ontimeupdate=()=>{if(current)$$('[data-sample="'+current.id+'"]').forEach(paint)}
  a.onpause=a.onplay=a.onended=refresh
  function favorite(s){
    if(favorites.has(s.id))favorites.delete(s.id)
    else favorites.add(s.id)
    try{localStorage.setItem('phasecrate.favorites',JSON.stringify([...favorites]))}catch{notice('浏览器禁用了收藏持久化。',true)}
    $('starCount').textContent=favorites.size
    if(onlyStars){
      if(a.src&&!a.paused&&current===s)a.pause()
      filter(false)
    }else {
      const b=document.querySelector('[data-sample="'+s.id+'"] .fav')
      b.setAttribute('aria-pressed',String(favorites.has(s.id)))
      b.setAttribute('aria-label',(favorites.has(s.id)?'取消收藏 ':'收藏 ')+s.name)
    }
  }
  function sampleRow(s,isPick=false){
    const row=document.createElement('div')
    row.className=isPick?'pick':'tr'
    row.dataset.sample=s.id
    const fileName=[s.name, s.edit, s.bpm?s.bpm+'bpm':''].filter(Boolean).join('-')+'.wav'
    const fav=favorites.has(s.id)
    const add='<button class="icon add" title="带入混音台" aria-label="使用 '+s.name+'">'+icon('plus')+'</button>'
    const mini='<button class="mini" aria-label="播放 '+s.name+'">'+icon('play')+'</button>'
    const wf='<button class="small-wave" aria-label="从波形位置试听 '+s.name+'"><canvas></canvas></button>'
    if(isPick){
      row.innerHTML=mini+'<div><b>'+s.name+'</b><small>'+assetLabel(s)+'</small></div>'+add+wf
    }else{
      row.innerHTML=mini+'<button class="item-name" title="'+s.name+'">'+s.name+'<small>'+assetLabel(s)+
        '<span class="mobile-meta"> · '+edits[s.edit]+' · '+timeLabel(s)+'</span></small></button>'+wf+
        '<span class="edit-label">'+edits[s.edit]+'</span><span class="duration">'+timeLabel(s)+'</span>'+
        '<span><button class="icon fav" aria-label="'+(fav?'取消收藏 ':'收藏 ')+s.name+'" aria-pressed="'+fav+'" title="收藏">'+icon('heart')+
        '</button><a class="icon" title="下载 WAV" aria-label="下载 '+s.name+'" href="'+s.file+'" download="'+fileName+'">'+icon('download')+'</a>'+add+'</span>'
      row.querySelector('.fav').onclick=()=>favorite(s)
      row.querySelector('.item-name').onclick=()=>playItem(s)
    }
    row.querySelector('.mini').onclick=()=>playItem(s)
    row.querySelector('.add').onclick=()=>load(s)
    row.querySelector('.small-wave').onclick=e=>playItem(s,e.detail?ratioAt(e):0)
    return row
  }
  function picks(ident){
    const preferred=['prism','halo'].includes(ident)?['Glass · Bounce','Close Your Eyes','Fire 01','Silver 01']:
                                    ['Steel · Furnace','Into The Dark','Crush 01','Gravity 01']
    const selected=preferred.map(title=>items.find(s=>s.name===title&&s.edit==='Source')).filter(Boolean)
    for(const genre of ['Kick','Vox','FX','Clap','Synth','Bass']){
      if(selected.length>=4)break
      if(!selected.some(x=>x.category===genre))selected.push(items.find(x=>x.category===genre))
    }
    $('picks').replaceChildren(...selected.map(s=>sampleRow(s,true)))
    refresh()
  }
  function categoryBar(){
    $('cats').replaceChildren(...['',...categories].map(cat=>{
      const b=document.createElement('button')
      const count=cat?items.filter(x=>x.category===cat).length:items.length
      b.innerHTML=(cat?categoryNames[cat]:'全部采样')+' <span>'+count.toLocaleString('en-US')+'</span>'
      b.dataset.name=cat
      b.setAttribute('aria-pressed',cat===active)
      b.onclick=()=>{
        active=cat
        for(const x of $$('#cats button'))x.setAttribute('aria-pressed',String(x===b))
        b.scrollIntoView({block:'nearest',inline:'nearest'})
        filter()
      }
      return b
    }))
  }
  function render(){
    const pages=Math.max(1,Math.ceil(view.length/PAGE))
    page=Math.min(pages-1,Math.max(0,page))
    $('rows').replaceChildren(...view.slice(page*PAGE,(page+1)*PAGE).map(s=>sampleRow(s)))
    $('matches').textContent=view.length.toLocaleString('en-US')+' 个结果'
    $('pages').hidden=pages<=1
    $('pages').innerHTML='<button id="prev" '+(page===0?'disabled':'')+'>上一页</button><span>'+
                         (page+1)+' / '+pages+'</span><button id="next" '+(page===pages-1?'disabled':'')+'>下一页</button>'
    $('prev').onclick=()=>move(-1)
    $('next').onclick=()=>move(1)
    $('random').disabled=!view.length
    if(!view.length){
      $('rows').innerHTML='<div class="empty"><p>'+(onlyStars&&!favorites.size?'点击爱心收藏喜欢的采样。':'没有符合条件的采样。')+
        '</p><button class="plain" id="resetFilter">查看全部采样</button></div>'
      $('resetFilter').onclick=reset
    }
    refresh()
  }
  function move(i){
    page+=i
    render()
    $('listHead').scrollIntoView({block:'start'})
  }
  // Alternate categories for a representative initial page, retaining every file exactly once.
  const buckets=categories.map(cat=>items.filter(s=>s.category===cat).sort((a,b)=>(b.edit==='Source')-(a.edit==='Source')))
  const ordered=[]
  for(let i=0;i<Math.max(...buckets.map(b=>b.length));i++) for(const bucket of buckets)if(bucket[i])ordered.push(bucket[i])
  function filter(reset=true){
    const query=$('query').value.trim().toLowerCase().split(/\s+/).filter(Boolean)
    const style=$('styleFilter').value,edit=$('editFilter').value,sort=$('sort').value
    view=ordered.filter(s=>(!active||s.category===active)&&(!onlyStars||favorites.has(s.id))&&
      (!edit||s.edit===edit)&&(!style||s.style==='Both'||s.style===style)&&query.every(q=>lookup.get(s.id).includes(q)))
    const cmp={short:(a,b)=>a.length-b.length,long:(a,b)=>b.length-a.length,
               bright:(a,b)=>b.centroid-a.centroid,bass:(a,b)=>a.centroid-b.centroid}[sort]
    if(cmp)view.sort(cmp)
    if(reset)page=0
    render()
  }
  function reset(){
    for(const k of ['query','styleFilter','editFilter','sort'])$(k).value=''
    onlyStars=false;active=''
    $('starred').setAttribute('aria-pressed','false')
    categoryBar();filter()
  }
  function next(delta){
    if(!view.length)return
    const n=view.indexOf(current)
    const at=n<0?page*PAGE:(n+delta+view.length)%view.length
    if(Math.floor(at/PAGE)!==page){page=Math.floor(at/PAGE);render()}
    playItem(view[at],0)
    document.querySelector('#rows [data-sample="'+view[at].id+'"]')?.scrollIntoView({block:'nearest'})
  }
  $('starCount').textContent=favorites.size
  $('starred').onclick=()=>{onlyStars=!onlyStars;$('starred').setAttribute('aria-pressed',String(onlyStars));filter()}
  $('repeat').onclick=()=>{loop=!loop;a.loop=loop;$('repeat').setAttribute('aria-pressed',String(loop))}
  $('random').onclick=()=>{
    if(!view.length)return
    const n=Math.floor(Math.random()*view.length)
    page=Math.floor(n/PAGE);render()
    playItem(view[n],0)
    document.querySelector('#rows [data-sample="'+view[n].id+'"]')?.scrollIntoView({block:'nearest'})
  }
  $('query').oninput=()=>filter()
  for(const key of ['styleFilter','editFilter','sort'])$(key).onchange=()=>filter()
  $$('.count').forEach(el=>el.textContent=items.length.toLocaleString('en-US'))
  const count=items.filter(x=>x.edit==='Source').length
  $('summary').textContent=categories.length+' 类声音　·　'+count+' 个原始切片　·　'+(items.length-count)+
    ' 个处理版　·　'+items.filter(x=>x.type==='Loop').length+' 个循环　/　48 kHz 立体声 WAV'
  categoryBar();filter()
  return {picks,refresh,next,toggle(){if(current)playItem(current);else next(1)}}
}
