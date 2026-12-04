import os, tempfile
os.environ['DATABASE_URL'] = 'sqlite:///' + tempfile.mktemp(suffix='.db')
os.environ['UPLOAD_DIR'] = tempfile.mkdtemp()
os.environ['DEMO_MODE'] = 'true'
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models import User, Profile

client=TestClient(app)
with SessionLocal() as db:
    for i in range(1,5):
        u=User(auth_id=f'test-{i}',email=f'test{i}@bennett.edu.in',verified=True,role='admin' if i==4 else 'student')
        db.add(u); db.flush(); db.add(Profile(user_id=u.id,display_name=f'Test Student {i}'))
    db.commit()

def auth(i): return {'X-Demo-User':str(i)}
def test_auth_and_item_ownership():
    assert client.get('/users/me').status_code==401
    r=client.post('/items',headers=auth(1),json={'name':'Test calculator','category':'Scientific calculators','pickup_location':'Library'})
    assert r.status_code==201
    item=r.json()['id']
    assert client.patch(f'/items/{item}',headers=auth(2),json={'name':'Stolen'}).status_code==403
    assert client.get(f'/items/{item}').json()['name']=='Test calculator'

def test_list_pagination_rejects_invalid_bounds():
    for path in ['/items','/item-requests','/lost','/found','/resources']:
        for params in [{'offset':-1},{'limit':0},{'limit':101}]:
            response=client.get(path,params=params)
            assert response.status_code==422,(path,params,response.text)
        assert client.get(path,params={'offset':0,'limit':100}).status_code==200

def test_borrow_lifecycle_and_conflict():
    item=client.get('/items',params={'q':'Test calculator'}).json()[0]['id']
    a=client.post(f'/items/{item}/request',headers=auth(2),json={'message':'Exam tomorrow'}).json()['id']
    b=client.post(f'/items/{item}/request',headers=auth(3),json={'message':'Need it too'}).json()['id']
    assert client.post(f'/borrow/{a}/accept',headers=auth(2)).status_code==403
    assert client.post(f'/borrow/{a}/accept',headers=auth(1)).json()['status']=='accepted'
    assert client.post(f'/borrow/{b}/accept',headers=auth(1)).status_code==409
    assert client.post(f'/borrow/{a}/handover',headers=auth(1)).json()['status']=='borrowed'
    assert client.post(f'/borrow/{a}/request-return',headers=auth(2)).json()['status']=='return_requested'
    assert client.post(f'/borrow/{a}/confirm-return',headers=auth(1)).json()['status']=='returned'
    assert client.get(f'/items/{item}').json()['status']=='available'
    assert 'Campus Helper' in client.get('/users/me',headers=auth(2)).json()['badges']
    assert client.post(f'/borrow/{a}/review',headers=auth(2),json={'rating':5,'comment':'Great'}).status_code==201
    assert any(n['type']=='borrow_update' for n in client.get('/notifications',headers=auth(2)).json())

def test_lost_match_and_claim_privacy():
    lost=client.post('/lost',headers=auth(1),json={'name':'Black HP charger','category':'Electronics','description':'Laptop charger','color':'Black','brand':'HP','location':'Library','private_details':'Small scratch under plug'}).json()
    found=client.post('/found',headers=auth(2),json={'name':'Black HP charger','category':'Electronics','description':'Laptop charger','color':'Black','brand':'HP','location':'Library'}).json()
    assert found['private_details'] == ''
    public=client.get('/found').json()
    assert all(x['private_details'] is None for x in public)
    assert client.get('/matches',headers=auth(1)).json()
    claim=client.post(f"/claims/{found['id']}",headers=auth(1),json={'answer':'Small scratch under plug'}).json()['id']
    assert client.post(f'/claims/{claim}/verify',headers=auth(1)).status_code==403
    assert client.post(f'/claims/{claim}/verify',headers=auth(2)).status_code==200
    assert client.post(f'/claims/{claim}/return',headers=auth(2)).status_code==200

def test_pdf_upload_and_search():
    import fitz
    doc=fitz.open();page=doc.new_page();page.insert_text((50,50),'Q1. Explain DFA minimization with an example.')
    pdf=doc.tobytes()
    data={'title':'Automata test paper','subject':'Automata Theory','exam_type':'End-Sem Paper','academic_year':'2025','semester':'4','authorized':'true'}
    r=client.post('/resources/upload',headers=auth(1),data=data,files={'file':('paper.pdf',pdf,'application/pdf')})
    assert r.status_code==201,r.text
    rid=r.json()['id']
    assert client.post('/resources/upload',headers=auth(1),data=data,files={'file':('same.pdf',pdf,'application/pdf')}).status_code==409
    assert client.get(f'/resources/{rid}/file',headers=auth(1)).status_code==200
    assert client.get('/resources/search',params={'q':'DFA minimization'}).json()
    assert client.get('/search',params={'q':'Automata paper'}).json()['resources']

def test_messages_are_private():
    convo=client.post('/messages/conversations/2',headers=auth(1)).json()['id']
    assert client.post(f'/messages/{convo}',headers=auth(1),json={'body':'Meet at library'}).status_code==201
    assert client.get(f'/messages/{convo}',headers=auth(2)).status_code==200
    assert client.get(f'/messages/{convo}',headers=auth(3)).status_code==403

def test_image_upload_permissions_and_validation():
    item=client.get('/items',params={'q':'Test calculator'}).json()[0]['id']
    fake=b'not-an-image'
    assert client.post(f'/items/{item}/images',headers=auth(1),files={'file':('bad.png',fake,'image/png')}).status_code==415
    from PIL import Image
    import io
    output=io.BytesIO();Image.new('RGB',(2,2),'purple').save(output,format='PNG');png=output.getvalue()
    assert client.post(f'/items/{item}/images',headers=auth(2),files={'file':('test.png',png,'image/png')}).status_code==403
    response=client.post(f'/items/{item}/images',headers=auth(1),files={'file':('test.png',png,'image/png')})
    assert response.status_code==201
    image_id=response.json()['id']
    assert client.get(f'/items/{item}/images/{image_id}').status_code==401
    assert client.get(f'/items/{item}/images/{image_id}',headers=auth(2)).content==png

def test_admin_role_gate():
    assert client.get('/admin',headers=auth(1)).status_code==403
    assert client.get('/admin',headers=auth(4)).status_code==200
    item=client.post('/items',headers=auth(1),json={'name':'Reported item','category':'Other','pickup_location':'Library'}).json()['id']
    report=client.post('/reports',headers=auth(2),json={'target_type':'item','target_id':item,'reason':'Misleading listing'}).json()['id']
    assert client.post(f'/admin/reports/{report}/remove-target',headers=auth(1)).status_code==403
    assert client.post(f'/admin/reports/{report}/remove-target',headers=auth(4)).status_code==200
    assert client.get(f'/items/{item}').json()['status']=='removed'
    assert all(x['id']!=item for x in client.get('/items').json())

def test_discovery_typo_request_and_listing_alert():
    empty=client.get('/search',params={'q':'servo motor'}).json()
    assert empty['items']==[]
    assert 'Arduino Uno' in empty['related_terms']
    sub=client.post('/search/subscriptions',headers=auth(2),json={'query':'servo motor'})
    assert sub.status_code==201
    assert client.post('/search/subscriptions',json={'query':'servo motor'}).status_code==401
    need=client.post('/item-requests',headers=auth(2),json={'title':'Need a servo motor','message':'For a robot arm'})
    assert need.status_code==201
    assert any(x['id']==need.json()['id'] for x in client.get('/search',params={'q':'servo motor'}).json()['requests'])
    item=client.post('/items',headers=auth(1),json={'name':'SG90 micro servo motor','category':'Robotics components','pickup_location':'Robotics lab'})
    assert item.status_code==201
    assert any(x['id']==item.json()['id'] for x in client.get('/search',params={'q':'servo motor'}).json()['items'])
    assert any(x['id']==item.json()['id'] for x in client.get('/search',params={'q':'servo moter'}).json()['items'])
    assert any(x['type']=='item_alert' for x in client.get('/notifications',headers=auth(2)).json())

def test_lost_found_handover_history_and_locations():
    assert client.post('/admin/locations',headers=auth(1),json={'name':'Robotics laboratory'}).status_code==403
    assert client.post('/admin/locations',headers=auth(4),json={'name':'Robotics laboratory'}).status_code==201
    assert any(x['name']=='Robotics laboratory' for x in client.get('/locations').json())
    lost=client.post('/lost',headers=auth(3),json={'name':'Black boAt earbuds','category':'Electronics','description':'Black wireless earphones in a case','color':'Black','brand':'boAt','location':'Library','private_details':'A red sticker inside the lid'}).json()
    found=client.post('/found',headers=auth(1),json={'name':'Black wireless earphones','category':'Electronics','description':'boAt earbuds in a black case','color':'Black','brand':'boAt','location':'Library','verification_question':'What is inside the lid?'}).json()
    assert found['verification_question']=='What is inside the lid?'
    assert client.get('/found').json()[0]['private_details'] is None
    assert any(x['found']['id']==found['id'] for x in client.get('/matches',headers=auth(3)).json())
    claim=client.post(f"/claims/{found['id']}",headers=auth(3),json={'answer':'A red sticker inside the lid'}).json()['id']
    assert client.post(f'/claims/{claim}/handover',headers=auth(1),json={'location':'Library'}).status_code==409
    assert client.post(f'/claims/{claim}/verify',headers=auth(1)).status_code==200
    assert client.post(f'/claims/{claim}/handover',headers=auth(3),json={'location':'Library'}).status_code==403
    assert client.post(f'/claims/{claim}/handover',headers=auth(1),json={'location':'Robotics laboratory'}).json()['status']=='handover_pending'
    assert client.post(f'/claims/{claim}/confirm',headers=auth(1)).status_code==403
    assert client.post(f'/claims/{claim}/confirm',headers=auth(3)).json()['status']=='returned'
    result=next(x for x in client.get('/claims',headers=auth(3)).json() if x['id']==claim)
    assert result['handover_location']=='Robotics laboratory'
    assert result['collected_at']
    assert [e['action'] for e in result['history']]==['claim_requested','verify','handover','confirm']
    assert client.get('/lost-found/my-reports',headers=auth(3)).json()[0]['status']=='reunited'

def test_academic_filters_and_private_external_boundary():
    resources=client.get('/resources',params={'subject':'Automata Theory','degree':'B.Tech','semester':4}).json()
    assert any(x['title']=='Automata test paper' for x in resources)
    assert client.get('/resources',params={'subject':'Automata Theory','degree':'MBA'}).json()==[]
    search=client.get('/search',params={'q':'Automata Theory'}).json()
    assert search['resources']
    assert 'external' not in search and 'repositories' not in search

def test_rejected_claim_reopens_found_report():
    found=client.post('/found',headers=auth(1),json={'name':'Red pencil case','category':'Stationery','location':'Cafeteria'}).json()
    claim=client.post(f"/claims/{found['id']}",headers=auth(2),json={'answer':'My initials are on the inside'}).json()['id']
    assert client.post(f'/claims/{claim}/reject',headers=auth(1)).json()['status']=='rejected'
    reopened=next(x for x in client.get('/found').json() if x['id']==found['id'])
    assert reopened['status']=='open'
