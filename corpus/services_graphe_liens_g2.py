"""Service deterministe de graphe de liens juridiques interactif (lot G, G2)."""

from calculateurs.services import DELAIS
from corpus.models import QuestionVerifiee
from dossiers.models import TraceGenerationPacte
from parcours.models import ArgumentMiroir


def construire_graphe_liens_question(question, langue="fr", traces_pacte=None):
    """Construit les noeuds et aretes du graphe juridique autour d'une QuestionVerifiee.

    S'appuie uniquement sur les relations reelles :
    - QuestionVerifiee.domaine et ArticleBO.domaine
    - QuestionVerifiee.articles (plusieurs a plusieurs vers ArticleBO)
    - ArgumentMiroir lies a la question
    - TraceGenerationPacte lies aux parcours de la question (ou traces_pacte fournis)
    - point 5 de la question (pieces a preparer, via texte_point)
    - catalogue ferme des 4 delais (references en texte libre, sans FK vers ArticleBO)
    """
    if not isinstance(question, QuestionVerifiee):
        raise ValueError("Une QuestionVerifiee existante est requise.")

    noeuds = []
    aretes = []
    noeuds_vus = set()

    def _ajouter_noeud(noeud_id, type_noeud, libelle, meta=None):
        if noeud_id in noeuds_vus:
            return
        noeuds_vus.add(noeud_id)
        noeuds.append(
            {
                "id": noeud_id,
                "type": type_noeud,
                "libelle": libelle,
                "meta": meta or {},
            }
        )

    def _ajouter_arete(source_id, cible_id, relation, meta=None):
        aretes.append(
            {
                "source": source_id,
                "cible": cible_id,
                "relation": relation,
                "meta": meta or {},
            }
        )

    q_id = f"question:{question.id}"
    _ajouter_noeud(
        q_id,
        "question",
        question.intitule,
        {
            "numero": question.numero,
            "statut_verification": question.statut_verification,
        },
    )

    domaine_q = question.domaine
    if domaine_q is not None:
        d_id = f"domaine:{domaine_q.id}"
        _ajouter_noeud(
            d_id,
            "domaine",
            domaine_q.nom,
            {"slug": domaine_q.slug},
        )
        _ajouter_arete(q_id, d_id, "appartient_au_domaine")

    articles = list(
        question.articles.select_related("domaine").order_by("loi_numero", "article_numero", "id")
    )
    for article in articles:
        a_id = f"article_bo:{article.id}"
        _ajouter_noeud(
            a_id,
            "article_bo",
            str(article),
            {
                "loi_numero": article.loi_numero,
                "article_numero": article.article_numero,
                "bo_numero": article.bo_numero,
                "statut": article.statut,
            },
        )
        _ajouter_arete(q_id, a_id, "cite_article_bo")

        if article.domaine is not None:
            ad_id = f"domaine:{article.domaine.id}"
            _ajouter_noeud(
                ad_id,
                "domaine",
                article.domaine.nom,
                {"slug": article.domaine.slug},
            )
            _ajouter_arete(a_id, ad_id, "article_rattache_au_domaine")

    arguments = list(
        ArgumentMiroir.objects.filter(question=question)
        .select_related("article")
        .order_by("ordre", "id")
    )
    for arg in arguments:
        m_id = f"miroir:{arg.id}"
        _ajouter_noeud(
            m_id,
            "argument_miroir",
            arg.argument,
            {
                "ordre": arg.ordre,
                "preuve_a_reunir": arg.preuve_a_reunir,
            },
        )
        _ajouter_arete(q_id, m_id, "a_argument_miroir")
        if arg.article_id is not None:
            _ajouter_arete(m_id, f"article_bo:{arg.article_id}", "miroir_cite_article_bo")

    if traces_pacte is not None:
        liste_traces = list(traces_pacte)
    else:
        liste_traces = list(
            TraceGenerationPacte.objects.filter(parcours__question=question).order_by(
                "-genere_le", "-id"
            )
        )

    for trace in liste_traces:
        t_id = f"trace_pacte:{trace.id}"
        _ajouter_noeud(
            t_id,
            "trace_pacte",
            trace.url_bo_cible,
            {
                "langue": trace.langue,
                "sha256_pdf": trace.sha256_pdf,
                "parcours_id": trace.parcours_id,
            },
        )
        _ajouter_arete(q_id, t_id, "a_trace_pacte")

    texte_point_5, complet_point_5 = question.texte_point(5, langue)
    pieces_a_preparer = []
    if texte_point_5:
        for idx, ligne in enumerate(
            [l.strip() for l in str(texte_point_5).splitlines() if l.strip()],
            start=1,
        ):
            p_id = f"piece_point5:{question.id}:{idx}"
            pieces_a_preparer.append(ligne)
            _ajouter_noeud(
                p_id,
                "piece_a_preparer",
                ligne,
                {"point": 5, "langue": langue, "complet": complet_point_5},
            )
            _ajouter_arete(q_id, p_id, "requiert_piece_point_5")

    catalogue_delais = []
    for delai in DELAIS:
        dl_id = f"delai_catalogue:{delai['id']}"
        catalogue_delais.append(dict(delai))
        _ajouter_noeud(
            dl_id,
            "delai_catalogue",
            delai["libelle"],
            {
                "duree": delai["duree"],
                "reference_texte_libre": delai["reference"],
                "cle_etrangere_article_bo": False,
            },
        )

    return {
        "question_id": question.id,
        "langue": langue,
        "noeuds": noeuds,
        "aretes": aretes,
        "pieces_point_5": {
            "texte": texte_point_5,
            "complet": complet_point_5,
            "elements": pieces_a_preparer,
        },
        "catalogue_delais": catalogue_delais,
    }
