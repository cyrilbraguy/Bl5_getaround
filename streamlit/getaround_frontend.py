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
AFFICHAGE = ("connect", "mobile")  # ordre d'affichage dans l'interface
COULEURS = {"mobile": "blue", "connect": "red"}
ORDRE_TRACES = ["mobile", "connect"]  # connect est tracé en dernier, donc devant ; la légende est inversée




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
    moyenne_globale = sub_delays["delay_at_checkout_in_minutes"].mean()
    fig = px.histogram(
        sub_delays, x="delay_at_checkout_in_minutes", color="checkin_type",
        title=(f"Retards de restitution des véhicules terminés<br>"
               f"Moyenne globale : {format_duration(moyenne_globale)}"),
        labels={"delay_at_checkout_in_minutes": "Retard (minutes)", "checkin_type": "Check-in"},
        color_discrete_map=COULEURS, category_orders={"checkin_type": ORDRE_TRACES},
        opacity=0.5, barmode="overlay", range_x=[-400, 720], nbins=400,
    )
    fig.update_traces(xbins=dict(size=10))
    for trace in fig.data:
        classe = trace.name
        moyenne = sub_delays.loc[
            sub_delays["checkin_type"] == classe, "delay_at_checkout_in_minutes"
        ].mean()
        fig.add_vline(x=moyenne, line_color=trace.marker.color)
        fig.add_vline(x=seuils[classe], line_color=trace.marker.color, line_dash="dash")
        trace.name = f"{classe} (moyenne : {format_duration(moyenne)}, seuil : {format_duration(seuils[classe])})"
    return placer_legende_sous_titre(fig)


def placer_legende_sous_titre(fig):
    """Place la légende horizontale entre le titre et le graphique."""
    fig.update_layout(
        title=dict(y=0.97, yanchor="top"),
        legend=dict(orientation="h", x=0, xanchor="left", y=1.0, yanchor="bottom", title_text="",
                    traceorder="reversed"),
        margin=dict(t=150),
    )
    return fig


def _taux_retard_suivant(df):
    """Taux (%) et nombre de locations suivies avec delay_at_next_checkin > 0, par type de check-in."""
    suivies = df.dropna(subset=["delay_at_next_checkin_in_minutes"])
    resultat = {}
    for classe in CLASSES:
        retards = suivies.loc[suivies["checkin_type"] == classe, "delay_at_next_checkin_in_minutes"]
        resultat[classe] = (float((retards > 0).mean() * 100) if len(retards) else 0.0, int((retards > 0).sum()))
    return resultat


def _legende_taux_retard(fig, df):
    taux = _taux_retard_suivant(df)
    fig.for_each_trace(
        lambda t: t.update(name=f"{t.name} (delay > 0 : {taux[t.name][0]:.1f} %, n = {taux[t.name][1]})")
        if t.name in taux else None
    )
    return fig


def plot_histo_delay_checkin_next_shifted(df_delays_merged_shifted):
    fig = px.histogram(
        df_delays_merged_shifted,
        x="delay_at_next_checkin_in_minutes",
        color="checkin_type",
        color_discrete_map=COULEURS,
        category_orders={"checkin_type": ORDRE_TRACES},
        opacity=0.5,
        barmode="overlay",
        range_x=[-800, 720],
        nbins=400,
        title="Locations suivies par type de checkin<br>"
              "<sup>delay at next checkin : si positif, la voiture est rendue en retard</sup>",
    )
    fig.update_traces(xbins=dict(size=30))
    return placer_legende_sous_titre(_legende_taux_retard(fig, df_delays_merged_shifted))


def plot_histo_deltas_next(df_delays_merged_shifted):
    fig = px.histogram(
        df_delays_merged_shifted,
        x="time_delta_with_next_rental_in_minutes",
        color="checkin_type",
        color_discrete_map=COULEURS,
        category_orders={"checkin_type": ORDRE_TRACES},
        opacity=0.5,
        barmode="overlay",
        range_x=[0, 1000],
        nbins=400,
        title="Délais avec la location suivante<br>"
              "<sup>time delta with next rental : seuil ajouté aux délais inférieurs au threshold</sup>",
    )
    fig.update_traces(xbins=dict(size=30))
    return placer_legende_sous_titre(_legende_taux_retard(fig, df_delays_merged_shifted))


def afficher_graphique(fig, cle_zoom, hauteur=500):
    post_script = """
    const graph = document.getElementById('{plot_id}');
    const storageKey = "getaround_zoom_CLE";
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
    """.replace("CLE", cle_zoom)
    fig.update_layout(uirevision=cle_zoom, height=hauteur - 10)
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
        height=hauteur,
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
    """ calcul le montant total de CA généré par les retards pour chaque type de check-in
    pour les retards >0 """
    seuils = _valeurs_par_classe(thresholds)
    jointure_sub = jointure[jointure['state'] == 'ended']
    df_retards = jointure_sub[
        ((jointure_sub['checkin_type'] == 'mobile') & (jointure_sub['delay_at_checkout_in_minutes'] > seuils['mobile']))
        | ((jointure_sub['checkin_type'] == 'connect') & (jointure_sub['delay_at_checkout_in_minutes'] > seuils['connect']))
    ]
    retard_ca_part = (df_retards['delay_at_checkout_in_minutes'] * df_retards['rental_price_per_day'] / (24 * 60)).sum()
    return retard_ca_part

def simulate_threshold(df_delays_merged, thresholds):
    """Ajoute le threshold au delta avec la location suivante lorsque delta < threshold.

    thresholds : nombre commun ou liste de 2 valeurs dans l'ordre [connect, mobile].
    """
    if isinstance(thresholds, (int, float)):
        thresholds = [thresholds, thresholds]
    elif not isinstance(thresholds, list) or len(thresholds) != 2:
        raise ValueError("Le threshold doit être un nombre ou une liste de 2 éléments [connect, mobile]")
    df_temp = df_delays_merged.copy()
    df_temp["threshold"] = 0.0
    for checkin_type, threshold in zip(["connect", "mobile"], thresholds):
        masque = df_temp["checkin_type"] == checkin_type
        df_type = df_temp.loc[masque].copy()
        df_type["threshold"] = float(threshold)
        a_decaler = df_type["time_delta_with_next_rental_in_minutes"] < threshold
        df_type.loc[a_decaler, "time_delta_with_next_rental_in_minutes"] += threshold
        df_type["delay_at_next_checkin_in_minutes"] = (
            df_type["delay_at_checkout_in_minutes"] - df_type["time_delta_with_next_rental_in_minutes"]
        )
        df_temp.loc[masque] = df_type
    return df_temp


def nb_locations_impactees(df_delays_merged_shifted_next):
    return df_delays_merged_shifted_next.loc[
        df_delays_merged_shifted_next["delay_at_next_checkin_in_minutes"] > 0, "rental_id"
    ].nunique()


def pourcentage_locations_impactees(df_delays_merged_shifted_next):
    """Retourne le pourcentage et le nombre de locations impactées (delay at next checkin > 0)."""
    nb_impactees = nb_locations_impactees(df_delays_merged_shifted_next)
    nb_total = df_delays_merged_shifted_next["rental_id"].nunique()
    return (nb_impactees / nb_total * 100 if nb_total else 0.0), nb_impactees


def impact_threshold_revenu(df_delays_merged_shifted_next, df_delays_merged_next, ca_par_checkin):
    """Impact du threshold sur le revenu pour les locations suivies, par type de check-in.

    Les locations impactées sont celles dont le delta initial (df_delays_merged_next)
    est inférieur au threshold ; chacune compte threshold * rental_price / (24 * 60).
    Les deux dataframes doivent avoir le même index et la colonne rental_price
    (rental_price_per_day de la voiture). ca_par_checkin : chiffre d'affaires des
    retards par type de check-in, qui sert de base au pourcentage de CA.
    """
    df = df_delays_merged_shifted_next
    delta_initial = df_delays_merged_next.loc[df.index, "time_delta_with_next_rental_in_minutes"]
    impactees = df.loc[delta_initial < df["threshold"]]
    impact = impactees["rental_price"] * impactees["threshold"] / (24 * 60)
    resultat = pd.DataFrame({
        "nb": impactees.groupby("checkin_type").size(),
        "suivies": df.groupby("checkin_type").size(),
        "impact": impact.groupby(impactees["checkin_type"]).sum(),
        "ca": pd.Series(ca_par_checkin),
    }).reindex(list(AFFICHAGE)).fillna(0)
    resultat.loc["total"] = resultat.sum()
    resultat["% locations"] = (resultat["nb"] / resultat["suivies"] * 100).where(resultat["suivies"] > 0, 0.0)
    resultat["% CA"] = (resultat["impact"] / resultat["ca"] * 100).where(resultat["ca"] > 0, 0.0)
    return resultat[["nb", "% locations", "ca", "impact", "% CA"]]


@st.cache_data
def simuler_threshold(_df_delays_merged, thresholds):
    """Calcule df_delays_merged_shifted ; seul le tuple de thresholds sert de clé de cache."""
    return simulate_threshold(_df_delays_merged, list(thresholds))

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


def _initialiser_thresholds():
    if "th_global_actif" not in st.session_state:
        st.session_state["th_global_actif"] = True
        for cle in ("global", *CLASSES):
            st.session_state[f"th_seuil_{cle}"] = 0


def _modifier_threshold():
    if st.session_state["th_global_actif"]:
        for classe in CLASSES:
            st.session_state[f"th_seuil_{classe}"] = st.session_state["th_seuil_global"]


def _afficher_ligne_threshold(classe, global_actif):
    colonnes = st.columns([1.3, 2.9], vertical_alignment="center")
    with colonnes[0]:
        if classe == "global":
            st.checkbox("Global", key="th_global_actif", on_change=_modifier_threshold)
        else:
            st.write(classe.capitalize())
    with colonnes[1]:
        st.number_input(
            "Threshold (min)", min_value=0, step=1, key=f"th_seuil_{classe}",
            disabled=(classe == "global") != global_actif,
            on_change=_modifier_threshold, label_visibility="collapsed",
        )


def _tableau_taux_retards(df_next_initial, df_next_shifted):
    """Nombre et % de locations suivies avec delay at next checkin > 0, avant et après threshold."""
    lignes = []
    for libelle, classes in (*[(c, [c]) for c in AFFICHAGE], ("total", list(CLASSES))):
        ligne = {"checkin": libelle}
        for nom, df in (("avant", df_next_initial), ("après", df_next_shifted)):
            sous_ensemble = df.loc[df["checkin_type"].isin(classes)]
            nb = int((sous_ensemble["delay_at_next_checkin_in_minutes"] > 0).sum())
            ligne[f"nb {nom}"] = nb
            ligne[f"% {nom}"] = round(nb / len(sous_ensemble) * 100, 2) if len(sous_ensemble) else 0.0
        lignes.append(ligne)
    return pd.DataFrame(lignes).set_index("checkin")


def afficher_analyse(delays, jointure):
    df_merged = delays.assign(rental_price=jointure["rental_price_per_day"].to_numpy())
    # une ligne par location terminée, sans doublon issu de la jointure sur la location suivante
    retards = delays.loc[delays["state"].eq("ended") & delays["checkin_type"].isin(CLASSES)]
    retards = retards.drop_duplicates("rental_id")
    _initialiser_seuils(retards)
    _initialiser_thresholds()
    st.title("Getaround : analyse des retards")
    gauche, droite = st.columns([1, 1.3])
    with gauche:
        st.subheader("Analyse des retards de restitution")
        st.caption("Cochez Global pour appliquer un seuil unique ; décochez pour régler chaque classe.")
        entetes = st.columns([1.3, 1.4, 1, 1.5])
        for colonne, libelle in zip(entetes, ["", "Fréquence retards (%)", "Nb retards", "Seuil délai (min)"]):
            colonne.markdown(f"**{libelle}**")
        seuils = [st.session_state[f"seuil_{classe}"] for classe in CLASSES]
        n_m, n_c = calcule_nombre_retards(retards, seuils)
        global_actif = st.session_state["global_actif"]
        _afficher_ligne(retards, "global", n_m + n_c, not global_actif, global_actif)
        _afficher_ligne(retards, "connect", n_c, global_actif, global_actif)
        _afficher_ligne(retards, "mobile", n_m, global_actif, global_actif)
        st.caption(
            "Fréquence observée parmi les retards renseignés. Les valeurs sont recalculées "
            "après chaque modification ; les égalités peuvent modifier le taux demandé. "
            "En réactivant Global, le dernier seuil global est réappliqué."
        )

        st.subheader("Définition du threshold")
        st.markdown("**Seuil délai (min)** entre deux locations")
        th_global_actif = st.session_state["th_global_actif"]
        for classe in ("global", *AFFICHAGE):
            _afficher_ligne_threshold(classe, th_global_actif)
        # simulate_threshold attend l'ordre [connect, mobile]
        thresholds = [st.session_state["th_seuil_connect"], st.session_state["th_seuil_mobile"]]
        df_delays_merged_shifted = simuler_threshold(df_merged, tuple(thresholds))
        mask_next = df_delays_merged_shifted["delay_at_next_checkin_in_minutes"].notna()
        df_delays_merged_shifted_next = df_delays_merged_shifted[mask_next]
        df_delays_merged_next = df_merged[mask_next]
        df_merged_initial_next = simuler_threshold(df_merged, (0, 0)).loc[mask_next]

        st.subheader("Taux de retards des restitutions")
        st.caption("Locations suivies dont la voiture est rendue en retard à l'enregistrement suivant (delay > 0).")
        st.dataframe(_tableau_taux_retards(df_merged_initial_next, df_delays_merged_shifted_next), width="stretch")

        st.subheader("Locations impactées")
        lignes = []
        for libelle, classes in (*[(c, [c]) for c in AFFICHAGE], ("total", list(CLASSES))):
            sous_ensemble = df_delays_merged_shifted_next.loc[df_delays_merged_shifted_next["checkin_type"].isin(classes)]
            pourcentage, nb = pourcentage_locations_impactees(sous_ensemble)
            lignes.append({"checkin": libelle, "locations suivies": sous_ensemble["rental_id"].nunique(),
                           "impactées": nb, "taux (%)": round(pourcentage, 2)})
        st.dataframe(pd.DataFrame(lignes).set_index("checkin"), width="stretch")

        st.subheader("Impact sur revenu")
        locations = jointure.loc[
            jointure["state"].eq("ended") & jointure["checkin_type"].isin(CLASSES)
        ]
        if locations["rental_price_per_day"].notna().any():
            impact = impact_threshold_revenu(
                df_delays_merged_shifted_next, df_delays_merged_next,
                {classe: calcul_retard_ca_part(locations[locations["checkin_type"] == classe], 0) for classe in CLASSES},
            )
            st.markdown("**Impact du threshold** (threshold × prix journalier / 1 440, locations suivies dont le délai est inférieur au threshold)")
            st.dataframe(
                impact.rename(columns={
                    "nb": "locations impactées", "% locations": "% des locations suivies",
                    "ca": "chiffre d'affaires (€)",
                    "impact": "impact (€)", "% CA": "% du chiffre d'affaires",
                }).round({"chiffre d'affaires (€)": 2, "impact (€)": 2, "% des locations suivies": 2, "% du chiffre d'affaires": 2}),
                width="stretch",
            )
            st.caption(
                "Chiffre d'affaires : celui des retards (retards > 0, durée × prix journalier / 1 440) du type. "
                "% des locations suivies : normé par le nombre de locations suivies du type. "
                "% du chiffre d'affaires : impact normé par ce chiffre d'affaires. "
                "Estimation ; les locations sans prix associé sont exclues et la correspondance voitures/tarifs est indicative."
            )
        else:
            st.warning("Impact indisponible : aucun prix associé aux locations terminées.")
    with droite:
        afficher_graphique(affiche_retards(retards, seuils), "retards")
        precedentes = retards.dropna(subset=["time_delta_with_next_rental_in_minutes"])
        st.caption(
            "Trait plein : moyenne ; pointillés : seuil. Intervalles avec la location suivante sous le seuil : "
            + ", ".join(
                f"{classe} {int((precedentes.loc[precedentes['checkin_type'] == classe, 'time_delta_with_next_rental_in_minutes'] < seuil).sum())}"
                f" / {int((precedentes['checkin_type'] == classe).sum())}"
                for classe, seuil in sorted(zip(CLASSES, seuils), key=lambda t: AFFICHAGE.index(t[0]))
            )
        )
        afficher_graphique(plot_histo_delay_checkin_next_shifted(df_delays_merged_shifted), "suivies")
        afficher_graphique(plot_histo_deltas_next(df_delays_merged_shifted), "deltas")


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

