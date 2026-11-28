import os, re, math, json, io
from collections import Counter
from datetime import datetime, timezone
from difflib import SequenceMatcher
from functools import lru_cache
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import LostFound, ItemMatch, Notification, Resource, Question, DocumentPage, DocumentChunk, DocumentEmbedding, Profile
from . import storage
from .discovery import canonical

STOP = {"a", "an", "the", "of", "in", "for", "to", "and", "on", "is", "my", "i", "me", "near", "from", "with", "find", "show", "questions"}
def tokens(s): return [x for x in re.findall(r"[a-z0-9]+", (s or "").lower()) if x not in STOP]
def text_similarity(a, b):
    av,bv=embed_text(a),embed_text(b)
    if av is not None and bv is not None:
        dot=sum(x*y for x,y in zip(av,bv));na=math.sqrt(sum(x*x for x in av));nb=math.sqrt(sum(x*x for x in bv))
        return max(0,min(1,dot/max(1e-9,na*nb)))
    aa, bb = {canonical(x) for x in tokens(a)}, {canonical(x) for x in tokens(b)}
    return .6 * (len(aa & bb) / max(1, len(aa | bb))) + .4 * SequenceMatcher(None, a.lower(), b.lower()).ratio()
@lru_cache(maxsize=1)
def _text_model():
    if os.getenv('ENABLE_EMBEDDINGS','false').lower()!='true': return None
    try:
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(os.getenv('TEXT_EMBEDDING_MODEL','sentence-transformers/all-MiniLM-L6-v2'))
    except (ImportError,OSError,RuntimeError): return None
@lru_cache(maxsize=2048)
def embed_text(value):
    model=_text_model()
    return model.encode(value,normalize_embeddings=True).tolist() if model and value else None
@lru_cache(maxsize=1)
def _image_model():
    if os.getenv('ENABLE_IMAGE_EMBEDDINGS','false').lower()!='true': return None
    try:
        from transformers import CLIPModel, CLIPProcessor
        name=os.getenv('IMAGE_EMBEDDING_MODEL','openai/clip-vit-base-patch32')
        return CLIPModel.from_pretrained(name),CLIPProcessor.from_pretrained(name)
    except (ImportError,OSError,RuntimeError): return None
@lru_cache(maxsize=256)
def embed_image(key):
    model_pair=_image_model()
    if not model_pair or not key: return None
    try:
        from PIL import Image
        import torch
        model,processor=model_pair
        image=Image.open(io.BytesIO(storage.get(key))).convert('RGB')
        values=processor(images=image,return_tensors='pt')
        with torch.no_grad(): vector=model.get_image_features(**values)[0]
        return (vector/vector.norm()).tolist()
    except (ImportError,OSError,RuntimeError,FileNotFoundError): return None
def match_score(lost, found):
    text = text_similarity(f"{lost.name} {lost.category} {lost.description}", f"{found.name} {found.category} {found.description}")
    location = text_similarity(lost.location, found.location) if lost.location and found.location else 0
    days = abs((lost.event_at.replace(tzinfo=timezone.utc) - found.event_at.replace(tzinfo=timezone.utc)).total_seconds()) / 86400
    temporal = math.exp(-days / 14)
    attrs = sum([lost.category.lower() == found.category.lower(), bool(lost.color and lost.color.lower() == found.color.lower()), bool(lost.brand and lost.brand.lower() == found.brand.lower())]) / 3
    parts = [(text, .35), (location, .15), (temporal, .10), (attrs, .10)]
    left,right=embed_image(lost.image_key),embed_image(found.image_key)
    if left is not None and right is not None:
        image=max(0,min(1,(sum(x*y for x,y in zip(left,right))+1)/2))
        parts.append((image,.30))
    # Missing image weight is redistributed proportionally; no image score is invented.
    total = sum(w for _, w in parts)
    score = sum(v * w for v, w in parts) / total
    reasons = []
    if lost.category.lower() == found.category.lower(): reasons.append("Matching category")
    if lost.color and lost.color.lower() == found.color.lower(): reasons.append("Matching colour")
    if lost.brand and lost.brand.lower() == found.brand.lower(): reasons.append("Matching brand")
    if location > .4: reasons.append("Nearby location")
    if days <= 7: reasons.append("Relevant date")
    if left is not None and right is not None and image > .65: reasons.append("Similar appearance")
    return round(score, 3), ", ".join(reasons) or "Similar description"

def update_matches(db: Session, report: LostFound):
    others = db.scalars(select(LostFound).where(LostFound.kind != report.kind, LostFound.status.not_in(["returned","removed"]))).all()
    threshold = float(os.getenv("MATCH_THRESHOLD", ".64"))
    results = []
    for other in others:
        lost, found = (report, other) if report.kind == "lost" else (other, report)
        score, why = match_score(lost, found)
        existing = db.scalar(select(ItemMatch).where(ItemMatch.lost_id == lost.id, ItemMatch.found_id == found.id))
        if existing:
            existing.score=score;existing.explanation=why
            if score>=threshold:
                if lost.status=="open": lost.status="matched"
                if found.status=="open": found.status="matched"
            continue
        if score < threshold: continue
        match = ItemMatch(lost_id=lost.id, found_id=found.id, score=score, explanation=why)
        db.add(match)
        if lost.status=="open": lost.status="matched"
        if found.status=="open": found.status="matched"
        if db.get(Profile,lost.owner_id).notify_matches: db.add(Notification(user_id=lost.owner_id, type="match", title="Potential match for your lost item", body=why, href="/lost-found/matches"))
        if db.get(Profile,found.owner_id).notify_matches: db.add(Notification(user_id=found.owner_id, type="match", title="Potential match for an item you found", body=why, href="/lost-found/matches"))
        results.append(match)
    db.commit()
    return results

TOPICS = {
    "Automata Theory": ["DFA", "NFA", "Pumping Lemma", "Regular Expressions", "Turing Machines"],
    "Computer Vision": ["SIFT", "HOG", "Edge Detection", "Image Segmentation", "Convolution"],
    "Deep Learning": ["Transformers", "Backpropagation", "CNN", "Attention", "Optimization"],
    "Data Structures and Algorithms": ["Trees", "Graphs", "Dynamic Programming", "Sorting", "Complexity"],
    "Operating Systems": ["Scheduling", "Deadlocks", "Memory Management", "Processes", "File Systems"],
    "Database Management Systems": ["Normalization", "Transactions", "SQL", "Indexing", "ER Model"],
    "Natural Language Processing": ["Tokenization", "Embeddings", "Transformers", "Language Models", "Evaluation"],
    "Internet of Things": ["Sensors", "Protocols", "Arduino", "MQTT", "Security"],
    "Reinforcement Learning": ["Q Learning", "Policy Gradient", "Markov Decision Process", "Exploration", "Reward"]
}
def classify_topic(text, subject):
    candidates = TOPICS.get(subject, [])
    for topic in candidates:
        if topic.lower() in text.lower(): return topic
    return "General"

def process_document(db: Session, resource: Resource, file_bytes: bytes):
    import fitz
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    for i, page in enumerate(doc):
        page_text = page.get_text().strip()
        ocr_used = False
        if len(page_text) < 30:
            try:
                from paddleocr import PaddleOCR
                from PIL import Image
                import io
                image = Image.open(io.BytesIO(page.get_pixmap(matrix=fitz.Matrix(2, 2)).tobytes("png")))
                ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
                import numpy as np
                lines = ocr.ocr(np.array(image), cls=True)
                page_text = "\n".join(line[1][0] for group in lines for line in (group or []))
                ocr_used = True
            except (ImportError, OSError, RuntimeError):
                pass
        record = DocumentPage(resource_id=resource.id, page_number=i + 1, text=page_text, ocr_used=ocr_used)
        db.add(record); db.flush()
        for block in [x.strip() for x in re.split(r"\n\s*\n", page_text) if x.strip()]:
            chunk = DocumentChunk(page_id=record.id, text=block[:4000], topic=classify_topic(block, resource.subject))
            db.add(chunk); db.flush()
            vector=embed_text(block[:4000])
            if vector is not None:
                db.add(DocumentEmbedding(chunk_id=chunk.id,model=os.getenv('TEXT_EMBEDDING_MODEL','sentence-transformers/all-MiniLM-L6-v2'),vector_json=json.dumps(vector)))
            if re.search(r"(?:^|\n)\s*(?:Q\.?\s*\d+|\d+[.)])", block, re.I) or block.endswith("?"):
                db.add(Question(resource_id=resource.id, page_number=i + 1, text=block[:4000], topic=chunk.topic))
    db.commit()
    if db.bind.dialect.name=='postgresql':
        from sqlalchemy import text
        vectors=db.scalars(select(DocumentEmbedding).join(DocumentChunk,DocumentEmbedding.chunk_id==DocumentChunk.id).join(DocumentPage,DocumentChunk.page_id==DocumentPage.id).where(DocumentPage.resource_id==resource.id)).all()
        for row in vectors:
            db.execute(text('UPDATE document_embeddings SET embedding = CAST(:vector AS vector) WHERE id=:id'),{'vector':row.vector_json,'id':row.id})
        db.commit()

def search_questions(db: Session, query: str, subject: str | None = None, limit: int = 20):
    rows = db.execute(select(Question, Resource).join(Resource, Question.resource_id == Resource.id).where(Resource.subject == subject) if subject else select(Question, Resource).join(Resource, Question.resource_id == Resource.id)).all()
    if not rows: return []
    docs = [q.text + " " + r.subject + " " + q.topic for q, r in rows]
    from sklearn.feature_extraction.text import TfidfVectorizer
    qv=embed_text(query)
    if qv is not None:
        sem=[max(0,sum(a*b for a,b in zip(qv,embed_text(d) or []))) for d in docs]
    else:
        matrix=TfidfVectorizer(stop_words='english').fit_transform([query]+docs)
        sem=(matrix[1:] @ matrix[0].T).toarray().ravel()
    corpus=[tokens(d) for d in docs];query_terms=tokens(query)
    n=len(corpus);avgdl=sum(map(len,corpus))/max(1,n)
    df=Counter(w for doc in corpus for w in set(doc))
    lexical=[]
    for doc in corpus:
        counts=Counter(doc);dl=len(doc)
        lexical.append(sum(math.log(1+(n-df[w]+.5)/(df[w]+.5))*counts[w]*2.2/(counts[w]+1.2*(.25+.75*dl/max(1,avgdl))) for w in query_terms if counts[w]))
    a = sorted(range(len(rows)), key=lambda j: sem[j], reverse=True)
    b = sorted(range(len(rows)), key=lambda j: lexical[j], reverse=True)
    rank_a, rank_b = {v:i for i,v in enumerate(a)}, {v:i for i,v in enumerate(b)}
    ranked = sorted(range(len(rows)), key=lambda j: 1/(60+rank_a[j]+1)+1/(60+rank_b[j]+1), reverse=True)
    return [{"id":rows[j][0].id,"text":rows[j][0].text,"topic":rows[j][0].topic,"page":rows[j][0].page_number,"resource_id":rows[j][1].id,"title":rows[j][1].title,"subject":rows[j][1].subject,"academic_year":rows[j][1].academic_year,"score":round(1/(60+rank_a[j]+1)+1/(60+rank_b[j]+1),5)} for j in ranked[:limit] if sem[j] > 0 or lexical[j] > 0]
