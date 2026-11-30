import os, sys, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

TMP = tempfile.TemporaryDirectory()
os.environ['GRABBER_DATA'] = TMP.name
os.environ['GRABBER_PASSWORD'] = 'test-password-123456789'
os.environ['GRABBER_HOSTS'] = 'testserver,localhost'
import app

AUTH = ('dexatron', os.environ['GRABBER_PASSWORD'])
HEADERS = {'X-Grabber-Request': '1'}
URL = 'https://youtu.be/abcdefghijk'

def fake_command(job, folder):
    suffix = {'video':'mp4','mp3':'mp3','wav':'wav','thumbnail':'jpg','subtitles':'vtt'}[job['mode']]
    return [sys.executable,'-c','from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(b"test media")',str(folder / ('test.' + suffix))]

class Tests(unittest.TestCase):
    def test_url_validation(self):
        for url in (URL, 'https://www.youtube.com/watch?v=abcdefghijk&list=ignored', 'https://youtube.com/shorts/abcdefghijk'):
            self.assertEqual(app.normalize_url(url),'https://www.youtube.com/watch?v=abcdefghijk')
        for url in ('https://youtube.com.evil.test/watch?v=abcdefghijk','https://127.0.0.1','https://youtube.com/playlist?list=x','https://user@youtube.com/watch?v=abcdefghijk','http://youtu.be/abcdefghijk','https://youtube.com:123/watch?v=abcdefghijk'):
            with self.assertRaises(ValueError): app.normalize_url(url)
    def test_command(self):
        job={'mode':'video','quality':720,'start':2,'end':5,'url':URL}
        cmd=app.command(job,Path('/tmp/output'))
        self.assertIn('bv*[height<=720]+ba/b[height<=720]',cmd)
        self.assertIn('*2-5',cmd)
        self.assertEqual(cmd[-2:],['--',URL])
    def test_api_workflow(self):
        # Simulated subprocess and disk size: real YouTube not contacted.
        with patch.object(app,'command',fake_command), patch.object(app.shutil,'disk_usage',return_value=type('Disk',(),{'free':10*1024**3})()):
            with TestClient(app.app) as client:
                self.assertEqual(client.get('/').status_code,401)
                self.assertEqual(client.get('/',auth=AUTH).status_code,200)
                self.assertEqual(client.get('/',auth=AUTH,headers={'host':'evil.test'}).status_code,400)
                payload={'urls':[URL], 'authorized':True}
                self.assertEqual(client.post('/api/jobs',auth=AUTH,json=payload).status_code,403)
                self.assertEqual(client.post('/api/jobs',auth=AUTH,headers=HEADERS,json={**payload,'authorized':False}).status_code,400)
                self.assertEqual(client.post('/api/jobs',auth=AUTH,headers=HEADERS,json={**payload,'start':10,'end':5}).status_code,400)
                self.assertEqual(client.post('/api/jobs',auth=AUTH,headers=HEADERS,json={**payload,'urls':['https://example.com']}).status_code,400)
                ids=[]
                for mode in ['video','mp3','wav','thumbnail','subtitles']:
                    r=client.post('/api/jobs',auth=AUTH,headers=HEADERS,json={**payload,'urls':[URL,URL],'mode':mode})
                    self.assertEqual(r.status_code,200,r.text); self.assertEqual(len(r.json()['ids']),1); ids+=r.json()['ids']
                deadline=time.monotonic()+15
                while time.monotonic()<deadline:
                    rows=client.get('/api/jobs',auth=AUTH).json(); jobs=[j for j in rows if j['id'] in ids]
                    if len(jobs)==5 and all(j['status']=='done' for j in jobs): break
                    time.sleep(.1)
                self.assertTrue(all(j['status']=='done' for j in jobs),jobs)
                for j in jobs:
                    name=j['files'][0]['name']; route=f"/api/jobs/{j['id']}/files/{name}"
                    self.assertEqual(client.get(route).status_code,401)
                    self.assertEqual(client.get(route,auth=AUTH).content,b'test media')
                    self.assertEqual(client.get(f"/api/jobs/{j['id']}/files/job.log",auth=AUTH).status_code,404)
                    self.assertEqual(client.delete(f"/api/jobs/{j['id']}",auth=AUTH,headers=HEADERS).status_code,200)
                self.assertEqual(client.get('/api/jobs',auth=AUTH).json(),[])
if __name__=='__main__': unittest.main()
