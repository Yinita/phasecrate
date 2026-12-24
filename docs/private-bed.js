import {$,icon,notice,play,setButton,release,draw,seekKeys,ratioAt,stopAll,clamp,format} from './player.js'

// Local backings are memory-only. Neither a filename nor raw audio is sent to a server.
export function customBed({analyse,changed,busy,lock,status}){
  const player=$('bedAudio')
  let data=null,selected=false
  const bpm=()=>Number($('bedBpm').value)
  const at=()=>Number($('bedAt').value)
  function drawBed(){
    if(!data)return
    const ratio=clamp(at()/data.duration,0,1)
    draw($('bedWave').querySelector('canvas'),data.wave,'#bdfa54',ratio,'#777f86',2)
    $('bedWave').querySelector('i').style.left=100*ratio+'%'
    $('bedWave').setAttribute('aria-valuenow',at().toFixed(3))
    $('bedWave').setAttribute('aria-valuetext',format(at()))
    $('bedDetails').textContent=format(data.duration)+' · 入点 '+at().toFixed(2)+' s'
  }
  function select(value){
    selected=Boolean(data&&value)
    if(!selected)player.pause()
    $('customBed').classList.toggle('active',selected)
    $('useBed').setAttribute('aria-pressed',String(selected))
    $('useBed').innerHTML=selected?icon('check')+'已选用':'选用'+icon('plus')
    $('ownCue').hidden=!selected
    $('cueLabel').hidden=selected
    changed(selected)
    drawBed()
  }
  function setPoint(ratio){
    if(!data)return
    const t=clamp(ratio*data.duration,0,data.duration-.025)
    $('bedAt').value=t.toFixed(3)
    player.pause()
    select(true)
  }
  function listen(){
    if(!data)return
    if(!player.paused){player.pause();return}
    if(!selected)select(true)
    player.currentTime=clamp(at()-1.5,0,data.duration-.05)
    play(player)
  }
  function current(){
    if(!selected||!data)return null
    return {id:'external',title:'Local',bpm:bpm(),start:at(),audio:data.audio,stats:{seconds:data.duration}}
  }
  $('pickBed').onclick=()=>$('bedFile').click()
  $('bedFile').onchange=async e=>{
    const file=e.target.files[0]
    e.target.value=''
    if(!file||busy())return
    if(file.size>160*1024*1024){notice('伴奏文件超过 160 MB，请用本地版处理。',true);return}
    lock(true)
    stopAll()
    status('正在读取本地伴奏并检测速度…')
    try{
      const result=await analyse(file)
      if(result.audio.duration<2)throw Error('自选伴奏需要至少 2 秒的音频。')
      data={...result,duration:result.audio.duration}
      release(player)
      player.src=URL.createObjectURL(file)
      $('bedTitle').textContent=file.name
      $('bedTitle').title=file.name
      $('bedBpm').value=result.bpm
      $('bedAt').value=result.start.toFixed(3)
      $('bedAt').max=(data.duration-.015).toFixed(3)
      $('bedWave').setAttribute('aria-valuemax',data.duration.toFixed(3))
      $('customBed').hidden=false
      select(true)
      status((result.confident?'检测到 '+result.bpm+' BPM。':'节拍不明确，暂用 '+result.bpm+' BPM，请校准。')+
        '点击伴奏波形设置混入点，试听键从入点前 1.5 秒开始播放。')
    }catch(err){notice(err.message,true);status('',false)}
    finally{lock(false)}
  }
  $('useBed').onclick=()=>select(!selected)
  $('playBed').onclick=listen
  player.onplay=player.onpause=player.onended=()=>setButton($('playBed'),!player.paused,'本地伴奏')
  $('bedWave').onclick=e=>setPoint(ratioAt(e))
  seekKeys($('bedWave'),()=>data?at()/data.duration:0,setPoint)
  $('bedBpm').oninput=()=>select(true)
  $('bedAt').oninput=()=>{player.pause();select(true)}
  $('removeBed').onclick=()=>{
    release(player)
    const was=selected
    data=null
    $('customBed').hidden=true
    $('bedTitle').textContent=''
    $('bedTitle').title=''
    if(was)select(false)
  }
  return {current,drawBed,select,toggle(){if(!selected)return false;listen();return true}}
}
