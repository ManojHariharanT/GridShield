"""Execute the original, byte-identical regression script with an authenticated URL opener."""
import json, runpy, sys, urllib.request
from http.cookiejar import CookieJar
from unittest.mock import patch
from tests.support import installation

def verify():
    with installation(network=True) as (url,setup):
        opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
        req=urllib.request.Request(url+'/api/setup',data=json.dumps(setup).encode(),headers={'Content-Type':'application/json'})
        with opener.open(req) as resp:
            token=json.load(resp)['csrf']
        opener.addheaders=[('X-CSRF-Token',token)]
        with patch.object(urllib.request,'_opener',opener),patch.object(sys,'argv',['test_real_consumers.py','--url',url]):
            try:
                runpy.run_module('test_real_consumers',run_name='__main__')
            except SystemExit as e:
                if e.code:
                    raise
if __name__=='__main__':
    verify()
