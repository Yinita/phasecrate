import {$,icon,notice,play,setButton,release,draw,seekKeys,ratioAt,fillRange,stopAll,download,clamp,format,fetchOk} from './player.js'

import {customBed} from './private-bed.js'

function runWorker(data,transfer){
  return new Promise((resolve,reject)=>{
    const w=new Worker(new URL('./audio-worker.js',import.meta.url))
    w.onmessage=e=>{
      w.terminate()
      if(e.data.error)reject(Error(e.data.error))
      else resolve(e.data)
    }
    w.onerror=()=>{w.terminate();reject(Error('音频处理失败，请刷新页面后重试。'))}
    w.postMessage(data,transfer)
  })
}

function readFile(audio,file){
  return file.arrayBuffer().then(b=>audio.decodeAudioData(b)).catch(()=>{
    throw Error('无法解码音频，请尝试 WAV 或 MP3 文件。')
  })
}

function channels(buffer, start=0, duration=Infinity){
  const from=Math.max(0,Math.round(start*48000)),to=Math.min(buffer.length,from+Math.round(duration*48000))
  if(to<=from)throw Error('音频起点超出范围。')
  return [0,1].map(c=>buffer.getChannelData(Math.min(buffer.numberOfChannels-1,c)).slice(from,to))
}

function measureParams() {
  for(const id of ['level','drive','echo']){
    const el=$(id)
    $(id+'Text').textContent=el.value+(id==='level'?' dB':'%')
    fillRange(el)
  }
}

export function createEditor(items,onChange,onBedChange){
  const audio=new OfflineAudioContext(2,1,48000)
  const clip=$('srcAudio')
  let track,source=null,wave=null,loading=0,job=0,background=null,lastBed=null
  let local=false,token=null,busy=false
  const own=customBed({analyse:analyseBed,changed:ownChanged,busy:()=>busy,lock:buttonLock,status})
  function active(){return own.current()||track}
  function readout(){
    const t=active()
    $('into').replaceChildren()
    const text=document.createElement('b')
    text.textContent=(t.audio?'本地':t.title)+' / '+(t.bpm||'—')+' BPM'
    $('into').append('当前伴奏 ',text)
  }
  async function analyseBed(file){
    const decoded=await readFile(audio,file)
    if(decoded.duration>600)throw Error('浏览器支持 10 分钟内的伴奏。长文件请用命令行。')
    const pcm=mono(decoded)
    const res=await runWorker({type:'analyze',pcm,sr:decoded.sampleRate,target:track.bpm,bars:0},[pcm.buffer])
    const confident=!!res.bpm&&res.confidence>30
    const bpm=confident?res.bpm:track.bpm
    const start=confident?res.phase+Math.min(8,Math.floor(decoded.duration*bpm/240*.2))*240/bpm:0
    return {audio:decoded,wave:res.wave,bpm,confident,start}
  }
  function ownChanged(on){
    clean()
    onBedChange(on)
    if(on){background=null;lastBed=null}
    $('quickOption').hidden=on
    $('ideaNote').hidden=true
    readout()
    info()
  }
  function mono(decoded){
    const pcm=decoded.getChannelData(0).slice()
    if(decoded.numberOfChannels>1){
      const right=decoded.getChannelData(1)
      for(let i=0;i<pcm.length;i++)pcm[i]=.6*pcm[i]+.4*right[i]
    }
    return pcm
  }
  if(['127.0.0.1','localhost'].includes(location.hostname)){
    fetch('local-status',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(r=>{
      if(r?.separation && r.token) {
        local=true;token=r.token
        $('mode').textContent='本机工作台 · 人声分离'
        $('localOnly').hidden=false
        $('privacy').textContent='仅在这台电脑处理。需要提取人声时，在更多参数里勾选「先分离人声」。'
      }
    }).catch(()=>{})
  }
  function clean(){
    job++
    release($('preview'))
    $('result').hidden=true
    if(!busy)$('progress').hidden=true
  }
  function drawSource(){
    own.drawBed()
    if(!source)return
    const pos=Number($('startAt').value)/source.audio.duration
    draw($('sourceWave').querySelector('canvas'),wave,'#a7de5b',pos,'#69757e',2)
    $('sourceWave').querySelector('i').style.left=pos*100+'%'
    $('sourceWave').setAttribute('aria-valuemax',source.audio.duration.toFixed(3))
    $('sourceWave').setAttribute('aria-valuenow',$('startAt').value)
    for(const b of $('suggestions').querySelectorAll('button')){
      b.setAttribute('aria-pressed',String(Math.abs(Number(b.dataset.start)-Number($('startAt').value))<.006))
    }
  }
  function status(s,show=true){
    $('progress').textContent=s
    $('progress').hidden=!show
  }
  function buttonLock(lock){
    busy=lock
    $('export').disabled=$('render').disabled=lock
    $('demo').disabled=$('pickBed').disabled=$('loadFile').disabled=lock
  }
  function select(t,force=false,preserveBed=false){
    if(own.current()&&!preserveBed)own.select(false)
    if(t===track&&!force)return
    const preserve=!force && t.family===track?.family
    if(t!==track){background=null;lastBed=null}
    track=t
    readout()
    if(preserve){clean();return}
    document.querySelectorAll(".templates [data-preset]").forEach(b=>b.classList.remove("picked"))
    $('cue').innerHTML=[['lead1','Drop 1 前'],['lead2','Drop 2 前'],['drop1','Drop 1 起'],['drop2','Drop 2 起'],
        ['break','间奏起点'],['build','第一段渐强'],['intro','从头开始']].map(v=>'<option value="'+v[0]+'">'+v[1]+'</option>').join('')
    const raw=t.family==='raw'
    $('drive').value=raw?'42':'0'
    $('echo').value=raw?'10':'16'
    $('bars').value=source?.bars?String(source.bars):'16'
    $('nudge').value=0
    $('level').value=0
    measureParams()
    clean()
  }
  function info(){
    if(!source)return
    const bpm=Number($('srcBpm').value)
    $('sourceInfo').textContent=source.audio.duration.toFixed(2)+' s · '+
      (bpm>0&&$('sync').checked ? bpm+' BPM → '+(active().bpm||'—') : '保留原速')+' · 从 '+Number($('startAt').value).toFixed(2)+' s 开始'
  }
  async function loadFile(file,label,libEntry=null){
    if(!file || busy)return
    if(file.size>160*1024*1024){notice('文件超过 160 MB，请用本地命令行处理。',true);return}
    if(!libEntry&&!own.current()&&!$('ideaText').value.trim()){
      const name=file.name||''
      const key=/盲[选選]|mangxuan/i.test(name)?'prism':/大展[鸿宏鴻][图圖]|dazhanhongtu/i.test(name)?'foundry':''
      if(key) {
        const same=track.family===(key==='prism'?'big':'raw')
        const previous=track.id
        document.querySelector('[data-preset="'+key+'"]').click()
        if(same)onChange(previous,false)
      }
    }
    const seq=++loading
    clean()
    stopAll()
    status('正在读取音频并检测节拍…')
    buttonLock(true)
    try{
      const decoded=await readFile(audio,file)
      if(decoded.duration>600)throw Error('浏览器支持 10 分钟内的录音。长文件请用本地版。')
      if(decoded.duration<.015)throw Error('片段短于 15 毫秒。')
      const pcm=mono(decoded)
      const bars=libEntry?0:Number($('bars').value)
      const res=await runWorker({type:'analyze',pcm,sr:decoded.sampleRate,target:active().bpm||track.bpm,bars},[pcm.buffer])
      if(seq!==loading)return
      wave=res.wave
      const known=libEntry?.bpm||(!libEntry&&res.bpm&&res.confidence>30?res.bpm:null)
      const orig=label||file.name
      source={audio:decoded,orig,file,bars:libEntry?.bars||null,known,phase:libEntry?0:res.phase}
      release(clip)
      clip.src=URL.createObjectURL(file)
      $('loadFile').hidden=true
      $('sourceDetails').hidden=false
      $('dropzone').classList.add('loaded')
      $('fileName').textContent=orig
      $('fileName').title=orig
      $('srcBpm').value=known??''
      $('sync').checked=!!known
      $('startAt').max=(decoded.duration-.01).toFixed(3)
      const picks=res.suggestions||[]
      const container=$('suggestions')
      container.replaceChildren()
      container.hidden=!picks.length
      if(picks.length){
        const label=document.createElement('span')
        label.textContent='起点建议'
        container.append(label)
        for(const point of picks){
          const b=document.createElement('button')
          b.dataset.start=point
          b.title='将素材起点设为 '+point+' 秒'
          b.textContent=format(point)
          b.onclick=()=>snap(point/source.audio.duration)
          container.append(b)
        }
      }
      $('startAt').value=picks[0]??(known?source.phase.toFixed(2):0)
      const preset=document.querySelector('.templates .picked')?.dataset.preset
      $('bars').value=libEntry?.bars?String(libEntry.bars):preset==='foundry'?'8':$('bars').value
      $('nudge').value=0
      if(libEntry?.type==='Loop' && $('cue').value==='lead1' && !preset)$('cue').value='drop1'
      if(!$('ideaNote').hidden)$('ideaNote').textContent='当前音频为 '+orig+'，将与 '+track.title+' 混合。'
      const fullSong=local&&!libEntry&&decoded.duration>=50&&!/人声|人聲|干声|清唱|vocals?|acapp?ella|a cappella/i.test(orig)
      $('isolate').checked=Boolean(fullSong)
      $('level').value=libEntry&&libEntry.type==='Loop'?-5:0
      measureParams();info();drawSource()
      if(!libEntry&&decoded.duration>12) {
        const rhythm=known?'估计 '+known+' BPM，置信度 '+res.confidence+'%。':'节拍不明确，保留原速。'
        status((picks.length?'已选活跃片段，可点时间切换。':'')+rhythm+(fullSong?' 已开启本机人声分离，可在更多参数里关闭。':local?' 整曲可在更多参数里提取人声。':' 整曲会保留原伴奏，提取人声请用本地版。'))
      }else status('',false)
    }catch(e){notice(e.message,true);status('',false)}
    finally{buttonLock(false);$('file').value=''}
  }
  async function use(s){
    if(busy){notice('请等待当前处理结束。');return}
    if(location.hash!=='#studio')location.hash='studio'
    stopAll()
    const seq=++loading
    buttonLock(true)
    status('正在获取 '+s.name+'…')
    try{
      const file=await (await fetchOk(s.file)).blob()
      if(seq!==loading)return
      buttonLock(false)
      await loadFile(file,s.name+' · '+s.category,s)
      if(source?.file===file) {
        $('mixdesk').scrollIntoView({block:'nearest',behavior:'smooth'})
        notice(s.name+' 已加入混音台')
      }
    }catch(e){notice(e.message,true);status('',false)}
    finally{buttonLock(false)}
  }
  function remove(){
    loading++
    clean()
    release(clip)
    source=null;wave=null
    $('suggestions').hidden=true
    $('suggestions').replaceChildren()
    $('ideaNote').hidden=true
    $('fileName').textContent=''
    $('sourceDetails').hidden=true
    $('loadFile').hidden=false
    $('dropzone').classList.remove('loaded')
    $('startAt').value=0
    $('srcBpm').value=''
    $('isolate').checked=false
    $('file').value=''
    $('sync').checked=true
    status('',false)
  }
  function position(p){
    const t=active(),cue=t.audio?'local':$('cue').value, marker=name=>t.markers.find(m=>m.label===name).sec
    const endAligned=cue==='lead1'||cue==='lead2'
    const at=t.audio?t.start:({lead1:marker('Drop 1'),lead2:marker('Drop 2'),drop1:marker('Drop 1'),
      drop2:marker('Drop 2'),break:marker('Break'),build:marker('Build'),intro:0})[cue]
    const rate=p.srcBpm&&p.sync?p.bpm/[p.srcBpm,p.srcBpm*2,p.srcBpm/2].filter(k=>k>=45&&k<=230)
                       .sort((a,b)=>Math.abs(Math.log2(a/p.bpm))-Math.abs(Math.log2(b/p.bpm)))[0]:1
    const length=Math.min((source.audio.duration-p.start)/rate,p.bars?240*p.bars/p.bpm:Infinity)
    if(!Number.isFinite(rate)||!Number.isFinite(length)||length<=0)throw Error('检查起点和 BPM 参数。')
    const amount=endAligned?Math.min(8*240/p.bpm,length+(length<4?.13:0)):0
    let start=Math.max(0,at-amount)+Number($('nudge').value)
    if(!Number.isFinite(start)||start<0||start>=t.stats.seconds-.025)throw Error('混入点超出伴奏范围。')
    return {start,rate,length}
  }
  async function backingFile(url,label,id){
    const response=await fetchOk(url)
    const total=Number(response.headers.get('Content-Length'))
    if(!response.body||!total)return response.blob()
    const reader=response.body.getReader(),parts=[]
    let size=0,last=-1
    while(true){
      const part=await reader.read()
      if(part.done)break
      parts.push(part.value)
      size+=part.value.byteLength
      const pct=Math.floor(100*size/total)
      if(id!==job){await reader.cancel();throw Error('参数已更新，请重新试听。')}
      if(pct!==last)status(label+' · '+pct+'%')
      last=pct
    }
    status('正在解码伴奏并处理混音…')
    return new Blob(parts)
  }
  async function getBed(t,full,id){
    if(background && (lastBed===t.id+'full' || (!full&&lastBed===t.id+'quick')))return background
    let data,lossless=full
    try {
      data=await readFile(audio,await backingFile(full?t.master:t.url,full?'正在载入无损伴奏':'正在载入试听伴奏',id))
    }catch(e){
      if(!full||id!==job)throw e
      lossless=false
      data=await readFile(audio,await backingFile(t.url,'正在尝试 MP3 伴奏',id))
      notice('无损伴奏无法解码，已改用 MP3 音源。')
    }
    if(data.duration<t.stats.seconds-.2)throw Error('伴奏载入不完整，请重试。')
    if(t===track) {background=data;lastBed=t.id+(lossless?'full':'quick')}
    return data
  }
  async function isolate(a){
    if(!local||!token)throw Error('需要在本地版启用人声分离。')
    const length=a[0].length
    if(length>48000*150)throw Error('人声分离单次最多 150 秒，请缩短片段。')
    const pcm=new Float32Array(length*2)
    for(let i=0;i<length;i++){pcm[i*2]=a[0][i];pcm[i*2+1]=a[1][i]}
    const r=await fetch('local-isolate',{method:'POST',body:pcm,headers:{'Content-Type':'application/octet-stream','X-Phasecrate':token},redirect:'error'})
    if(!r.ok)throw Error((await r.json()).error||'分离失败。')
    const data=new Float32Array(await r.arrayBuffer())
    if(data.length!==pcm.length)throw Error('分离结果不完整。')
    for(let i=0;i<length;i++){a[0][i]=data[2*i];a[1][i]=data[2*i+1]}
  }
  async function run(full){
    if(busy)return
    if(!source){notice('先导入一段声音，或点「试用内置口白」。');$('loadFile').focus();return}
    stopAll();clean()
    $('toast').hidden=true
    const id=job
    const t=active()
    buttonLock(true)
    try{
      const p={bpm:t.bpm,sync:$('sync').checked,srcBpm:Number($('srcBpm').value),
        level:Number($('level').value),start:Number($('startAt').value),drive:Number($('drive').value),
        bars:Number($('bars').value),echo:Number($('echo').value)/100}
      if(!Number.isFinite(t.bpm)||t.bpm<45||t.bpm>230)throw Error('请将伴奏 BPM 设为 45 到 230。')
      if(p.srcBpm&&(p.srcBpm<45||p.srcBpm>230))throw Error('素材 BPM 需在 45 到 230 之间。')
      if(!Number.isFinite(p.start)||p.start<0||p.start>=source.audio.duration)throw Error('请检查素材起点。')
      const placement=position(p)
      const left=full?0:Math.max(0,placement.start-480/p.bpm)
      // Preview includes the drop, without needing to process the entire backing.
      const end=full?t.stats.seconds:Math.min(t.stats.seconds,placement.start+Math.max(16,Math.min(30,placement.length)+6))
      p.position=placement.start-left
      const pair=channels(source.audio,p.start,Math.min(end-placement.start,placement.length)*placement.rate)
      if($('isolate').checked){
        status('正在这台电脑上提取人声…')
        await isolate(pair)
      }
      if(id!==job)return
      const lossless=full&&!$('quickExport').checked
      status(full?(t.audio?'正在导出本地混音 WAV…':lossless?'正在载入无损伴奏并导出立体声 WAV…':'正在用 MP3 伴奏导出 WAV…'):'正在按混入位置生成试听…')
      const music=t.audio||await getBed(t,lossless,id)
      if(id!==job)return
      const bed=channels(music,left,end-left)
      const r=await runWorker({type:'mix',bed,source:pair,params:p},[...pair,...bed].map(x=>x.buffer))
      if(id!==job)return
      const blob=new Blob([r.buffer],{type:'audio/wav'})
      if(full){
        download(blob,'Phasecrate-'+t.title+'-Edit.wav')
        const label=t.audio?'本地伴奏':lastBed===t.id+'full'?'无损伴奏':'MP3 伴奏'
        status('已导出 '+format(r.seconds)+' · 48 kHz 立体声 WAV，混入 '+r.mixed.toFixed(2)+' 秒 · '+label+'。')
      }else{
        $('result').hidden=false
        $('preview').src=URL.createObjectURL(blob)
        status('片段在 '+placement.start.toFixed(2)+' 秒进入 · 已混入 '+r.mixed.toFixed(2)+' 秒'+
          (Math.abs(r.ratio-1)>.001?' · 保持音高变速 '+r.ratio.toFixed(3)+'×':' · 原速'))
        $('result').scrollIntoView({block:'nearest',behavior:'smooth'})
        await play($('preview'))
      }
    }catch(e){notice(e.message,true);status('',false)}
    finally{buttonLock(false);if(id!==job)status('参数已更新，请重新试听。')}
  }
  function snap(x){
    if(!source)return
    $('startAt').value=clamp(x*source.audio.duration,0,Math.max(0,source.audio.duration-.025)).toFixed(3)
    clip.pause();info();drawSource();clean()
  }
  const dz=$('dropzone')
  for(const type of ['dragenter','dragover'])dz.addEventListener(type,e=>{e.preventDefault();dz.classList.add('over')})
  dz.ondragleave=()=>dz.classList.remove('over')
  dz.ondrop=e=>{e.preventDefault();dz.classList.remove('over');loadFile(e.dataTransfer.files[0])}
  $('loadFile').onclick=()=>$('file').click()
  $('file').onchange=e=>loadFile(e.target.files[0])
  $('clearSource').onclick=remove
  $('demo').onclick=()=>use(items.find(s=>s.category==='Vox'&&s.name===(track.family==='raw'?'Into The Dark':'Close Your Eyes')))
  $('render').onclick=()=>run(false)
  $('export').onclick=()=>run(true)
  $('fine').onclick=()=>{
    const visible=$('advanced').hidden
    $('advanced').hidden=!visible
    $('fine').setAttribute('aria-expanded',visible)
    $('fine').querySelector('span').textContent=visible?'−':'＋'
  }
  $('hideResult').onclick=clean
  $('reset').onclick=()=>{
    select(track,true,true)
    $('isolate').checked=false
    $('quickExport').checked=false
    $('srcBpm').value=source?.known??''
    $('sync').checked=!!source?.known
    $('startAt').value=source?.known?source.phase.toFixed(2):0
    $('ideaText').value=''
    $('ideaNote').hidden=true
    info();drawSource();notice('已重置混音参数。')
  }
  $('sourceWave').onclick=e=>snap(ratioAt(e))
  seekKeys($('sourceWave'),()=>source?Number($('startAt').value)/source.audio.duration:0,snap)
  $('sourcePlay').onclick=()=>{
    if(!source)return
    if(!clip.paused){clip.pause();return}
    clip.currentTime=clamp(Number($('startAt').value),0,source.audio.duration)
    play(clip)
  }
  clip.onplay=clip.onpause=clip.onended=()=>setButton($('sourcePlay'),!clip.paused,'原片段')
  for(const id of ['level','drive','echo','cue','bars','sync','srcBpm','startAt','nudge','isolate']){
    $(id).addEventListener('input',()=>{clean();measureParams();info();drawSource()})
  }
  document.querySelectorAll('.templates [data-preset]').forEach(button=>button.onclick=()=>{
    const big=button.dataset.preset==='prism'
    $('ideaText').value=big?'黄霄雲《盲选》 Big Room，空灵一点':'《大展鸿图》 Hard Techno，Raw 一点'
    $('idea').requestSubmit()
    button.classList.add('picked')
    $('bars').value=big?'16':'8'
    $('cue').value=big?'break':'lead1'
    if(!source)$('loadFile').focus({preventScroll:true})
  })
  $('idea').onsubmit=e=>{
    e.preventDefault()
    const s=$('ideaText').value.toLowerCase().trim()
    if(!s){notice('输入想法，比如「空灵的 Big Room」。');return}
    const big=/big[\s-]*room|主舞台|大房间|音乐节|盲[选選]|festival|prism|halo/i.test(s)
    const hard=/techno|schranz|仓库|硬派|工业|硬核|铁克诺|大展[鸿宏鴻][图圖]|因果|foundry|kiln/i.test(s)
    const raw=/raw|毛刺|粗糙|狂暴|粗粝|工业|工業|脏|髒|凶|狠|大展[鸿宏鴻][图圖]/i.test(s)
    const explicitBig=/big[\s-]*room|主舞台|大房间|音乐节|festival|halo|prism/i.test(s)
    const b=/(\d{2,3}(?:\.\d+)?)\s*bpm|bpm\s*(\d{2,3}(?:\.\d+)?)/i.exec(s)
    const target=b?Number(b[1]||b[2]):0
    const family=explicitBig?'big':hard||raw?'raw':big?'big':b?(target>144?'raw':'big'):track.family
    const alt=/b\s*版|版本\s*b|halo|kiln/i.test(s)||(!/a\s*版|版本\s*a|prism|foundry/i.test(s)&&
      (family==='big'?target>=130||/钢琴|弦乐|旋律向/.test(s):target>=159||/锣|木击|铜鑼/.test(s)))
    const id=family==='big'?(alt?'halo':'prism'):(alt?'kiln':'foundry')
    onChange(id,true)
    if(/盲[选選]/.test(s)&&family==='big')$('cue').value='break'
    if(/大展[鸿宏鴻][图圖]/.test(s)&&family==='raw')$('bars').value='8'
    if(raw)$('drive').value=70
    if(/清澈|干净|通透|清亮|clean/.test(s))$('drive').value=0
    if(/空灵|梦幻|长回声|echo|空间/.test(s))$('echo').value=28
    if(/干声|不要回声|干一点/.test(s))$('echo').value=0
    if(/第二|drop\s*2/i.test(s))$('cue').value='lead2'
    if(/间奏|break/i.test(s))$('cue').value='break'
    const bars=/(2|4|8|16|32)\s*(小节|bars?)/i.exec(s)
    if(bars)$('bars').value=bars[1]
    measureParams();info();clean()
    const title=s.match(/盲[选選]|大展[鸿宏鴻][图圖]|因果|《([^》]+)》/)
    const hint=title?'《'+(title[1]||title[0])+'》':'音频'
    const matchNote=!big&&!hard&&!raw&&!b?'按当前风格匹配 '+track.title+'。':'已匹配 '+track.title+' · '+track.bpm+' BPM。'+track.description+'。'
    const bpmNote=b&&target!==track.bpm?'网页使用伴奏原速，自定义目标速度请用本地命令。':''
    $('ideaNote').textContent=matchNote+bpmNote+(source?'当前素材为 '+source.orig+'。':'请导入'+hint+'的干声或片段。')
    $('ideaNote').hidden=false
  }
  return {select(t,force){select(t,force);info()},use,drawSource,toggleBed:own.toggle}
}
