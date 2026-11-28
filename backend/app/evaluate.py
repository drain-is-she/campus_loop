"""Reproducible synthetic benchmark. Never interpret these scores as campus performance."""
import json, math, time
from statistics import mean
from sqlalchemy import select
from .database import SessionLocal
from .models import LostFound, Question, Resource
from .services import match_score, search_questions, TOPICS

def metrics(runs,k=5):
    if not runs: return {}
    values={'precision_at_5':[],'recall_at_5':[],'mrr':[],'ndcg_at_5':[],'hit_rate_at_5':[],'latency_ms':[]}
    for ranking,relevant,elapsed in runs:
        top=ranking[:k];hits=[1 if x in relevant else 0 for x in top]
        values['precision_at_5'].append(sum(hits)/k)
        values['recall_at_5'].append(sum(hits)/max(1,len(relevant)))
        values['mrr'].append(next((1/(i+1) for i,x in enumerate(ranking) if x in relevant),0))
        dcg=sum(h/math.log2(i+2) for i,h in enumerate(hits))
        ideal=sum(1/math.log2(i+2) for i in range(min(k,len(relevant))))
        values['ndcg_at_5'].append(dcg/max(ideal,1))
        values['hit_rate_at_5'].append(float(bool(sum(hits))))
        values['latency_ms'].append(elapsed)
    return {key:round(mean(v),4) for key,v in values.items()}

def evaluate():
    with SessionLocal() as db:
        lost=db.scalars(select(LostFound).where(LostFound.kind=='lost').order_by(LostFound.id)).all()
        found=db.scalars(select(LostFound).where(LostFound.kind=='found').order_by(LostFound.id)).all()
        if len(lost)<20 or len(found)<20: raise RuntimeError('Run python -m app.seed before evaluation')
        match_runs=[]
        for i,row in enumerate(lost[:10]):
            start=time.perf_counter()
            ranking=[x.id for x in sorted(found,key=lambda f:match_score(row,f)[0],reverse=True)]
            match_runs.append((ranking,{found[i].id},(time.perf_counter()-start)*1000))
        resource_runs=[]
        questions=db.execute(select(Question,Resource).join(Resource,Question.resource_id==Resource.id)).all()
        for subject,topics in TOPICS.items():
            for topic in topics:
                relevant={q.id for q,r in questions if r.subject==subject and topic.lower() in q.text.lower()}
                if not relevant: continue
                start=time.perf_counter()
                results=search_questions(db,f'{topic} {subject}',limit=1000)
                resource_runs.append(([x['id'] for x in results],relevant,(time.perf_counter()-start)*1000))
        return {'dataset':'Synthetic demonstration data only','lost_found':{'queries':len(match_runs),**metrics(match_runs)},'academic':{'queries':len(resource_runs),**metrics(resource_runs)},'limitations':['Exact seeded pairs and template-generated papers make evaluation optimistic.','Fallback lexical/TF-IDF retrieval is measured unless ENABLE_EMBEDDINGS=true.','No real student submissions or human relevance judgments are included.']}

if __name__=='__main__': print(json.dumps(evaluate(),indent=2))
