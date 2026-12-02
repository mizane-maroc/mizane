"""Catalogue B1 v1 : etapes de frais de procedure a montant fixe,
adossees a des references BO verifiees au corpus.

Regle du catalogue : un poste n'entre ici que si son montant est
fixe (pas de pourcentage ni de montant liquide par le juge) et si
sa reference (loi, article, BO) se verifie contre un ArticleBO reel
du corpus, au sens strict de corpus.services_frais_procedure
(l'ArticleBO doit exister, etre en vigueur, et porter le meme
numero de BO).

Postes retenus (inventaire du 20 novembre 2026, 16 postes verifies
au corpus, dont 6 a montant fixe et reference complete) :
- Depots de garantie du recours en revision (loi 58-25, art. 429,
  BO 7485) : 3 000 / 4 000 / 5 000 DH selon la juridiction.
- Caution pour reexamen d'une decision de cassation penale
  (loi 03-23, art. 564, BO 7437) : 5 000 DH.
- Consignation du pourvoi en cassation penale (CPP, art. 530
  dans sa version issue de la loi 03-23, BO 7437 p. 6999) :
  3 000 DH au greffe ; verifie au BO le 20 novembre 2026.
- Gratuite devant le juge de proximite pour les personnes
  physiques (loi 58-25, art. 329, BO 7108) : 0 DH.
- Exoneration des frais dans les matieres prevues (loi 58-25,
  art. 46, BO 7485) : 0 DH.

Postes verifies au corpus mais EXCLUS de la v1, avec la raison :
- Assistance judiciaire, dispense (decret royal 65-514, art. 1er) :
  numero de BO non renseigne au corpus, a verifier au BO.
- Droit de timbre par feuille 20 DH et passeport biometrique
  500 DH (CGI, art. 249 et 252) : articles au corpus sans numero
  de BO ; rattachement formel au BO du CGI consolide a stamper.
- Droits d'enregistrement en pourcentage (CGI, art. 133 : 4 %, 5 %,
  6 %, 3 %, 1,5 %) et timbre sur quittances (0,25 %) : montants
  proportionnels, hors du modele a montant fixe du simulateur.
- Taxe judiciaire par tranches : chantier CLOS le 20 novembre
  2026 apres verification integrale au BO sur sgg.gov.ma. La
  loi 23-86 (BO 3877) ne regit que les frais penaux, a montants
  fixes ; le barème en pourcentage cite par la fiche tribunal
  Q91 est une copie deformee du dahir n° 1-57-349 de 1958
  (BO 2360) pour les juridictions de cadis, en francs. Aucun
  barème civil en dirhams n'existe au BO : rien a cataloguer.
  Voir ~/workspace/mizane/verification-bo-loi-23-86.md.
- Tarifs des commissaires judiciaires (loi 81-03) : texte
  reglementaire tarifaire non retrouve ; aucun montant cataloguable.
"""

ETAPES_CATALOGUE_FRAIS = [
    {
        "code_etape": "depot_revision_premiere_instance",
        "libelles_i18n": {
            "fr": "Depot de garantie pour recours en revision (premiere instance)",
            "ar": "وديعة الضمان لطلب المراجعة (المحكمة الابتدائية)",
            "dar": "وديعة الضمان ديال طلب المراجعة (المحكمة الابتدائية)",
            "en": "Security deposit for a review application (court of first instance)",
        },
        "pieces": [],
        "montant_dh": 3000,
        "reference_bo": {
            "loi_numero": "58-25",
            "article_numero": "429",
            "bo_numero": "7485",
        },
    },
    {
        "code_etape": "depot_revision_appel",
        "libelles_i18n": {
            "fr": "Depot de garantie pour recours en revision (appel)",
            "ar": "وديعة الضمان لطلب المراجعة (الاستئناف)",
            "dar": "وديعة الضمان ديال طلب المراجعة (الاستئناف)",
            "en": "Security deposit for a review application (appeal)",
        },
        "pieces": [],
        "montant_dh": 4000,
        "reference_bo": {
            "loi_numero": "58-25",
            "article_numero": "429",
            "bo_numero": "7485",
        },
    },
    {
        "code_etape": "depot_revision_cassation",
        "libelles_i18n": {
            "fr": "Depot de garantie pour recours en revision (Cour de cassation)",
            "ar": "وديعة الضمان لطلب المراجعة (محكمة النقض)",
            "dar": "وديعة الضمان ديال طلب المراجعة (محكمة النقض)",
            "en": "Security deposit for a review application (Court of Cassation)",
        },
        "pieces": [],
        "montant_dh": 5000,
        "reference_bo": {
            "loi_numero": "58-25",
            "article_numero": "429",
            "bo_numero": "7485",
        },
    },
    {
        "code_etape": "caution_reexamen_cassation_penale",
        "libelles_i18n": {
            "fr": "Caution pour reexamen d'une decision de la Cour de cassation (penal)",
            "ar": "كفالة إعادة النظر في قرار محكمة النقض (الجنائي)",
            "dar": "الكفالة ديال إعادة النظر ف قرار محكمة النقض (الجنائي)",
            "en": "Bail for reconsideration of a Court of Cassation decision (criminal)",
        },
        "pieces": [],
        "montant_dh": 5000,
        "reference_bo": {
            "loi_numero": "3-23",
            "article_numero": "564",
            "bo_numero": "7437",
        },
    },
    {
        "code_etape": "consignation_pourvoi_cassation_penale",
        "libelles_i18n": {
            "fr": "Consignation du pourvoi en cassation (penal) : 3 000 DH au greffe",
            "ar": "إيداع مبلغ الطعن بالنقض (الجنائي) : 3.000 درهم بكتابة الضبط",
            "dar": "الإيداع ديال الطعن بالنقض (الجنائي) : 3.000 درهم ف كتابة الضبط",
            "en": "Cassation appeal deposit (criminal): MAD 3,000 at the registry",
        },
        "pieces": [],
        "montant_dh": 3000,
        "reference_bo": {
            "loi_numero": "22-1",
            "article_numero": "530",
            "bo_numero": "7437",
        },
    },
    {
        "code_etape": "gratuite_juge_proximite",
        "libelles_i18n": {
            "fr": "Frais de justice devant le juge de proximite (personnes physiques) : gratuite",
            "ar": "المصاريف القضائية أمام قاضي القرب (الأشخاص الذاتيون) : مجانية",
            "dar": "المصاريف القضائية عند قاضي القرب (الأشخاص) : بلاش",
            "en": "Court fees before the proximity judge (individuals): free",
        },
        "pieces": [],
        "montant_dh": 0,
        "reference_bo": {
            "loi_numero": "58-25",
            "article_numero": "329",
            "bo_numero": "7108",
        },
    },
    {
        "code_etape": "exoneration_frais_justice",
        "libelles_i18n": {
            "fr": "Exoneration des frais de justice dans les matieres prevues par la loi",
            "ar": "الإعفاء من المصاريف القضائية في المواد المنصوص عليها قانونا",
            "dar": "الإعفاء من المصاريف القضائية ف المواد اللي منصوص عليها ف القانون",
            "en": "Exemption from court fees in the matters provided for by law",
        },
        "pieces": [],
        "montant_dh": 0,
        "reference_bo": {
            "loi_numero": "58-25",
            "article_numero": "46",
            "bo_numero": "7485",
        },
    },
]
