import os, re, subprocess, time, urllib.request

URL = "https://www.inli.fr/locations/offres/paris-departement_d:75"
SEEN = "seen.txt"
TOPIC = os.environ["NTFY_TOPIC"]
MIN_PIECES = 3  # 3 pièces = au moins 2 chambres

def check():
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")

    pattern = r'(?:https://www\.inli\.fr)?(/location-[a-z0-9-]+/(?:PRV-\d{6}|\d{3}-\d{4}-\d{4}))'
    matches = list(re.finditer(pattern, html))

    # Pour chaque annonce, cherche "X pièces" dans le texte qui suit son lien
    pieces = {}
    for i, m in enumerate(matches):
        link = "https://www.inli.fr" + m.group(1)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(html)
        seg = html[m.end():end]
        found = re.findall(r'(\d+)\s*pi(?:è|&egrave;|&#232;)ces?\b', seg)
        if not found and re.search(r'studio', seg, re.I):
            found = ["1"]
        pieces[link] = max([pieces.get(link) or 0] + [int(n) for n in found]) or None

    current = set(pieces)
    first_run = not os.path.exists(SEEN)
    seen = set() if first_run else set(open(SEEN).read().split())
    new = current - seen

    if new and not first_run:
        for link in sorted(new):
            n = pieces[link]
            if n is not None and n < MIN_PIECES:
                continue  # trop petit, on ignore
            info = f"{n} pièces" if n else "nb de pièces inconnu"
            urllib.request.urlopen(urllib.request.Request(
                f"https://ntfy.sh/{TOPIC}",
                data=f"Nouvelle annonce Inli Paris ({info}) : {link}".encode(),
                headers={"Title": "Nouveau logement Inli", "Click": link, "Priority": "high"},
            ))

    with open(SEEN, "w") as f:
        f.write("\n".join(sorted(seen | current)))
    if new and not first_run:
        # Sauvegarde immédiate pour ne jamais renvoyer une annonce déjà notifiée
        sh = lambda c: subprocess.run(c, shell=True)
        sh('git config user.name bot && git config user.email bot@users.noreply.github.com')
        sh('git add seen.txt && git commit -qm "maj annonces" && (git pull -q --rebase -X theirs; git push -q)')
    print({k: v for k, v in pieces.items()})


# Tourne ~50 min en vérifiant chaque minute (le cron GitHub relance ensuite)
end = time.time() + 50 * 60
while time.time() < end:
    try:
        check()
    except Exception as e:
        print("erreur:", e)
    time.sleep(60)
