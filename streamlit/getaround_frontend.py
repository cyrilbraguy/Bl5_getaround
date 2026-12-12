import os
from math import isfinite
from numbers import Real
from pathlib import Path

import pandas as pd
import plotly.express as px
import requests
import streamlit as st
from dotenv import load_dotenv

PROJECT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_DIR / ".env")
load_dotenv(Path(__file__).resolve().parent / ".env")
api_url = os.getenv("API_URL", "http://127.0.0.1:8000")
FEATURES = [
    "model_key", "mileage", "engine_power", "fuel", "paint_color", "car_type",
    "private_parking_available", "has_gps", "has_air_conditioning", "automatic_car",
    "has_getaround_connect", "has_speed_regulator", "winter_tires",
]
CLASSES = ("mobile", "connect")




def format_duration(minutes):
    total_minutes = round(minutes)
    sign = "-" if total_minutes < 0 else ""
    hours, remaining_minutes = divmod(abs(total_minutes), 60)
    return f"{sign}{hours} h {remaining_minutes:02d} min"


def _valeurs_par_classe(valeurs):
    """Normalise une valeur commune ou deux valeurs dans l'ordre mobile, connect."""
    if isinstance(valeurs, Real) and not isinstance(valeurs, bool):
        valeurs = [valeurs, valeurs]
    elif isinstance(valeurs, (list, tuple)) and len(valeurs) == 2:
        valeurs = list(valeurs)
    elif isinstance(valeurs, pd.DataFrame):
        if "threshold" not in valeurs.columns or not valeurs.index.is_unique:
            raise ValueError("Le tableau doit contenir une colonne threshold et un index unique.")
        valeurs = valeurs["threshold"].reindex(["mobile", "connect"]).tolist()
    else:
        raise ValueError("Fournir une valeur commune ou deux valeurs : mobile, connect.")
    if any(not isinstance(value, Real) or isinstance(value, bool) or not isfinite(value) for value in valeurs):
        raise ValueError("Les valeurs doivent être des nombres finis pour mobile et connect.")
    return pd.Series(valeurs, index=pd.Index(["mobile", "connect"], name="checkin_type"))


def find_thresholds(subset, taux_de_defaut):
    """Calcule les seuils en minutes et percentiles (entre 0 et 1) par classe.

    Le taux est commun ou une liste de deux taux : [mobile, connect].
    """
    taux = _valeurs_par_classe(taux_de_defaut)
    if not taux.between(0, 1).all():
        raise ValueError("Les taux de défaut doivent être compris entre 0 et 1.")
    groupes = subset.groupby("checkin_type")["delay_at_checkout_in_minutes"]
    classes = list(groupes.groups)
    unknown = set(classes) - set(taux.index)
    if unknown:
        raise ValueError(f"Types de check-in inconnus : {sorted(unknown)}")
    percentiles = (1 - taux).reindex(classes)
    seuils = [
        groupes.get_group(classe).quantile(percentiles.loc[classe])
        for classe in classes
    ]
    return pd.DataFrame(
        {"threshold": seuils, "percentile": percentiles},
        index=pd.Index(classes, name="checkin_type"),
    )

def find_threshold_for_checkin_type(subset, checkin_type, taux_de_defaut):
    """recherche du threshold pour un type de checkin spécifique"""
    subset_checkin = subset[subset['checkin_type'] == checkin_type]
    return find_thresholds(subset_checkin, taux_de_defaut)  

def find_default_rate(subset, threshold):
    """Taux observé au-dessus du seuil par classe, hors retards manquants.

    Le seuil en minutes est commun, une liste [mobile, connect], ou un tableau
    issu de find_thresholds. Une classe absente donne un taux manquant.
    """
    seuils = _valeurs_par_classe(threshold)
    taux = {}
    for classe, seuil in seuils.items():
        retards = subset.loc[
            subset["checkin_type"] == classe, "delay_at_checkout_in_minutes"
        ].dropna()
        taux[classe] = (retards > seuil).mean()
    return pd.Series(taux, name="taux_de_defaut").rename_axis("checkin_type")



# calcule la frequence des retards 
def calcule_frequence_retards(sub_delays, thresholds):
    taux = find_default_rate(sub_delays, thresholds)
    return taux.loc["mobile"], taux.loc["connect"]

def calcule_nombre_retards(sub_delays,thresholds):
    seuils = _valeurs_par_classe(thresholds)
    n_m = ((sub_delays['checkin_type'] == 'mobile') & (sub_delays['delay_at_checkout_in_minutes'] > seuils['mobile'])).sum()
    n_c = ((sub_delays['checkin_type'] == 'connect') & (sub_delays['delay_at_checkout_in_minutes'] > seuils['connect'])).sum()
    return n_m, n_c

def affiche_retards(sub_delays, thresholds):
    seuils = _valeurs_par_classe(thresholds)
    sub_delays = sub_delays.loc[
        sub_delays["checkin_type"].isin(CLASSES),
        ["checkin_type", "delay_at_checkout_in_minutes"],
    ].copy()
    sub_delays["delay_at_checkout_in_minutes"] = pd.to_numeric(
        sub_delays["delay_at_checkout_in_minutes"], errors="raise"
    )
    fig = px.histogram(
        sub_delays, x="delay_at_checkout_in_minutes", color="checkin_type",
        title="Retards de restitution par type de check-in",
        labels={"delay_at_checkout_in_minutes": "Retard (minutes)", "checkin_type": "Check-in"},
        color_discrete_map={"mobile": "#3674B5", "connect": "#D65353"},
        opacity=0.6, barmode="overlay", log_y=True,
    )
    fig.update_xaxes(range=[-2000, 5000])
    fig.update_layout(
        uirevision="retards",
        legend=dict(orientation="h", x=0, xanchor="left", y=1.02, yanchor="bottom", title_text=""),
        margin=dict(t=150),
    )
    for trace in fig.data:
        if trace.name not in seuils.index:
            continue
        classe = trace.name
        moyenne = sub_delays.loc[
            sub_delays["checkin_type"] == classe, "delay_at_checkout_in_minutes"
        ].mean()
        fig.add_vline(x=seuils[classe], line_color=trace.marker.color, line_dash="dash")
        if pd.notna(moyenne):
            fig.add_vline(x=moyenne, line_color=trace.marker.color, line_dash="dot")
            trace.name = f"{classe} : moy. {format_duration(moyenne)}, seuil {format_duration(seuils[classe])}"
    return fig

def afficher_graphique_retards(delays, thresholds):
    fig = affiche_retards(delays, thresholds)
    post_script = """
    const graph = document.getElementById('{plot_id}');
    const storageKey = "getaround_retards_zoom";
    try {
        const zoom = JSON.parse(sessionStorage.getItem(storageKey));
        if (zoom) {
            Plotly.relayout(graph, {"xaxis.range": zoom.x, "yaxis.range": zoom.y});
        }
    } catch (error) {
        console.warn("Impossible de restaurer le zoom :", error);
    }
    graph.on("plotly_relayout", () => {
        try {
            sessionStorage.setItem(storageKey, JSON.stringify({
                x: graph._fullLayout.xaxis.range,
                y: graph._fullLayout.yaxis.range
            }));
        } catch (error) {
            console.warn("Impossible de conserver le zoom :", error);
        }
    });
    """
    st.iframe(
        fig.to_html(
            full_html=False,
            include_plotlyjs=True,
            post_script=post_script,
            config={
                "displaylogo": False,
                "modeBarButtonsToRemove": ["sendDataToCloud", "sendChartToCloud", "select2d", "lasso2d"],
            },
        ),
        height=500,
    )

def join_pricing(df_delays, df_pricing, mapping):
    pricing = df_pricing["rental_price_per_day"].rename_axis("pricing_idx").reset_index()

    jointure = (
        df_delays
        .merge(mapping, on="car_id", how="left", validate="many_to_one")
        .merge(pricing, on="pricing_idx", how="left",
               validate="many_to_one", indicator=True)
    )

    return jointure

def calcul_retard_ca_part(jointure, thresholds):
    """ calcul le montant total de CA généré par les retards pour chaque type de check-in """
    seuils = _valeurs_par_classe(thresholds)
    jointure_sub = jointure[jointure['state'] == 'ended']
    df_retards = jointure_sub[
        ((jointure_sub['checkin_type'] == 'mobile') & (jointure_sub['delay_at_checkout_in_minutes'] > seuils['mobile']))
        | ((jointure_sub['checkin_type'] == 'connect') & (jointure_sub['delay_at_checkout_in_minutes'] > seuils['connect']))
    ]
    retard_ca_part = (df_retards['delay_at_checkout_in_minutes'] * df_retards['rental_price_per_day'] / (24 * 60)).sum()
    return retard_ca_part

def calcul_ca_perdu(jointure, thresholds):
    """Estime le CA du temps bloqué après chaque location terminée."""
    seuils = _valeurs_par_classe(thresholds).clip(lower=0)
    locations = jointure.loc[
        jointure["state"].eq("ended") & jointure["checkin_type"].isin(CLASSES)
    ]
    minutes_bloquees = locations["checkin_type"].map(seuils)
    return (minutes_bloquees * locations["rental_price_per_day"] / (24 * 60)).sum()

@st.cache_data
def load_data(data_dir):
    return (
        pd.read_csv(data_dir / "get_around_delay_analysis_clean.csv"),
        pd.read_csv(data_dir / "get_around_pricing_project_clean.csv", index_col=0),
        pd.read_csv(data_dir / "car_id_price_map.csv"),
    )


def _actualiser_taux(delays):
    seuils = [st.session_state[f"seuil_{classe}"] for classe in CLASSES]
    taux = find_default_rate(delays, seuils)
    if taux.isna().any():
        raise ValueError("Chaque type de check-in doit avoir des retards renseignés.")
    for classe in CLASSES:
        st.session_state[f"taux_{classe}"] = float(taux[classe] * 100)
    n_m, n_c = calcule_nombre_retards(delays, seuils)
    total_valide = delays["delay_at_checkout_in_minutes"].count()
    st.session_state["taux_global"] = float((n_m + n_c) / total_valide * 100)


def _modifier_seuil(delays, classe):
    if classe == "global":
        st.session_state["dernier_seuil_global"] = st.session_state["seuil_global"]
        for checkin in CLASSES:
            st.session_state[f"seuil_{checkin}"] = st.session_state["seuil_global"]
    _actualiser_taux(delays)


def _modifier_taux(delays, classe):
    taux = st.session_state[f"taux_{classe}"] / 100
    if classe == "global":
        seuil = delays["delay_at_checkout_in_minutes"].quantile(1 - taux)
        st.session_state["seuil_global"] = float(seuil)
        st.session_state["dernier_seuil_global"] = float(seuil)
        for checkin in CLASSES:
            st.session_state[f"seuil_{checkin}"] = float(seuil)
    else:
        resultat = find_threshold_for_checkin_type(delays, classe, taux)
        st.session_state[f"seuil_{classe}"] = float(resultat.loc[classe, "threshold"])
    _actualiser_taux(delays)


def _changer_mode(delays):
    if st.session_state["global_actif"]:
        st.session_state["seuil_global"] = st.session_state["dernier_seuil_global"]
        _modifier_seuil(delays, "global")
    else:
        _actualiser_taux(delays)


def _initialiser_seuils(delays):
    if "global_actif" not in st.session_state:
        st.session_state["global_actif"] = True
        st.session_state["dernier_seuil_global"] = 0.0
        for classe in ("global", *CLASSES):
            st.session_state[f"seuil_{classe}"] = 0.0
        _actualiser_taux(delays)


def _afficher_ligne(delays, classe, nombre, disabled, global_actif):
    colonnes = st.columns([1.3, 1.4, 1, 1.5], vertical_alignment="center")
    with colonnes[0]:
        if classe == "global":
            st.checkbox("Global", key="global_actif", on_change=_changer_mode, args=(delays,))
        else:
            st.write(classe.capitalize())
    with colonnes[1]:
        st.number_input(
            "Fréquence (%)", min_value=0.0, max_value=100.0, step=0.1,
            format="%.2f", key=f"taux_{classe}", disabled=disabled,
            on_change=_modifier_taux, args=(delays, classe), label_visibility="collapsed",
        )
    with colonnes[2]:
        st.write(f"{nombre:,}".replace(",", " "))
    with colonnes[3]:
        if classe == "global" and not global_actif:
            st.write("—")
        else:
            st.number_input(
                "Seuil (min)", step=1.0, format="%.2f",
                key=f"seuil_{classe}", disabled=disabled,
                on_change=_modifier_seuil, args=(delays, classe), label_visibility="collapsed",
            )


def afficher_analyse(delays, jointure):
    delays = delays.loc[delays["state"].eq("ended") & delays["checkin_type"].isin(CLASSES)].copy()
    _initialiser_seuils(delays)
    st.title("Getaround : analyse des retards")
    gauche, droite = st.columns([1, 1.3])
    with gauche:
        st.subheader("Définir le seuil de délai entre locations")
        st.caption("Cochez Global pour appliquer un seuil unique ; décochez pour régler chaque classe.")
        entetes = st.columns([1.3, 1.4, 1, 1.5])
        for colonne, libelle in zip(entetes, ["Classe", "Fréquence (%)", "Nb retards", "Seuil (min)"]):
            colonne.markdown(f"**{libelle}**")
        seuils = [st.session_state[f"seuil_{classe}"] for classe in CLASSES]
        n_m, n_c = calcule_nombre_retards(delays, seuils)
        global_actif = st.session_state["global_actif"]
        _afficher_ligne(delays, "global", n_m + n_c, not global_actif, global_actif)
        _afficher_ligne(delays, "mobile", n_m, global_actif, global_actif)
        _afficher_ligne(delays, "connect", n_c, global_actif, global_actif)
        st.caption(
            "Fréquence observée parmi les retards renseignés. Les valeurs sont recalculées "
            "après chaque modification ; les égalités peuvent modifier le taux demandé. "
            "En réactivant Global, le dernier seuil global est réappliqué."
        )
        st.subheader("Impact sur chiffre d'affaires")
        locations = jointure.loc[
            jointure["state"].eq("ended") & jointure["checkin_type"].isin(CLASSES)
        ]
        if locations["rental_price_per_day"].notna().any():
            ca_retards = calcul_retard_ca_part(locations, 0)
            ca_perdu = calcul_ca_perdu(locations, seuils)
            st.metric("Chiffre d'affaires des retards", f"{ca_retards:,.2f} €".replace(",", " "))
            st.metric("CA potentiellement perdu", f"{ca_perdu:,.2f} €".replace(",", " "))
            st.caption(
                "Estimation : durée × prix journalier / 1 440. La perte valorise le temps "
                "bloqué après chaque location terminée, avec un seuil négatif ramené à zéro ; "
                "elle ne correspond pas à une perte réellement observée. La correspondance "
                "entre voitures et tarifs est indicative."
            )
        else:
            st.warning("Impact indisponible : aucun prix associé aux locations terminées.")
    taux = find_default_rate(delays, seuils)
    thresholds = pd.DataFrame(
        {"threshold": seuils, "percentile": [1 - taux[classe] for classe in CLASSES]},
        index=pd.Index(CLASSES, name="checkin_type"),
    )
    with droite:
        afficher_graphique_retards(delays, thresholds)
        st.caption("Lignes pointillées : seuils ; lignes en pointillés fins : moyennes.")
        precedentes = delays.dropna(subset=["previous_ended_rental_id", "time_delta_with_previous_rental_in_minutes"])
        st.subheader("Comparaison avec les locations précédentes")
        st.caption("Locations terminées dont l'intervalle avec la location précédente est connu.")
        for classe in CLASSES:
            intervalles = precedentes.loc[precedentes["checkin_type"] == classe, "time_delta_with_previous_rental_in_minutes"]
            n = int((intervalles < thresholds.loc[classe, "threshold"]).sum())
            st.write(f"{classe.capitalize()} : {n} intervalle(s) sur {len(intervalles)} sous le seuil.")


def afficher_prediction(pricing, api_url):
    st.title("Prédictions de prix")
    st.caption(f"API : {api_url}")
    nb_voitures = st.number_input("Nombre de voitures", min_value=1, max_value=3, value=1, step=1)
    voitures = []
    with st.form("prediction"):
        for i in range(nb_voitures):
            st.subheader(f"Voiture {i + 1}")
            colonnes = st.columns(2)
            valeurs = {}
            for j, feature in enumerate(FEATURES):
                with colonnes[j % 2]:
                    if feature in ("mileage", "engine_power"):
                        valeurs[feature] = st.number_input(
                            feature, min_value=0, value=int(pricing[feature].median()),
                            step=1, key=f"voiture_{i}_{feature}",
                        )
                    else:
                        options = sorted(pricing[feature].dropna().unique().tolist())
                        valeurs[feature] = st.selectbox(feature, options, key=f"voiture_{i}_{feature}")
            voitures.append([valeurs[feature] for feature in FEATURES])
        envoyer = st.form_submit_button("Prédire les prix")
    if envoyer:
        try:
            response = requests.post(f"{api_url.rstrip('/')}/predict", json={"input": voitures}, timeout=30)
            response.raise_for_status()
            predictions = response.json()["predictions"]
            if not isinstance(predictions, list) or len(predictions) != len(voitures):
                raise ValueError("La réponse ne contient pas une prédiction par voiture.")
            if any(not isinstance(prix, Real) or isinstance(prix, bool) or not isfinite(prix) for prix in predictions):
                raise ValueError("La réponse contient une prédiction non numérique ou non finie.")
        except (requests.RequestException, ValueError, KeyError) as exc:
            st.error(f"Impossible d'obtenir les prédictions : {exc}")
        else:
            for i, prix in enumerate(predictions, start=1):
                st.success(f"Voiture {i} : {prix:.2f} € / jour")


def main():
    st.set_page_config(page_title="Getaround", layout="wide")
    data_dir = Path(os.getenv("DATA_DIR", str(PROJECT_DIR / "data")))
    if not data_dir.is_absolute():
        data_dir = PROJECT_DIR / data_dir
    # api_url = os.getenv("API_URL", "http://127.0.0.1:8000")  # il est au début du fichier 
    try:
        delays, pricing, mapping = load_data(data_dir)
        jointure = join_pricing(delays, pricing, mapping)
        if delays.loc[delays["state"].eq("ended")].groupby("checkin_type")["delay_at_checkout_in_minutes"].count().reindex(CLASSES, fill_value=0).eq(0).any():
            raise ValueError("Les deux types de check-in doivent avoir des retards renseignés.")
    except (OSError, ValueError, KeyError, pd.errors.ParserError) as exc:
        st.error(f"Impossible de charger les données : {exc}")
        st.stop()
    analyse, prediction = st.tabs(["Analyse des retards", "Prédictions de prix"])
    with analyse:
        non_associees = int(jointure["rental_price_per_day"].isna().sum())
        if non_associees:
            st.warning(f"{non_associees} locations n'ont pas de prix associé et sont exclues des calculs de CA.")
        afficher_analyse(delays, jointure)
    with prediction:
        afficher_prediction(pricing, api_url)


if __name__ == "__main__":
    main()

