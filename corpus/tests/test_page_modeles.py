"""Tests de la page Modeles (defaut 2, test avocat live 2026-12-09) :
chaque carte porte un libelle distinct (type et domaine), et le
lien de type "Mise en demeure" ouvre la mise en demeure simple,
pas un modele bilingue du meme type."""
from django.test import TestCase
from django.urls import reverse

from corpus.models import ModeleActe


def _creer_modele(type_acte, domaine, texte, texte_ar=""):
    return ModeleActe.objects.create(
        type_acte=type_acte,
        domaine_modele=domaine,
        texte_modele=texte,
        texte_modele_ar=texte_ar,
        statut="actif",
    )


class PageModelesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        # La migration 0005 cree les 4 modeles simples (domaine
        # "autre", ids 1 a 4) : la mise en demeure simple est le
        # modele graine id 1, pas un modele cree ici. Creer un
        # deuxieme modele (mise_en_demeure, autre) donnerait deux
        # cartes "Mise en demeure - Général" identiques.
        cls.simple = ModeleActe.objects.get(
            type_acte="mise_en_demeure", domaine_modele="autre"
        )
        cls.travail = _creer_modele(
            "mise_en_demeure",
            "travail",
            "MODELE TRAVAIL BILINGUE",
            texte_ar="MODELE TRAVAIL ARABE",
        )
        cls.baux = _creer_modele(
            "mise_en_demeure",
            "baux",
            "MODELE BAUX BILINGUE",
            texte_ar="MODELE BAUX ARABE",
        )
        cls.requete_societe = _creer_modele(
            "requete",
            "societe",
            "REQUETE SOCIETE BILINGUE",
            texte_ar="REQUETE SOCIETE ARABE",
        )
        cls.url_modeles = reverse("corpus:page_modeles")
        cls.url_redacteur = reverse("corpus:page_redacteur")

    def test_libelle_complet_distinct_par_domaine(self):
        self.assertEqual(
            self.simple.libelle_complet, "Mise en demeure - Général"
        )
        self.assertEqual(
            self.travail.libelle_complet,
            "Mise en demeure - Droit du travail",
        )
        self.assertEqual(
            self.baux.libelle_complet, "Mise en demeure - Baux"
        )
        self.assertEqual(
            self.requete_societe.libelle_complet,
            "Requete - Droit des sociétés",
        )

    def test_chaque_carte_porte_un_libelle_distinct(self):
        reponse = self.client.get(self.url_modeles)
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        for libelle in (
            "Mise en demeure - Général",
            "Mise en demeure - Droit du travail",
            "Mise en demeure - Baux",
            "Requete - Droit des sociétés",
        ):
            self.assertEqual(
                contenu.count(libelle), 1, f"libelle ambigu ou absent : {libelle}"
            )
        # Les trois mises en demeure ne partagent plus un badge
        # identique : aucun badge "Mise en demeure" seul dans la
        # section des modeles actifs.
        self.assertNotIn(">Mise en demeure</span>", contenu)
        # Chaque carte renvoie vers son propre modele.
        for modele in (
            self.simple,
            self.travail,
            self.baux,
            self.requete_societe,
        ):
            self.assertContains(
                reponse, f"?modele={modele.id}" + '"', msg_prefix=str(modele.id)
            )

    def test_type_mise_en_demeure_ouvre_le_modele_simple(self):
        # Le modele simple est le premier par id parmi les mises
        # en demeure : c'est lui que le redacteur doit choisir.
        self.assertLess(self.simple.id, self.travail.id)
        self.assertLess(self.simple.id, self.baux.id)
        reponse = self.client.get(
            self.url_redacteur + "?type=mise_en_demeure"
        )
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(
            reponse.context["valeurs"]["modele"], str(self.simple.id)
        )

    def test_lien_modele_ouvre_le_bon_modele(self):
        for modele in (self.simple, self.travail, self.baux):
            with self.subTest(modele=modele.libelle_complet):
                reponse = self.client.get(
                    self.url_redacteur + f"?modele={modele.id}"
                )
                self.assertEqual(reponse.status_code, 200)
                self.assertEqual(
                    reponse.context["valeurs"]["modele"], str(modele.id)
                )

    def test_redacteur_liste_les_modeles_par_libelle_complet(self):
        reponse = self.client.get(self.url_redacteur)
        self.assertEqual(reponse.status_code, 200)
        contenu = reponse.content.decode("utf-8")
        for libelle in (
            "Mise en demeure - Général",
            "Mise en demeure - Droit du travail",
            "Mise en demeure - Baux",
        ):
            self.assertIn(libelle, contenu)
