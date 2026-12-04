#!/usr/bin/env python3
"""Baja portadas que faltan para Mesa de novedades.
Fuentes, en orden: todostuslibros.com (CEGAL, ediciones españolas) y Open Library.
Uso: python3 bajar_portadas.py [max_libros] [segundos_maximos]
Peticiones en serie, con pausa entre ellas. Actualiza books.json (cover, cover_tries, isbn si faltaba)."""
import json, os, sys, time, re, io, html, urllib.request, urllib.parse, unicodedata
from PIL import Image
DIR=os.path.dirname(os.path.abspath(__file__)); MAX=int(sys.argv[1]) if len(sys.argv)>1 else 20
DEADLINE=time.time()+(int(sys.argv[2]) if len(sys.argv)>2 else 160); PAUSA=3
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) MesaDeNovedades/2.0 (lista personal de lecturas)"
def norm(s): return re.sub(r"[^a-z0-9 ]"," ",unicodedata.normalize("NFKD",s or "").encode("ascii","ignore").decode().lower())
def get(url):
    req=urllib.request.Request(url,headers={"User-Agent":UA})
    with urllib.request.urlopen(req,timeout=25) as r: return r.read()
VACIA_GIF="9d8c20e7b08c5f398d82cbd4f1a55d97"
def a_jpg(raw):
    im=Image.open(io.BytesIO(raw)); 
    if im.size[1]<200 or im.size[0]<120: return None
    if __import__("hashlib").md5(raw).hexdigest()==VACIA_GIF: return None  # imagen «sin portada» de CEGAL
    out=io.BytesIO(); im.convert("RGB").save(out,"JPEG",quality=88); return out.getvalue()
def tw(t): return [w for w in norm(t).split() if len(w)>3][:3]
def casa(b,titulo,autores):
    al=norm(b["author"].split(" y ")[0]).split()[-1]
    t=tw(b["title"]); nt=norm(titulo)
    return (all(w in nt for w in t) if t else True) and al in norm(autores)
def ttl(b):
    q=b.get("isbn") or (b["title"]+" "+b["author"].split(" y ")[0])
    h=get("https://www.todostuslibros.com/busquedas?"+urllib.parse.urlencode({"keyword":q})).decode("utf-8","ignore")
    time.sleep(PAUSA)
    # ficha directa (búsqueda por ISBN redirige a la ficha)
    bloques=re.findall(r'<li class="book-col"(.*?)</li>',h,re.S)
    if not bloques and "static.cegal.es" in h:
        m=re.search(r'<title>\s*(.*?)\s*</title>',h,re.S); img=re.search(r'(https://static\.cegal\.es/imagenes/[^"]+)',h)
        if m and img and casa(b,html.unescape(m.group(1)),html.unescape(m.group(1))): return img.group(1),b.get("isbn")
        return None,None
    for bl in bloques[:6]:
        tit=re.search(r'data-gtm-titulo="([^"]*)"',bl); aut=re.search(r'<p class="author">(.*?)</p>',bl,re.S)
        img=re.search(r'(https://static\.cegal\.es/imagenes/[^"]+)',bl); isbn=re.search(r'data-gtm-isbn="([^"]*)"',bl)
        if tit and aut and img and casa(b,html.unescape(tit.group(1)),html.unescape(aut.group(1))):
            return img.group(1),(isbn.group(1).replace("-","") if isbn else None)
    return None,None
def ol(b):
    al=norm(b["author"].split(" y ")[0]).split()[-1]
    if b.get("isbn"):
        try:
            x=get(f"https://covers.openlibrary.org/b/isbn/{b['isbn']}-L.jpg?default=false"); time.sleep(PAUSA)
            if len(x)>3000: return x
        except Exception: time.sleep(PAUSA)
    j=json.loads(get("https://openlibrary.org/search.json?"+urllib.parse.urlencode({"q":b["title"]+" "+b["author"].split(" y ")[0],"limit":5,"fields":"title,author_name,cover_i"})))
    time.sleep(PAUSA)
    for doc in j.get("docs",[]):
        if doc.get("cover_i") and casa(b,doc.get("title","")," ".join(doc.get("author_name",[]))):
            y=get(f"https://covers.openlibrary.org/b/id/{doc['cover_i']}-L.jpg"); time.sleep(PAUSA)
            if len(y)>3000 and y[:2]==b"\xff\xd8": return y
    return None
p=os.path.join(DIR,"books.json"); d=json.load(open(p)); os.makedirs(os.path.join(DIR,"covers"),exist_ok=True)
cands=sorted([b for b in d["books"] if not b.get("cover") and b.get("cover_tries",0)<3],key=lambda b:b.get("cover_tries",0))[:MAX]
fail=errs=0; nuevas=[]
for b in cands:
    if time.time()>DEADLINE or errs>=2: break
    x=None; fuente=None
    try:
        url,isbn=ttl(b)
        if url:
            x=a_jpg(get(url)); time.sleep(PAUSA)
            if x:
                fuente="todostuslibros"
                if isbn and not b.get("isbn"): b["isbn"]=isbn
        if not x:
            x=ol(b); fuente="openlibrary" if x else None
        errs=0
    except Exception as e:
        errs+=1; print("error",b["slug"],e); time.sleep(PAUSA*3); continue
    if x:
        open(os.path.join(DIR,"covers",b["slug"]+".jpg"),"wb").write(x); b["cover"]=f"covers/{b['slug']}.jpg"; nuevas.append(b["slug"]+" ("+fuente+")")
    else:
        b["cover_tries"]=b.get("cover_tries",0)+1; fail+=1
    json.dump(d,open(p,"w"),ensure_ascii=False,indent=1)
# Copia para abrir la web como archivo en el Mac (file:// no deja leer books.json)
open(os.path.join(DIR,"books.js"),"w").write("window.MESA_BOOKS="+json.dumps(d,ensure_ascii=False)+";")
pend=sum(1 for b in d["books"] if not b.get("cover") and b.get("cover_tries",0)<3)
print(json.dumps({"nuevas":nuevas,"sin_portada":fail,"pendientes":pend},ensure_ascii=False))
