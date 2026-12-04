import os, re, uuid, hashlib, pathlib, httpx, time
from collections import defaultdict, deque
from datetime import datetime, timezone, timedelta
from typing import Annotated
from fastapi import FastAPI, Depends, HTTPException, Header, UploadFile, File, Form, Query, Request
from fastapi.responses import Response, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session
from .database import Base, engine, db_session
from . import models as m
from .services import update_matches, search_questions, process_document, match_score, TOPICS
from .discovery import classify_intent, related_terms, relevance
from . import storage

DEMO = os.getenv("DEMO_MODE", "true").lower() == "true"
UPLOAD_DIR = pathlib.Path(os.getenv("UPLOAD_DIR", "uploads")); UPLOAD_DIR.mkdir(exist_ok=True)
DOMAINS = [x.strip().lower() for x in os.getenv("ALLOWED_EMAIL_DOMAINS", "bennett.edu.in").split(",")]
app = FastAPI(title="CampusLoop API", version="0.1.0", description="Campus resource sharing API. Demo mode is explicitly labeled and uses fictional users.")
ORIGINS=[x.strip() for x in os.getenv('FRONTEND_ORIGINS','http://localhost:3000,http://127.0.0.1:3000').split(',') if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
_writes=defaultdict(deque)
@app.middleware('http')
async def write_rate_limit(request:Request,call_next):
    if request.method not in ('POST','PATCH','PUT','DELETE'): return await call_next(request)
    key=request.client.host if request.client else 'unknown'
    now=time.monotonic();times=_writes[key]
    while times and times[0]<now-60: times.popleft()
    if len(times)>=int(os.getenv('WRITE_RATE_LIMIT_PER_MINUTE','120')): return JSONResponse({'detail':'Too many write requests'},status_code=429)
    times.append(now)
    return await call_next(request)
Base.metadata.create_all(engine)
DB = Annotated[Session, Depends(db_session)]

def public_user(db, user_id):
    user = db.get(m.User, user_id); profile = db.get(m.Profile, user_id)
    if not user or not profile: return None
    completed = db.scalar(select(func.count()).select_from(m.BorrowTransaction).where(m.BorrowTransaction.lender_id == user_id, m.BorrowTransaction.status == "returned")) or 0
    reviews = db.scalars(select(m.BorrowReview).join(m.BorrowTransaction).where(m.BorrowTransaction.lender_id == user_id)).all()
    rating = round(sum(r.rating for r in reviews)/len(reviews), 1) if reviews else None
    badges=[b.name for b in db.scalars(select(m.Badge).join(m.UserBadge,m.UserBadge.badge_id==m.Badge.id).where(m.UserBadge.user_id==user_id))]
    points=db.scalar(select(func.sum(m.UserPoints.points)).where(m.UserPoints.user_id==user_id)) or 0
    return {"id":user_id,"display_name":profile.display_name,"university":profile.university,"degree":profile.degree,"branch":profile.branch,"semester":profile.semester,"avatar_url":profile.avatar_url,"reputation":rating,"completed_lends":completed,"role":user.role,"verified":user.verified,"badges":badges,"points":points}

def current_user(db: DB, authorization: str | None = Header(None), x_demo_user: str | None = Header(None)):
    if DEMO and x_demo_user:
        try: user = db.get(m.User, int(x_demo_user))
        except ValueError: user = None
        if user: return user
    if authorization and authorization.lower().startswith("bearer "):
        import jwt
        token = authorization.split(" ", 1)[1]
        supabase_url = os.getenv("SUPABASE_URL")
        if not supabase_url: raise HTTPException(503, "Supabase is not configured")
        try:
            jwk = jwt.PyJWKClient(supabase_url.rstrip("/") + "/auth/v1/.well-known/jwks.json")
            key = jwk.get_signing_key_from_jwt(token).key
            data = jwt.decode(token, key, algorithms=["RS256", "ES256"], audience=os.getenv("SUPABASE_JWT_AUDIENCE", "authenticated"), issuer=supabase_url.rstrip('/')+'/auth/v1')
            email = data.get("email", "").lower()
            if not any(email.endswith("@"+d) for d in DOMAINS): raise HTTPException(403, "University email required")
            user = db.scalar(select(m.User).where(m.User.auth_id == data["sub"]))
            if not user:
                user = m.User(auth_id=data["sub"], email=email, verified=True)
                db.add(user); db.flush()
                db.add(m.Profile(user_id=user.id, display_name=data.get("user_metadata",{}).get("display_name") or email.split("@")[0])); db.commit()
            return user
        except HTTPException: raise
        except Exception: raise HTTPException(401, "Invalid authentication token")
    raise HTTPException(401, "Sign in required")

UserDep = Annotated[m.User, Depends(current_user)]
def admin(user: UserDep):
    if user.role != "admin": raise HTTPException(403, "Administrator required")
    return user
AdminDep = Annotated[m.User, Depends(admin)]
def notify(db, user_id, type, title, body="", href="/"):
    db.add(m.Notification(user_id=user_id, type=type, title=title, body=body, href=href))
def award_points(db,user_id,event_type,event_id,points):
    db.flush()
    if db.scalar(select(m.UserPoints.id).where(m.UserPoints.user_id==user_id,m.UserPoints.event_type==event_type,m.UserPoints.event_id==event_id)): return
    db.add(m.UserPoints(user_id=user_id,event_type=event_type,event_id=event_id,points=points));db.flush()
    total=db.scalar(select(func.sum(m.UserPoints.points)).where(m.UserPoints.user_id==user_id)) or 0
    earned=[]
    if total>=10: earned.append('Campus Helper')
    if total>=100: earned.append('Community Champion')
    if event_type=='recovery': earned.append('Lost & Found Hero')
    if event_type=='verified_resource': earned.append('Academic Contributor')
    if total>=50: earned.append('Campus Hero')
    if event_type in ('recovery','recovery_claim'): earned.append('Lost & Found Detective')
    if event_type=='verified_resource':
        earned.append('Knowledge Dealer')
        resource=db.get(m.Resource,event_id)
        if resource and 'Paper' in resource.exam_type: earned.append('Exam Saviour')
    if event_type=='returned_borrow':
        transaction=db.get(m.BorrowTransaction,event_id)
        item=db.get(m.Item,transaction.item_id) if transaction else None
        if item and item.category=='Robotics components': earned.append('Robotics Wizard')
        if item and item.category=='Hostel essentials': earned.append('Hostel MVP')
    lends=db.scalar(select(func.count()).select_from(m.BorrowTransaction).where(m.BorrowTransaction.lender_id==user_id,m.BorrowTransaction.status=='returned')) or 0
    if lends>=3: earned.append('Trusted Lender')
    if lends>=3: earned.append('Super Lender')
    for name in earned:
        badge=db.scalar(select(m.Badge).where(m.Badge.name==name))
        if not badge: badge=m.Badge(name=name,description='Awarded for verified campus contributions');db.add(badge);db.flush()
        if not db.get(m.UserBadge,(user_id,badge.id)): db.add(m.UserBadge(user_id=user_id,badge_id=badge.id))
def check_owner(row, user, attr="owner_id"):
    if getattr(row, attr) != user.id and user.role != "admin": raise HTTPException(403, "Not your record")
def page(q, offset, limit): return q.offset(offset).limit(min(limit,100))
def item_json(db, x):
    return {"id":x.id,"name":x.name,"description":x.description,"category":x.category,"condition":x.condition,"available_from":x.available_from,"available_until":x.available_until,"max_days":x.max_days,"pickup_location":x.pickup_location,"instructions":x.instructions,"status":x.status,"owner":public_user(db,x.owner_id),"images":[{"id":i.id,"key":i.storage_key} for i in db.scalars(select(m.ItemImage).where(m.ItemImage.item_id==x.id))],"created_at":x.created_at}
def report_json(db, x, viewer=None):
    return {"id":x.id,"kind":x.kind,"name":x.name,"category":x.category,"description":x.description,"private_details":x.private_details if viewer and (viewer.id==x.owner_id or viewer.role=="admin") else None,"verification_question":x.verification_question,"color":x.color,"brand":x.brand,"location":x.location,"event_at":x.event_at,"handover_location":x.handover_location,"with_security":x.with_security,"status":x.status,"image_key":x.image_key,"owner":public_user(db,x.owner_id),"created_at":x.created_at}
def resource_json(x):
    return {k:getattr(x,k) for k in ["id","university","school","degree","branch","semester","subject","course_code","academic_year","exam_type","title","faculty","verified","synthetic","download_count","created_at"]}
def image_content_type(content:bytes):
    mime='image/jpeg' if content.startswith(b'\xff\xd8\xff') else 'image/png' if content.startswith(b'\x89PNG\r\n\x1a\n') else 'image/webp' if content[:4]==b'RIFF' and content[8:12]==b'WEBP' else None
    if not mime: raise HTTPException(415,'JPEG, PNG, or WebP image required')
    try:
        from PIL import Image
        import io
        with Image.open(io.BytesIO(content)) as image:
            if image.format.lower()!=mime.split('/')[1]: raise ValueError()
            image.verify()
    except (OSError,ValueError): raise HTTPException(415,'Corrupt or mismatched image')
    return mime

class ItemIn(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    description: str = Field(default="", max_length=3000)
    category: str = Field(min_length=2, max_length=60)
    condition: str = "Good"
    available_from: str | None = None
    available_until: str | None = None
    max_days: int = Field(default=7, ge=1, le=60)
    pickup_location: str = Field(min_length=2, max_length=120)
    instructions: str = ""
class RequestIn(BaseModel):
    message: str = Field(default="", max_length=2000)
    start_date: str | None = None
    end_date: str | None = None
class NeedIn(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    message: str = Field(default="", max_length=2000)
class ReportIn(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    category: str = Field(min_length=2,max_length=60)
    description: str = Field(default="",max_length=3000)
    private_details: str = Field(default="",max_length=1000)
    verification_question: str = Field(default="",max_length=240)
    color: str = Field(default="",max_length=40)
    brand: str = Field(default="",max_length=60)
    location: str = Field(default="",max_length=120)
    event_at: datetime | None = None
    handover_location: str = Field(default="",max_length=120)
    with_security: bool = False
class ClaimIn(BaseModel): answer: str = Field(min_length=8, max_length=2000)
class MessageIn(BaseModel): body: str = Field(min_length=1, max_length=2000)
class ReviewIn(BaseModel):
    rating: int = Field(ge=1,le=5)
    comment: str = Field(default="",max_length=1000)
class SubscriptionIn(BaseModel):
    query: str = Field(min_length=2,max_length=120)
class HandoverIn(BaseModel):
    location: str = Field(min_length=2,max_length=120)

@app.get("/health")
def health(): return {"status":"ok","demo_mode":DEMO}
@app.get("/auth/config")
def auth_config(): return {"demo_mode":DEMO,"domains":DOMAINS,"supabase_configured":bool(os.getenv("SUPABASE_URL"))}
@app.get("/auth/demo-users")
def demo_users(db:DB):
    if not DEMO: raise HTTPException(404)
    return [public_user(db,u.id) for u in db.scalars(select(m.User).limit(30))]
@app.get("/users/me")
def me(db:DB,user:UserDep):
    result=public_user(db,user.id); result["email"]=user.email; result["hostel_block"]=db.get(m.Profile,user.id).hostel_block
    result["leaderboard_opt_in"]=db.get(m.Profile,user.id).leaderboard_opt_in
    result["notify_matches"]=db.get(m.Profile,user.id).notify_matches
    return result
@app.patch("/users/me")
def update_me(data:dict,db:DB,user:UserDep):
    profile=db.get(m.Profile,user.id)
    for key in ["display_name","degree","branch","semester","hostel_block","leaderboard_opt_in","notify_matches"]:
        if key in data: setattr(profile,key,data[key])
    db.commit(); return me(db,user)
@app.get("/users/me/contributions")
def my_contributions(db:DB,user:UserDep):
    rows=db.scalars(select(m.UserPoints).where(m.UserPoints.user_id==user.id).order_by(m.UserPoints.id.desc()).limit(50))
    return [{"event_type":row.event_type,"event_id":row.event_id,"points":row.points,"created_at":row.created_at} for row in rows]
@app.get("/users/{user_id}")
def user_profile(user_id:int,db:DB):
    value=public_user(db,user_id)
    if not value: raise HTTPException(404)
    return value

@app.get("/stats")
def stats(db:DB):
    return {"active_students":db.scalar(select(func.count()).select_from(m.User)) or 0,"items_shared":db.scalar(select(func.count()).select_from(m.Item).where(m.Item.status!="removed")) or 0,"belongings_recovered":db.scalar(select(func.count()).select_from(m.LostFound).where(m.LostFound.kind=="found",m.LostFound.status.in_(["returned","reunited"]))) or 0,"papers_uploaded":db.scalar(select(func.count()).select_from(m.Resource)) or 0}
@app.get("/dashboard")
def dashboard(db:DB,user:UserDep):
    return {"stats":stats(db),"items":[item_json(db,x) for x in db.scalars(select(m.Item).where(m.Item.status=="available").order_by(m.Item.id.desc()).limit(8))],"found":[report_json(db,x) for x in db.scalars(select(m.LostFound).where(m.LostFound.kind=="found",m.LostFound.status.not_in(["returned","reunited","removed"])).order_by(m.LostFound.id.desc()).limit(5))],"resources":[resource_json(x) for x in db.scalars(select(m.Resource).order_by(m.Resource.download_count.desc()).limit(6))],"my_requests":db.scalar(select(func.count()).select_from(m.BorrowRequest).where(m.BorrowRequest.requester_id==user.id)) or 0,"unread":db.scalar(select(func.count()).select_from(m.Notification).where(m.Notification.user_id==user.id,m.Notification.read==False)) or 0}

@app.get("/activity")
def campus_activity(db:DB,limit:int=Query(default=12,ge=1,le=30)):
    events=[]
    for item in db.scalars(select(m.Item).where(m.Item.status!="removed").order_by(m.Item.id.desc()).limit(limit)):
        events.append({"type":"shared","title":item.name,"href":f"/borrow/browse?item={item.id}","actor":public_user(db,item.owner_id),"created_at":item.created_at})
    for report in db.scalars(select(m.LostFound).where(m.LostFound.status!="removed").order_by(m.LostFound.id.desc()).limit(limit)):
        events.append({"type":"found" if report.kind=="found" else "lost","title":report.name,"href":"/lost-found","actor":public_user(db,report.owner_id),"created_at":report.created_at})
    for resource in db.scalars(select(m.Resource).order_by(m.Resource.id.desc()).limit(limit)):
        events.append({"type":"resource","title":resource.title,"href":f"/academics/resource/{resource.id}","actor":public_user(db,resource.uploader_id),"created_at":resource.created_at})
    return sorted(events,key=lambda event:event["created_at"],reverse=True)[:limit]

@app.get("/locations")
def campus_locations(db:DB):
    return [{"id":x.id,"name":x.name,"area":x.area} for x in db.scalars(select(m.CampusLocation).where(m.CampusLocation.active==True).order_by(m.CampusLocation.name))]

class LocationIn(BaseModel):
    name: str = Field(min_length=2,max_length=100)
    area: str = Field(default="",max_length=80)
    active: bool = True

@app.post("/admin/locations",status_code=201)
def add_location(data:LocationIn,db:DB,user:AdminDep):
    if db.scalar(select(m.CampusLocation).where(func.lower(m.CampusLocation.name)==data.name.lower())):
        raise HTTPException(409,"Location already exists")
    row=m.CampusLocation(**data.model_dump());db.add(row);db.flush()
    db.add(m.AuditLog(actor_id=user.id,action="create_location",target_type="campus_location",target_id=row.id))
    db.commit()
    return {"id":row.id,"name":row.name,"area":row.area,"active":row.active}

@app.patch("/admin/locations/{location_id}")
def edit_location(location_id:int,data:LocationIn,db:DB,user:AdminDep):
    row=db.get(m.CampusLocation,location_id)
    if not row: raise HTTPException(404)
    duplicate=db.scalar(select(m.CampusLocation).where(func.lower(m.CampusLocation.name)==data.name.lower(),m.CampusLocation.id!=location_id))
    if duplicate: raise HTTPException(409,"Location already exists")
    for key,value in data.model_dump().items(): setattr(row,key,value)
    db.add(m.AuditLog(actor_id=user.id,action="edit_location",target_type="campus_location",target_id=row.id))
    db.commit()
    return {"id":row.id,"name":row.name,"area":row.area,"active":row.active}

@app.get("/items")
def items(db:DB,q:str="",category:str="",status:str="",location:str="",date:str="",offset:int=Query(default=0,ge=0),limit:int=Query(default=24,ge=1,le=100)):
    stmt=select(m.Item).where(m.Item.status!='removed')
    if q: stmt=stmt.where(or_(m.Item.name.ilike(f"%{q}%"),m.Item.description.ilike(f"%{q}%"),m.Item.category.ilike(f"%{q}%")))
    if category: stmt=stmt.where(m.Item.category==category)
    if status: stmt=stmt.where(m.Item.status==status)
    if location: stmt=stmt.where(m.Item.pickup_location.ilike(f"%{location}%"))
    if date: stmt=stmt.where(or_(m.Item.available_from==None,m.Item.available_from<=date),or_(m.Item.available_until==None,m.Item.available_until>=date))
    return [item_json(db,x) for x in db.scalars(page(stmt.order_by(m.Item.id.desc()),offset,limit))]
@app.post("/items",status_code=201)
def create_item(data:ItemIn,db:DB,user:UserDep):
    x=m.Item(owner_id=user.id,**data.model_dump()); db.add(x); db.flush()
    for subscription in db.scalars(select(m.SearchSubscription).where(m.SearchSubscription.active==True,m.SearchSubscription.user_id!=user.id)):
        if relevance(subscription.query,f"{x.name} {x.category} {x.description}")>=.58:
            notify(db,subscription.user_id,"item_alert","An item you follow is available",x.name,f"/borrow/browse?item={x.id}")
    db.commit(); return item_json(db,x)
@app.get("/items/{item_id}")
def get_item(item_id:int,db:DB):
    x=db.get(m.Item,item_id)
    if not x: raise HTTPException(404)
    return item_json(db,x)
@app.patch("/items/{item_id}")
def edit_item(item_id:int,data:dict,db:DB,user:UserDep):
    x=db.get(m.Item,item_id)
    if not x: raise HTTPException(404)
    check_owner(x,user)
    for key in ItemIn.model_fields:
        if key in data: setattr(x,key,data[key])
    db.commit(); return item_json(db,x)
@app.delete("/items/{item_id}",status_code=204)
def delete_item(item_id:int,db:DB,user:UserDep):
    x=db.get(m.Item,item_id)
    if not x: raise HTTPException(404)
    check_owner(x,user)
    if x.status!="available": raise HTTPException(409,"Active borrowing prevents removal")
    x.status="removed"; db.commit()
@app.post('/items/{item_id}/images',status_code=201)
async def upload_item_image(item_id:int,db:DB,user:UserDep,file:UploadFile=File(...)):
    item=db.get(m.Item,item_id)
    if not item: raise HTTPException(404)
    check_owner(item,user)
    if db.scalar(select(func.count()).select_from(m.ItemImage).where(m.ItemImage.item_id==item_id))>=4: raise HTTPException(409,'Four images maximum')
    content=await file.read(5*1024*1024+1)
    if len(content)>5*1024*1024: raise HTTPException(413,'Image too large')
    mime=image_content_type(content); key=f'item-{item_id}-{uuid.uuid4().hex}.{mime.split("/")[1]}'
    storage.put(key,content,mime)
    row=m.ItemImage(item_id=item_id,storage_key=key);db.add(row);db.commit()
    return {'id':row.id,'key':key}
@app.get('/items/{item_id}/images/{image_id}')
def item_image(item_id:int,image_id:int,db:DB,user:UserDep):
    row=db.get(m.ItemImage,image_id)
    if not row or row.item_id!=item_id: raise HTTPException(404)
    try: content=storage.get(row.storage_key)
    except (FileNotFoundError,httpx.HTTPError): raise HTTPException(404)
    return Response(content,media_type=image_content_type(content))

@app.post("/items/{item_id}/request",status_code=201)
def request_item(item_id:int,data:RequestIn,db:DB,user:UserDep):
    x=db.get(m.Item,item_id)
    if not x or x.status!="available": raise HTTPException(409,"Item unavailable")
    if x.owner_id==user.id: raise HTTPException(400,"Cannot borrow your own item")
    if data.start_date and data.end_date and data.start_date>data.end_date: raise HTTPException(422,"Invalid date range")
    existing=db.scalar(select(m.BorrowRequest).where(m.BorrowRequest.item_id==item_id,m.BorrowRequest.requester_id==user.id,m.BorrowRequest.status=="requested"))
    if existing: raise HTTPException(409,"Request already pending")
    req=m.BorrowRequest(item_id=item_id,requester_id=user.id,**data.model_dump()); db.add(req)
    notify(db,x.owner_id,"borrow_request","New borrowing request",x.name,"/borrow/transactions")
    db.commit(); return {"id":req.id,"status":req.status}
@app.post("/item-requests",status_code=201)
def create_need(data:NeedIn,db:DB,user:UserDep):
    req=m.BorrowRequest(requester_id=user.id,**data.model_dump()); db.add(req)
    for item in db.scalars(select(m.Item).where(m.Item.status=="available")):
        if item.owner_id!=user.id and any(w in item.name.lower() for w in data.title.lower().split() if len(w)>3): notify(db,item.owner_id,"item_need","A student needs an item like yours",data.title,"/borrow/transactions")
    db.commit(); return {"id":req.id,"status":req.status}
@app.get("/item-requests")
def needs(db:DB,offset:int=Query(default=0,ge=0),limit:int=Query(default=30,ge=1,le=100)):
    return [{"id":x.id,"title":x.title,"message":x.message,"requester":public_user(db,x.requester_id),"created_at":x.created_at} for x in db.scalars(page(select(m.BorrowRequest).where(m.BorrowRequest.item_id==None).order_by(m.BorrowRequest.id.desc()),offset,limit))]
@app.get("/borrow")
def borrow_history(db:DB,user:UserDep):
    reqs=db.scalars(select(m.BorrowRequest).outerjoin(m.Item,m.BorrowRequest.item_id==m.Item.id).where(or_(m.BorrowRequest.requester_id==user.id,m.Item.owner_id==user.id)).order_by(m.BorrowRequest.id.desc())).all()
    return [{"id":r.id,"item":item_json(db,db.get(m.Item,r.item_id)) if r.item_id else None,"title":r.title,"requester":public_user(db,r.requester_id),"status":r.status,"start_date":r.start_date,"end_date":r.end_date,"message":r.message} for r in reqs]
@app.post("/borrow/{request_id}/review",status_code=201)
def review(request_id:int,data:ReviewIn,db:DB,user:UserDep):
    txn=db.scalar(select(m.BorrowTransaction).where(m.BorrowTransaction.request_id==request_id))
    if not txn or txn.status!="returned": raise HTTPException(409,"Return must be completed")
    if user.id not in (txn.lender_id,txn.borrower_id): raise HTTPException(403)
    review=m.BorrowReview(transaction_id=txn.id,reviewer_id=user.id,**data.model_dump()); db.add(review); db.commit(); return {"id":review.id}

@app.post("/borrow/{request_id}/{action}")
def borrow_action(request_id:int,action:str,db:DB,user:UserDep):
    req=db.get(m.BorrowRequest,request_id)
    if not req or not req.item_id: raise HTTPException(404)
    item=db.get(m.Item,req.item_id)
    transitions={"accept":("requested","accepted","lender"),"reject":("requested","rejected","lender"),"handover":("accepted","borrowed","lender"),"request-return":("borrowed","return_requested","borrower"),"confirm-return":("return_requested","returned","lender")}
    if action not in transitions: raise HTTPException(404)
    before,after,actor=transitions[action]
    if user.id != (item.owner_id if actor=="lender" else req.requester_id): raise HTTPException(403)
    if req.status!=before: raise HTTPException(409,"Invalid state transition")
    # Row lock serializes competing acceptances on PostgreSQL.
    if action=="accept":
        locked=db.scalar(select(m.Item).where(m.Item.id==item.id).with_for_update())
        if locked.status!="available": raise HTTPException(409,"Item already reserved")
        locked.status="reserved"
        db.add(m.BorrowTransaction(request_id=req.id,item_id=item.id,lender_id=item.owner_id,borrower_id=req.requester_id,status="accepted",due_at=datetime.now(timezone.utc)+timedelta(days=item.max_days)))
        for other in db.scalars(select(m.BorrowRequest).where(m.BorrowRequest.item_id==item.id,m.BorrowRequest.id!=req.id,m.BorrowRequest.status=="requested")):
            other.status="rejected"; notify(db,other.requester_id,"borrow_rejected","Item reserved by another student",item.name,"/borrow/transactions")
    if action in ["handover","request-return","confirm-return"]:
        txn=db.scalar(select(m.BorrowTransaction).where(m.BorrowTransaction.request_id==req.id))
        txn.status=after
        if action=="confirm-return":
            txn.returned_at=datetime.now(timezone.utc); item.status="available"
            for who in [txn.lender_id,txn.borrower_id]: award_points(db,who,"returned_borrow",txn.id,10)
    req.status=after
    notify(db,req.requester_id if actor=="lender" else item.owner_id,"borrow_update",f"Borrow request {after.replace('_',' ')}",item.name,"/borrow/transactions")
    db.commit(); return {"id":req.id,"status":after}

@app.get("/lost")
def lost(db:DB,q:str="",category:str="",status:str="",offset:int=Query(default=0,ge=0),limit:int=Query(default=30,ge=1,le=100)): return list_reports("lost",db,q,category,status,offset,limit)
@app.get("/found")
def found(db:DB,q:str="",category:str="",status:str="",offset:int=Query(default=0,ge=0),limit:int=Query(default=30,ge=1,le=100)): return list_reports("found",db,q,category,status,offset,limit)
def list_reports(kind,db,q,category,status,offset,limit):
    stmt=select(m.LostFound).where(m.LostFound.kind==kind,m.LostFound.status!='removed')
    if q: stmt=stmt.where(or_(m.LostFound.name.ilike(f"%{q}%"),m.LostFound.description.ilike(f"%{q}%")))
    if category: stmt=stmt.where(m.LostFound.category==category)
    if status: stmt=stmt.where(m.LostFound.status==status)
    return [report_json(db,x) for x in db.scalars(page(stmt.order_by(m.LostFound.id.desc()),offset,limit))]
@app.post("/lost",status_code=201)
def report_lost(data:ReportIn,db:DB,user:UserDep): return create_report("lost",data,db,user)
@app.post("/found",status_code=201)
def report_found(data:ReportIn,db:DB,user:UserDep): return create_report("found",data,db,user)
def create_report(kind,data,db,user):
    x=m.LostFound(kind=kind,owner_id=user.id,**data.model_dump(exclude_none=True)); db.add(x); db.commit(); update_matches(db,x); return report_json(db,x,user)
@app.post('/lost-found/{report_id}/image',status_code=201)
async def upload_report_image(report_id:int,db:DB,user:UserDep,file:UploadFile=File(...)):
    row=db.get(m.LostFound,report_id)
    if not row: raise HTTPException(404)
    check_owner(row,user)
    content=await file.read(5*1024*1024+1)
    if len(content)>5*1024*1024: raise HTTPException(413,'Image too large')
    mime=image_content_type(content);key=f'report-{report_id}-{uuid.uuid4().hex}.{mime.split("/")[1]}'
    storage.put(key,content,mime);row.image_key=key;db.commit();update_matches(db,row);return {'key':key}
@app.get('/lost-found/{report_id}/image')
def report_image(report_id:int,db:DB,user:UserDep):
    row=db.get(m.LostFound,report_id)
    if not row or not row.image_key: raise HTTPException(404)
    try: content=storage.get(row.image_key)
    except (FileNotFoundError,httpx.HTTPError): raise HTTPException(404)
    return Response(content,media_type=image_content_type(content))
@app.get("/lost-found/my-reports")
def my_reports(db:DB,user:UserDep): return [report_json(db,x,user) for x in db.scalars(select(m.LostFound).where(m.LostFound.owner_id==user.id).order_by(m.LostFound.id.desc()))]
@app.get("/matches")
def matches(db:DB,user:UserDep):
    stmt=select(m.ItemMatch,m.LostFound).join(m.LostFound,m.ItemMatch.lost_id==m.LostFound.id).where(or_(m.LostFound.owner_id==user.id,m.ItemMatch.found_id.in_(select(m.LostFound.id).where(m.LostFound.owner_id==user.id))))
    return [{"id":match.id,"score":match.score,"explanation":match.explanation,"status":match.status,"lost":report_json(db,db.get(m.LostFound,match.lost_id),user),"found":report_json(db,db.get(m.LostFound,match.found_id),user)} for match,_ in db.execute(stmt).all()]
@app.post("/claims/{found_id}",status_code=201)
def claim(found_id:int,data:ClaimIn,db:DB,user:UserDep):
    found=db.get(m.LostFound,found_id)
    if not found or found.kind!="found": raise HTTPException(404)
    if found.owner_id==user.id: raise HTTPException(400,"Cannot claim your own report")
    if found.status in ("returned","reunited","removed","expired"): raise HTTPException(409,"Item unavailable")
    existing=db.scalar(select(m.Claim).where(m.Claim.found_id==found_id,m.Claim.claimant_id==user.id,m.Claim.status=="requested"))
    if existing: raise HTTPException(409,"Claim already pending")
    row=m.Claim(found_id=found_id,claimant_id=user.id,answer=data.answer); db.add(row);db.flush()
    db.add(m.ClaimEvent(claim_id=row.id,actor_id=user.id,action="claim_requested"))
    found.status="claimed"
    notify(db,found.owner_id,"claim","New ownership claim",found.name,"/lost-found/my-reports")
    db.commit(); return {"id":row.id,"status":row.status}
@app.get("/claims")
def claims(db:DB,user:UserDep):
    rows=db.scalars(select(m.Claim).join(m.LostFound,m.Claim.found_id==m.LostFound.id).where(or_(m.LostFound.owner_id==user.id,m.Claim.claimant_id==user.id))).all()
    return [{"id":x.id,"found":report_json(db,db.get(m.LostFound,x.found_id),user),"claimant":public_user(db,x.claimant_id),"answer":x.answer if db.get(m.LostFound,x.found_id).owner_id==user.id or x.claimant_id==user.id else None,"status":x.status,"handover_location":x.handover_location,"handover_at":x.handover_at,"collected_at":x.collected_at,"history":[{"action":event.action,"location":event.location,"actor":public_user(db,event.actor_id),"created_at":event.created_at} for event in db.scalars(select(m.ClaimEvent).where(m.ClaimEvent.claim_id==x.id).order_by(m.ClaimEvent.id))]} for x in rows]
@app.post("/claims/{claim_id}/{action}")
def claim_action(claim_id:int,action:str,db:DB,user:UserDep,data:HandoverIn|None=None):
    row=db.get(m.Claim,claim_id)
    if not row: raise HTTPException(404)
    found=db.get(m.LostFound,row.found_id)
    if action not in ["verify","reject","handover","confirm","return"]: raise HTTPException(404)
    if action=="confirm":
        if row.claimant_id!=user.id and user.role!="admin": raise HTTPException(403)
    elif found.owner_id!=user.id and user.role!="admin": raise HTTPException(403)
    expected={"verify":"requested","reject":"requested","handover":"verified","confirm":"handover_pending","return":"verified"}[action]
    if row.status!=expected: raise HTTPException(409,"Invalid claim state")
    if action=="handover":
        if not data: raise HTTPException(422,"Handover location required")
        row.handover_location=data.location
        row.handover_at=datetime.now(timezone.utc)
    row.status={"verify":"verified","reject":"rejected","handover":"handover_pending","confirm":"returned","return":"returned"}[action]
    if action=="reject":
        remaining=db.scalar(select(m.Claim.id).where(m.Claim.found_id==found.id,m.Claim.id!=row.id,m.Claim.status.in_(["requested","verified","handover_pending"])).limit(1))
        if not remaining:
            matched=db.scalar(select(m.ItemMatch.id).where(m.ItemMatch.found_id==found.id).limit(1))
            found.status="matched" if matched else "open"
    if action in ("confirm","return"):
        row.collected_at=datetime.now(timezone.utc)
        found.status="reunited"
        for lost in db.scalars(select(m.LostFound).join(m.ItemMatch,m.ItemMatch.lost_id==m.LostFound.id).where(m.ItemMatch.found_id==found.id,m.LostFound.owner_id==row.claimant_id)):
            lost.status="reunited"
        award_points(db,found.owner_id,"recovery",found.id,20)
        award_points(db,row.claimant_id,"recovery_claim",found.id,10)
    db.add(m.ClaimEvent(claim_id=row.id,actor_id=user.id,action=action,location=row.handover_location))
    notify(db,row.claimant_id,"claim_update",f"Claim {row.status}",found.name,"/lost-found/my-reports")
    if action=="handover":
        notify(db,found.owner_id,"claim_update","Handover arranged",row.handover_location,"/lost-found/my-reports")
    db.commit(); return {"id":row.id,"status":row.status}

@app.get("/resources")
def resources(db:DB,q:str="",subject:str="",semester:int|None=None,exam_type:str="",degree:str="",course_code:str="",academic_year:str="",offset:int=Query(default=0,ge=0),limit:int=Query(default=30,ge=1,le=100)):
    stmt=select(m.Resource)
    if q: stmt=stmt.where(or_(m.Resource.title.ilike(f"%{q}%"),m.Resource.subject.ilike(f"%{q}%")))
    if subject: stmt=stmt.where(m.Resource.subject==subject)
    if semester: stmt=stmt.where(m.Resource.semester==semester)
    if exam_type: stmt=stmt.where(m.Resource.exam_type==exam_type)
    if degree: stmt=stmt.where(m.Resource.degree==degree)
    if course_code: stmt=stmt.where(m.Resource.course_code.ilike(f"%{course_code}%"))
    if academic_year: stmt=stmt.where(m.Resource.academic_year==academic_year)
    return [resource_json(x) for x in db.scalars(page(stmt.order_by(m.Resource.id.desc()),offset,limit))]
@app.get("/resources/search")
def resource_search(q:str,db:DB,subject:str|None=None): return search_questions(db,q,subject)
@app.get("/resources/analytics")
def resource_analytics(db:DB,subject:str=""):
    stmt=select(m.Question,m.Resource).join(m.Resource,m.Question.resource_id==m.Resource.id)
    if subject: stmt=stmt.where(m.Resource.subject==subject)
    rows=db.execute(stmt).all()
    from collections import Counter
    topics=Counter(q.topic for q,r in rows if q.topic!="General")
    years=Counter(r.academic_year for q,r in rows)
    popular=[resource_json(x) for x in db.scalars(select(m.Resource).order_by(m.Resource.download_count.desc()).limit(8))]
    return {"topics":dict(topics.most_common(12)),"years":dict(years),"popular":popular,"note":"Observed patterns in uploaded documents only; not a forecast."}
@app.get("/resources/{resource_id}")
def resource_detail(resource_id:int,db:DB):
    row=db.get(m.Resource,resource_id)
    if not row: raise HTTPException(404)
    value=resource_json(row); value["questions"]=[{"text":q.text,"page":q.page_number,"topic":q.topic} for q in db.scalars(select(m.Question).where(m.Question.resource_id==resource_id).limit(30))]
    return value
@app.post("/resources/upload",status_code=201)
async def upload_resource(db:DB,user:UserDep,file:UploadFile=File(...),title:str=Form(...),subject:str=Form(...),exam_type:str=Form(...),academic_year:str=Form(...),semester:int=Form(...),course_code:str=Form(""),school:str=Form("School of Computer Science"),degree:str=Form("B.Tech"),branch:str=Form("Computer Science"),faculty:str=Form(""),authorized:bool=Form(False)):
    if not authorized: raise HTTPException(422,"Confirm you are authorized to share this file")
    if file.content_type!="application/pdf": raise HTTPException(415,"PDF required")
    content=await file.read(int(os.getenv("UPLOAD_MAX_MB","15"))*1024*1024+1)
    if len(content)>int(os.getenv("UPLOAD_MAX_MB","15"))*1024*1024: raise HTTPException(413,"File too large")
    if not content.startswith(b"%PDF"): raise HTTPException(415,"Invalid PDF")
    sha=hashlib.sha256(content).hexdigest()
    if db.scalar(select(m.Resource).where(m.Resource.sha256==sha)): raise HTTPException(409,"Duplicate document")
    key=f"{uuid.uuid4().hex}.pdf"; storage.put(key,content,'application/pdf')
    row=m.Resource(uploader_id=user.id,university="Bennett University",school=school,degree=degree,branch=branch,semester=semester,subject=subject,course_code=course_code,academic_year=academic_year,exam_type=exam_type,title=title,faculty=faculty,storage_key=key,sha256=sha)
    db.add(row); db.commit()
    try: process_document(db,row,content)
    except Exception as exc:
        # The source remains available even if extraction fails.
        db.rollback()
    return resource_json(row)
@app.get("/resources/{resource_id}/file")
def resource_file(resource_id:int,db:DB,user:UserDep,download:bool=False):
    row=db.get(m.Resource,resource_id)
    if not row: raise HTTPException(404)
    try: content=storage.get(row.storage_key)
    except (FileNotFoundError,httpx.HTTPError): raise HTTPException(404,"File unavailable")
    if download: row.download_count+=1; db.commit()
    name=re.sub('[^A-Za-z0-9_-]','_',row.title)+'.pdf'
    return Response(content,media_type='application/pdf',headers={'Content-Disposition':('attachment' if download else 'inline')+f'; filename="{name}"'})
@app.get("/study-assistant")
def study_assistant(subject:str,db:DB,user:UserDep):
    data=resource_analytics(db,subject)
    rows=db.execute(select(m.Question,m.Resource).join(m.Resource,m.Question.resource_id==m.Resource.id).where(m.Resource.subject==subject).limit(100)).all()
    topics=list(data["topics"].keys())[:8]
    return {"subject":subject,"important_topics":topics,"checklist":[f"Review {t}" for t in topics],"practice":[{"text":q.text,"source":f"{r.title}, p. {q.page_number}","resource_id":r.id} for q,r in rows[:10]],"note":"Generated from uploaded papers. Review source documents; historical frequency is not a prediction."}

@app.get("/search")
def universal_search(db:DB,q:str=Query(min_length=2,max_length=120)):
    intent=classify_intent(q)
    def ranked(rows, text, minimum=.48, limit=8):
        scored=sorted(((relevance(q,text(row)),row) for row in rows),key=lambda entry:entry[0],reverse=True)
        return [row for score,row in scored if score>=minimum][:limit]
    available=db.scalars(select(m.Item).where(m.Item.status=="available")).all()
    item_rows=ranked(available,lambda x:f"{x.name} {x.category} {x.description}")
    report_rows=ranked(db.scalars(select(m.LostFound).where(m.LostFound.status.not_in(["returned","reunited","removed","expired"]))).all(),
                       lambda x:f"{x.name} {x.category} {x.description} {x.color} {x.brand}")
    resource_rows=ranked(db.scalars(select(m.Resource)).all(),
                         lambda x:f"{x.title} {x.subject} {x.course_code} {x.exam_type}")
    need_rows=ranked(db.scalars(select(m.BorrowRequest).where(m.BorrowRequest.item_id.is_(None))).all(),
                     lambda x:f"{x.title} {x.message}",minimum=.42)
    suggestions=related_terms(q)
    related_rows=sorted(
        ((max((relevance(term,f"{item.name} {item.description}") for term in suggestions),default=0),item)
         for item in available if item.id not in {row.id for row in item_rows}),
        key=lambda pair:pair[0],reverse=True,
    )
    return {
        "query":q,"intent":intent,
        "items":[item_json(db,x) for x in item_rows],
        "related_items":[item_json(db,x) for score,x in related_rows if score>=.65][:4],
        "reports":[report_json(db,x) for x in report_rows],
        "resources":[resource_json(x) for x in resource_rows],
        "requests":[{"id":x.id,"title":x.title,"message":x.message,"requester":public_user(db,x.requester_id)}
                    for x in need_rows],
        "questions":search_questions(db,q,limit=8),
        "related_terms":suggestions,
    }

@app.get("/search/subscriptions")
def search_subscriptions(db:DB,user:UserDep):
    return [{"id":x.id,"query":x.query,"active":x.active,"created_at":x.created_at}
            for x in db.scalars(select(m.SearchSubscription).where(m.SearchSubscription.user_id==user.id).order_by(m.SearchSubscription.id.desc()))]

@app.post("/search/subscriptions",status_code=201)
def subscribe_search(data:SubscriptionIn,db:DB,user:UserDep):
    query=" ".join(data.query.lower().strip().split())
    existing=db.scalar(select(m.SearchSubscription).where(m.SearchSubscription.user_id==user.id,m.SearchSubscription.query==query))
    if existing:
        existing.active=True; db.commit()
        return {"id":existing.id,"query":query,"active":True}
    row=m.SearchSubscription(user_id=user.id,query=query);db.add(row);db.commit()
    return {"id":row.id,"query":query,"active":True}

@app.delete("/search/subscriptions/{subscription_id}",status_code=204)
def unsubscribe_search(subscription_id:int,db:DB,user:UserDep):
    row=db.get(m.SearchSubscription,subscription_id)
    if not row: raise HTTPException(404)
    check_owner(row,user,attr="user_id")
    row.active=False;db.commit()

@app.get("/notifications")
def notifications(db:DB,user:UserDep): return [{"id":x.id,"type":x.type,"title":x.title,"body":x.body,"href":x.href,"read":x.read,"created_at":x.created_at} for x in db.scalars(select(m.Notification).where(m.Notification.user_id==user.id).order_by(m.Notification.id.desc()).limit(100))]
@app.post("/notifications/{notification_id}/read")
def read_notification(notification_id:int,db:DB,user:UserDep):
    x=db.get(m.Notification,notification_id)
    if not x: raise HTTPException(404)
    check_owner(x,user,"user_id"); x.read=True; db.commit(); return {"id":x.id,"read":True}
@app.get("/messages")
def conversations(db:DB,user:UserDep):
    rows=db.scalars(select(m.Conversation).where(or_(m.Conversation.user_a_id==user.id,m.Conversation.user_b_id==user.id))).all()
    return [{"id":x.id,"with_user":public_user(db,x.user_b_id if x.user_a_id==user.id else x.user_a_id)} for x in rows]
@app.post("/messages/conversations/{other_id}",status_code=201)
def open_conversation(other_id:int,db:DB,user:UserDep):
    if other_id==user.id or not db.get(m.User,other_id): raise HTTPException(400)
    a,b=sorted([other_id,user.id]); row=db.scalar(select(m.Conversation).where(m.Conversation.user_a_id==a,m.Conversation.user_b_id==b))
    if not row: row=m.Conversation(user_a_id=a,user_b_id=b); db.add(row); db.commit()
    return {"id":row.id}
@app.get("/messages/{conversation_id}")
def messages(conversation_id:int,db:DB,user:UserDep):
    row=db.get(m.Conversation,conversation_id)
    if not row: raise HTTPException(404)
    if user.id not in (row.user_a_id,row.user_b_id): raise HTTPException(403)
    return [{"id":x.id,"sender_id":x.sender_id,"body":x.body,"created_at":x.created_at} for x in db.scalars(select(m.Message).where(m.Message.conversation_id==conversation_id).order_by(m.Message.id))]
@app.post("/messages/{conversation_id}",status_code=201)
def send_message(conversation_id:int,data:MessageIn,db:DB,user:UserDep):
    row=db.get(m.Conversation,conversation_id)
    if not row: raise HTTPException(404)
    if user.id not in (row.user_a_id,row.user_b_id): raise HTTPException(403)
    msg=m.Message(conversation_id=row.id,sender_id=user.id,body=data.body); db.add(msg)
    notify(db,row.user_b_id if user.id==row.user_a_id else row.user_a_id,"message","New message",data.body[:80],"/messages")
    db.commit(); return {"id":msg.id}
@app.get("/bookmarks")
def bookmarks(db:DB,user:UserDep): return [item_json(db,db.get(m.Item,x.item_id)) for x in db.scalars(select(m.Bookmark).where(m.Bookmark.user_id==user.id))]
@app.post("/bookmarks/{item_id}")
def bookmark(item_id:int,db:DB,user:UserDep):
    if not db.get(m.Item,item_id): raise HTTPException(404)
    old=db.scalar(select(m.Bookmark).where(m.Bookmark.user_id==user.id,m.Bookmark.item_id==item_id))
    if old: db.delete(old); saved=False
    else: db.add(m.Bookmark(user_id=user.id,item_id=item_id)); saved=True
    db.commit(); return {"saved":saved}
@app.post("/reports",status_code=201)
def content_report(data:dict,db:DB,user:UserDep):
    if not all(k in data for k in ["target_type","target_id","reason"]): raise HTTPException(422)
    row=m.Report(reporter_id=user.id,target_type=data["target_type"],target_id=data["target_id"],reason=str(data["reason"])[:2000]); db.add(row); db.commit(); return {"id":row.id}
@app.get("/leaderboard")
def leaderboard(db:DB):
    rows=db.execute(select(m.UserPoints.user_id,func.sum(m.UserPoints.points)).join(m.Profile,m.UserPoints.user_id==m.Profile.user_id).where(m.Profile.leaderboard_opt_in==True).group_by(m.UserPoints.user_id).order_by(func.sum(m.UserPoints.points).desc()).limit(30)).all()
    return [{"user":public_user(db,uid),"points":points} for uid,points in rows]
@app.get("/admin")
def admin_dashboard(db:DB,user:AdminDep):
    counts={**stats(db),"borrowing_transactions":db.scalar(select(func.count()).select_from(m.BorrowTransaction)) or 0,"successful_returns":db.scalar(select(func.count()).select_from(m.BorrowTransaction).where(m.BorrowTransaction.status=='returned')) or 0}
    return {"stats":counts,"pending_resources":[resource_json(x) for x in db.scalars(select(m.Resource).where(m.Resource.verified==False).limit(50))],"reports":[{"id":x.id,"target_type":x.target_type,"target_id":x.target_id,"reason":x.reason,"status":x.status} for x in db.scalars(select(m.Report).where(m.Report.status=="open"))],"users":[public_user(db,x.id) for x in db.scalars(select(m.User).order_by(m.User.id.desc()).limit(50))],"audit_logs":[{"action":x.action,"target_type":x.target_type,"target_id":x.target_id,"created_at":x.created_at} for x in db.scalars(select(m.AuditLog).order_by(m.AuditLog.id.desc()).limit(30))]}
@app.post('/admin/users/{user_id}/verify')
def verify_user(user_id:int,db:DB,user:AdminDep):
    row=db.get(m.User,user_id)
    if not row: raise HTTPException(404)
    row.verified=True;db.add(m.AuditLog(actor_id=user.id,action='verify',target_type='user',target_id=user_id));db.commit()
    return public_user(db,user_id)
@app.post("/admin/resources/{resource_id}/verify")
def verify_resource(resource_id:int,db:DB,user:AdminDep):
    row=db.get(m.Resource,resource_id)
    if not row: raise HTTPException(404)
    row.verified=True; db.add(m.AuditLog(actor_id=user.id,action="verify",target_type="resource",target_id=row.id)); award_points(db,row.uploader_id,"verified_resource",row.id,15); db.commit(); return resource_json(row)
@app.post("/admin/reports/{report_id}/resolve")
def resolve_report(report_id:int,db:DB,user:AdminDep):
    row=db.get(m.Report,report_id)
    if not row: raise HTTPException(404)
    row.status="resolved"; db.add(m.AuditLog(actor_id=user.id,action="resolve",target_type="report",target_id=row.id)); db.commit(); return {"id":row.id,"status":row.status}
@app.post('/admin/reports/{report_id}/remove-target')
def remove_reported_content(report_id:int,db:DB,user:AdminDep):
    row=db.get(m.Report,report_id)
    if not row: raise HTTPException(404)
    if row.target_type=='item': target=db.get(m.Item,row.target_id)
    elif row.target_type in ('lost','found','lost_found'): target=db.get(m.LostFound,row.target_id)
    else: raise HTTPException(422,'Unsupported target type')
    if not target: raise HTTPException(404,'Reported content unavailable')
    target.status='removed';row.status='resolved'
    db.add(m.AuditLog(actor_id=user.id,action='remove',target_type=row.target_type,target_id=row.target_id))
    db.commit();return {'id':row.id,'status':row.status}
@app.post('/admin/reminders/run')
def send_deadline_reminders(db:DB,user:AdminDep):
    horizon=datetime.now(timezone.utc)+timedelta(hours=24)
    rows=db.scalars(select(m.BorrowTransaction).where(m.BorrowTransaction.status=='borrowed',m.BorrowTransaction.due_at<=horizon)).all()
    sent=0
    for txn in rows:
        body=f'Transaction #{txn.id} is due soon. Arrange a public handover with your lender.'
        exists=db.scalar(select(m.Notification.id).where(m.Notification.user_id==txn.borrower_id,m.Notification.type=='deadline',m.Notification.body==body))
        if not exists:
            notify(db,txn.borrower_id,'deadline','Return deadline approaching',body,'/borrow/transactions');sent+=1
    db.commit();return {'notifications_sent':sent}
