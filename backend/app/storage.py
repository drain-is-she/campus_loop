"""Private storage adapter. Supabase Storage in configured mode, local volume in demo mode."""
import os
from pathlib import Path
import httpx

BUCKET=os.getenv('SUPABASE_STORAGE_BUCKET','campusloop-private')
ROOT=Path(os.getenv('UPLOAD_DIR','uploads'))
ROOT.mkdir(exist_ok=True)

def remote(): return bool(os.getenv('SUPABASE_URL') and os.getenv('SUPABASE_SERVICE_ROLE_KEY'))
def _url(key): return os.getenv('SUPABASE_URL','').rstrip('/')+f'/storage/v1/object/{BUCKET}/{key}'
def _headers(content_type=None):
    secret=os.getenv('SUPABASE_SERVICE_ROLE_KEY','')
    h={'apikey':secret,'Authorization':'Bearer '+secret}
    if content_type: h['Content-Type']=content_type
    return h
def put(key:str,content:bytes,content_type:str):
    if remote():
        response=httpx.post(_url(key),headers=_headers(content_type),content=content,timeout=30)
        response.raise_for_status()
    else:
        (ROOT/key).write_bytes(content)
def get(key:str):
    if remote():
        response=httpx.get(_url(key),headers=_headers(),timeout=30)
        response.raise_for_status()
        return response.content
    return (ROOT/key).read_bytes()
