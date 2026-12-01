#!/usr/bin/env python3
"""Přidá (nebo nahradí) tiskovou zprávu ve feed.json.

Použití:
  python3 nastroje/pridat_zpravu.py --id 2026-12-02-rozplavby --title "…" --date 2026-12-02T08:30:00+01:00 \
      --perex "…" --html cesta/tz.html --pdf cesta/zprava.pdf --foto-dir cesta/k/fotkam

HTML je tělo zprávy (bez titulku a perexu) s <img src="nazev.jpg"> odkazujícími na soubory ve --foto-dir.
Soubory se zkopírují do zpravy/<id>/. Vzniknou dva výstupy:
  - zpravy/<id>/zprava.html  – pro blog plavecelecesko.cz (úvodní blok title/perex/date/cover + HTML s místními názvy souborů)
  - položka ve feed.json     – pro czechswimming.cz (HTML s plnými adresami souborů v úložišti)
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

# Doplnit alt (popis pro nevidomé) z popisku fotky, pokud chybí
def add_alt(m):
    fig = m.group(0)
    if re.search(r'<img\b[^>]*\balt=', fig): return fig
    cap = re.search(r'<figcaption>(.*?)</figcaption>', fig, re.S)
    alt = re.sub(r'<[^>]+>', '', cap.group(1)).split('Foto:')[0].strip().rstrip('.') if cap else ''
    alt = alt.replace('"', '&quot;')
    return re.sub(r'<img\b', f'<img alt="{alt}"', fig, count=1)
html = re.sub(r'<figure>.*?</figure>', add_alt, html, flags=re.S)

def safe(n): return re.sub(r'[^A-Za-z0-9._-]+', '-', n).lower()

lead = None
def repl(m):
    global lead
    src = m.group(2)
    if src.startswith('http'): return m.group(0)
    path = os.path.join(a.foto_dir, src)
    if not os.path.isfile(path): raise SystemExit('chybí fotka: ' + path)
    name = safe(os.path.basename(src)); shutil.copy2(path, os.path.join(dest, name))
    if lead is None: lead = name
    return m.group(1) + name + m.group(3)
local = re.sub(r'(<img\b[^>]*\bsrc=")([^"]+)(")', repl, html).strip()
html = re.sub(r'(<img\b[^>]*\bsrc=")(?!https?:)([^"]+)(")', lambda m: m.group(1) + RAW + f'zpravy/{a.id}/' + m.group(2) + m.group(3), local)

pdf_url = pdf_name = None
if a.pdf:
    pdf_name = safe(os.path.basename(a.pdf)); shutil.copy2(a.pdf, os.path.join(dest, pdf_name)); pdf_url = RAW + f'zpravy/{a.id}/{pdf_name}'

# zprava.html pro blog plavecelecesko.cz
def fm(v): return ' '.join(str(v).split())
dt = datetime.datetime.fromisoformat(a.date)
front = ['---', 'title: ' + fm(a.title), 'perex: ' + fm(a.perex), 'date: ' + dt.strftime('%Y-%m-%d %H:%M')]
if lead: front.append('cover: ' + lead)
front.append('---')
blog_body = local + (f'\n<p><a href="{pdf_name}">Tisková zpráva v PDF</a></p>' if pdf_name else '')
open(os.path.join(dest, 'zprava.html'), 'w', encoding='utf-8').write('\n'.join(front) + '\n' + blog_body + '\n')

# popisek úvodní fotky = první figcaption
cap = re.search(r'<figcaption>(.*?)</figcaption>', html, re.S)
credit = ''
if cap:
    m = re.search(r'Foto:\s*[^<]+', cap.group(1)); credit = m.group(0).strip() if m else ''

item = {'id': a.id, 'title': a.title, 'date': a.date, 'perex': a.perex, 'html': html.strip()}
if lead: item['lead_image'] = {'url': RAW + f'zpravy/{a.id}/{lead}', 'alt': a.title, 'credit': credit}
if pdf_url: item['pdf'] = pdf_url

fp = os.path.join(ROOT, 'feed.json')
feed = json.load(open(fp, encoding='utf-8'))
feed['items'] = [i for i in feed['items'] if i.get('id') != a.id] + [item]
feed['items'].sort(key=lambda i: i.get('date', ''), reverse=True)
feed['updated'] = datetime.datetime.now(datetime.timezone.utc).astimezone().isoformat(timespec='seconds')
json.dump(feed, open(fp, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print('OK', a.id, '–', len(feed['items']), 'zpráv ve feedu')
