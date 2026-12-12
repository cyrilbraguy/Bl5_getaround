<table>
  <tr>
    <td align="left" valign="middle"><img src="https://lever-client-logos.s3.amazonaws.com/2bd4cdf9-37f2-497f-9096-c2793296a75f-1568844229943.png" alt="Getaround" height="140"></td>
    <td align="right" valign="middle"><img src="https://cdn.prod.website-files.com/62233c592d2a1e515b42f468/68c2e5378ea7ebd20bb86d79_logo-jedha.webp" alt="Jedha" height="40"></td>
  </tr>
</table>

# Getaround API de prédiction de prix de location de voiture par Cyril Braguy

API qui prédit le prix de location journalier (en €/jour) d'une ou plusieurs voitures à partir de leurs caractéristiques.

Lancement en local :

```bash
uvicorn API_getaround_predict:app --port 8000
```

La documentation interactive (Swagger) est disponible sur `http://localhost:8000/docs`.

## Endpoints

### `GET /`

Renvoie un message d'accueil et le lien vers la documentation.

**Requête** : aucun paramètre.

**Réponse** `200 OK` :

```json
{
  "message": "API de prédiction du prix de location Getaround",
  "docs": "/docs"
}
```

### `POST /predict`

Prédit le prix de location journalier de chaque voiture envoyée.

**Corps de la requête** : un objet JSON avec la clé `input`. Chaque élément de `input` est une voiture, sous forme de liste de 13 valeurs, dans cet ordre :

| #  | Colonne                       | Type     | Exemple           |
| -- | ----------------------------- | -------- | ----------------- |
| 1  | `model_key`                 | texte    | `"Citroën"`    |
| 2  | `mileage`                   | nombre   | `97097`         |
| 3  | `engine_power`              | nombre   | `160`           |
| 4  | `fuel`                      | texte    | `"diesel"`      |
| 5  | `paint_color`               | texte    | `"silver"`      |
| 6  | `car_type`                  | texte    | `"convertible"` |
| 7  | `private_parking_available` | booléen | `true`          |
| 8  | `has_gps`                   | booléen | `true`          |
| 9  | `has_air_conditioning`      | booléen | `false`         |
| 10 | `automatic_car`             | booléen | `false`         |
| 11 | `has_getaround_connect`     | booléen | `false`         |
| 12 | `has_speed_regulator`       | booléen | `true`          |
| 13 | `winter_tires`              | booléen | `true`          |

**Réponse** `200 OK` : un objet JSON avec la clé `predictions`, qui contient un prix (arrondi à 2 décimales) par voiture envoyée, dans le même ordre.

**Erreurs** :

- `422 Unprocessed Entity` : `input` est vide, ou une voiture n'a pas exactement 13 valeurs. Le message indique la voiture concernée.
- `500 Internal Server Error` : erreur pendant la prédiction.

#### Exemple avec 1 voiture

Requête :

```json
{
  "input": [
    ["Citroën", 97097, 160, "diesel", "silver", "convertible", true, true, false, false, false, true, true]
  ]
}
```

Réponse (valeur d'exemple) :

```json
{
  "predictions": [183.27]
}
```

#### Exemple avec 2 voitures

Requête :

```json
{
  "input": [
    ["Citroën", 97097, 160, "diesel", "silver", "convertible", true, true, false, false, false, true, true],
    ["Renault", 109839, 135, "diesel", "black", "sedan", true, true, false, false, true, false, true]
  ]
}
```

Réponse (valeurs d'exemple) :

```json
{
  "predictions": [183.27, 96.5]
}
```

#### Exemple d'appel avec curl

Dans Swagger, le menu des exemples de `POST /predict` permet aussi de
sélectionner une requête contenant une ou trois voitures.

```bash
curl -X POST http://localhost:8000/predict \
  -H "Content-Type: application/json" \
  -d '{"input": [["Renault", 109839, 135, "diesel", "black", "sedan", true, true, false, false, true, false, true]]}'
```

---

(c) Cyril Braguy 12/2026 — Jedha bootcamp dsfs-ft-41
