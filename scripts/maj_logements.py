#!/usr/bin/env python3
"""Relève chaque jour les logements dispo sur la centrale officielle des 2 Alpes
(booking.les2alpes.com) pour 2 adultes du 27/02 au 06/03/2027, et écrit logements.json.
Seuls sont gardés les logements à 900 € maximum et à 300 m maximum des pistes.
Bibliothèque standard uniquement. Si la lecture échoue, le fichier existant n'est pas touché."""
import html, http.cookiejar, json, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

BASE = "https://booking.les2alpes.com/booking"
SEARCH = (BASE + "?action=result&reload=1&redirectionUrl=0&cid=5&target=&MOTEUR_TYPES_PRESTATAIRE=HEBERGEMENT_SELECT"
          "&type_prestataire=G&datedeb=27%2F02%2F2027&datefin=06%2F03%2F2027&duree=7&adultes=2&enfants=0")
PRIX_MAX, DIST_MAX = 900, 300
OUT = sys.argv[1] if len(sys.argv) > 1 else "logements.json"

def texte(h):
    h = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", h, flags=re.S)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))).strip()

def nombre(s):
    s = s.replace(" ", "").replace("\xa0", "").replace(" ", "")
    s = re.sub(r"[.,](?=\d{3}\b)", "", s).replace(",", ".")
    try: return float(s)
    except ValueError: return None

def distance(acc):
    a = acc.lower()
    if re.search(r"ski[- ]in|skis? aux pieds|pied des pistes", a): return 50
    n = [int(x) for x in re.findall(r"(\d+)\s*m\b", a)]
    return max(n) if n else None

def lire(h):
    out = []
    for bloc in re.split(r'<div class="fiche-info[^"]*" id="PRESTATION-', h)[1:]:
        ident = bloc.split('"', 1)[0]
        ld = {}
        m = re.search(r'<script type="application/ld\+json">(.*?)</script>', bloc, re.S)
        if m:
            try: ld = json.loads(m.group(1))
            except ValueError: pass
        t = texte(bloc)
        nom = re.search(r'<div class="nom"><div>(?:<!--.*?-->)?\s*<a [^>]*>(.*?)</a>', bloc, re.S)
        acc = re.search(r"(?:Slopes access|Accès (?:aux )?pistes)\s*:\s*(.+?)\s+(?:Rooms|Pièces|Chambres|Total surface|Surface|From|À partir|A partir)", t)
        sur = re.search(r"(?:Total surface \(sq\.m\)|Surface totale[^:]*|Surface[^:]*)\s*:\s*([\d.,]+)", t)
        prix = re.search(r"From\s*€\s*([\d.,\s ]+)|(?:À|A) partir de\s*([\d.,\s ]+)\s*€", t)
        p = nombre(next(g for g in prix.groups() if g)) if prix else None
        geo = (ld.get("location") or {}).get("geo") or {}
        url = html.unescape(ld.get("url", "")).replace("\\/", "/")
        out.append({
            "id": ident,
            "nom": texte(nom.group(1)).rstrip(" -") if nom else ld.get("name", ""),
            "url": url.split("?")[0] if url else "",
            "lat": float(geo["latitude"]) if geo.get("latitude") else None,
            "lon": float(geo["longitude"]) if geo.get("longitude") else None,
            "acces": acc.group(1).strip() if acc else "",
            "dmax": distance(acc.group(1)) if acc else None,
            "surface": nombre(sur.group(1)) if sur else None,
            "prix": p,
        })
    return out

def main():
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [("User-Agent", "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"),
                     ("Accept-Language", "fr-FR,fr;q=0.9")]
    tous, url, page, complet = {}, SEARCH, 1, False
    while url and page <= 60:
        try:
            h = op.open(url, timeout=60).read().decode("utf-8", "replace")
        except Exception as e:
            print(f"page {page} illisible : {e}", file=sys.stderr); break
        neufs = [x for x in lire(h) if x["id"] not in tous]
        if not neufs: break
        for x in neufs: tous[x["id"]] = x
        print(f"page {page} : {len(neufs)} logements")
        page += 1
        m = re.search(r'<div id="lasuite">\s*<a href="([^"]+)"', h)
        url = urllib.parse.urljoin(BASE, html.unescape(m.group(1))) if m else None
        complet = url is None
        time.sleep(2)
    if len(tous) < 5:
        print("Lecture impossible ou vide, fichier inchangé", file=sys.stderr); sys.exit(1)
    garde = [x for x in tous.values() if x["prix"] and x["prix"] <= PRIX_MAX and x["dmax"] is not None and x["dmax"] <= DIST_MAX]
    garde.sort(key=lambda x: x["prix"])
    data = {"maj": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "vus": len(tous), "pages": page - 1, "complet": complet, "liste": garde}
    try:
        ancien = json.load(open(OUT, encoding="utf-8"))
        if ancien.get("liste") == garde and ancien.get("vus") == len(tous):
            print("Aucun changement"); return
    except (OSError, ValueError):
        pass
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(tous)} logements lus sur {page-1} pages, {len(garde)} gardés")

if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--test":
        r = lire(open(sys.argv[2], encoding="utf-8").read()); print(json.dumps(r[:3], ensure_ascii=False, indent=1)); print(len(r))
    else:
        main()
