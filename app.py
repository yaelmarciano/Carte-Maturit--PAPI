import gzip
import re
import folium
from folium.plugins import Fullscreen
import geopandas as gpd
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

# Configuration de la page Streamlit (mode large)
st.set_page_config(
    page_title="Carte interactive des phases de maturité des PAPI",
    layout="wide"
)

# --- EN-TÊTE ET LÉGENDE ---
st.title("Carte interactive des phases de maturité des PAPI à l'échelle communale")
st.subheader("Sources : Géorisques & Contours administratifs des communes (IGN)")

st.markdown("""
Cette carte recense les communes couvertes par un Programme d'Actions de Prévention des Inondations (PAPI) selon les données **Géorisques**, en précisant pour chaque commune (et code INSEE) le nom du dispositif, son année de déploiement et sa phase d'avancement. *Lorsqu'une commune est couverte par plusieurs PAPI, seule la phase de maturité la plus avancée est retenue.*

**Légende des phases de maturité :**
* 🔴 **Rouge / Orange — PEP (Phase 1) :** Programme d'Études Préalables (diagnostic et élaboration de la stratégie).
* 🔵 **Bleu — Premier PAPI (Phase 2) :** Premier programme d'actions opérationnel mis en œuvre sur le territoire.
* 🟢 **Vert — PAPI Mature (Phase 3) :** PAPI renouvelé ou consolidé (démarche de prévention aboutie et pérenne).
""")

# Chargement et traitement des données (optimisé avec le cache pour aller plus vite)
@st.cache_data
def load_data():
    print("1. Chargement et traitement du fichier Excel (Ref_PAPI_maturité.xlsx)...")
    df_excel = pd.read_excel('Ref_PAPI_maturité.xlsx')
    df_excel['Code INSEE'] = df_excel['Code INSEE'].astype(str).str.strip().str.zfill(5)
    
    priorite_maturite = {
        'PEP (phase 1)': 1,
        'Premier PAPI (phase 2)': 2,
        'PAPI Mature (phase 3)': 3
    }
    df_excel['priorite'] = df_excel['Maturité du projet'].map(priorite_maturite).fillna(0)
    df_excel = df_excel.sort_values(by='priorite', ascending=False)
    df_unique = df_excel.drop_duplicates(subset=['Code INSEE'], keep='first').copy()

    print("2. Chargement du fichier géographique...")
    with gzip.open("communes-100m.geojson.gz", "rb") as f:
        gdf_communes = gpd.read_file(f)

    if gdf_communes.crs is not None:
        gdf_communes = gdf_communes.to_crs(epsg=4326)

    colonne_code = "code"
    for col in ["code", "INSEE_COM", "insee", "code_insee"]:
        if col in gdf_communes.columns:
            colonne_code = col
            break

    colonne_nom = "nom"
    for col in ["nom", "NOM", "nom_commune", "NOM_COMM", "libelle", "LIBELLE"]:
        if col in gdf_communes.columns:
            colonne_nom = col
            break

    gdf_communes[colonne_code] = gdf_communes[colonne_code].astype(str).str.strip().str.zfill(5)

    print("3. Fusion des données...")
    gdf_merged = gdf_communes.merge(df_unique, left_on=colonne_code, right_on='Code INSEE', how='inner')
    
    return gdf_merged, colonne_code, colonne_nom

# Indicateur de chargement dans l'application
with st.spinner("Chargement des données en cours..."):
    gdf_merged, colonne_code, colonne_nom = load_data()

# Séparation des géographies selon leur niveau de maturité
gdf_pep = gdf_merged[gdf_merged['Maturité du projet'] == 'PEP (phase 1)'].copy()
gdf_papi_1 = gdf_merged[gdf_merged['Maturité du projet'] == 'Premier PAPI (phase 2)'].copy()
gdf_papi_mat = gdf_merged[gdf_merged['Maturité du projet'] == 'PAPI Mature (phase 3)'].copy()

# Fonctions de style
def style_pep(feature):
    return {"fillColor": "#e6550d", "fillOpacity": 0.75, "color": "#FFFFFF", "weight": 0.5}

def style_papi_1(feature):
    return {"fillColor": "#1f77b4", "fillOpacity": 0.75, "color": "#FFFFFF", "weight": 0.5}

def style_papi_mat(feature):
    return {"fillColor": "#2ca02c", "fillOpacity": 0.75, "color": "#FFFFFF", "weight": 0.5}

print("4. Génération de la carte interactive...")
m = folium.Map(tiles="OpenStreetMap")

Fullscreen(
    position="topleft",
    title="Plein écran",
    title_cancel="Quitter",
    force_separate_button=True,
).add_to(m)

fields_to_show = [colonne_nom, colonne_code, 'CAISSE REGIONALE', 'PAPI correspondant', 'Maturité du projet']
aliases_to_show = ["Commune :", "Code INSEE :", "Caisse Régionale :", "PAPI :", "Maturité :"]

if not gdf_pep.empty:
    folium.GeoJson(
        gdf_pep,
        name="PEP (phase 1) - Rouge/Orange",
        style_function=style_pep,
        tooltip=folium.GeoJsonTooltip(fields=fields_to_show, aliases=aliases_to_show, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_to_show, aliases=aliases_to_show, localize=True, labels=True),
    ).add_to(m)

if not gdf_papi_1.empty:
    folium.GeoJson(
        gdf_papi_1,
        name="Premier PAPI (phase 2) - Bleu",
        style_function=style_papi_1,
        tooltip=folium.GeoJsonTooltip(fields=fields_to_show, aliases=aliases_to_show, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_to_show, aliases=aliases_to_show, localize=True, labels=True),
    ).add_to(m)

if not gdf_papi_mat.empty:
    folium.GeoJson(
        gdf_papi_mat,
        name="PAPI Mature (phase 3) - Vert",
        style_function=style_papi_mat,
        tooltip=folium.GeoJsonTooltip(fields=fields_to_show, aliases=aliases_to_show, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_to_show, aliases=aliases_to_show, localize=True, labels=True),
    ).add_to(m)

folium.LayerControl(position="topright", collapsed=False).add_to(m)

toutes_geometries = pd.concat([gdf_pep, gdf_papi_1, gdf_papi_mat])
if not toutes_geometries.empty:
    minx, miny, maxx, maxy = toutes_geometries.total_bounds
    m.fit_bounds([[miny, minx], [maxy, maxx]])

# Affichage final de la carte dans Streamlit
st_folium(m, use_container_width=True, height=650)
