import gzip
import re
import folium
from folium.plugins import Fullscreen
import geopandas as gpd
import pandas as pd

print("1. Chargement et traitement du fichier Excel (Ref_PAPI_maturité.xlsx)...")
df_excel = pd.read_excel('Ref_PAPI_maturité.xlsx')

# Nettoyage et formatage du Code INSEE sur 5 caractères
df_excel['Code INSEE'] = df_excel['Code INSEE'].astype(str).str.strip().str.zfill(5)

# Définition de la hiérarchie de maturité pour gérer les doublons (plus le chiffre est grand, plus c'est mature)
priorite_maturite = {
    'PEP (phase 1)': 1,
    'Premier PAPI (phase 2)': 2,
    'PAPI Mature (phase 3)': 3
}

# Attribution d'un score de priorité
df_excel['priorite'] = df_excel['Maturité du projet'].map(priorite_maturite).fillna(0)

# Tri par ordre décroissant de priorité pour garder le PAPI le plus mature en cas de doublon sur un code INSEE
df_excel = df_excel.sort_values(by='priorite', ascending=False)
df_unique = df_excel.drop_duplicates(subset=['Code INSEE'], keep='first').copy()

print(f"Nombre de communes uniques identifiées : {len(df_unique)}")

print("2. Chargement du fichier géographique (communes-100m.geojson (1).gz)...")
with gzip.open("communes-100m.geojson (1).gz", "rb") as f:
    gdf_communes = gpd.read_file(f)

if gdf_communes.crs is not None:
    gdf_communes = gdf_communes.to_crs(epsg=4326)
# Détection dynamique des colonnes du GeoJSON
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
# Formatage du code INSEE dans le GeoJSON
gdf_communes[colonne_code] = gdf_communes[colonne_code].astype(str).str.strip().str.zfill(5)

print("3. Fusion des données géographiques et du fichier Excel...")
gdf_merged = gdf_communes.merge(df_unique, left_on=colonne_code, right_on='Code INSEE', how='inner')

# Séparation des géographies selon leur niveau de maturité
gdf_pep = gdf_merged[gdf_merged['Maturité du projet'] == 'PEP (phase 1)'].copy()
gdf_papi_1 = gdf_merged[gdf_merged['Maturité du projet'] == 'Premier PAPI (phase 2)'].copy()
gdf_papi_mat = gdf_merged[gdf_merged['Maturité du projet'] == 'PAPI Mature (phase 3)'].copy()

# Fonctions de style (couleurs d'origine)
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

# Champs à afficher dans les popups et infobulles
fields_to_show = [colonne_nom, colonne_code, 'CAISSE REGIONALE', 'PAPI correspondant', 'Maturité du projet']
aliases_to_show = ["Commune :", "Code INSEE :", "Caisse Régionale :", "PAPI :", "Maturité :"]

# Couche 1 : PEP (Orange)
if not gdf_pep.empty:
    folium.GeoJson(
        gdf_pep,
        name="PEP (phase 1) - Orange",
        style_function=style_pep,
        tooltip=folium.GeoJsonTooltip(fields=fields_to_show, aliases=aliases_to_show, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_to_show, aliases=aliases_to_show, localize=True, labels=True),
    ).add_to(m)

# Couche 2 : Premier PAPI (Bleu)
if not gdf_papi_1.empty:
    folium.GeoJson(
        gdf_papi_1,
        name="Premier PAPI (phase 2) - Bleu",
        style_function=style_papi_1,
        tooltip=folium.GeoJsonTooltip(fields=fields_to_show, aliases=aliases_to_show, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_to_show, aliases=aliases_to_show, localize=True, labels=True),
    ).add_to(m)

# Couche 3 : PAPI Mature (Vert)
if not gdf_papi_mat.empty:
    folium.GeoJson(
        gdf_papi_mat,
        name="PAPI Mature (phase 3) - Vert",
        style_function=style_papi_mat,
        tooltip=folium.GeoJsonTooltip(fields=fields_to_show, aliases=aliases_to_show, localize=True),
        popup=folium.GeoJsonPopup(fields=fields_to_show, aliases=aliases_to_show, localize=True, labels=True),
    ).add_to(m)

folium.LayerControl(position="topright", collapsed=False).add_to(m)

# Centrage automatique de la carte sur les communes concernées
toutes_geometries = pd.concat([gdf_pep, gdf_papi_1, gdf_papi_mat])
if not toutes_geometries.empty:
    minx, miny, maxx, maxy = toutes_geometries.total_bounds
    m.fit_bounds([[miny, minx], [maxy, maxx]])

print("Carte générée avec succès !")
m
