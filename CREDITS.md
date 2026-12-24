# Phasecrate 01

## Audio

The four instrumental backing tracks, drum reels, effects, instrument shots and spoken English calls were created for this collection using OpenAI Sound. Phasecrate applies local segmentation, fades, gain control and the edits described in the catalog. The titles Prism, Halo, Foundry and Kiln refer to these instrumental recordings only. The original sample kit and backing tracks contain no excerpts of commercial songs. The separate listening room includes non-official edits, credited below.

Every audio asset in the sample browser is listed in [samples.json](docs/samples.json). Source means a cut from a Sound reel, not a full independent recording. Down slows a copy by a factor of 0.75. Tight shortens its decay. Drive adds saturation and Reverse reverses the excerpt. Loop entries state their tempo and bar count.

## Tools and type

- The four instrumental covers were made with OpenAI ImageGen. Each Style Studies cover is a graphic visualization of its recording. The site uses local copies of [Space Grotesk](https://github.com/google/fonts/tree/main/ofl/spacegrotesk) and [Barlow Condensed](https://github.com/google/fonts/tree/main/ofl/barlowcondensed) with their respective [Space Grotesk](docs/fonts/space-LICENSE.txt) and [Barlow](docs/fonts/barlow-LICENSE.txt) licenses.
- The optional offline vocal separator uses [Kim Vocal 2](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models) via ONNX Runtime. [Parameter source](https://github.com/TRvlvr/application_data/blob/main/mdx_model_data/model_data_new.json). The weights are fetched separately by the local setup command.
- [FFmpeg](https://ffmpeg.org/) decodes and encodes local files. Its rubberband filter, when present, enables pitch-preserving stretch and independent pitch adjustments.
- Full source files, isolated stems, model weights and Sound continuation data remain outside the public tree.
- Piano stems for selected studies were extracted locally with the [BS-RoFormer SW six-stem model](https://huggingface.co/koidn/bs-roformer-sw-onnx).

## 成品试听

[Style Studies 02 与 Club Edits 01](https://yinita.github.io/phasecrate/edits/) 包含现有录音的剪辑。钢琴组使用原录音中的钢琴片段，人声组保留原录音中的演唱。新增器乐由 OpenAI Sound 生成，剪辑与混音由 Phasecrate 完成。纯钢琴页的歌手名表示所用版本的原演唱者。

非官方混音与剪辑。原词曲、表演及录音权益归各自权利人。署名仅说明素材来源，不代表已获发行授权或权利人背书。 发行资料与取样版本分列。视频发布者不一定持有录音权。以下作品及其片段不属于采样包。

### 盲选

原作《盲选》　作词　小寒　／　作曲、编曲、键盘、制作及演唱　黄霄雲

发行版标注　℗ 2024 Beijing Echo If Culture Media Studio

原出版　Funkie Monkies Publishing Pte Ltd / 北京回音如果文化传媒工作室

代理　Warner Chappell Music Publishing Agency (Beijing) Ltd. / 亚洲华纳（北京）音乐娱乐咨询有限公司

- [Vesper · Classical Nocturne](https://yinita.github.io/phasecrate/edits/?mix=vesper)　本版取用原录音的钢琴片段，接入由 OpenAI Sound 生成的原创钢琴段落 Vesper。剪辑　Phasecrate
- [Halo · Big Room](https://yinita.github.io/phasecrate/edits/?mix=halo)　本版人声取自原录音。新增器乐　Halo（OpenAI Sound 生成）　／　混音剪辑　Phasecrate
- [Prism · Big Room](https://yinita.github.io/phasecrate/edits/?mix=prism)　本版人声取自原录音。新增器乐　Prism（OpenAI Sound 生成）　／　混音剪辑　Phasecrate

[词曲及出版](https://www.joox.com/mo/single/bJzX_zLKTM1PEQV%2BTYc2Wg%3D%3D) · [发行资料](https://www.youtube.com/watch?v=qygYqJ4VTJg) · [原版出处](https://www.bilibili.com/video/BV1DU6YYSEVU/)

### 四季与你

原作《四季与你》　作词　丁聪　／　作曲、编曲　彭轩　／　演唱　黄霄雲

取样版本　中央音乐学院 2022 年毕业典礼 MV　／　制作人　沈力

2020 年单曲标注　℗ 腾讯音乐人。毕业典礼版本的录音权属及钢琴演奏者尚未核实。

- [Maple · Ragtime Piano](https://yinita.github.io/phasecrate/edits/?mix=maple)　本版取用原录音的钢琴片段，接入由 OpenAI Sound 生成的原创钢琴段落 Maple。剪辑　Phasecrate
- [Rain · UK Garage](https://yinita.github.io/phasecrate/edits/?mix=rain)　本版人声取自原录音。新增器乐　Rain（OpenAI Sound 生成）　／　混音剪辑　Phasecrate

[毕业典礼署名](https://www.ccom.edu.cn/info/2621/27771.htm) · [录音出处](https://www.bilibili.com/video/BV1Za411X7WF/) · [单曲发行](https://open.spotify.com/album/2QDrUAgUsiisT7wCbg5ace)

### 她说

原作《她说》　作词　孙燕姿　／　作曲、原唱　林俊杰

取样版本　黄霄雲北京场翻唱的现场录音　／　视频发布　Koeni-魔星8K版

现场录音权属及钢琴演奏者尚未核实。

- [Velvet · Jazz Piano](https://yinita.github.io/phasecrate/edits/?mix=velvet)　本版取用原录音的钢琴片段，接入由 OpenAI Sound 生成的原创钢琴段落 Velvet。剪辑　Phasecrate

[原作署名](https://www.qobuz.com/us-en/album/-/9787881012322) · [现场出处](https://www.bilibili.com/video/BV1WKyNzSEzG/)

### 回音如果

原作《回音如果》　作词　易家扬　／　作曲、演唱、制作　黄霄雲　／　编曲　王义雄、黄霄雲

发行版标注　℗ 2024 Beijing Echo If Culture Media Studio，独家许可给 Warner Music Beijing Co. Ltd。本段钢琴演奏者尚未单独核实。

- [Linen · Solo Piano](https://yinita.github.io/phasecrate/edits/?mix=linen)　本版仅使用原录音中分离出的钢琴，由 Phasecrate 剪辑。

[录音出处](https://www.bilibili.com/video/BV1dYsCeiEra/) · [原作署名](https://www.joox.com/th/single/ICYwrYT%2BTVV6bbSuUjPduw%3D%3D) · [专辑发行](https://open.spotify.com/intl-ja/album/2zMkA1hnJBsoS2Oaf1gIAc)

### 左手指月

原作《左手指月》　作词　喻江　／　作曲、原唱　萨顶顶

取样版本　黄霄雲于 2024 年发布的演唱片段。该版现场录音权属尚未核实。

- [Iris · Chamber Classical](https://yinita.github.io/phasecrate/edits/?mix=iris)　本版人声取自原录音。新增器乐　Iris（OpenAI Sound 生成）　／　混音剪辑　Phasecrate

[原作署名](https://www.joox.com/my-zh_cn/single/WBIXXJwi63xfUWXsMf6kDQ%3D%3D) · [现场出处](https://www.bilibili.com/video/BV1xtDxY7Ea7/)

### 月光河畔

原作《月光河畔》　作词　天马人龙　／　作曲　彭原　／　演唱　黄霄雲

取样版本　2021 年黄霄雲版　／　重新编曲　高嘉欣、黄霄雲　／　制作人　黄一

两家平台的发行标注不同。Apple Music 列为 ℗ 2021 环球百代娱乐版权代理集团，Amazon Music 列为 ℗ 2021 腾讯音乐人。实际录音权属尚未核实。

- [Parlor · Ragtime Vocal](https://yinita.github.io/phasecrate/edits/?mix=parlor)　本版人声取自原录音。新增器乐　Parlor（OpenAI Sound 生成）　／　混音剪辑　Phasecrate

[版本及署名](https://www.bilibili.com/video/BV1U3411v7QD/) · [Apple Music](https://music.apple.com/us/album/%E6%9C%88%E5%85%89%E6%B2%B3%E7%95%94-single/1602725304) · [Amazon Music](https://music.amazon.com/tracks/B0D7SY4CF6)

### 星辰大海

原作《星辰大海》　作词　瞿子千、刘涛、温莨　／　作曲　瞿子千、刘涛　／　演唱　黄霄雲

发行版标注　℗ 2021 好乐无荒　／　原出版　好乐无荒　／　代理　索尼音乐版权代理（北京）有限公司

- [Swell · Liquid DnB](https://yinita.github.io/phasecrate/edits/?mix=swell)　本版人声取自原录音。新增器乐　Swell（OpenAI Sound 生成）　／　混音剪辑　Phasecrate

[录音出处](https://www.bilibili.com/video/BV1Rz4y1U7ZH/) · [发行署名](https://www.youtube.com/watch?v=BOJHWk0ZiCc) · [出版信息](https://www.htjwx.com/songs/00LRr6UN)

### 时间折叠

原作《时间折叠》　演唱　黄霄雲　／　作词　雷雨心　／　作曲、制作　Sihan 李思瀚　／　发行标注　℗ 2020 Liquid State

节奏录音　Fantasm 与 INNERGATED《Venom》　／　词曲　Kenzo Meservey　／　发行标注　℗ INNER GATE

- [Alloy · Raw Hard Techno](https://yinita.github.io/phasecrate/edits/?mix=alloy)　本版采用两首现有录音的人声与伴奏分轨，由 Phasecrate 重新剪辑混音。

[词曲资料](https://edm-press.com/sihan-china/) · [发行资料](https://music.amazon.in/tracks/B08LHB641S) · [人声出处](https://www.bilibili.com/video/BV1ca4y1x71D/) · [Venom 署名](https://www.qobuz.com/us-en/album/venom-fantasm-innergated/uh0ppa5xcfbma) · [录音标注](https://www.youtube.com/watch?v=ewL5YNARoQg) · [节奏出处](https://www.bilibili.com/video/BV18UkkzZEKg/)

### 小云

原作《小云》　作词　临渡　／　作曲、演唱　黄霄雲　／　发行标注　℗ 2024 Beijing Echo If Culture Media Studio，独家许可给 Warner Music Beijing Co. Ltd.

节奏录音　LE SSERAFIM《CELEBRATION (Sara Landry Remix)》　／　混音　Sara Landry　／　发行标注　℗ 2026 SOURCE MUSIC

混音版制作　Softest Hard、Pär Almqvist、13、“hitman” bang、Alexis Duvivier、Victor Cossement、Dannie Fite、Sara Landry

《CELEBRATION》创作署名　Supreme Boi、Aino Jawo、Caroline Hjelt、Louice Hellström、Matilda Winberg、Pär Almqvist、“hitman” bang、Alexis Duvivier、Victor Cossement、김채원、SCORE(13)、Megatone(13)、JBACH、Dannie Fite、Softest Hard、허윤진、Young Chance

- [Flare · Hard Techno](https://yinita.github.io/phasecrate/edits/?mix=flare)　本版采用两首现有录音的人声与伴奏分轨，由 Phasecrate 重新剪辑混音。

[原作署名](https://www.joox.com/my-en/single/fIn7d76Az1vWE6dZMiUEtw%3D%3D) · [专辑发行](https://open.spotify.com/intl-ja/album/2zMkA1hnJBsoS2Oaf1gIAc) · [人声出处](https://www.bilibili.com/video/BV1hVpxezEMC/) · [混音版署名](https://music.bugs.co.kr/album/4146865?wl_ref=list_ab_01_ar) · [混音版发行](https://music.apple.com/us/album/celebration-sara-landry-remix-single/1896024036) · [节奏出处](https://www.bilibili.com/video/BV1dvReBZEWL/)

### 大展鸿图

原作《大展鸿图》　演唱及词曲　揽佬 SKAI ISYOURGOD / AR 刘夫阳

原制作　揽佬 SKAI ISYOURGOD　／　原编曲　Jacking / Beatlab_Studio

发行版标注　℗ 2024 揽佬 SKAI ISYOURGOD　／　发行　秀动发行 ShowStart Release

开场戏腔取自原曲录音。戏腔采样的独立录音权属尚未核实。

- [Kiln · Raw Hard Techno](https://yinita.github.io/phasecrate/edits/?mix=kiln)　本版人声取自原录音。新增器乐　Kiln（OpenAI Sound 生成）　／　混音剪辑　Phasecrate
- [Foundry · Industrial Hard Techno](https://yinita.github.io/phasecrate/edits/?mix=foundry)　本版人声取自原录音。新增器乐　Foundry（OpenAI Sound 生成）　／　混音剪辑　Phasecrate

[原作署名](https://www.bilibili.com/video/BV1wvKGzzEab/) · [发行资料](https://www.youtube.com/watch?v=yWT-UopFlAs)
