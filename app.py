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

# --- EN-TÊTE ET EXPLICATIONS DÉTAILLÉES ---
st.title("Carte interactive des phases de maturité des PAPI à l'échelle communale")
st.subheader("Croisement des données officielles (Géorisques) et des données complémentaires (IA)")

st.markdown("""
Cette application cartographie les communes couvertes par un Programme d'Actions de Prévention des Inondations (PAPI) selon leur phase de maturité :
* **PEP (Phase 1) :** Programme d'Études Préalables (diagnostic et élaboration de la stratégie).
* **Premier PAPI (Phase 2) :** Premier programme d'actions opérationnel mis en œuvre sur le territoire.
* **PAPI Mature (Phase 3) :** PAPI renouvelé ou consolidé (démarche de prévention aboutie et pérenne).

### 🔍 Origine et fiabilité des sources :
1. **Sources Officielles / Géorisques (Couleurs Vives) :** 
   Données officielles et fiables confirmées. La liste est toutefois potentiellement non exhaustive. *(Les contours épousent la couleur vive correspondante).*
2. **Sources Complémentaires / Détection IA (Couleurs Pastel) :** 
   Données indicatives issues d'une analyse complémentaire par IA pour compléter la couverture non exhaustive de Géorisques. **À prendre avec précaution :** la fiabilité n'est pas garantie à 100 %, que ce soit sur la présence effective de la commune ou sur le PAPI associé. *(Teintes plus claires avec contours assortis).*
""")

# Chargement et traitement des données (optimisé avec le cache Streamlit)
@st.cache_data
def load_data():
    print("1. Chargement et traitement des fichiers Excel...")

    # --- A. Fichier principal (Référence - Couleurs vives) ---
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

    # --- B. Fichier complémentaire (IA - Couleurs pastel) ---
    df_comp = pd.read_excel('Complémentaire - Communes_PAPI_à_vérifier.xlsx')
    df_comp['CODE INSEE COMMUNE'] = df_comp['CODE INSEE COMMUNE'].astype(str).str.strip().str.zfill(5)
    df_comp['priorite'] = df_comp['Maturité du projet'].map(priorite_maturite).fillna(0)
    df_comp = df_comp.sort_values(by='priorite', ascending=False)
    df_comp_unique = df_comp.drop_duplicates(subset=['CODE INSEE COMMUNE'], keep='first').copy()

    print("2. Chargement du fichier géographique (communes-100m.geojson.gz)...")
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

    print("3. Fusions géographiques des deux jeux de données...")
    # Fusion Fichier Principal
    gdf_merged_main = gdf_communes.merge(df_unique, left_on=colonne_code, right_on='Code INSEE', how='inner')
    
    # Fusion Fichier Complémentaire
    gdf_merged_comp = gdf_communes.merge(df_comp_unique, left_on=colonne_code, right_on='CODE INSEE COMMUNE', how='inner')
    
    return gdf_merged_main, gdf_merged_comp, colonne_code, colonne_nom

# Indicateur de chargement dans l'application
with st.spinner("Chargement des données géographiques et des fichiers Excel en cours..."):
    gdf_merged_main, gdf_merged_comp, colonne_code, colonne_nom = load_data()

# Séparation des géographies par niveau de maturité (Principal)
gdf_pep_main = gdf_merged_main[gdf_merged_main['Maturité du projet'] == 'PEP (phase 1)'].copy()
gdf_papi_1_main = gdf_merged_main[gdf_merged_main['Maturité du projet'] == 'Premier PAPI (phase 2)'].copy()
gdf_papi_mat_main = gdf_merged_main[gdf_merged_main['Maturité du projet'] == 'PAPI Mature (phase 3)'].copy()

# Séparation des géographies par niveau de maturité (Complémentaire / IA)
gdf_pep_comp = gdf_merged_comp[gdf_merged_comp['Maturité du projet'] == 'PEP (phase 1)'].copy()
gdf_papi_1_comp = gdf_merged_comp[gdf_merged_comp['Maturité du projet'] == 'Premier PAPI (phase 2)'].copy()
gdf_papi_mat_comp = gdf_merged_comp[gdf_merged_comp['Maturité du projet'] == 'PAPI Mature (phase 3)'].copy()

# --- Fonctions de style (Contours et remplissage assortis) ---
# 1. Couleurs Vives (Principal / Géorisques)
def style_pep(feature): return {"fillColor": "#e6550d", "fillOpacity": 0.75, "color": "#e6550d", "weight": 0.8}
def style_papi_1(feature): return {"fillColor": "#1f77b4", "fillOpacity": 0.75, "color": "#1f77b4", "weight": 0.8}
def style_papi_mat(feature): return {"fillColor": "#2ca02c", "fillOpacity": 0.75, "color": "#2ca02c", "weight": 0.8}

# 2. Couleurs Pastel (Complémentaire / IA)
def style_pep_pastel(feature): return {"fillColor": "#fdbb84", "fillOpacity": 0.75, "color": "#fdbb84", "weight": 0.8}
def style_papi_1_pastel(feature): return {"fillColor": "#9ecae1", "fillOpacity": 0.75, "color": "#9ecae1", "weight": 0.8}
def style_papi_mat_pastel(feature): return {"fillColor": "#74c476", "fillOpacity": 0.75, "color": "#74c476", "weight": 0.8}

print("4. Génération de la carte interactive...")
m = folium.Map(tiles="OpenStreetMap")

Fullscreen(
    position="topleft",
    title="Plein écran",
    title_cancel="Quitter",
    force_separate_button=True,
).add_to(m)

# Champs pour les popups
fields_main = [colonne_nom, colonne_code, 'CAISSE REGIONALE', 'PAPI correspondant', 'Maturité du projet']
aliases_main = ["Commune :", "Code INSEE :", "Caisse Régionale :", "PAPI :", "Maturité :"]

fields_comp = [colonne_nom, 'CODE INSEE COMMUNE', 'CAISSE REGIONALE', 'PAPI correspondant', 'Maturité du projet']
aliases_comp = ["Commune :", "Code INSEE :", "Caisse Régionale (Compl.) :", "PAPI (Compl.) :", "Maturité (Compl.) :"]

# --- Ajout des couches PRINCIPALES (Vives) ---
if not gdf_pep_main.empty:
    folium.GeoJson(
        gdf_pep_main,
        name="PEP (Géorisques) - Orange Vif",
        style_function=style_pep,
        tooltip=folium.GeoJsonTooltip(fields=fields_main, aliases=aliases_main, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_main, aliases=aliases_main, localize=True, labels=True),
    ).add_to(m)

if not gdf_papi_1_main.empty:
    folium.GeoJson(
        gdf_papi_1_main,
        name="Premier PAPI (Géorisques) - Bleu Vif",
        style_function=style_papi_1,
        tooltip=folium.GeoJsonTooltip(fields=fields_main, aliases=aliases_main, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_main, aliases=aliases_main, localize=True, labels=True),
    ).add_to(m)

if not gdf_papi_mat_main.empty:
    folium.GeoJson(
        gdf_papi_mat_main,
        name="PAPI Mature (Géorisques) - Vert Vif",
        style_function=style_papi_mat,
        tooltip=folium.GeoJsonTooltip(fields=fields_main, aliases=aliases_main, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_main, aliases=aliases_main, localize=True, labels=True),
    ).add_to(m)

# --- Ajout des couches COMPLÉMENTAIRES (Pastel / IA) ---
if not gdf_pep_comp.empty:
    folium.GeoJson(
        gdf_pep_comp,
        name="PEP (Complémentaire IA) - Orange Pastel",
        style_function=style_pep_pastel,
        tooltip=folium.GeoJsonTooltip(fields=fields_comp, aliases=aliases_comp, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_comp, aliases=aliases_comp, localize=True, labels=True),
    ).add_to(m)

if not gdf_papi_1_comp.empty:
    folium.GeoJson(
        gdf_papi_1_comp,
        name="Premier PAPI (Complémentaire IA) - Bleu Pastel",
        style_function=style_papi_1_pastel,
        tooltip=folium.GeoJsonTooltip(fields=fields_comp, aliases=aliases_comp, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_comp, aliases=aliases_comp, localize=True, labels=True),
    ).add_to(m)

if not gdf_papi_mat_comp.empty:
    folium.GeoJson(
        gdf_papi_mat_comp,
        name="PAPI Mature (Complémentaire IA) - Vert Pastel",
        style_function=style_papi_mat_pastel,
        tooltip=folium.GeoJsonTooltip(fields=fields_comp, aliases=aliases_comp, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_comp, aliases=aliases_comp, localize=True, labels=True),
    ).add_to(m)

folium.LayerControl(position="topright", collapsed=False).add_to(m)

# Centrage automatique de la carte sur l'ensemble des données combinées
toutes_geometries = pd.concat([gdf_pep_main, gdf_papi_1_main, gdf_papi_mat_main, gdf_pep_comp, gdf_papi_1_comp, gdf_papi_mat_comp])
if not toutes_geometries.empty:
    minx, miny, maxx, maxy = toutes_geometries.total_bounds
    m.fit_bounds([[miny, minx], [maxy, maxx]])

# Affichage final de la carte dans Streamlit
st_folium(m, use_container_width=True, height=650)
