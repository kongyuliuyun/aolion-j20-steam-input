"""Offline checks. Never connect to a physical device or send real keys."""
import asyncio
from unittest.mock import patch, Mock, AsyncMock
from types import SimpleNamespace as Obj
import unittest
from J20Hub import Hub, QApplication, Qt
import duolink as D
import engine as E
from translate import NEUTRAL, Translator


def frame(bits=0, **fields):
    b = bytearray(NEUTRAL)
    b[:2] = bits.to_bytes(2, 'little')
    for k,v in fields.items():
        b[dict(hat=2,lx=3,ly=4,rx=5,ry=6,lt=8,rt=7)[k]] = v
    return bytes(b)


class Pipeline(unittest.TestCase):
    def setUp(self):
        self.e = E.Engine()

    def test_trigger_reports(self):
        # Real 0079:181C packets, with sticks centered for replay.
        # Single presses, both orders of release, unequal levels and bit-only input.
        t=Translator()
        for data,expected in [
            ('00010f8080808000ff',(255,0)),
            ('00000f808080800000',(0,0)),
            ('00020f80808080ff00',(0,255)),
            ('00030f80808080ffff',(255,255)),
            ('00010f8080808000ff',(255,0)),
            ('00030f80808080ffff',(255,255)),
            ('00020f80808080ff00',(0,255)),
            ('00030f8080808040bf',(191,64)),
            ('00000f808080800021',(33,0)),
            ('00000f808080803a00',(0,58)),
            ('00010f808080800000',(255,0)),
            ('00020f808080800000',(0,255)),
            ('00000f808080800000',(0,0))]:
            b=bytes.fromhex(data)
            r=t.convert(b)
            self.assertEqual((r.lt,r.rt),expected,data)
            self.assertEqual(r.buttons,8)
            active=E.decode(b,t.paddles)
            for rules in ({},{'ML':'R5'}):
                out=E.remap(r,active,rules)
                self.assertEqual((out.lt,out.rt),expected)
            self.e.activity=(0.,0.)
            self.e.track(NEUTRAL,b,1.)
            self.assertEqual(self.e.activity,tuple(float(x>24) for x in expected))

    def test_trigger_remapping(self):
        t=Translator()
        for data,key,target in [('00010f8080808000ff','b8',(0,255)),
                                ('00020f80808080ff00','b9',(255,0))]:
            b=bytes.fromhex(data)
            r=t.convert(b)
            active=E.decode(b,t.paddles)
            self.assertEqual(active,{key})
            self.assertEqual(E.keyboard(active,{'b8':'A','b9':'B'}),{65 if key=='b8' else 66})
            disabled=E.remap(r,active,{key:'禁用'})
            self.assertEqual((disabled.lt,disabled.rt),(0,0))
            swapped=E.remap(r,active,{'b8':'RT','b9':'LT'})
            self.assertEqual((swapped.lt,swapped.rt),target)

    def test_each_side(self):
        e = self.e
        for i,buttons in enumerate(((6,8,10,13), (0,1,3,4,7,9,11,14))):
            cases = [frame(1<<x) for x in buttons]
            cases += ([frame(hat=2),frame(lx=67),frame(ly=215),frame(lt=145)],
                      [frame(rx=40),frame(ry=200),frame(rt=243)])[i]
            for sample in cases:
                e.activity = (0.,0.)
                e.track(NEUTRAL, sample, 7.)
                e.track(sample, sample, 9.)
                e.track(sample, NEUTRAL, 10.)
                self.assertEqual(e.activity, [(7.,0.), (0.,7.)][i])
        e.activity = (0.,0.)
        e.track(NEUTRAL, bytes.fromhex('00000f777180800000'), 11.)
        e.track(NEUTRAL, frame(0x9000), 11.)
        self.assertEqual(e.activity, (0.,0.))
        e.track(NEUTRAL, frame(0x60c0), 12.)
        self.assertEqual(e.activity,(12.,12.))

    def test_full_stall_resume(self):
        e = self.e
        e.configure(True,True,{'ML':'F24'}, {})
        e.pad = pad = Mock()
        d = Mock()
        d.read.side_effect = [NEUTRAL,frame(0x2040),b'',b'',b'',frame(0x2040),NEUTRAL,b'']
        with patch.object(E.time,'monotonic',side_effect=[1.,1.,1.1,1.2,1.8,1.9,2.,2.1,5.2]), \
             patch.object(E.C.windll.user32,'keybd_event') as emit:
            with self.assertRaisesRegex(OSError,'重试'):
                e._read(d)
            self.assertEqual([(x.args[0],x.args[2]) for x in emit.call_args_list], [(135,0),(135,2)]*2)
        self.assertEqual([r.args[0].buttons for r in pad.send.call_args_list],[8,1032,8,1032,8,8])
        self.assertEqual(bytes(pad.send.call_args_list[2].args[0]),bytes(Translator().convert(NEUTRAL)))
        self.assertEqual([r[1] for r in list(e.events.queue) if r[0]=='hid'],[True,False,True,False])
        self.assertFalse(e.held)
        pad.close.assert_not_called()
        e._expire_pad(12.2)
        pad.close.assert_called_once()

    def test_no_false_connection(self):
        d=Mock()
        d.read.return_value=b''
        with patch.object(E.time,'monotonic',side_effect=[0.,3.5]):
            with self.assertRaises(OSError):self.e._read(d)
        self.assertTrue(self.e.events.empty())

    def test_manual_reopen(self):
        e=self.e
        first,second=Mock(),Mock()
        e.configure(True,False,{}, {})
        e.pad=pad=Mock()
        def reset(*args):
            e.reopen.set()
            return frame(64)
        def stop(*args):
            e.stop.set()
            return b''
        first.read.side_effect=reset
        second.read.side_effect=stop
        with patch.object(E.hid,'enumerate',return_value=[dict(usage=5,path=b'dummy')]), \
             patch.object(E.hid,'device',side_effect=[first,second]):
            e.loop()
        for d in (first,second):
            d.close.assert_called_once()
            d.open_path.assert_called_once()
        self.assertEqual([r.args[0].buttons for r in pad.send.call_args_list],[8,8])
        pad.close.assert_called_once()

    def test_held_button_kept_even_if_other_side_idles(self):
        e=self.e
        e.configure(True,False,{}, {})
        e.pad=pad=Mock()
        d=Mock()
        d.read.side_effect=[NEUTRAL,frame(64),frame(64),frame(64),frame(64),frame(192),OSError()]
        with patch.object(E.time,'monotonic',side_effect=[1.,1.,1.1,1.4,1.8,2.2,2.5]):
            with self.assertRaises(OSError):e._read(d)
        self.assertEqual([r.args[0].buttons for r in pad.send.call_args_list],[8,264,776])


class Wireless(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.known=patch.object(D,'known',return_value=True)
        self.known.start()
        self.addCleanup(self.known.stop)
        self.scan=patch.object(D.back,'scan',new=AsyncMock(return_value=[
            Obj(address=s,name='AL-J20-'+s,device=s) for s in 'LR'])).start()
        self.addCleanup(patch.stopall)
        self.links=[Obj(connect=AsyncMock(),read_info=AsyncMock(),disconnect=AsyncMock(),
                        info=Obj(vid='1025',pid='2009',version='2.01'),side=s,connected=True,
                        read_capabilities=AsyncMock(return_value=Obj(macro_slots=[D.back.slots[s]]))) for s in 'LR']
        self.factory=patch.object(D.back,'ControllerConnection',side_effect=self.links).start()

    def status(self, value, side='L'):
        proto = D.back.proto
        data = bytes([9,223,170,0,value,2,0,0,0,93 if side=='L' else 94])
        return proto.parse_frame_plain(proto.build(proto.OP_WRAPPER,data,3))

    def test_levels_and_charging(self):
        for bars, status in enumerate((0,32,64,128),1):
            for charging in (False,True):
                for side in 'LR':
                    f=self.status(status | int(charging)*16 | 7,side)
                    self.assertEqual(D.decode_battery(f,side),D.Battery(bars,charging))
        self.assertFalse(D.decode_battery(self.status(96),'L').bars)
        self.assertFalse(D.decode_battery(self.status(128),'R').bars)
        from dataclasses import replace
        f=self.status(48)
        for bad in (replace(f,crc_ok=False),replace(f,payload=f.payload[:-1]),
                    replace(f,opcode=0),replace(f,length=16),replace(f,payload=bytes(9)+b']')):
            self.assertFalse(D.decode_battery(bad,'L').bars)

    async def test_battery_two_sides(self):
        for link,code in zip(self.links,(0x30,0x50)):
            link.request=AsyncMock(return_value=self.status(code,link.side))
        seen={}
        await D.batteries(seen.__setitem__)
        self.assertEqual(seen,{'L':D.Battery(2,True),'R':D.Battery(3,True)})
        for link in self.links:
            link.request.assert_awaited_once_with(0x1D,D.back.proto.HEARTBEATS['settings'])
            link.disconnect.assert_awaited_once()

    async def test_battery_retry(self):
        left,right=self.scan.return_value
        self.scan.side_effect=[[left],[left,right]]
        for link,code in zip(self.links,(0x20,0x80)):
            link.request=AsyncMock(return_value=self.status(code,link.side))
        seen={}
        await D.batteries(seen.__setitem__)
        self.assertEqual(self.scan.await_count,2)
        self.assertEqual(seen,{'L':D.Battery(2),'R':D.Battery(4)})
        for link in self.links:link.connect.assert_awaited_once()

    async def test_single_battery(self):
        self.scan.return_value.pop()
        self.links[0].request=AsyncMock(return_value=self.status(0x40))
        seen={}
        with patch.object(D,'known',return_value=False):
            await D.batteries(seen.__setitem__)
            self.factory.assert_not_called()
            self.assertEqual(seen['L'].message,'请手动刷新')
            await D.batteries(seen.__setitem__,manual=True)
        self.assertEqual(seen['L'],D.Battery(3))
        self.assertEqual(seen['R'].message,'未检测到')

    async def test_battery_failures(self):
        seen={}
        self.links[0].connect.side_effect=TimeoutError()
        self.links[1].request=AsyncMock(return_value=self.status(0x80,'R'))
        await D.batteries(seen.__setitem__)
        self.assertEqual(seen['R'],D.Battery(4))
        self.assertEqual(seen['L'].message,'连接失败')
        self.links[0].disconnect.assert_awaited_once()
        self.scan.side_effect=OSError()
        await D.batteries(seen.__setitem__)
        self.assertTrue(all(x.message=='蓝牙不可用' for x in seen.values()))

    async def test_battery_duplicate(self):
        self.scan.return_value *= 2
        seen={}
        await D.batteries(seen.__setitem__,manual=True)
        self.factory.assert_not_called()
        self.assertTrue(all(seen[s].message=='多个设备' for s in 'LR'))

    async def test_cancel_both(self):
        ready=asyncio.Event()
        task=asyncio.create_task(D.session(lambda s:ready.set() if '响应' in s else None))
        await asyncio.wait_for(ready.wait(),1.)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):await task
        for link in self.links:
            link.read_info.assert_awaited_once()
            link.disconnect.assert_awaited_once()

    async def test_duplicate(self):
        self.scan.return_value.append(Obj(name='AL-J20-R',address='another'))
        with self.assertRaises(D.LinkError):await D.session(lambda s:None)
        self.links[0].connect.assert_not_called()

    async def test_passive_scan(self):
        self.scan.return_value[0].rssi=-57
        self.scan.return_value.pop()
        self.assertEqual(await D.observe(),['蓝牙可见  -57 dBm','未见蓝牙广播'])
        with patch.object(D,'known',return_value=False):
            self.assertEqual((await D.observe())[0],'同名设备未核实')
        self.factory.assert_not_called()

    async def test_unknown(self):
        with patch.object(D,'known',return_value=False):
            with self.assertRaises(D.LinkError):await D.session(lambda s:None)
        self.factory.assert_not_called()

    async def test_wrong_firmware(self):
        self.links[1].info.version='2.20'
        with self.assertRaises(D.LinkError):await D.session(lambda s:None)
        for link in self.links:
            link.read_info.assert_not_awaited()
            link.disconnect.assert_awaited_once()

    async def test_no_input(self):
        guard=D.DuoLink(E.Engine())
        self.assertFalse(guard.active())
        with patch.object(D.time,'monotonic',return_value=100.):
            guard.engine.activity=(0.,41.)
            self.assertTrue(guard.active())
            guard.engine.activity=(40.,0.)
            self.assertFalse(guard.active())


class UI(unittest.TestCase):
    def test_battery_overview(self):
        app=QApplication.instance() or QApplication([])
        w=Hub(True)
        self.addCleanup(w.shutdown)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.resize(900,540)
        w.show()
        app.processEvents()
        self.assertLessEqual(w.minimumSizeHint().height(),540)
        w.e.events.put(('battery','L',D.Battery(2,True)))
        w.e.events.put(('battery','R',D.Battery(message='未检测到')))
        w.tick()
        left,right=[w.power_fields[s][1] for s in 'LR']
        self.assertIn('充电中',left.text())
        self.assertEqual(right.text(),'未检测到')
        w.power_tick(w.power_expiry['L']+1)
        self.assertEqual(left.text(),'已过期')
        w.testing=False
        w.power_due=0
        with patch.object(w,'refresh_power') as refresh:
            w.tuck()
            w.connection_tick()
            w.show()
            w.busy=True
            w.connection_tick()
            w.busy=False
            w.scanning=True
            w.connection_tick()
            refresh.assert_not_called()
            w.scanning=False
            w.connection_tick()
            refresh.assert_called_once_with(False)
        w.testing=True

    def test_diagnostics(self):
        app=QApplication.instance() or QApplication([])
        w=Hub(True)
        self.addCleanup(w.shutdown)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.resize(900,540)
        w.show()
        w.nav[4].click()
        app.processEvents()
        self.assertEqual(w.stack.currentIndex(),4)
        self.assertFalse(w.guard.isChecked() or w.duo.running or w.warn.isChecked())
        w.e.events.put(('hid',True,''))
        w.tick()
        w.e.track(NEUTRAL,frame(64),w.since+1)
        w.connection_tick()
        self.assertIn('已收到',w.halves[0].text())
        self.assertIn('等待输入',w.halves[1].text())
        w.e.activity=(1.,2.)
        w.resetCheck.click()
        self.assertIn('等待输入',w.halves[0].text())
        w.warn.setChecked(True)
        w.warning_start=10.
        with patch.object(w.tray,'showMessage') as message:
            w.check_warning(249.,(10.,248.))
            message.assert_not_called()
            w.check_warning(250.,(10.,249.))
            w.check_warning(251.,(10.,250.))
            message.assert_called_once()
            self.assertIn('左侧',message.call_args.args[0])
        w.recover.click()
        self.assertTrue(w.e.reopen.is_set())
        w.e.events.put(('hid',False,'断流'))
        w.tick()
        self.assertIn('等待接收器',w.halves[1].text())


if __name__ == '__main__':
    unittest.main(verbosity=2)
