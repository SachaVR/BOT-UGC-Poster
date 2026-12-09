# 🎬 UGC Poster Monitor

Un bot automatisé permettant de surveiller en temps réel le catalogue de cadeaux du programme de fidélité UGC. Il envoie une notification immédiate sur Discord dès qu'un poster de film repasse en stock.

## 🚀 Fonctionnalités
- **Scraping ciblé** : Analyse du catalogue UGC pour extraire uniquement les affiches de films.
- **Détection d'état** : Identification précise de la disponibilité (gestion des statuts *Victime de son succès*).
- **Notifications instantanées** : Envoi d'alertes enrichies sur Discord via Webhook.
- **Exécution 100 % Cloud & Automatique** : Tourne toutes les 15 minutes via GitHub Actions, déclenché à l'heure près par cron-job.org.
- **Gestion d'état** : Historisation de l'état du stock dans un fichier JSON pour éviter le spam.

## 🛠️ Stack Technique
- **Langage** : Python 3.10+
- **Parsing HTML** : BeautifulSoup4 & Requests
- **CI/CD & Cloud** : GitHub Actions
- **Alertes** : Discord Webhook API

## ⚙️ Configuration

### Préréquis
1. Créer un Webhook sur ton serveur Discord (*Paramètres du salon -> Intégrations -> Webhooks*).
2. Ajouter le Webhook à ton dépôt GitHub :
   - Aller dans **Settings** > **Secrets and variables** > **Actions**.
   - Cliquer sur **New repository secret**.
   - Nom : `DISCORD_WEBHOOK_URL`
   - Valeur : URL de ton webhook Discord.

### Déclenchement toutes les 15 min (gratuit, sans carte)
Le cron interne de GitHub est imprécis, on le déclenche donc depuis [cron-job.org](https://cron-job.org) :
1. GitHub > Settings > Developer settings > Fine-grained tokens : créer un token sur ce dépôt avec **Actions : Read and write**.
2. Ajouter aussi le secret `DISCORD_ROLE_ID` (optionnel) à côté de `DISCORD_WEBHOOK_URL`.
3. Sur cron-job.org, créer un job toutes les 15 min :
   - URL : `https://api.github.com/repos/SachaVR/BOT-UGC-Poster/actions/workflows/monitor.yml/dispatches`
   - Méthode : `POST`, corps : `{"ref":"main"}`
   - En-têtes : `Authorization: Bearer <TOKEN>`, `Accept: application/vnd.github+json`, `Content-Type: application/json`

Alternative : sur une VM ou un Raspberry Pi, `python bot_ugc.py` tourne en boucle (voir `deploy/ugc-bot.service`).

---
*Projet développé à des fins d'automatisation personnelle.*
