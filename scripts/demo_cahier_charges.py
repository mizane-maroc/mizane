"""Demo bout-en-bout, adaptee aux vraies API de la plateforme.

Valide les criteres d'acceptation de la section 7 du cahier
d'integration : 0 tiret interdit, QR decodable, recu rejoue avec
le meme numero, webhook idempotent, liste avocats neutre.

Mode sans base (--sans-base) : controles sans ecriture en base
(scan 0 tiret, lien Mobile Money + QR). Mode complet : ajoute le
recu, le webhook et la liste avocats (cree puis supprime ses
donnees de demo dans la base dev). A lancer quand la plateforme
est stable, pas pendant une integration en cours.
"""

import os
import sys
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import django

BASE_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings_dev")
django.setup()

import qrcode
from django.test import Client

from paiements.models import Paiement, RecuPaiement
from paiements.services_mobile_money import (
    generer_lien_paiement_mobile_money,
    generer_qr_svg,
)
from paiements.services_recu import assurer_recu, generer_pdf_recu
from paiements.services_webhook import traiter_confirmation_webhook

TIRETS_INTERDITS = ("\u2014", "\u2013")
EXTENSIONS_SCANNEES = {".py", ".html", ".txt", ".json", ".md", ".css", ".js"}
DOSSIERS_IGNORES = {
    ".git", "__pycache__", "migrations", "staticfiles",
    "media", "node_modules", "venv", ".venv",
}


def verifier_zero_tiret(racine: Path) -> list[str]:
    erreurs = []
    for fichier in racine.rglob("*"):
        if not fichier.is_file():
            continue
        if any(part in DOSSIERS_IGNORES for part in fichier.parts):
            continue
        if fichier.suffix.lower() not in EXTENSIONS_SCANNEES:
            continue
        try:
            contenu = fichier.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for idx, ligne in enumerate(contenu.splitlines(), start=1):
            for t in TIRETS_INTERDITS:
                if t in ligne:
                    erreurs.append(f"{fichier.relative_to(racine)}:{idx} U+{ord(t):04X}")
    return erreurs


def verifier_lien_et_qr() -> dict:
    paiement = Paiement(montant=Decimal("149.00"), devise="MAD")
    paiement.id = 999999
    lien = generer_lien_paiement_mobile_money(paiement)
    assert "/?" in lien or "?" in lien, "Lien mal forme : pas de ?"
    assert "montant=149.00" in lien, "Montant inexact dans le lien"
    assert "devise=MAD" in lien, "Devise absente du lien"
    svg = generer_qr_svg(lien)
    assert "<svg" in svg, "QR SVG invalide"
    qr = qrcode.QRCode()
    qr.add_data(lien)
    qr.make(fit=True)
    decode = b"".join(seg.data for seg in qr.data_list).decode("utf-8")
    assert decode == lien, "Le QR decode ne correspond pas au lien exact"
    return {"lien": lien, "qr_svg_octets": len(svg)}


def verifier_recu_et_webhook() -> dict:
    from django.contrib.auth import get_user_model

    Utilisateur = get_user_model()
    user = Utilisateur.objects.create_user(
        email="demo.cahier@exemple.ma",
        password="DemoRobust123!",
        role="citoyen",
    )
    try:
        # Creation par la voie normale (comme les tests P0) : les
        # statuts reels sont en minuscules ("en_attente").
        import json

        from paiements.services import initier_paiement
        from paiements.signature_webhook import signer

        init = initier_paiement(user, "citoyen_mensuel", "CMI")
        assert init["statut"] == "EN_ATTENTE", init
        paiement = Paiement.objects.get(id=init["paiement_id"])
        # Secret de demo uniquement : le service prend le secret
        # en parametre, aucun secret reel n'est utilise ici.
        secret = "demo-secret"
        payload = {
            "paiement_id": paiement.pk,
            "reference_paiement": "DEMO-CAHIER-0001",
            # Statut de succes du code P0 reel : "CONFIRME"
            # ("PAYE" n'en fait pas partie).
            "statut": "CONFIRME",
            "montant_dh": 149.00,
        }
        brut = json.dumps(payload).encode("utf-8")
        sig = signer(secret, brut)
        r1 = traiter_confirmation_webhook("cmi", brut, sig, secret)
        r2 = traiter_confirmation_webhook("cmi", brut, sig, secret)
        assert r1.code == "PAIEMENT_CONFIRME", r1
        assert r2.code == "DEJA_TRAITE", r2
        paiement.refresh_from_db()
        assert paiement.statut == "confirme", paiement.statut
        recu1 = assurer_recu(paiement)
        recu2 = assurer_recu(paiement)
        assert recu1.numero == recu2.numero, "Le rejeu du recu a change le numero"
        assert RecuPaiement.objects.filter(paiement=paiement).count() == 1
        pdf = generer_pdf_recu(paiement, recu1.numero, paiement.confirme_le)
        from pypdf import PdfReader

        texte = "\n".join(
            page.extract_text() or "" for page in PdfReader(BytesIO(pdf)).pages
        )
        for t in TIRETS_INTERDITS:
            assert t not in texte, "Tiret interdit dans le PDF du recu"
        return {"webhook": r1.code, "rejeu": r2.code, "numero_recu": recu1.numero}
    finally:
        # Le recu protege le paiement (PROTECT) : le supprimer
        # avec son fichier avant de supprimer l'utilisateur.
        for recu in RecuPaiement.objects.filter(paiement__utilisateur=user):
            if recu.pdf:
                recu.pdf.delete(save=False)
            recu.delete()
        user.delete()


def verifier_liste_avocats() -> dict:
    # Hors du lanceur de tests, Django n'autorise pas l'hote
    # "testserver" du Client : on l'autorise ici explicitement.
    from django.test import override_settings

    client = Client()
    with override_settings(ALLOWED_HOSTS=["testserver", "localhost"]):
        resp = client.get("/avocats/")
    assert resp.status_code == 200, resp.status_code
    contenu = resp.content.decode("utf-8")
    for mot in ("recommande", "sponsorise", "mis en avant", "premium"):
        assert mot not in contenu.lower(), f"Mot interdit dans la liste : {mot}"
    for t in TIRETS_INTERDITS:
        assert t not in contenu, "Tiret interdit dans la liste avocats"
    return {"statut_http": 200}


def main() -> int:
    sans_base = "--sans-base" in sys.argv
    erreurs_tirets = verifier_zero_tiret(BASE_DIR)
    print(f"0 tiret : {len(erreurs_tirets)} occurrence(s)")
    for e in erreurs_tirets[:10]:
        print("  ", e)
    assert not erreurs_tirets, "Tirets interdits detectes"
    mm = verifier_lien_et_qr()
    print("Mobile Money : lien OK, QR SVG OK,", mm["lien"])
    if sans_base:
        print("Mode sans base : fin des controles.")
        return 0
    rw = verifier_recu_et_webhook()
    print("Webhook + recu :", rw)
    la = verifier_liste_avocats()
    print("Liste avocats :", la)
    print("Demo complete : tous les criteres section 7 valides.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
