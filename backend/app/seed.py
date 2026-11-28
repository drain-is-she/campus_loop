"""Deterministic, entirely fictional demonstration data. Run: python -m app.seed"""
import hashlib
from datetime import datetime, timezone, timedelta
from pathlib import Path
from sqlalchemy import select
from .database import Base, engine, SessionLocal
from .models import User, Profile, Item, BorrowRequest, BorrowTransaction, LostFound, ItemMatch, Resource, Notification, UserPoints, Badge, UserBadge
from .services import TOPICS, process_document, update_matches
from .migrate import migrate
from .seed_upgrade import upgrade_demo

FIRST=["Aarav","Diya","Kabir","Anaya","Vihaan","Ishita","Reyansh","Meera","Arjun","Sara","Rohan","Aditi","Dev","Naina","Krish","Tara","Yash","Riya","Samar","Kiara","Advik","Pihu","Ishaan","Mira","Neil","Zoya","Parth","Saanvi","Ayaan","Avni"]
LAST=["Mehta","Sharma","Kapoor","Rao","Malhotra","Jain","Sinha","Bose","Khanna","Nair"]
ITEMS=[("Casio fx-991ES Plus","Scientific calculators"),("Arduino Uno starter kit","Robotics components"),("USB-C 65W charger","Chargers and adapters"),("C Programming textbook","Books"),("Badminton racket","Sports equipment"),("Breadboard and jumper wires","Robotics components"),("Lab coat, medium","Laboratory equipment"),("HDMI adapter","Electronics"),("Geometry set","Stationery"),("Football","Sports equipment")]
OBJECTS=[("Black umbrella","Umbrella","Black","","Library"),("HP laptop charger","Electronics","Black","HP","B Block"),("Blue water bottle","Bottle","Blue","Milton","Sports Complex"),("Silver keychain","Keys","Silver","","Main Gate"),("Wireless earbuds case","Electronics","White","Boat","Cafeteria"),("Student ID card","Documents","Blue","","Academic Block"),("Grey hoodie","Clothing","Grey","","Library"),("Scientific calculator","Electronics","Black","Casio","Exam Hall"),("Red notebook","Stationery","Red","","Lecture Hall"),("Wrist watch","Accessories","Brown","Titan","Hostel Gate")]
EXAMS=["Mid-Sem Paper","End-Sem Paper","Quiz Paper","Practice Paper","Lecture Notes"]

def seed():
    migrate()
    with SessionLocal() as db:
        if db.scalar(select(User.id).limit(1)):
            print("Base database already seeded; applying additive demo upgrade.")
            db.close()
            upgrade_demo()
            return
        for i,name in enumerate(FIRST):
            user=User(auth_id=f"demo-{i+1}",email=f"{name.lower()}.{LAST[i%10].lower()}{i+1}@bennett.edu.in",role="admin" if i==29 else "student",verified=True)
            db.add(user); db.flush()
            db.add(Profile(user_id=user.id,display_name=f"{name} {LAST[i%10]}",semester=i%8+1,branch=["Computer Science","Electronics","Mechanical Engineering"][i%3],hostel_block=["A Block","B Block","C Block"][i%3],leaderboard_opt_in=i%4==0))
        for name in ['Campus Helper','Trusted Lender','Lost & Found Hero','Academic Contributor','Community Champion']:
            db.add(Badge(name=name,description='Earned from verified campus contributions'))
        db.commit()
        for i in range(40):
            name,cat=ITEMS[i%len(ITEMS)]
            db.add(Item(owner_id=i%30+1,name=name,category=cat,description=f"Well maintained {name.lower()} available to borrow on campus.",condition=["Good","Like new","Fair"][i%3],pickup_location=["Library entrance","Cafeteria","Academic Block","Hostel reception"][i%4],max_days=i%7+2))
        db.commit()
        for i in range(15):
            item_id=i+1; requester=(i+7)%30+1
            if requester==item_id: requester=(requester%30)+1
            status="returned" if i<4 else "requested"
            req=BorrowRequest(item_id=item_id,requester_id=requester,message="Could I borrow this for my coursework?",status=status)
            db.add(req);db.flush()
            if status=="returned":
                db.add(BorrowTransaction(request_id=req.id,item_id=item_id,lender_id=item_id,borrower_id=requester,status="returned",returned_at=datetime.now(timezone.utc)-timedelta(days=i+1)))
                db.add(UserPoints(user_id=item_id,event_type="returned_borrow",event_id=req.id,points=10))
                db.add(UserPoints(user_id=requester,event_type="returned_borrow",event_id=req.id,points=10))
        db.commit()
        helper=db.scalar(select(Badge).where(Badge.name=='Campus Helper'))
        for uid in set(db.scalars(select(UserPoints.user_id)).all()): db.add(UserBadge(user_id=uid,badge_id=helper.id))
        db.commit()
        for i in range(20):
            name,cat,color,brand,location=OBJECTS[i%10]
            event=datetime.now(timezone.utc)-timedelta(days=i%9+1)
            lost=LostFound(kind="lost",owner_id=i%30+1,name=name,category=cat,description=f"Lost my {name.lower()} near {location}.",private_details=f"Private demo detail {i}: small mark on the underside",color=color,brand=brand,location=location,event_at=event)
            db.add(lost)
            if i<10:
                found=LostFound(kind="found",owner_id=(i+12)%30+1,name=name,category=cat,description=f"Found a {name.lower()} near {location}.",color=color,brand=brand,location=location,event_at=event+timedelta(hours=2),handover_location="Campus security desk")
            else:
                n,c,co,b,loc=OBJECTS[(i+3)%10]
                found=LostFound(kind="found",owner_id=(i+12)%30+1,name=n,category=c,description=f"Found a {n.lower()} by {loc}.",color=co,brand=b,location=loc,event_at=event,handover_location="Campus security desk")
            db.add(found)
        db.commit()
        for report in db.scalars(select(LostFound).where(LostFound.kind=="lost")): update_matches(db,report)
        import fitz
        uploads=Path("uploads");uploads.mkdir(exist_ok=True)
        subjects=list(TOPICS)
        for i in range(20):
            subject=subjects[i%len(subjects)]; topics=TOPICS[subject]
            title=f"{subject} {EXAMS[i%5]} {2021+i%5} — SYNTHETIC DEMO"
            doc=fitz.open(); page=doc.new_page()
            page.insert_text((50,60),title,fontsize=16)
            for j in range(5): page.insert_text((50,105+j*35),f"Q{j+1}. Explain {topics[(i+j)%len(topics)]} with an example.",fontsize=11)
            content=doc.tobytes(); sha=hashlib.sha256(content).hexdigest(); key=f"demo-{i+1}.pdf"; (uploads/key).write_bytes(content)
            row=Resource(uploader_id=i%30+1,subject=subject,title=title,exam_type=EXAMS[i%5],academic_year=str(2021+i%5),semester=i%8+1,course_code=f"CSE{200+i}",storage_key=key,sha256=sha,verified=True,synthetic=True,download_count=(i*7)%23)
            db.add(row);db.commit();process_document(db,row,content)
        for i in range(10): db.add(Notification(user_id=i+1,type="welcome",title="Welcome to the CampusLoop demo",body="All profiles and papers are fictional.",href="/dashboard"))
        db.commit()
        print("Seeded 30 fictional profiles, 40 items, 15 requests, 20 lost + 20 found reports, 20 synthetic PDFs.")
    upgrade_demo()

if __name__=="__main__": seed()
