# Tribunaux: brouillon CSV et sources

Date de preparation: 2026-12-02.
Statut: brouillon pour validation avant import. Aucun import en base live ou production n'a ete fait.

## Fichier

- `tribunaux-carte-judiciaire-brouillon.csv`
- En-tete exact attendu par `importer_tribunaux`: `type_tribunal,ville,adresse,telephone,source_verification`
- Lignes: 142 lignes de donnees.
- Repartition: cassation 1, cour_appel 24, tpi 87, commerce 10, administratif 10, cour_appel_commerciale 5, cour_appel_administrative 5.
- Adresse: vide partout.
- Telephone: vide partout.

## Source officielle utilisee

- Decret numero 2.23.665 du 10 novembre 2023 fixant la carte judiciaire du Royaume.
- Version consolidee Adala au 16 mars 2026, portail juridique du ministere de la Justice.
- Publication initiale: Bulletin officiel numero 7260 du 28 decembre 2023, page 11493.
- Modifications citees dans la version consolidee: decret 2.24.401, Bulletin officiel numero 7319 du 22 juillet 2024, page 4676; decret 2.25.963, Bulletin officiel numero 7491 du 16 mars 2026, page 1641.
- URL officielle du decret consolide: https://adala.justice.gov.ma/api/uploads/2026/07/02/%D9%85%D8%B1%D8%B3%D9%88%D9%85%20%D8%B1%D9%82%D9%85%202.23.665%20%D8%A8%D8%AA%D8%AD%D8%AF%D9%8A%D8%AF%20%D8%A7%D9%84%D8%AE%D8%B1%D9%8A%D8%B7%D8%A9%20%D8%A7%D9%84%D9%82%D8%B6%D8%A7%D8%A6%D9%8A%D8%A9%20%D9%84%D9%84%D9%85%D9%85%D9%84%D9%83%D8%A9%28%20%D8%AA%D8%AD%D8%AF%D9%8A%D8%AF%202%29-1783003702659.pdf
- URL officielle de la loi 42-10 sur les juridictions de proximite: https://adala.justice.gov.ma/api/uploads/2024/03/11/Organisation%20des%20juridictions%20de%20proximit%C3%A9%20et%20leur%20comp%C3%A9tence-1710159097968.pdf
- Article 1: Cour de cassation, siege a Rabat.
- Article 2: 109 juridictions de premier degre, dont 89 tribunaux de premiere instance, 10 tribunaux de premiere instance commerciaux et 10 tribunaux de premiere instance administratifs; 34 juridictions de second degre, dont 24 cours d'appel, 5 cours d'appel commerciales et 5 cours d'appel administratives; 82 centres judiciaires rattaches aux tribunaux de premiere instance.
- Tableau 1: sieges des tribunaux de premiere instance et des cours d'appel.
- Tableau 2: sieges des tribunaux de premiere instance commerciaux et des cours d'appel commerciales.
- Tableau 3: sieges des tribunaux de premiere instance administratifs et des cours d'appel administratives.
- Tableau 6: sections specialisees commerciale et administrative a la cour d'appel d'Oujda. Ces sections ne sont pas ajoutees comme cours d'appel commerciales ou administratives dans le CSV, car le modele Tribunal n'a pas de type dedie pour une section specialisee d'appel.

## Choix de transcription

- Les noms de ville sont transcrits sans accents pour garder la recherche par ville simple dans le GPS tribunal actuel.
- Casablanca compte trois tribunaux de premiere instance classes dans le decret: civil, social et penal. Le CSV contient une seule ligne `tpi,Casablanca` parce que le modele Tribunal impose une ligne unique par couple type et ville. Le total CSV est donc 142 lignes pour 144 juridictions comptees par le decret, avant centres judiciaires.
- Les adresses et telephones restent vides: le decret consolide donne les sieges et ressorts, pas les adresses postales ni les telephones des juridictions.

## Points a valider avant import

- Confirmer que les juridictions visees par l'article 6 du decret doivent etre importees avant ou apres la nomination des responsables judiciaires concernes. L'article 6 vise notamment Bouznika, Tahannaout, Chichaoua, Arfoud, Rich, Assa-Zag, Mdiq, les juridictions commerciales et administratives de Laayoune, Dakhla et Beni Mellal, la cour d'appel de Dakhla et la cour d'appel de Taroudant.
- Decider du traitement des 82 centres judiciaires du tableau 4 et des sections de justice de proximite. Le type `proximite` du modele signifie section de justice de proximite. La loi 42-10 place les sections de proximite dans les tribunaux de premiere instance et dans les centres du juge siegeant. Le brouillon ne convertit pas automatiquement les centres judiciaires en lignes `proximite`, pour eviter un mapping non valide.
- Ajouter les adresses et telephones seulement depuis une source officielle qui les publie explicitement, juridiction par juridiction.

## Ce qui n'a pas ete fait

- Aucune adresse inventee.
- Aucun telephone invente.
- Aucun import en base live ou production.
- Aucune ligne `proximite` ajoutee dans ce brouillon.
