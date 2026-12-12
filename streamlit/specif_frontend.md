Spécification du frontend :

l'appli charge les données des 3 fichiers

elle contient des variables d'environnement chargees depuis un .env
l'appli a 2 onglets :

- onglet 1 : titre Getaround : analyse des retards
  ------------------------------------------------


  - affiche a droite une analyse en histogramme des retards de restitution des véhicules par checkin_type , selon la fonction
    affiche les positions des mean et une ligne (pour la moyenne ou par checkin type) correspondant au(x) curseurs ci dessus
    comparés aux time delta des locations precedentes
    calcule
    propose un
- 
- A gauche : un sous titre : "définir le seuil de délai entre locations"
  un tableau avec des cases et des curseurs :
  case vide | frequence retards | nb retards | seuil délai (min)
  case a cocher : global     | * {taux global} |  {nb global |  seuil global
  mobile  |  {taux mobile} |  nb mobile|  seuil mobile
  connect | {tauxconnect} |  nb connect|  seuil connect

  au début, la case est cochée, et les 3 variables délai = 0

  les cases taux, et seuil sont des variables modifiables par l'utilisateur dans les cases ou si possible avec des curseurs et des petites fleches cliquables gauche droite; les cases nb sont calculées a partir de la fonction `calcule_nombre_retards`
  a gauche de mobile une case a cocher bloque les modification utilisateur des lignes mobile et connect , et les entrées de taux global ou seuil global permettent de calculer les 4 valeurs de ces lignes bloquées , si la case est decochee, le comportement est inverse : la ligne global est calculée a partir des autres,
  quand je modifie taux, on calcule seuil et vice versa dans chaque ligne
  une fois une modification faite, on calcule la variable thresholds faite avec les 4 cases mobile et connect, et on déclenche l'affichage des histogrammees de droite a partir de la variable thresholds

  ## onglet 2: prédictions de prix : propose des cases avec menus déroulants permettant d'entrer les caracteristiques de 1 a 3 votures selon les categories existantes dans la base pricing, et appelle l'api de prédiction et affiche le prix prédit pour chaque véhicule
