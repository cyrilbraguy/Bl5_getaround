Spécification du frontend :

l'appli charge les données des 3 fichiers

elle contient des variables d'environnement chargees depuis un .env
l'appli a 2 onglets :

- onglet 1 : titre Getaround : analyse des retards
  ------------------------------------------------

  - affiche a droite :
    - une analyse en histogramme des retards de restitution des véhicules par checkin_type , selon la fonction
      affiche les positions des mean et une ligne (pour la moyenne ou par checkin type) correspondant au(x) curseurs ci dessus
      comparés aux time delta des locations precedentes
    - l'histogramme des locations suivies : titre: 'Locations suivies par type de checkin' ; utilise la fonction `plot_histo_delay_checkin_next_shifted(df_delays_merged_shifted)`; calcule des le depart le dataframe `df_delays_merged_shifted`, avec un threshold=0, et le graphique sera rafraichi a chaque nouvelles valeurs de threshold ; mets les legendes entre le titre et le graphique ; ajoute a chaque legende le taux de 'delay >0' pour chaque checkin_type
    - puis dessous les delais selon `plot_histo_deltas_next(df_delays_merged_shifted)`
      meme remarque sur laposition des legendes
- - A gauche :

    - un sous titre : "Analyse des retards de restitution "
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

    - dessous, on affiche titre: 'Definition du threshold' ,
      avec un tableau :
    - case vide | seuil délai (min)
      case a cocher : global     |   seuil global
      mobile  |   seuil mobile
      connect |   seuil connect

    au début, la case est cochée, et les 3 variables seuil = 0 (le threshold global ou threshold(mobile, connect)
    a chaque modification de threshold, on recalcule

    ```python
    thresholds = [80,209]  # selon les valeurs dans les cases 
    df_delays_merged_shifted = simulate_threshold(df_delays_merged, thresholds)
    ```
    puis on recalcule les retrace les 2 histogrammes Locations suivies par type de checkin et delais

    sous titre : 'Taux de retards des restitutions'  un tableau avec les valeurs du nombre (et %) de locations avec delay_ impactees par le threshold

    sous titre : locations impactees :
    un tableau montrant par checkin le nombre et taux de locatins impactees selon `pourcentage_locations_impactees(df_delays_merged_shifted_next)`

    sous titre : Impact sur revenu :
    affiche : Chiffre d'affaires des retards : la valeur deja calculée
    puis mets en place une nouvelle fonction inspiree de `impact_threshold_revenu(df_delays_merged_shifted_next):` avec la table des 'rental_price_per_day' deja en place

    ## onglet 2: prédictions de prix : propose des cases avec menus déroulants permettant d'entrer les caracteristiques de 1 a 3 votures selon les categories existantes dans la base pricing, et appelle l'api de prédiction et affiche le prix prédit pour chaque véhicule
