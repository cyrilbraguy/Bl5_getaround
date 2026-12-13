# Bl5_getaround

CDSD block 5 project getaround from Jedha : https://app.jedha.co/course/project-deployment-ft/getaround-analysis-ftcccccccccc

## Application Streamlit

Depuis le dossier `Bl5_getaround` :

```powershell
python -m pip install -r .\streamlit\requirements.txt
python -m streamlit run .\streamlit\getaround_frontend.py
```

Le dossier `data` doit contenir `get_around_delay_analysis_clean.csv`,
`get_around_pricing_project_clean.csv` et `car_id_price_map.csv`. Ces fichiers
ne sont pas tous suivis par Git. L'association entre voitures et prix est une
correspondance de travail ; elle ne prouve pas l'identité réelle des voitures.

Les variables peuvent être définies dans `.env` à la racine du projet ou dans
`streamlit\.env` (sans remplacer celles déjà présentes dans l'environnement) :

```dotenv
DATA_DIR=data
API_URL=http://127.0.0.1:8000
```

L'onglet de prédiction appelle `POST /predict` sur l'API configurée. Il faut
démarrer séparément l'API et son modèle ; sa configuration est décrite dans
`api_prediction\readme.txt`. Le mode global applique le même seuil aux deux
classes. En mode indépendant, le taux et le nombre globaux sont calculés sur
l'ensemble des locations, mais il n'y a pas de seuil global unique. Les taux
sont calculés parmi les retards renseignés ; les égalités au seuil peuvent
empêcher d'obtenir exactement un taux demandé.

L'impact sur le chiffre d'affaires est une estimation : les retards positifs
sont valorisés au prorata du prix journalier. Le tableau « Définition du
threshold » (ordre `[connect, mobile]` pour `simulate_threshold`) pilote les
histogrammes des locations suivies et l'impact sur le revenu : pour chaque
location suivie dont le délai initial est inférieur au threshold, l'impact vaut
threshold × prix journalier / 1 440. Les locations sans prix sont exclues de
ces calculs, et la correspondance de prix reste une hypothèse de travail.
