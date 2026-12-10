import argparse, json, os, re, shutil
from pathlib import Path
from urllib.parse import urlparse
import pandas as pd
from bs4 import BeautifulSoup

def load_manifest(path):
    df = pd.read_excel(path).fillna("") if path.suffix.lower() in {".xlsx",".xls"} else pd.read_csv(path).fillna("")
    if "source_file" not in df.columns: raise ValueError("Manifest requires a source_file column")
    return {str(r["source_file"]).strip():r.to_dict() for _,r in df.iterrows()}

def tags_of(value):
    return [x.strip() for x in re.split(r"[;,|]",str(value or "")) if x.strip()]

def ai_text(prompt, model):
    key=os.getenv("GEMINI_API_KEY")
    if not key: return ""
    try:
        from google import genai
        response=genai.Client(api_key=key).models.generate_content(model=model,contents=prompt)
        return (response.text or "").strip()
    except Exception as exc:
        print("[warning] Gemini skipped:",exc); return ""

def visible_text(soup):
    clone=BeautifulSoup(str(soup),"html.parser")
    for x in clone(["script","style","noscript"]): x.decompose()
    return " ".join(clone.get_text(" ",strip=True).split())[:5000]

def wrap_page(title,description,tags,body):
    tag_html="".join(f"<li>{t}</li>" for t in tags)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{description}"><meta name="keywords" content="{', '.join(tags)}">
<link rel="stylesheet" href="assets/site.css"></head><body>
<header class="site-header"><span>Legacy Site</span></header>
<main class="page-shell"><article><h1>{title}</h1>{body}<ul class="tag-list">{tag_html}</ul></article></main>
<footer class="site-footer">Migrated with Bulk Content Migration Tool</footer></body></html>"""

def migrate(source,target,row,use_ai,model):
    soup=BeautifulSoup(source.read_text(encoding="utf-8",errors="replace"),"html.parser")
    body=soup.body or soup
    for node in body(["script","style","noscript","nav","footer"]): node.decompose()
    text=visible_text(body)
    title=str(row.get("title") or "").strip() or (soup.title.get_text(strip=True) if soup.title else source.stem.title())
    desc=str(row.get("description") or "").strip()
    tags=tags_of(row.get("tags",""))
    if use_ai and not desc: desc=ai_text("Write a factual SEO meta description under 160 characters. Page text: "+text,model)
    alt_map=row.get("alt_texts","")
    try: alt_map=json.loads(alt_map) if isinstance(alt_map,str) and alt_map.strip() else {}
    except json.JSONDecodeError: alt_map={}
    for img in body.find_all("img"):
        if not img.get("alt"):
            filename=Path(urlparse(img.get("src","")).path).name
            alt=alt_map.get(filename,"") if isinstance(alt_map,dict) else ""
            if not alt and use_ai: alt=ai_text(f"Write concise factual alt text. Context: {text[:1000]}. Filename: {filename}",model)
            if alt: img["alt"]=alt
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(wrap_page(title,desc,tags,str(body)),encoding="utf-8")
    return {"source":str(source),"output":str(target),"title":title,"missing_description":not bool(desc),
            "missing_image_alt":sum(not bool(i.get("alt")) for i in body.find_all("img"))}

def qa_scan(folder):
    issues=[]
    for page in folder.rglob("*.html"):
        soup=BeautifulSoup(page.read_text(encoding="utf-8",errors="replace"),"html.parser")
        if not soup.title or not soup.title.get_text(strip=True): issues.append({"file":str(page),"type":"empty_title","value":""})
        meta=soup.find("meta",attrs={"name":"description"})
        if not meta or not meta.get("content","").strip(): issues.append({"file":str(page),"type":"empty_description","value":""})
        for img in soup.find_all("img"):
            src=img.get("src","")
            if not img.get("alt"): issues.append({"file":str(page),"type":"missing_alt","value":src})
            if not src or (not urlparse(src).scheme and not src.startswith("//") and not (page.parent/src).exists()):
                issues.append({"file":str(page),"type":"missing_or_broken_image","value":src})
        for a in soup.find_all("a",href=True):
            href=a["href"]; u=urlparse(href)
            if u.scheme in {"http","https","mailto","tel"} or href.startswith("#"): continue
            if u.path and not (page.parent/u.path).exists(): issues.append({"file":str(page),"type":"broken_local_link","value":href})
    return issues

def main():
    ap=argparse.ArgumentParser(description="Bulk migrate HTML and update metadata")
    ap.add_argument("--input",required=True); ap.add_argument("--manifest",required=True); ap.add_argument("--output",default="dist")
    ap.add_argument("--ai",action="store_true"); ap.add_argument("--model",default="gemini-2.0-flash")
    a=ap.parse_args(); src=Path(a.input); out=Path(a.output); manifest=load_manifest(Path(a.manifest)); results=[]
    (out/"assets").mkdir(parents=True,exist_ok=True)
    css=Path(__file__).parent/"assets"/"site.css"
    if css.exists(): shutil.copy2(css,out/"assets"/"site.css")
    for file in src.rglob("*.html"):
        rel=file.relative_to(src); row=manifest.get(rel.as_posix(),manifest.get(file.name,{}))
        results.append(migrate(file,out/rel,row,a.ai,a.model))
    issues=qa_scan(out); out.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(results).to_csv(out/"migration_summary.csv",index=False)
    pd.DataFrame(issues,columns=["file","type","value"]).to_csv(out/"qa_report.csv",index=False)
    (out/"qa_report.json").write_text(json.dumps(issues,indent=2),encoding="utf-8")
    print(f"Migrated {len(results)} page(s); found {len(issues)} QA issue(s).")
if __name__=="__main__": main()
