"""Offline tests. Simulated GATT and isolated install/registry state."""
import asyncio
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch, AsyncMock, MagicMock
import idle
import startup as A
from J20Hub import Hub, QApplication, Qt

ORIGINAL = bytes.fromhex('08 50 50 00 00 60 ea 00 00')

class Config(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(patch.stopall)
        self.store=Path(self.tmp.name)
        patch.object(idle.back,'base',self.store).start()
        patch.object(idle.asyncio,'sleep',new=AsyncMock()).start()
        patch.object(idle.back,'scan',new=AsyncMock(return_value=[
            NS(name='AL-J20-'+s,address=s) for s in 'LR'])).start()
        self.blocks=dict.fromkeys('LR',ORIGINAL)
        self.writes=[]
        self.skip=None
        def make(addr,name,s):
            async def write(packet):
                self.assertEqual(packet[:3],bytes.fromhex('33 ee 81'))
                self.assertTrue(idle.protocol.check(packet))
                self.assertEqual(packet[4:9],ORIGINAL[:5])
                self.assertTrue(list(self.store.glob('*/idle/'+s+'-original.bin')))
                self.writes.append(s)
                if s!=self.skip:self.blocks[s]=packet[4:-1]
            async def read(op, payload, retries):
                self.assertEqual((op,payload),(0xb3,[0]))
                return NS(opcode=0x19,payload=self.blocks[s])
            return NS(connect=AsyncMock(),disconnect=AsyncMock(),
                      info=NS(vid='1025',pid='2009',version='2.01'),
                      read_capabilities=AsyncMock(return_value=NS(macro_slots=[idle.back.slots[s]])),
                      request=read,_write_plain=write)
        patch.object(idle.back,'ControllerConnection',side_effect=make).start()

    def test_all_values(self):
        self.assertEqual(idle.decode(ORIGINAL),5)
        for n in range(31):
            block=idle.replace(ORIGINAL,n)
            self.assertEqual(idle.decode(block),n)
            self.assertEqual(block[:5],ORIGINAL[:5])
        self.assertEqual(idle.replace(ORIGINAL,0)[5:],b'\xff'*4)
        for bad in (31, -1, 1.5, True):
            with self.assertRaises(ValueError):idle.replace(ORIGINAL,bad)
        for bad in (b'',ORIGINAL[1:],ORIGINAL[:-1]+b'\x80'):
            with self.assertRaises(ValueError):idle.decode(bad)

    async def test_apply(self):
        snapshot=await idle.run(report=lambda s:None)
        self.assertFalse(self.writes)
        await idle.run('LR',5,snapshot,lambda s:None)
        self.assertFalse(self.writes)
        after=await idle.run('LR',30,snapshot,lambda s:None)
        self.assertEqual(self.writes,['L','R'])
        await idle.run('R',0,after,lambda s:None)
        self.assertEqual([idle.decode(self.blocks[s]) for s in 'LR'],[30,0])
        originals=list(self.store.glob('*/idle/*-original.bin'))
        self.assertEqual([p.read_bytes() for p in originals],[ORIGINAL,ORIGINAL])

    async def test_stale(self):
        original=await idle.run(report=lambda s:None)
        self.blocks['R']=idle.replace(ORIGINAL,3)
        with self.assertRaises(RuntimeError):await idle.run('LR',15,original,lambda s:None)
        self.assertFalse(self.writes)

    async def test_partial(self):
        self.skip='R'
        original=await idle.run(report=lambda s:None)
        with self.assertRaisesRegex(RuntimeError,'左侧已回读成功'):
            await idle.run('LR',15,original,lambda s:None)
        self.assertEqual(idle.decode(self.blocks['R']),5)


class Install(unittest.TestCase):
    def test_portable(self):
        with patch.object(A,'is_installed',return_value=False):
            with self.assertRaises(ValueError):A.set_enabled(True)

    def test_run(self):
        self.addCleanup(patch.stopall)
        patch.object(A,'registered',return_value=Path('D:/Game Tools/J20Hub/J20Hub.exe')).start()
        patch.object(A,'is_installed',return_value=True).start()
        fake=MagicMock()
        store={}
        def setvalue(k,name,z,kind,v):store[name]=v
        def getvalue(k,name):
            if name not in store:raise FileNotFoundError
            return store[name],None
        fake.SetValueEx.side_effect=setvalue
        fake.QueryValueEx.side_effect=getvalue
        fake.DeleteValue.side_effect=lambda k,name:store.pop(name)
        with patch.object(A,'winreg',fake):
            A.set_enabled(True)
            self.assertEqual(store[A.NAME],A.command())
            A.set_enabled(False)
            self.assertEqual(store,{})
            store[A.NAME]='unrelated'
            with self.assertRaises(ValueError):A.set_enabled(True)
            self.assertEqual(store[A.NAME],'unrelated')


class Settings(unittest.TestCase):
    def test_selection(self):
        app=QApplication.instance() or QApplication([])
        w=Hub(True)
        self.addCleanup(w.shutdown)
        w.setAttribute(Qt.WA_DontShowOnScreen)
        w.show()
        w.nav[5].click()
        app.processEvents()
        self.assertEqual(w.stack.currentIndex(),5)
        self.assertEqual(w.idleMinutes.count(),31)
        self.assertFalse(w.idleWrite.isEnabled())
        w.idle_records={'L':('a',ORIGINAL),'R':('b',idle.replace(ORIGINAL,30))}
        w.choose_idle()
        self.assertEqual(w.idleMinutes.currentIndex(),-1)
        w.idleTarget.setCurrentIndex(2)
        self.assertEqual(w.idleMinutes.currentText(),'30 分钟')
        self.assertTrue(w.idleWrite.isEnabled())
        w.idleMinutes.setCurrentIndex(30)
        with patch.object(w,'confirm',return_value=False),patch.object(w,'job') as job:
            w.idleWrite.click()
            job.assert_not_called()
        w.scanning=True
        w.connection_tick()
        self.assertFalse(w.idleWrite.isEnabled())

if __name__=='__main__':
    unittest.main(verbosity=2)
