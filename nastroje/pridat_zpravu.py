#!/usr/bin/env python3
"""Přidá (nebo nahradí) tiskovou zprávu ve feed.json.

Použití:
  python3 nastroje/pridat_zpravu.py --id 2026-12-02-rozplavby --title "…" --date 2026-12-02T08:30:00+01:00 \
      --perex "…" --html cesta/tz.html --pdf cesta/zprava.pdf --foto-dir cesta/k/fotkam

HTML je tělo zprávy (bez titulku a perexu) s <img src="nazev.jpg"> odkazujícími na soubory ve --foto-dir.
Soubory se zkopírují do zpravy/<id>/ a adresy se přepíšou na veřejné adresy úložiště.
"""
import argparse, json, os, re, shutil, datetime

RAW = 'https://raw.githubusercontent.com/attcomm/csps-tiskove-zpravy/main/'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ap = argparse.ArgumentParser()
for a in ('id', 'title', 'date', 'perex', 'html'): ap.add_argument('--' + a, required=True)
ap.add_argument('--pdf'); ap.add_argument('--foto-dir', default='.')
a = ap.parse_args()

if not re.fullmatch(r'[a-z0-9-]+', a.id): raise SystemExit('id smí obsahovat jen malá písmena, číslice a pomlčky')
dest = os.path.join(ROOT, 'zpravy', a.id); os.makedirs(dest, exist_ok=True)
html = open(a.html, encoding='utf-8').read()

def safe(n): return re.sub(r'[^A-Za-z0-9._-]+', '-', n).lower()

lead = None
def repl(m):
    global lead
    src = m.group(2)
    if src.startswith('http'): return m.group(0)
    path = os.path.join(a.foto_dir, src)
    if not os.path.isfile(path): raise SystemExit('chybí fotka: ' + path)
    name = safe(os.path.basename(src)); shutil.copy2(path, os.path.join(dest, name))
    url = RAW + f'zpravy/{a.id}/{name}'
    if lead is None: lead = url
    return m.group(1) + url + m.group(3)
html = re.sub(r'(<img\b[^>]*\bsrc=")([^"]+)(")', repl, html)

pdf_url = None
if a.pdf:
    name = safe(os.path.basename(a.pdf)); shutil.copy2(a.pdf, os.path.join(dest, name)); pdf_url = RAW + f'zpravy/{a.id}/{name}'

# popisek úvodní fotky = první figcaption
cap = re.search(r'<figcaption>(.*?)</figcaption>', html, re.S)
credit = ''
if cap:
    m = re.search(r'Foto:\s*[^<]+', cap.group(1)); credit = m.group(0).strip() if m else ''

item = {'id': a.id, 'title': a.title, 'date': a.date, 'perex': a.perex, 'html': html.strip()}
if lead: item['lead_image'] = {'url': lead, 'alt': a.title, 'credit': credit}
if pdf_url: item['pdf'] = pdf_url

fp = os.path.join(ROOT, 'feed.json')
feed = json.load(open(fp, encoding='utf-8'))
feed['items'] = [i for i in feed['items'] if i.get('id') != a.id] + [item]
feed['items'].sort(key=lambda i: i.get('date', ''), reverse=True)
feed['updated'] = datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(timespec='seconds')
json.dump(feed, open(fp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('OK', a.id, '–', len(feed['items']), 'zpráv ve feedu')
