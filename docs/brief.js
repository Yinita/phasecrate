import {$,fetchOk,notice,stopAll} from './player.js'

const norm=s=>s.toLowerCase().replace(/《[^》]*》/g,'').replace(/[^a-z0-9\u3400-\u9fff]/gu,'')

// Only allowlisted descriptors can leave this builder. Never interpolate a file name
// or free-form text into the output, even when the user pasted a full reference.
function preset(data,active,idea){
  const s=norm(idea)
  let style=null,best=0
  for(const row of data.styles)for(const alias of row.aliases){
    if(s.includes(alias)&&alias.length>best){best=alias.length;style=row}
  }
  const target=/(\d{2,3}(?:\.\d+)?)\s*bpm|bpm\s*(\d{2,3}(?:\.\d+)?)/i.exec(idea)
  const tempo=target?Number(target[1]||target[2]):0
  const dark=/raw|techno|工业|仓库|硬核|大展[宏鸿鴻][图圖]|因果/i.test(idea)
  if(!style){
    const id=s.includes('trance')?'trance':dark?'hard':/盲[选選]/.test(idea)?'big':
      tempo?(tempo>144?'hard':'big'):active.family==='raw'?'hard':'big'
    style=data.styles.find(x=>x.id===id)
  }
  const alt=/b版|版本b|halo|kiln/.test(s)||(!/a版|版本a|prism|foundry/.test(s)&&
    (style.id==='big'?tempo>=130||/钢琴|弦乐|旋律向/.test(s):tempo>=159||/锣|木击|铜鑼/.test(s)))
  const normal=style.id==='big'&&alt?130:style.id==='hard'&&alt?160:style.bpm
  const bpm=tempo>=85&&tempo<=200?tempo:idea.trim()?normal:active.bpm
  const raw=!/清澈|干净|清亮|通透|clean/.test(s)
  const tags=data.moods.filter(m=>m.aliases.some(w=>s.includes(w))&&(raw||m.label!=='Raw')).slice(0,5)
  if(!idea.trim()&&active.family==='raw')tags.push(data.moods.find(m=>m.label==='Raw'))
  return {style,bpm,tags,alt:idea.trim()?alt:active.version==='B'}
}

export function briefBuilder(current){
  let data=null,choice=null
  let selected=new Set()
  const dialog=$('briefDialog')
  function display(){
    const style=data.styles.find(s=>s.id===$('briefStyle').value)
    const bpm=Number($('briefTempo').value)
    const brief=$('briefOutput')
    const valid=$('briefTempo').checkValidity()&&bpm>=85&&bpm<=200
    $('copyBrief').disabled=!valid
    $('briefCount').textContent=selected.size+' / 5'
    const keys=$('palette').querySelectorAll('button')
    for(const [idx,node] of keys.entries()){
      const active=selected.has(data.moods[idx])
      node.setAttribute('aria-pressed',String(active))
      node.disabled=!active&&selected.size>=5
    }
    if(!valid){
      $('briefInfo').textContent='目标速度需要在 85 到 200 BPM 之间。'
      brief.value=''
      $('briefDuration').textContent=''
      return
    }
    const extras=data.moods.filter(tag=>selected.has(tag)).map(m=>m.value)
    const tone=extras.length?extras.join(', ')+'. ':''
    const size=Number($('briefLength').value)
    const longer=(choice.alt&&style===choice.style)||
      (style.id==='big'&&bpm>=130)||(style.id==='hard'&&bpm>=159)
    const total=style.bars+(longer&&['hard','big'].includes(style.id)?8:0)
    const bars=size||Math.min(total,Math.floor(179.95*bpm/240/8)*8)
    const seconds=Math.round(2400*bars/bpm)/10
    const end=size?'Compact audition, immediate rhythmic hook, short build, powerful drop, clean ending. No vocals or crowd.':data.close
    const description='Original instrumental, '+bpm+' BPM locked 4/4. '+style.sound+'. '+tone+end
    brief.value=JSON.stringify({seconds,caption:{description}})
    $('briefDuration').textContent=seconds+' 秒 · '+bars+' 小节'
    $('briefInfo').textContent='仅在本页整理参数，不调用生成服务。'
  }
  $('newBrief').onclick=async()=>{
    stopAll()
    $('newBrief').disabled=true
    try{
      if(!data){
        data=await (await fetchOk('recipes.json')).json()
        for(const st of data.styles)$('briefStyle').add(new Option(st.label,st.id))
        for(const item of data.moods){
          const b=document.createElement('button')
          b.textContent=item.label
          b.onclick=()=>{if(selected.has(item))selected.delete(item);else selected.add(item);display()}
          $('palette').append(b)
        }
      }
      choice=preset(data,current(),$('ideaText').value)
      selected=new Set(choice.tags)
      $('briefStyle').value=choice.style.id
      $('briefTempo').value=choice.bpm
      $('briefLength').value='0'
      display()
      dialog.showModal()
    }catch(err){notice('简报载入失败，请检查连接后重试。',true)}
    finally{$('newBrief').disabled=false}
  }
  $('closeBrief').onclick=()=>dialog.close()
  $('briefStyle').onchange=()=>{
    $('briefTempo').value=data.styles.find(s=>s.id===$('briefStyle').value).bpm
    display()
  }
  $('briefLength').onchange=display
  $('briefTempo').oninput=display
  $('copyBrief').onclick=async()=>{
    const el=$('briefOutput')
    const request='请用 Sound 生成一首原创器乐，使用以下参数。\n'+el.value
    try{
      await navigator.clipboard.writeText(request)
      $('briefInfo').textContent='已复制提示词和参数，可粘贴到连接 Sound 的会话。'
    }catch{
      el.focus();el.select()
      $('briefInfo').textContent='已选中参数，请手动复制。'
    }
  }
}
