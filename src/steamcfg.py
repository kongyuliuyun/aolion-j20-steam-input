import os,winreg,re,subprocess,time,json
from pathlib import Path
from translate import *
base=Path(os.environ['LOCALAPPDATA'])/'J20Mapper'/'Paddles'
def locate():
 try:
  with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as k:
   path=Path(winreg.QueryValueEx(k,'SteamPath')[0])
  if path.is_absolute() and (path/'steam.exe').is_file():
   return path
 except (OSError, TypeError, ValueError):
  pass
 return None

def config_path(steam):
 if not steam:raise RuntimeError('未检测到 Steam，仍可使用键盘映射和蓝牙设置。')
 cfg=steam/'config/config.vdf'
 if not cfg.is_file():raise RuntimeError('未找到 Steam 配置，请先登录 Steam，再重新打开此页。')
 return cfg

sdl=rb'(?i)"SDL_GamepadBind"\s*"([^"]*)"'
black=rb'(?im)^\s*"controller_blacklist"[ \t]*"([^"]*)"'
def fields(data):
 rows=list(re.finditer(sdl,data));bl=list(re.finditer(black,data))
 if len(rows)!=1 or len(bl)>1: raise ValueError('Steam config format not supported')
 return rows[0],bl[0] if bl else None
def modify(data,on):
 m,b=fields(data)
 rows=m[1].split(b'\n')
 match=lambda z:bool(re.match(rb'(?i)0300[0-9a-f]{4}55f00000204a000000000000,',z))
 if any(match(z) and b'J20 Paddle Bridge' not in z for z in rows):raise ValueError('Virtual ID already in use')
 rows=[r for r in rows if not match(r)]
 if on:rows.append(MAPPING.encode())
 st=b'\n'.join(rows)
 data=data[:m.start(1)]+st+data[m.end(1):]
 m,b=fields(data)
 flags=[x for x in (b[1].split(b',') if b else []) if x and not re.fullmatch(rb'(?i)0?79/181c',x.strip())]
 if on:flags.append(b'79/181c')
 if b:
  if not flags and not on and (base/'before.json').exists() and json.loads((base/'before.json').read_text())['black'] is None:
   start=data.rfind(b'\n',0,b.start(1))+1
   return data[:start]+data[data.index(b'\n',b.end(1))+1:]
  return data[:b.start(1)]+b','.join(flags)+data[b.end(1):]
 if on:
  pos=data.rfind(b'\n',0,m.start())+1
  data=data[:pos]+b'\t"controller_blacklist"\t\t"79/181c"\n'+data[pos:]
 return data
def running():
 return b'steam.exe' in subprocess.check_output([str(Path(os.environ['SystemRoot'])/'System32/tasklist.exe'),'/FI','IMAGENAME eq steam.exe','/NH'],creationflags=0x8000000).lower()
def patch(on,cfg):
 if running():raise RuntimeError('请先从托盘完全退出 Steam。')
 old=cfg.read_bytes()
 m,b=fields(old)
 base.mkdir(exist_ok=True,parents=True)
 backup=base/'before.json'
 if not backup.exists():
  if b and b'79/181c' in b[1].lower():raise ValueError('Device already excluded')
  with backup.open('x',encoding='utf8') as f:json.dump({'mapping':m[1].decode(),'black':b[1].decode() if b else None},f)
 data=modify(old,on)
 if data==old:return
 if running() or cfg.read_bytes()!=old:raise RuntimeError('Steam 配置正在改变，请重试。')
 tmp=cfg.with_name('config.j20.'+str(time.time_ns())+'.tmp')
 with tmp.open('xb') as f:f.write(data)
 tmp.replace(cfg)
 assert cfg.read_bytes()==data
def restart(on):
 steam=locate()
 cfg=config_path(steam)
 with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as k:
  try:game=winreg.QueryValueEx(k,'RunningAppID')[0]
  except FileNotFoundError:game=0
 if game:raise ValueError('请先关闭正在运行的 Steam 游戏。')
 was=running()
 def start(*args):subprocess.Popen([str(steam/'steam.exe'),*args],cwd=steam,creationflags=0x8000000)
 if was:
  start('-shutdown')
  for i in range(60):
   time.sleep(.75)
   if not running():break
  else:raise RuntimeError('Steam 未退出，请检查 Steam。')
  time.sleep(1)
 try:patch(on,cfg)
 finally:
  if was and not running():start('-silent')
