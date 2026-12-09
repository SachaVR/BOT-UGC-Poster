from bs4 import BeautifulSoup

def test_poster_filtering_logic():
    """Vérifie que la logique de filtrage retient bien les affiches et ignore le reste."""
    sample_html = """
    <div class="catalog-list-item">
        <h3>Affiche du film DUNE</h3>
        <p>En salles le 28 février</p>
        <span class="points">250 points</span>
    </div>
    <div class="catalog-list-item">
        <h3>Popcorn Moyen</h3>
        <span class="points">100 points</span>
    </div>
    <div class="catalog-list-item">
        <h3>Poster collector SPIDER-MAN</h3>
        <div class="disabled">Victime de son succès</div>
    </div>
    """
    
    soup = BeautifulSoup(sample_html, "html.parser")
    items = soup.find_all("div", class_="catalog-list-item")
    
    KEYWORDS_POSTERS = ["affiche", "poster"]
    detected_posters = []

    for item in items:
        title_tag = item.find("h3")
        title = title_tag.text.strip() if title_tag else ""
        if title and any(kw in title.lower() for kw in KEYWORDS_POSTERS):
            detected_posters.append(title)

    # Vérifications
    assert len(detected_posters) == 2
    assert "Affiche du film DUNE" in detected_posters
    assert "Poster collector SPIDER-MAN" in detected_posters
    assert "Popcorn Moyen" not in detected_posters

def test_parse_film_details():
    """Vérifie l'extraction du réalisateur, du synopsis et du lien de la fiche film."""
    from bot_ugc import parse_film_details

    html = """
    <div id="product-presentation"><div class="product-description"><p class="p--medium">
    <h4>Sortie en salles le 2 d&eacute;cembre 2026</h4>
    <h5><small><big>De : Cl&eacute;ment Michel.<br />
    Avec : Andr&eacute; Dussollier, Val&eacute;rie Donzelli.<br /><br />
    Claude, 75 ans, aussi charmant qu&rsquo;irresponsable, est mis &agrave; la porte par sa femme.<br /><br />
    <strong><a href="https://www.ugc.fr/film.html?id=18038"><u>Voir la fiche du film</u></a></strong><br /><br />
    Affiche au format 40x60cm.</big></small></h5></p></div></div>
    """
    details = parse_film_details(html)
    assert details["director"] == "Clément Michel"
    assert details["synopsis"].startswith("Claude, 75 ans")
    assert details["film_url"] == "https://www.ugc.fr/film.html?id=18038"


def test_parse_film_details_sans_bloc():
    from bot_ugc import parse_film_details

    details = parse_film_details("<html><body>rien</body></html>")
    assert details == {"director": None, "synopsis": None, "film_url": None}
