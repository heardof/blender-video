# 配音与音轨规则

## edge-tts 使用

```bash
edge-tts --list-voices | grep zh-CN    # 列中文音色
```

常用音色（配置 `step5_配音.voice`）：
| 音色 | 特点 | 适合 |
|---|---|---|
| zh-CN-YunxiNeural | 阳光活泼男声 | 趣味科普（默认） |
| zh-CN-YunyangNeural | 专业可靠男声 | 新闻/正式 |
| zh-CN-YunjianNeural | 激情男声 | 体育/励志 |
| zh-CN-XiaoxiaoNeural | 温暖女声 | 生活/情感 |
| zh-CN-XiaoyiNeural | 活泼女声 | 儿童/轻快 |

## 生成逐句配音

Python + edge_tts：
```python
communicate = edge_tts.Communicate(text, VOICE, rate="+8%")
await communicate.save(f"public/voice/line_{i:02d}.mp3")
```

**健壮性**：必须加 try/retry（偶发 `NoAudioReceived`），失败降级纯中文短句。
**文本清洗**：英文缩写转口语读法（MFA→"M F A"、96110→"九六一幺零"、22%→"百分之二十二"），否则 TTS 读成乱码。

## 拼接单一音轨（关键）

```bash
# ffmpeg concat demuxer，零重编码
ffmpeg -f concat -safe 0 -i list.txt -acodec copy public/audio/narration-full.mp3
```

**为什么单音轨**：多轨 `<Audio>` 各自放会重叠，单轨从架构上杜绝。

## 精确时长（唯一真值）

必须用 ffprobe，不用手写帧头解析：
```bash
ffprobe -v error -show_entries format=duration -of csv=p=0 public/audio/narration-full.mp3
```

逐句时长也用 ffprobe 测，**`plan.json` 的 start/end 全部由它派生**。画面时长 = 音轨真实时长，**不要加 +0.8 之类的魔法留白**。
