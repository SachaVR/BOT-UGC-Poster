import os
import json
import time
import sys
from datetime import datetime
import requests
from bs4 import BeautifulSoup
import pytz

# Forcer l'affichage immédiat des logs dans systemd/journalctl
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)

URL_CATALOGUE = "https://fidelite.ugc.fr/catalogue-cadeaux.html"
DISCORD_WEBHOOK_URL = os.getenv("DISCORD_WEBHOOK_URL")
DISCORD_ROLE_ID = os.getenv("DISCORD_ROLE_ID")

# Chemin absolu du fichier d'état sur le VPS
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.path.join(BASE_DIR, "posters_state.json")

CHECK_INTERVAL_SECONDS = 900  # 15 minutes

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

def send_discord_alert(message, is_error=False):
    if not DISCORD_WEBHOOK_URL:
        print("Erreur : URL Webhook non configurée.", flush=True)
        return

    payload = {
        "username": "UGC Poster Bot",
        "avatar_url": "https://www.ugc.fr/favicon.ico",
        "content": f"⚠️ **[ALERTE BOT]** {message}" if is_error else message
    }
    try:
        requests.post(DISCORD_WEBHOOK_URL, json=payload)
    except Exception as e:
        print(f"Erreur d'envoi Discord : {e}", flush=True)

def send_discord_embed(title, release_date, image_url, points, director=None, synopsis=None, product_url=None, film_url=None):
    if not DISCORD_WEBHOOK_URL:
        return

    embed = {
        "title": f"🚨 ALERTE POSTER : {title}",
        "url": product_url or URL_CATALOGUE,
        "color": 15158332,
        "description": f"📖 **Résumé**\n{synopsis}" if synopsis else "Un poster de film vient de repasser en stock sur le catalogue de fidélité !",
        "fields": [
            {
                "name": "📅 Date de sortie / Statut",
                "value": release_date if release_date else "Non spécifiée",
                "inline": True
            },
            {
                "name": "🪙 Coût",
                "value": points if points else "250 points",
                "inline": True
            }
        ],
        "footer": {
            "text": "UGC Loyalty Monitor • Notification automatique"
        }
    }

    if director:
        embed["fields"].insert(0, {
            "name": "🎬 Réalisateur",
            "value": director,
            "inline": False
        })

    if image_url:
        embed["image"] = {"url": image_url}

    buttons = [{
        "type": 2,
        "label": "Voir sur le site UGC",
        "style": 5,
        "url": product_url or URL_CATALOGUE
    }]
    if film_url:
        buttons.append({
            "type": 2,
            "label": "Fiche du film",
            "style": 5,
            "url": film_url
        })
    components = [{"type": 1, "components": buttons}]

    content = f"<@&{DISCORD_ROLE_ID}> 🎬 NOUVELLE AFFICHE DISPONIBLE !" if DISCORD_ROLE_ID else "🎬 NOUVELLE AFFICHE DISPONIBLE !"

    payload = {
        "username": "UGC Poster Bot",
        "avatar_url": "https://www.ugc.fr/favicon.ico",
        "content": content,
        "embeds": [embed],
        "components": components
    }

    try:
        response = requests.post(DISCORD_WEBHOOK_URL, json=payload)
        response.raise_for_status()
    except Exception as e:
        print(f"Erreur d'envoi Discord : {e}", flush=True)

def send_daily_report():
    if not DISCORD_WEBHOOK_URL:
        return

    previous_state = load_previous_state()
    total_posters = len(previous_state)
    
    available_posters = [
        title for title, data in previous_state.items() 
        if (data.get("status") if isinstance(data, dict) else data) == "DISPONIBLE"
    ]
    
    embed = {
        "title": "📊 Rapport Journalier - Catalogue UGC",
        "url": URL_CATALOGUE,
        "color": 3447003,
        "description": "Résumé automatique de l'état du catalogue de posters.",
        "fields": [
            {
                "name": " Total suivi",
                "value": f"{total_posters} affiches",
                "inline": True
            },
            {
                "name": "🟢 En stock",
                "value": f"{len(available_posters)} disponible(s)",
                "inline": True
            }
        ],
        "footer": {
            "text": "UGC Loyalty Monitor • Rapport Quotidien"
        }
    }

    if available_posters:
        embed["fields"].append({
            "name": "🎬 Affiches actuellement disponibles",
            "value": "\n".join([f"• {title}" for title in available_posters]),
            "inline": False
        })

    payload = {
        "username": "UGC Poster Bot",
        "avatar_url": "https://www.ugc.fr/favicon.ico",
        "embeds": [embed]
    }

    try:
        requests.post(DISCORD_WEBHOOK_URL, json=payload)
        print("Rapport journalier envoyé avec succès.", flush=True)
    except Exception as e:
        print(f"Erreur rapport journalier : {e}", flush=True)

def fetch_catalogue_with_retry(max_retries=3, delay=5):
    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(URL_CATALOGUE, headers=HEADERS, timeout=10)
            if response.status_code == 200:
                return response.content
            print(f"Tentative {attempt}/{max_retries} (HTTP {response.status_code})", flush=True)
        except requests.RequestException as e:
            print(f"Tentative {attempt}/{max_retries} erreur : {e}", flush=True)
        
        if attempt < max_retries:
            time.sleep(delay)
            
    return None

def parse_film_details(html_content):
    """Extrait réalisateur, synopsis et lien de la fiche film depuis la page détail d'une affiche."""
    details = {"director": None, "synopsis": None, "film_url": None}
    soup = BeautifulSoup(html_content, "html.parser")
    block = soup.select_one("div.product-description")
    if not block:
        return details

    link = block.find("a", href=True)
    if link and "film.html" in link["href"]:
        href = link["href"]
        details["film_url"] = href if href.startswith("http") else f"https://www.ugc.fr/{href.lstrip('/')}"

    lines = [l.strip() for l in block.get_text("\n").splitlines() if l.strip()]
    for line in lines:
        if line.lower().startswith(("de :", "de:")):
            details["director"] = line.split(":", 1)[1].strip().rstrip(".")

    ignored = ("de :", "de:", "avec :", "avec:", "voir la fiche", "affiche au format", "sortie en salle")
    synopsis_lines = [l for l in lines if not l.lower().startswith(ignored)]
    if synopsis_lines:
        synopsis = max(synopsis_lines, key=len)
        if len(synopsis) > 400:
            synopsis = synopsis[:397].rsplit(" ", 1)[0] + "..."
        details["synopsis"] = synopsis
    return details

def fetch_film_details(product_url):
    """Télécharge la page détail de l'affiche puis en extrait les infos (jamais bloquant)."""
    empty = {"director": None, "synopsis": None, "film_url": None}
    if not product_url:
        return empty
    try:
        response = requests.get(product_url, headers=HEADERS, timeout=10)
        if response.status_code != 200:
            return empty
        return parse_film_details(response.content)
    except Exception as e:
        print(f"Détails film indisponibles : {e}", flush=True)
        return empty

def load_previous_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_current_state(state):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

def check_posters():
    paris_tz = pytz.timezone("Europe/Paris")
    now_str = datetime.now(paris_tz).strftime('%Y-%m-%d %H:%M:%S')
    print(f"[{now_str}] Vérification du catalogue...", flush=True)
    
    html_content = fetch_catalogue_with_retry()
    
    if not html_content:
        print("Impossible d'accéder au catalogue UGC.", flush=True)
        return

    soup = BeautifulSoup(html_content, "html.parser")
    items = soup.find_all("div", class_="catalog-list-item")

    if not items:
        send_discord_alert("Le bot n'a trouvé aucun article sur le site UGC.", is_error=True)
        return

    KEYWORDS_POSTERS = ["affiche", "poster"]
    current_state = {}
    posters_details = {}

    previous_state = load_previous_state()

    for item in items:
        title_tag = item.find("h3")
        title = title_tag.text.strip() if title_tag else ""

        if not title or not any(kw in title.lower() for kw in KEYWORDS_POSTERS):
            continue

        img_tag = item.find("img")
        image_url = ""
        if img_tag and img_tag.get("src"):
            src = img_tag["src"]
            image_url = src if src.startswith("http") else f"https://fidelite.ugc.fr{src}"

        date_tag = item.find("p") or item.find("span", class_="date")
        release_date = date_tag.text.strip() if date_tag else "Information non disponible"

        points_tag = item.find("span", class_="points") or item.find("div", class_="points")
        points = points_tag.text.strip() if points_tag else "250 points"

        link_tag = item.find("a", href=True)
        product_url = ""
        if link_tag and "detail-produit-catalogue" in link_tag["href"]:
            href = link_tag["href"]
            product_url = href if href.startswith("http") else f"https://fidelite.ugc.fr/{href.lstrip('/')}"

        item_text = item.text.lower()
        if "victime de son succès" in item_text or item.find(class_="disabled"):
            status = "ÉPUISÉ"
        else:
            status = "DISPONIBLE"

        prev_entry = previous_state.get(title)
        if isinstance(prev_entry, dict):
            prev_status = prev_entry.get("status")
            last_updated = prev_entry.get("last_updated", now_str)
        else:
            prev_status = prev_entry
            last_updated = now_str

        if status != prev_status:
            last_updated = now_str

        current_state[title] = {
            "status": status,
            "last_updated": last_updated
        }

        posters_details[title] = {
            "release_date": release_date,
            "image_url": image_url,
            "points": points,
            "product_url": product_url,
            "prev_status": prev_status
        }

    for title, data in current_state.items():
        status = data["status"]
        details = posters_details[title]
        prev_status = details["prev_status"]

        if status == "DISPONIBLE" and prev_status != "DISPONIBLE":
            film = fetch_film_details(details["product_url"])
            send_discord_embed(
                title=title,
                release_date=details["release_date"],
                image_url=details["image_url"],
                points=details["points"],
                director=film["director"],
                synopsis=film["synopsis"],
                product_url=details["product_url"],
                film_url=film["film_url"]
            )
        elif status == "ÉPUISÉ" and prev_status == "DISPONIBLE":
            send_discord_alert(f"❌ **RUPTURE DE STOCK** : L'affiche **{title}** est de nouveau épuisée.")

    save_current_state(current_state)
    print("Vérification terminée avec succès.", flush=True)

REPORT_FILE = os.path.join(BASE_DIR, "daily_report.json")

def maybe_send_daily_report(now_paris):
    """Envoie le rapport une seule fois par jour, à partir de minuit (heure de Paris)."""
    if now_paris.hour != 0:
        return
    today = now_paris.strftime("%Y-%m-%d")
    try:
        with open(REPORT_FILE, "r", encoding="utf-8") as f:
            if json.load(f).get("last_report_date") == today:
                return
    except Exception:
        pass
    send_daily_report()
    with open(REPORT_FILE, "w", encoding="utf-8") as f:
        json.dump({"last_report_date": today}, f)

def run_once():
    """Une seule passe (utilisé par GitHub Actions déclenché par un cron externe)."""
    paris_tz = pytz.timezone("Europe/Paris")
    try:
        check_posters()
    except Exception as e:
        print(f"Erreur inattendue : {e}", flush=True)
    maybe_send_daily_report(datetime.now(paris_tz))

if __name__ == "__main__":
    if "--once" in sys.argv:
        run_once()
        sys.exit(0)

    print("🚀 DÉMARRAGE DU BOT UGC POSTER (mode boucle)...", flush=True)
    while True:
        run_once()
        print("Pause de 15 minutes...", flush=True)
        time.sleep(CHECK_INTERVAL_SECONDS)
