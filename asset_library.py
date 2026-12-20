"""User-authorized local Foley import. Never downloads or executes content."""
import subprocess,hashlib,json,uuid,wave
from pathlib import Path
from acoustics import BASE,CACHE,pair_key
def import_sample(source,a,b,action,license,origin,author,ffmpeg):
 if a not in BASE or b not in BASE or action not in ('impact','roll'):raise ValueError('Unknown material pair or action.')
 if license not in ('CC0','CC BY','Own recording','Commercial permission') or not origin.strip():raise ValueError('Declare source and commercial-use rights.')
 if license=='CC BY' and not author.strip():raise ValueError('CC BY requires creator credit.')
 source=Path(source)
 if not source.is_file():raise ValueError('Choose an existing audio file.')
 CACHE.mkdir(parents=True,exist_ok=True)
 dest=CACHE/f'{pair_key(a,b)}__{action}__{uuid.uuid4().hex[:8]}.wav'
 try:
  subprocess.run([ffmpeg,'-v','error','-y','-i',str(source),'-vn','-t','5','-ac','1','-ar','24000','-c:a','pcm_s16le',str(dest)],capture_output=True,check=True,timeout=60)
  with wave.open(str(dest)) as w:
   if w.getnframes()<1200:raise ValueError('Clip shorter than 50 ms.')
  dest.with_suffix('.json').write_text(json.dumps(dict(license=license,source=origin,author=author,sha256=hashlib.sha256(dest.read_bytes()).hexdigest()),indent=2),encoding='utf-8')
  return dest
 except Exception:
  dest.unlink(missing_ok=True);raise
