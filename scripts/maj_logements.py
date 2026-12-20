#!/usr/bin/env python3
"""Relève chaque jour les locations dispo sur la centrale officielle des 2 Alpes
(reservation.les2alpes.com = booking.les2alpes.com) pour 2 adultes du 27/02 au 06/03/2027,
puis ouvre la fiche de chaque location à 900 € maximum pour lire : couchage, cuisine,
ménage, draps, caution, position GPS. Écrit logements.json (lu par le site).
Bibliothèque standard uniquement. Si la lecture échoue, le fichier existant n'est pas touché."""
import html, http.cookiejar, json, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

BASE = "https://booking.les2alpes.com/booking"
SEARCH = (BASE + "?action=result&reload=1&redirectionUrl=0&cid=5&target=&MOTEUR_TYPES_PRESTATAIRE=HEBERGEMENT_SELECT"
          "&type_prestataire=G&datedeb=27%2F02%2F2027&datefin=06%2F03%2F2027&duree=7&adultes=2&enfants=0")
PRIX_MAX = 900
OUT = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else "logements.json"


def texte(h):
    h = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", h, flags=re.S)
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))).strip()


def nombre(s):
    s = s.replace("\u202f", "").replace("\xa0", "").replace(" ", "")
    s = re.sub(r"[.,](?=\d{3}\b)", "", s).replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def distance(acc):
    a = acc.lower()
    if re.search(r"ski[- ]in|skis? aux pieds|pied des pistes", a):
        return 50
    n = [int(x) for x in re.findall(r"(\d+)\s*m\b", a)]
    return max(n) if n else None


def lire(h):
    """Page de résultats : un bloc par location."""
    out = []
    for bloc in re.split(r'<div class="fiche-info[^"]*" id="PRESTATION-', h)[1:]:
        ident = bloc.split('"', 1)[0]
        ld = {}
        m = re.search(r'<script type="application/ld\+json">(.*?)</script>', bloc, re.S)
        if m:
            try:
                ld = json.loads(m.group(1))
            except ValueError:
                pass
        t = texte(bloc)
        nom = re.search(r'<div class="nom"><div>(?:<!--.*?-->)?\s*<a [^>]*>(.*?)</a>', bloc, re.S)
        acc = re.search(r"(?:Slopes access|Accès (?:aux )?pistes|Distance des pistes)\s*:\s*(.+?)\s+(?:Rooms|Nombre de pièces|Pièces|Chambres|Total surface|Superficie|Surface|From|[ÀAà] partir)", t)
        sur = re.search(r"(?:Total surface \(sq\.m\)|Superficie|Surface totale[^:]*|Surface[^:]*)\s*:\s*([\d.,]+)", t)
        prix = re.search(r"From\s*€\s*([\d.,\s\u202f]+)|[ÀAà] partir de\s*([\d.,\s\u202f]+)\s*€", t)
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


LIT = re.compile(r"\bbed|\blit|canap|sofa|bunk|mezzanine", re.I)


def lire_fiche(h):
    """Fiche d'une location : les critères sont des <li class="CODE-VALEUR-G">."""
    crit = {}
    for m in re.finditer(r'<li class="(\w+)-G"><span class="type-titre[^"]*">.*?<ul class="valeur-critere">(.*?)</ul></li>', h, re.S):
        crit[m.group(1)] = [texte(v) for v in re.findall(r'<li class="\w+-\w+-G">(.*?)</li>', m.group(2), re.S)]
    savoir = [texte(v) for v in re.findall(r'<li class="\w+"><span class="contenu">(.*?)</span></li>', h, re.S)]
    lits = []
    for code, vals in crit.items():
        if code in ("GNOTE2", "GMENA"):
            continue
        for v in vals:
            if LIT.search(v) and re.search(r"\d", v) and not re.search(r"linen|linge", v, re.I):
                lits.append(re.sub(r"(\d)\s*(?=[a-zA-Zé]{2})", r"\1 ", v))
    draps = " ".join(crit.get("GNOTE2", []))
    menage = " ".join(crit.get("GMENA", []))
    m_men = re.search(r"(\d+(?:[.,]\d+)?)\s*€", menage)
    lat = re.search(r'itemprop="latitude" content="([\d.]+)"', h)
    lon = re.search(r'itemprop="longitude" content="([\d.]+)"', h)
    caution = re.search(r"(?:Deposit|Caution)\s*\(€\)\s*:\s*(\d+)", " ".join(savoir))
    village = next((s for s in savoir if re.search(r"2 Alpes|Venosc|Mont.de.Lans|1650|1800", s)), "")
    pres = texte(h[h.find("DISTANCEPISTES"):h.find("DISTANCEPISTES") + 6000]) if "DISTANCEPISTES" in h else ""
    pieces = re.search(r"(?:Rooms|Pièces)\s*:\s*(.+?)\s+(?:People|Personnes|Total|Surface)", pres)
    etage = re.search(r"(?:Floor|Étage)\s*:\s*(.+?)\s+(?:Balcony|Balcon|Exposure|Exposition|Property|Gestion)", pres)
    return {
        "lits": lits,
        "cuisine": crit.get("GEQUCU", []),
        "draps_fournis": not re.search(r"not provided|non fourni", draps, re.I) and bool(re.search(r"provided|fourni|inclu", draps, re.I)),
        "draps_info": draps[:220],
        "menage": nombre(m_men.group(1)) if m_men else None,
        "menage_oblig": bool(re.search(r"compulsory|mandatory|obligatoire", menage, re.I)),
        "menage_inclus": bool(re.search(r"included|inclus", menage, re.I)) and not m_men,
        "caution": int(caution.group(1)) if caution else None,
        "village": village,
        "pieces": pieces.group(1).strip() if pieces else "",
        "etage": etage.group(1).strip() if etage else "",
        "parking": crit.get("GPARKI", [])[:2],
        "lat": float(lat.group(1)) if lat else None,
        "lon": float(lon.group(1)) if lon else None,
        "a_savoir": [s for s in savoir if re.search(r"\bm\b|\bm\.", s) and not re.search(r"registration|enregistrement", s, re.I)][:6],
    }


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
            print(f"page {page} illisible : {e}", file=sys.stderr)
            break
        neufs = [x for x in lire(h) if x["id"] not in tous]
        if not neufs:
            break
        for x in neufs:
            tous[x["id"]] = x
        print(f"page {page} : {len(neufs)} logements")
        page += 1
        m = re.search(r'<div id="lasuite">\s*<a href="([^"]+)"', h)
        url = urllib.parse.urljoin(BASE, html.unescape(m.group(1))) if m else None
        complet = url is None
        time.sleep(2)
    if len(tous) < 5:
        print("Lecture impossible ou vide, fichier inchangé", file=sys.stderr)
        sys.exit(1)
    garde = sorted((x for x in tous.values() if x["prix"] and x["prix"] <= PRIX_MAX), key=lambda x: x["prix"])
    for x in garde:
        if not x["url"]:
            continue
        try:
            f = lire_fiche(op.open(x["url"], timeout=60).read().decode("utf-8", "replace"))
            for k, v in f.items():
                if v not in (None, "", []) or k not in x:
                    x[k] = v if v not in (None, "") or k not in x else x[k]
        except Exception as e:
            print(f"fiche illisible {x['nom']} : {e}", file=sys.stderr)
        time.sleep(1.5)
    data = {"maj": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "vus": len(tous), "pages": page - 1,
            "complet": complet, "prix_max": PRIX_MAX, "liste": garde,
            "prix_tous": sorted(int(x["prix"]) for x in tous.values() if x["prix"]),
            "juste_au_dessus": [{k: x[k] for k in ("nom", "url", "prix", "acces", "surface", "lat", "lon")}
                                for x in sorted(tous.values(), key=lambda x: x["prix"] or 1e9) if x["prix"] and PRIX_MAX < x["prix"] <= 1000]}
    try:
        ancien = json.load(open(OUT, encoding="utf-8"))
        if ancien.get("liste") == garde and ancien.get("vus") == len(tous) and "prix_tous" in ancien:
            print("Aucun changement")
            return
    except (OSError, ValueError):
        pass
    json.dump(data, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(tous)} logements lus sur {page - 1} pages, {len(garde)} à {PRIX_MAX} € ou moins")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--test-fiche":
        print(json.dumps(lire_fiche(open(sys.argv[2], encoding="utf-8").read()), ensure_ascii=False, indent=1))
    else:
        main()
