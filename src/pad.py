import ctypes as c,os,time,sys
from pathlib import Path
P=c.c_void_p
class DS(c.Structure):
 _fields_=[('lx',c.c_ubyte),('ly',c.c_ubyte),('rx',c.c_ubyte),('ry',c.c_ubyte),('buttons',c.c_uint16),('special',c.c_ubyte),('lt',c.c_ubyte),('rt',c.c_ubyte)]
def ok(code):
 if code!=0x20000000:raise RuntimeError('ViGEm '+hex(code&0xffffffff))
VID,PID=0xf055,0x4a20
class Pad:
 def __init__(self):
  d=self.d=c.CDLL(str(Path(__file__).with_name('ViGEmClient.dll').resolve()))
  d.vigem_alloc.restype=d.vigem_target_ds4_alloc.restype=P
  self.client=p=P(d.vigem_alloc())
  ok(d.vigem_connect(p))
  self.target=t=P(d.vigem_target_ds4_alloc())
  d.vigem_target_set_vid(t,VID);d.vigem_target_set_pid(t,PID)
  ok(d.vigem_target_add(p,t))
  self.send(DS(128,128,128,128,8))
 def send(self,r):ok(self.d.vigem_target_ds4_update(self.client,self.target,r))
 def close(self):
  d=self.d
  d.vigem_target_remove(self.client,self.target)
  d.vigem_target_free(self.target)
  d.vigem_disconnect(self.client)
  d.vigem_free(self.client)
