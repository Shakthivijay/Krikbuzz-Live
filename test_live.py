import os, asyncio, time, unittest
os.environ['DB']=':memory:'
os.environ.pop('LLM_KEY',None)
from aiohttp.test_utils import TestServer,TestClient
import server as s

class Match(unittest.IsolatedAsyncioTestCase):
    def test_score(self):
        b=s.fresh()
        for r in ['Wd','1','2','0','4','6','W']: s.advance(b,r)
        self.assertEqual((b['overs'],b['runs'],b['wickets'],b['rate']),('1.0',14,1,14))
        self.assertEqual([s.bucket(n) for n in (5,6,10,11)],['0-5','6-10','6-10','11+'])
        for _ in range(9): s.advance(b,'W')
        self.assertTrue(b['done'])
        self.assertTrue(s.advance(s.fresh(1,2,1),'Wd')['done'])

    async def test_live(self):
        asyncio.get_running_loop().set_debug(False)
        async with TestClient(TestServer(s.app)) as c:
            root='/api/matches/demo/'
            for url in ['/', '/app.js','/style.css','/sw.js','/manifest.json','/field.svg','/icon.svg','/api/matches',root+'leaderboard',root+'chat']:
                self.assertEqual((await c.get(url)).status,200,url)
            self.assertEqual(await (await c.get('/api/health')).json(),{'status':'ok'})
            creds=dict(email='fan@example.org',name='Fan',password='testing123',role='admin')
            for action in ('signup','login'):
                result=await (await c.post('/api/auth/'+action,json=creds)).json()
                self.assertEqual(result['user']['role'],'fan')
            async def post(path,**data):
                return await c.post(root+path,json=data,headers={'Authorization':'Bearer '+result['token']})
            self.assertEqual((await post('simulate')).status,403)
            pick=dict(**s.upcoming(),bucket='0-5')
            self.assertEqual((await post('predictions',**pick)).status,200)
            self.assertEqual((await post('predictions',**pick)).status,409)
            while s.last['started']: s.tick('0')
            s.tick('Wd')
            self.assertEqual((await post('predictions',**pick)).status,409)
            for _ in range(6): s.tick('0')
            self.assertEqual(s.board()[0]['points'],10)
            self.assertEqual((await post('chat',text='you idiot')).status,422)
            for n in range(6):
                self.assertEqual((await post('chat',text='Great shot')).status,200 if n<5 else 429)
            self.assertIn("can't",(await (await post('ask',question='Who wins?')).json())['answer'])
            self.assertIn('Top scorer',(await (await post('ask',question='Who is the top scorer?')).json())['answer'])
            from unittest.mock import AsyncMock, patch
            with patch.object(s,'model',new=AsyncMock(return_value='3')):
                await s.narrate(s.last)
                self.assertIn('overs',s.replay(s.last['seq']-1)[0]['commentary'])
            with patch.object(s,'model',new=AsyncMock(return_value='9999')):
                self.assertNotIn('9999',await s.ask('who is the top scorer?'))
            with s.db: s.sql("update users set role='admin' where id=?",result['user']['id'])
            self.assertEqual((await post('simulate')).status,200)
            async def connect(seq): return await c.ws_connect('/ws?matchId=demo&since='+str(seq))
            start=s.last['seq']
            clients=await asyncio.gather(*(connect(start) for _ in range(50)))
            async def read(ws,seq):
                while True:
                    b=await ws.receive_json(timeout=4)
                    if b['type']=='ball':
                        self.assertEqual(b['seq'],seq)
                        return time.time()*1000-b['ts']
            delays=[]
            for n in range(1,4):
                delays.extend(await asyncio.gather(*(read(ws,start+n) for ws in clients)))
            print('50 clients, 150 deliveries, worst ms',round(max(delays),2))
            self.assertLess(max(delays),1000)
            await clients[0].close()
            for _ in range(4): s.tick('0')
            seq=start+3
            replay=(await (await c.get(root+'balls?since='+str(seq))).json())['balls']
            self.assertEqual([b['seq'] for b in replay],list(range(seq+1,seq+5)))
            ws=await connect(seq)
            s.tick('1')
            for n in range(1,6): await read(ws,seq+n)
            await asyncio.gather(*(socket.close() for socket in clients+[ws]))

if __name__=='__main__': unittest.main()
