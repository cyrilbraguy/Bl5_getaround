Spécification du frontend : 



l'appli charge les données des 2 fichiers, et fait le nettoyage comme dans le notebook

elle contient des variables d'environnement chargees depuis un .env
l'appli a 2 onglets :

- onglet 1 analyse des retards : affiche
  - en haut :  un curseur s'affiche avec par défaut le taux actuel de défaut de restitution (taux de restitutions en retard ) (une case cochée : on affiche la  moyenne sur les 2 checkin_type) , si la case est décochée, 2 curseurs sont affichés : un par  checkin_type , avec la valeur du taux de defaut de restitution, ces curseurs peuvent etre déplacés
  - affiche a gauche une analyse en histogramme des retards de restitution des véhicules par checkin_type ,
    affiche les positions des mean et une ligne (pour la moyenne ou par checkin type) correspondant au(x) curseurs ci dessus
    comparés aux time delta des locations precedentes
    calcule
    propose un
- 2: prédictions de prix : propose des cases avec menus déroulants permettant d'entrer les caracteristiques de 1 a 3 votures selon les categories existantes dans la base pricing, et appelle l'api de prédiction et affiche le prix prédit pour chaque véhicule
