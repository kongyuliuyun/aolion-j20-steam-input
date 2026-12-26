from pad import DS
GUID='0300000055f00000204a000000000000'
MAPPING=GUID+',J20 Paddle Bridge,a:b1,b:b2,x:b0,y:b3,back:b8,start:b9,guide:b12,leftstick:b10,rightstick:b11,leftshoulder:b4,rightshoulder:b5,lefttrigger:a3,righttrigger:a4,leftx:a0,lefty:a1,rightx:a2,righty:a5,dpup:h0.1,dpright:h0.2,dpdown:h0.4,dpleft:h0.8,paddle1:b7,paddle2:b6,platform:Windows,'
NEUTRAL=bytes.fromhex('00000f808080800000')
# The J20 receiver sends digital LT/RT in bits 8/9, but analog RT before LT.
LT_OFFSET, RT_OFFSET = 8, 7
pairs=[0x2040,0x4080]
class Translator:
 def __init__(self):
  self.prev=0
  self.paddles=0
 def convert(self,b):
  if len(b)!=9:raise ValueError('Expected 9 byte report')
  raw=bits=int.from_bytes(b[:2],'little')
  for i,pair in enumerate(pairs):
   flag=1<<i
   if bits&pair!=pair:self.paddles&=~flag
   elif not self.prev&pair:self.paddles|=flag
   if self.paddles&flag:bits&=~pair
  self.prev=raw
  hat=b[2]&15
  buttons=(hat if hat<8 else 8)|(self.paddles<<10)
  for src,dst in ((0,5),(1,6),(3,4),(4,7),(6,8),(7,9),(10,12),(11,13),(13,14),(14,15)):
   buttons|=((bits>>src)&1)<<dst
  lt=b[LT_OFFSET] or (255 if bits&256 else 0)
  rt=b[RT_OFFSET] or (255 if bits&512 else 0)
  return DS(*b[3:7],buttons,int(bool(bits&0x9000)),lt,rt)
