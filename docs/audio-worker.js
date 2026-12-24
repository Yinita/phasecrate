// All audio operations transform a source buffer supplied by the caller.
// This worker receives only local samples decoded by the page.
const clamp = (n, lo, hi) => Math.max(lo, Math.min(hi, n))
const gain = db => Math.pow(10, db/20)
const RATE = 48000

// Score actual passages, with a mild preference for midrange activity and clean cuts.
// The score locates active material, it does not identify a chorus or a particular singer.
function activeParts(pcm,sr,secs,bpm,phase){
  const fps=20,hop=Math.round(sr/fps),n=Math.floor(pcm.length/hop)
  if(!secs||n<fps*Math.max(12,secs+1))return []
  const activity=new Float32Array(n)
  let low=0,mid=0,peak=0
  const a=1-Math.exp(-2*Math.PI*165/sr),b=1-Math.exp(-2*Math.PI*3700/sr)
  for(let i=0;i<n;i++){
    let total=0,band=0
    for(let j=i*hop;j<(i+1)*hop;j++){
      const v=pcm[j]
      low+=a*(v-low);mid+=b*(v-mid)
      band+=(mid-low)**2
      total+=v*v
    }
    const v=Math.sqrt((band+.04*total)/hop)
    peak=Math.max(peak,v)
    activity[i]=v
  }
  if(peak<.0001)return []
  const energy=new Float64Array(n+1)
  for(let i=0;i<n;i++){
    const db=20*Math.log10((activity[i]+1e-7)/peak)
    energy[i+1]=energy[i]+clamp((db+36)/32,0,1.1)
  }
  const avg=(start,end)=>(energy[clamp(end,0,n)]-energy[clamp(start,0,n)])/(end-start)
  const span=Math.round(secs*fps),candidates=[]
  for(let sec=bpm?phase:0;sec<=(n-span)/fps;sec+=bpm?60/bpm:.10){
    const i=Math.round(sec*fps),j=i+span
    const body=avg(i,j),entry=avg(i,i+12)-avg(i-4,i),end=avg(j,j+5)
    const rest=clamp(1-avg(i-3,i+5)*2,0,1)
    const cut=Math.min(avg(i-2,i),avg(i,i+2))+Math.min(avg(j-2,j),avg(j,j+2))
    if(body>.1)candidates.push({at:Math.round(1000*sec)/1000,
      score:body+.08*entry-.04*end-.1*cut-.13*avg(i-12,i)-.15*avg(j-3,j)+.2*rest})
  }
  candidates.sort((a,b)=>b.score-a.score)
  const picks=[]
  for(const point of candidates){
    if(picks.every(v=>Math.abs(v-point.at)>=Math.max(4,secs*.84)))picks.push(point.at)
    if(picks.length===3)break
  }
  return picks
}

function detect(pcm, sr, target, bars) {
  // Band-weighted onset strength followed by a normalized multi-lag correlation.
  const f = 200, hop = Math.max(1, Math.round(sr/f))
  const n = Math.floor(Math.min(sr*130, pcm.length)/hop)
  const wave = [], energy = new Float32Array(n), curve = new Float32Array(n)
  const bins = 520, stride = Math.ceil(pcm.length/bins)
  let loudest = .00001
  for (let i=0; i<pcm.length; i+=stride) {
    let peak=0
    for(let j=i; j<Math.min(i+stride,pcm.length); j++) peak=Math.max(peak,Math.abs(pcm[j]))
    loudest=Math.max(loudest,peak)
    wave.push(peak)
  }
  if (loudest < .0003) throw Error('这个音频近乎静音，请选择有声音的片段。')
  const env = wave.map(v=>Math.round(Math.pow(v/loudest,.72)*100))
  if(n < 8*f) return {bpm:null, confidence:0, wave:env, phase:0}
  let smooth=0,total=0
  for(let i=0;i<n;i++) {
    let bass=0, top=0
    for(let j=i*hop;j<(i+1)*hop;j++) {
      const s=pcm[j]
      smooth += .019*(s-smooth)
      bass+=smooth*smooth
      top+=(s-smooth)*(s-smooth)
    }
    energy[i]=Math.pow((bass+.16*top)/hop,.27)
    curve[i]=i<3?0:Math.max(0,energy[i]-.65*energy[i-3]-.35*energy[i-2])
    total+=curve[i]
  }
  const mean=total/n
  let square=0
  for(let i=0;i<n;i++){curve[i]-=mean;square+=curve[i]*curve[i]}
  const maxLag=Math.min(n-1,Math.round(60*f/64*8)+2), corr=new Float32Array(maxLag+1)
  for(let lag=1;lag<=maxLag;lag++) {
    let dot=0
    for(let j=lag;j<n;j++) dot+=curve[j]*curve[j-lag]
    corr[lag]=dot/Math.max(square,1e-9)
  }
  let best=-1, bpm=target
  for (let i=650; i<=1940; i++) {
    const b=i/10, period=60*f/b
    let score=0
    for(const [k,w] of [[1,1],[2,.8],[3,.4],[4,.8],[8,.5]]) {
      const lag=k*period, a=Math.floor(lag), t=lag-a
      if(a+1<corr.length)score+=w*(corr[a]*(1-t)+corr[a+1]*t)
    }
    score*=1-.25*Math.abs(Math.log2(b/target))
    if(score>best){best=score;bpm=b}
  }
  if(Math.abs(Math.round(bpm)-bpm)<.26)bpm=Math.round(bpm)
  const nearest=matchTempo(bpm,target)
  const beat=60*f/nearest, phases=new Float32Array(120)
  for(let i=0;i<n;i++)phases[Math.round(((i%beat)/beat)*120)%120]+=curve[i]
  let high=-1,index=0
  for(let i=0;i<120;i++){
    let amount=0
    for(let k=-3;k<=3;k++)amount+=phases[(i+k+120)%120]
    if(amount>high){high=amount;index=i}
  }
  const phase = index>114 ? 0 : Math.max(0,index*beat/120/f-.008)
  const confidence=Math.round(clamp(best/2.1,0,1)*100)
  const known=confidence>30?nearest:null
  const suggestions=activeParts(pcm,sr,bars?bars*240/(known||target):0,known,phase)
  return {bpm:best>.42 ? nearest : null,confidence,wave:env,phase,suggestions}
}

function matchTempo(bpm,target){
  return [bpm,bpm/2,bpm*2].filter(v=>v>=45&&v<=230).sort(
    (a,b)=>Math.abs(Math.log2(a/target))-Math.abs(Math.log2(b/target)))[0]
}

// Stereo-linked waveform similarity overlap-add. Playback speed changes, pitch is retained.
// Native channel phase is preserved by selecting one offset for both channels.
function stretch(channels, ratio){
  const n=channels[0].length
  if(Math.abs(ratio-1)<.0007||n<RATE*.18)return channels
  const outN=Math.round(n/ratio)
  const out=channels.map(()=>new Float32Array(outN))
  const grain=2048, overlap=672, step=grain-overlap, radius=480
  for(let pos=0;pos<outN;pos+=step){
    const count=Math.min(grain,outN-pos)
    let predicted=Math.round(pos*ratio)
    let src=clamp(predicted,0,Math.max(0,n-count))
    if(pos && count>overlap){
      let score=-1e6
      const lo=Math.max(0,src-radius), hi=Math.min(n-count,src+radius)
      const a=out[0],b=channels[0]
      let norm=1e-9
      for(let k=0;k<overlap;k+=5)norm+=a[pos+k]*a[pos+k]
      const compare=j=>{
        let dot=0,denominator=1e-9
        for(let k=0;k<overlap;k+=5){
          const v=b[j+k];dot+=a[pos+k]*v;denominator+=v*v
        }
        const val=dot/Math.sqrt(denominator*norm)-.055*Math.abs(j-predicted)/radius
        if(val>score){score=val;src=j}
      }
      for(let j=lo;j<=hi;j+=8)compare(j)
      const mid=src
      for(let j=Math.max(lo,mid-7);j<=Math.min(hi,mid+7);j++)compare(j)
    }
    for(let c=0;c<channels.length;c++){
      const a=out[c],b=channels[c]
      for(let k=0;k<count;k++){
        const mix=pos?Math.min(1,k/overlap):1
        a[pos+k]+=mix*(b[src+k]-a[pos+k])
      }
    }
    if(pos+count>=outN)break
  }
  return out
}

function wav(ch) {
  const n=ch[0].length
  const data=new ArrayBuffer(44+4*n), dv=new DataView(data)
  function tag(i,s){for(let j=0;j<s.length;j++)dv.setUint8(i+j,s.charCodeAt(j))}
  tag(0,'RIFF');dv.setUint32(4,36+4*n,true);tag(8,'WAVEfmt ')
  dv.setUint32(16,16,true);dv.setUint16(20,1,true);dv.setUint16(22,2,true)
  dv.setUint32(24,RATE,true);dv.setUint32(28,RATE*4,true)
  dv.setUint16(32,4,true);dv.setUint16(34,16,true)
  tag(36,'data');dv.setUint32(40,4*n,true)
  for(let i=0;i<n;i++)for(let j=0;j<2;j++)
    dv.setInt16(44+i*4+j*2,Math.round(clamp(ch[j][i],-1,1)*32767),true)
  return data
}

function edit({bed,source,params:p}) {
  const ratio=p.sync && p.srcBpm ? p.bpm/matchTempo(p.srcBpm,p.bpm) : 1
  if(!isFinite(ratio)||ratio<.5||ratio>2) throw Error('速度差距过大，请检查素材 BPM。')
  const part=stretch(source,ratio)
  const at=Math.round(p.position*RATE)
  if(at<0||at>=bed[0].length)throw Error('混入点不在伴奏内，请调整入点。')
  const n=Math.min(part[0].length,bed[0].length-at,p.bars ? Math.round(p.bars*240*RATE/p.bpm) : Infinity)
  if(n<.015*RATE) throw Error('没有足够的音频，请调整素材起点。')
  const d=Math.round(60*RATE/p.bpm*.75), mix=p.drive/100
  let sum=0, count=0, peak=1e-6
  const block=480, env=new Float32Array(Math.ceil(n/block))
  // Measure active windows so long gaps don't amplify noise.
  for(let i=0;i<n;i+=block){
    let e=0
    const end=Math.min(i+block,n)
    for(let k=i;k<end;k++){
      const a=part[0][k],b=part[1][k]
      e+=(a*a+b*b)*.5
      peak=Math.max(peak,Math.abs(a),Math.abs(b))
    }
    e/=end-i;env[i/block]=Math.sqrt(e)
    if(e>1e-5){sum+=e;count++}
  }
  if(!count || peak<.0004)throw Error('选中片段没有清晰声音，请换一个起点。')
  const amplitude=Math.min(6, .155/Math.sqrt(sum/count),.9/peak)*gain(p.level)
  const envelope=new Float32Array(env.length+25)
  let follow=0
  for(let i=0;i<envelope.length;i++){
    const e=Math.min(1,Math.max(env[i]||0,env[i+1]||0,env[i+2]||0)*amplitude*13)
    follow+=(e>follow?.48:.065)*(e-follow)
    envelope[i]=follow
  }
  const l=bed[0].length
  for(let c=0;c<2;c++){
    const b=bed[c]
    for(let i=0;i<Math.min(l-at,envelope.length*block);i++){
      const f=i/block,j=Math.floor(f)
      const fade=envelope[j]*(1-(f-j))+(envelope[j+1]||0)*(f-j)
      b[at+i] *= 1-.39*fade
    }
  }
  let peakOut=0
  const startFade=Math.min(245,n*.05),endFade=Math.min(4100,n*.12)
  for(let i=0;i<n;i++){
    const f=Math.max(0,Math.min(1,i/startFade,(n-i-1)/endFade))
    for(let c=0;c<2;c++){
      const s=part[c][i]*amplitude
      const v=((1-mix)*s+mix*(Math.tanh(s*4)*.46))*f
      const pos=at+i
      bed[c][pos]+=v
      if(pos+d<l)bed[1-c][pos+d]+=v*p.echo
      if(pos+2*d<l)bed[c][pos+2*d]+=v*p.echo*.36
    }
  }
  // Linked soft peak limiter with headroom. Do not normalize the silent parts.
  for(let c=0;c<2;c++){
    const b=bed[c]
    for(let i=0;i<l;i++){
      const v=b[i], a=Math.abs(v)
      const z=a>.72 ? Math.sign(v)*(.72+.15*Math.tanh((a-.72)/.15)) : v
      b[i]=z*Math.min(1,i/180,(l-1-i)/2500)
      peakOut=Math.max(peakOut,Math.abs(b[i]))
    }
  }
  if(!isFinite(peakOut)||peakOut<1e-4)throw Error('混音数据异常。')
  const buffer=wav(bed)
  return {buffer, seconds:l/RATE, mixed:n/RATE, ratio, peak:peakOut}
}

onmessage = e=>{
  try {
    const m=e.data
    if(m.type==='analyze')postMessage(detect(m.pcm,m.sr,m.target,m.bars))
    else{
      const r=edit(m)
      postMessage(r,[r.buffer])
    }
  } catch(err){postMessage({error:err.message})}
}
