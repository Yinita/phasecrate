import {$,$$,fetchOk,decks,stopAll,play} from './player.js'
import {buildLibrary} from './library.js'
import {createEditor} from './editor.js'
import {briefBuilder} from './brief.js'

async function init(){
  const [tracks,items]=await Promise.all(['tracks','samples'].map(async n=>(await fetchOk(n+'.json')).json()))
  let active=tracks[0],view='studio'
  function choose(t,force=false){
    const changed=t!==active||force
    if(changed) {
      $('ideaNote').hidden=true
      $('preview').pause()
    }
    active=t
    desk.select(t)
    editor.select(t,force)
    if(changed)library.picks(t.id)
  }
  const desk=decks(tracks,choose)
  const editor=createEditor(items,(key,force)=>choose(tracks.find(t=>t.id===key),force),
    own=>desk.select(own?null:active))
  const library=buildLibrary(items,editor.use)
  briefBuilder(()=>active)
  const title={studio:'混音台',library:'采样库',guide:'使用指南'}
  function paint(){
    library.refresh()
    if(view==='studio'){desk.repaint();editor.drawSource()}
  }
  function route(){
    view=Object.hasOwn(title,location.hash.slice(1))?location.hash.slice(1):'studio'
    document.title=title[view]+' · Phasecrate'
    $$('.view').forEach(el=>el.hidden=el.id!==view)
    $$('[data-tab]').forEach(link=>{
      link.classList.toggle('active',link.dataset.tab===view)
      if(link.dataset.tab===view)link.setAttribute('aria-current','page')
      else link.removeAttribute('aria-current')
    })
    stopAll()
    window.scrollTo(0,0)
    requestAnimationFrame(paint)
  }
  let resize=0
  window.addEventListener('resize',()=>{cancelAnimationFrame(resize);resize=requestAnimationFrame(paint)})
  window.addEventListener('hashchange',route)
  document.addEventListener('keydown',e=>{
    if($('briefDialog').open)return
    if(e.key==='Escape'){stopAll();document.activeElement?.blur();return}
    if(e.metaKey||e.ctrlKey||e.altKey||e.target.matches('input,textarea,select,audio,[role=slider]'))return
    if(e.key==='/'){
      e.preventDefault()
      if(view!=='library')location.hash='library'
      setTimeout(()=>$('query').focus(),60)
    } else if(view==='library'&&['ArrowUp','ArrowDown'].includes(e.key)){
      e.preventDefault();library.next(e.key==='ArrowDown'?1:-1)
    } else if(e.code==='Space'&&!e.target.closest('a,button')&&!e.repeat){
      e.preventDefault()
      const playing=$$('audio').find(a=>!a.paused)
      if(playing)playing.pause()
      else if(view==='library')library.toggle()
      else if(view==='studio'&&!$('result').hidden)play($('preview'))
      else if(view==='studio'&&!editor.toggleBed())desk.toggle(active)
    }
  })
  $('load').hidden=true
  route()
  choose(tracks[0],true)
  const query=new URLSearchParams(location.search)
  const initial=tracks.find(t=>t.id===query.get('track'))
  if(initial){
    const preset=initial.family==='raw'?'foundry':'prism'
    if(query.get('preset')==='1')document.querySelector('[data-preset="'+preset+'"]').click()
    choose(initial)
    if(query.get('preset')==='1'){
      $('ideaText').value+=' · '+initial.version+' 版'
      $('ideaNote').textContent='已选 '+initial.title+' · '+initial.bpm+' BPM。'+initial.description+'。请导入《'+initial.link+'》的干声或片段。'
      $('ideaNote').hidden=false
    }
  }
  document.fonts.ready.then(paint)
}

init().catch(err=>{
  console.error(err)
  $('load').hidden=false
  $('load').textContent=location.protocol==='file:'?'请用 studio.cmd 或本地 HTTP 服务打开工作台。':'载入失败，请刷新重试。'
})
