"""Buduje data.js strony z arkusza sklepów (kolumny: Akronim, Miasto, Kod p., Ulica, Nazwa, lat, lon, adres Google).
Na stronę trafiają tylko: nazwa sieci, adres i współrzędne – bez NIP, telefonów i e-maili."""
import sys, re, json, unicodedata
import pandas as pd

src, out = sys.argv[1], sys.argv[2]
v = pd.read_excel(src)

def fold(s):
    s = unicodedata.normalize('NFKD', str(s).lower())
    return ''.join(c for c in s if not unicodedata.combining(c)).replace('ł', 'l').replace('-', ' ').strip()

L = 'A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż'
SMALL = {'i', 'w', 'nad', 'pod', 'z', 'na', 'im.'}
ROM = {'I', 'II', 'III', 'IV', 'V', 'VI'}

def tc_words(s):
    out = []
    for w in s.split(' '):
        core = re.sub('[^' + L + ']', '', w)
        if core and core.upper() in ROM and len(core) <= 3 and core.isupper():
            out.append(w.upper()); continue
        if w.lower() in SMALL and out:
            out.append(w.lower()); continue
        if core and ((core.isupper() and len(core) > 1) or core[0].islower()):
            w = '-'.join(re.sub('([' + L + '])([^.]*)', lambda m: m.group(1).upper() + m.group(2).lower(), x, count=1) for x in w.split('-'))
            w = re.sub(r'\.([' + L + '])', lambda m: '.' + m.group(1).upper(), w)
        out.append(w)
    return ' '.join(out)

def street(s):
    s = ' '.join(str(s).replace(',,', '"').split())
    s = re.sub(r'^(ul|al|pl|os)\.(?=\S)', r'\1. ', s, flags=re.I)
    pre = ''
    m = re.match(r'^(aleje|aleja|osiedle|plac|ul|al|pl|os)(\.\s*|\s+)', s, re.I)
    if m:
        p = m.group(1).lower()
        pre = {'ul': 'ul. ', 'al': 'al. ', 'aleja': 'al. ', 'aleje': 'al. ', 'pl': 'pl. ', 'plac': 'pl. ', 'os': 'os. ', 'osiedle': 'os. '}[p]
        s = s[m.end():]
        if re.match(r'(plac|aleja)\s', s, re.I):
            pre = {'p': 'pl. ', 'a': 'al. '}[s[0].lower()]; s = s.split(' ', 1)[1]
    s = re.sub(r'\.\s*\.', '.', pre + tc_words(s))
    return s.strip()

def town_title(s):
    s = ' '.join(str(s).split())
    return tc_words(s if not s.isupper() else s.lower().title())

def chain(name, ak):
    u = str(name).upper(); a = str(ak).upper()
    if 'TEKSTYLOWO' in u or 'WTOR' in a: return 'TekStylowo'
    if 'VIVE TEXTILE' in u or 'VIVE' in a: return 'VIVE Profit'
    if 'LECLERC' in u or re.search(r'[A-ZĄĆĘŁŃÓŚŹŻ]DIS\b', u) or 'DIS SP' in u: return 'E.Leclerc'
    if 'DELIKATESY CENTRUM' in u or 'DELIART' in u: return 'Delikatesy Centrum'
    if 'MRÓWK' in u: return 'Mini Mrówka' if 'MINI' in u else 'Market Mrówka'
    if 'PSB' in u or 'PSB' in a: return 'Market budowlany PSB'
    for key, lab in [('TOP MARKET', 'Top Market'), ('LEWIATAN', 'Lewiatan'), ('STOKROTKA', 'Stokrotka'),
                     ('SPAR', 'Eurospar'), ('SPOŁEM', 'Społem'), ('GRAM ', 'Gram Market'), ('SŁONECZKO', 'Słoneczko'),
                     ('SUPERMARKET EURO', 'Supermarket EURO'), ('GROSZEK', 'Groszek')]:
        if key in u + ' ': return lab
    return 'Sklep partnerski'

# sklepy, których faktyczny adres różni się od kolumn Miasto/Ulica (np. faktura na centralę)
OVR_STREET = {'GLE-LECLER1': 'ul. Rybnicka 148', 'OSALECLERC': 'al. Jana Pawła II 4',
              'O-WILECLERC': 'ul. Limanowskiego 8', 'JAO-PSBGRUP2': 'ul. Floriańska 121',
              'SZONOVENDA': 'ul. Ks. Czartoryskich 7', 'SUE-FANTAZ4': 'ul. Beskidzka 184'}
# Google trafił w złą miejscowość – stawiamy punkt w centrum właściwej
OVR_POINT = {'SAI-GRAM000': (52.333, 19.866, 'Sanniki')}

def town_from_google(g, kod, miasto):
    g = str(g)
    if g in ('nan', ''): return None
    parts = [p.strip() for p in g.split(',') if p.strip() and p.strip() != 'Polska']
    for p in parts:
        m = re.match(r'^\d{2}-\d{3}\s+(.+)$', p)
        if m: return m.group(1)
    if len(parts) == 1 and not re.search(r'\d', parts[0]): return parts[0]
    return None

OVR_TOWN = {'GLE-LECLER1': 'Gliwice', 'OSALECLERC': 'Ostrołęka', 'O-WILECLERC': 'Ostrów Wielkopolski',
            'JAO-PSBGRUP2': 'Jasło', 'SUE-FANTAZ4': 'Targanice', 'SZONOVENDA': 'Szówsko', 'DZE-RHS016': 'Dzietrzkowice'}

def nice(variants):
    # najładniejsza pisownia nazwy miejscowości spośród wariantów z listy
    vs = sorted(set(variants), key=lambda x: (x.isupper(), '-' not in x, -sum(c in 'ąćęłńóśźżĄĆĘŁŃÓŚŹŻ' for c in x)))
    return town_title(vs[0])

stores, towns = [], {}
for _, r in v.iterrows():
    ak = str(r['Akronim']).strip()
    lat, lon = float(r['lat']), float(r['lon'])
    miasto = str(r['Miasto']).strip() if str(r['Miasto']).strip() not in ('', 'nan') else None
    tname = OVR_TOWN.get(ak) or miasto or town_from_google(r['adres Google'], r['Kod p.'], r['Miasto'])
    if ak in OVR_POINT:
        lat, lon, tname = OVR_POINT[ak]
    tname = re.sub(r'\s+(I|II|III)$', '', ' '.join(str(tname).split()))
    tname = {'Ostrowiec Św.': 'Ostrowiec Świętokrzyski', 'OSTROWIEC ŚW.': 'Ostrowiec Świętokrzyski',
             'Gniewczyna Łań.': 'Gniewczyna Łańcucka', 'GNIEWCZYNA ŁAŃ.': 'Gniewczyna Łańcucka',
             'Cekow': 'Ceków'}.get(tname, tname)
    key = re.sub(r'\s+', ' ', fold(tname))
    t = towns.setdefault(key, {'v': [], 'pts': []}); t['v'].append(tname); t['pts'].append((lat, lon))
    stores.append({'l': key, 'u': OVR_STREET.get(ak) or street(r['Ulica']), 'd': chain(r['Nazwa'], ak),
                   'lat': round(lat, 6), 'lon': round(lon, 6)})
for t in towns.values(): t['name'] = nice(t['v'])

locs = {k: {'name': t['name'], 'lat': round(sum(p[0] for p in t['pts']) / len(t['pts']), 5),
            'lon': round(sum(p[1] for p in t['pts']) / len(t['pts']), 5)} for k, t in towns.items()}
open(out, 'w', encoding='utf-8').write('window.BB_DATA=' + json.dumps({'stores': stores, 'locs': locs}, ensure_ascii=False, separators=(',', ':')) + ';\n')
from collections import Counter
print(len(stores), 'sklepów,', len(locs), 'miejscowości')
print(Counter(s['d'] for s in stores).most_common())
