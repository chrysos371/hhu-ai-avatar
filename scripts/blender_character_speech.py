"""Decode an actual preview TTS clip locally and reuse the product lip-sync engine."""
import pathlib,json,dataclasses,miniaudio,numpy as np
from avatar.face.lipsync import LipSyncEngine
r=pathlib.Path('/data/Users/zyyh/runtime/blender-avatar')
d=miniaudio.decode_file(str(r/'speech.mp3'),output_format=miniaudio.SampleFormat.SIGNED16,nchannels=1,sample_rate=16000)
samples=np.array(d.samples,dtype=np.float32)/32768
frames=[dataclasses.asdict(f) for f in LipSyncEngine().analyze(samples,16000)]
for f in frames:f['mouth_open']=min(1,f['mouth_open']*.75)
(r/'speech.json').write_text(json.dumps({'source':'existing preview TTS service; local miniaudio decoding + unchanged LipSyncEngine','duration':len(samples)/16000,'frames':frames},ensure_ascii=False));print(len(frames),len(samples)/16000)
