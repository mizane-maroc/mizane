"""Commande de reparation sure des liaisons corpus.

Sans option, la commande simule seulement : elle compte les liaisons et
dates recuperables, sans ecrire en base. Avec --apply, elle ajoute
uniquement des liaisons vers des ArticleBO deja proteges et synchronise
uniquement les dates de questions dont tous les articles lies sont
proteges. Elle ne cree aucun ArticleBO et n'invente aucun numero BO,
aucune page BO et aucune date BO.
"""

from django.core.management.base import BaseCommand

from corpus.services_reparation_liaisons import reparer_liaisons_corpus


def _ligne_compte(prefixe, compte):
    return (
        f"{prefixe}: questions={compte['questions']} "
        f"sans_date={compte['questions_sans_date_verification']} "
        f"sans_article={compte['questions_sans_article']} "
        f"avec_articles={compte['questions_avec_articles']} "
        f"liaisons={compte['liaisons_questions_articles']} "
        f"articles_bo={compte['articles_bo']} "
        f"articles_proteges={compte['articles_bo_proteges']} "
        f"articles_sans_date={compte['articles_bo_sans_date_verification']} "
        f"articles_sans_numero_bo={compte['articles_bo_sans_numero_bo']} "
        f"articles_sans_page_bo={compte['articles_bo_sans_page_bo']}"
    )


class Command(BaseCommand):
    help = "Simule ou applique la reparation sure des liaisons corpus."

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Applique les reparations sures. Sans cette option, simulation seulement.",
        )

    def handle(self, *args, **options):
        rapport = reparer_liaisons_corpus(appliquer=options["apply"])
        mode = "application" if rapport["applique"] else "simulation"
        self.stdout.write(f"Mode: {mode}")
        self.stdout.write(_ligne_compte("Avant", rapport["avant"]))
        liaisons = rapport["liaisons"]
        self.stdout.write(
            "Liaisons: "
            f"questions_concernees={liaisons['questions_concernees']} "
            f"a_ajouter={liaisons['liaisons_a_ajouter']} "
            f"ajoutees={liaisons['liaisons_ajoutees']} "
            f"references_total={liaisons['references_total']} "
            f"references_protegees={liaisons['references_protegees']} "
            f"references_ignorees={liaisons['references_ignorees']} "
            f"ecarts_extraction={liaisons['ecarts_extraction']}"
        )
        dates = rapport["dates"]
        self.stdout.write(
            "Dates: "
            f"a_synchroniser={dates['dates_a_synchroniser']} "
            f"synchronisees={dates['dates_synchronisees']}"
        )
        self.stdout.write(_ligne_compte("Apres", rapport["apres"]))
