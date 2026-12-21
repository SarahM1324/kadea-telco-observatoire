#!/usr/bin/env python
# coding: utf-8

# ### Étape 1 : Création de l'architecture de la base de données (ETL - Schéma SQLite)
# 
# Ce bloc de code initialise notre base SQLite (`observatoire.db`) et met en place l'ensemble des tables relationnelles du projet Kadea Telco.
# * **Architecture :** 7 tables interconnectées (provinces, territoires, opérateurs, antennes, points de vente e-money, indicateurs de synthèse et journal d'exécution).
# * **Robustesse :** Activation des contraintes de clés étrangères (`PRAGMA foreign_keys = ON`) et création d'index pour optimiser les performances des futures requêtes et du dashboard Power BI.

# In[1]:


import sqlite3
import os

# 1. Création des dossiers de travail si n'existent pas
os.makedirs("data/raw", exist_ok=True)
os.makedirs("data/processed", exist_ok=True)

DB_PATH = "observatoire.db"

def creer_base_de_donnees():
    """Crée la base SQLite et l'ensemble des tables relationnelles du projet MVP Kadea Telco."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Activation des clés étrangères dans SQLite (très important)
    cursor.execute("PRAGMA foreign_keys = ON;")

    # Script SQL complet pour toutes les tables
    script_sql = """
    -- 1. Table des Provinces
    CREATE TABLE IF NOT EXISTS provinces (
        adm1_pcode   TEXT PRIMARY KEY,
        province     TEXT NOT NULL,
        population   REAL
    );

    -- 2. Table des Territoires (Niveau administratif 2)
    CREATE TABLE IF NOT EXISTS territoires (
        adm2_pcode       TEXT PRIMARY KEY,
        territoire       TEXT NOT NULL,
        adm1_pcode       TEXT NOT NULL REFERENCES provinces(adm1_pcode),
        province         TEXT NOT NULL,
        superficie_km2   REAL,
        population       REAL
    );

    -- 3. Table des Opérateurs
    CREATE TABLE IF NOT EXISTS operateurs (
        operateur_id     INTEGER PRIMARY KEY,
        operateur        TEXT NOT NULL,
        mnc              TEXT
    );

    -- 4. Table des Antennes (OpenCellID)
    CREATE TABLE IF NOT EXISTS antennes (
        antenne_id       TEXT PRIMARY KEY,
        operateur_id     INTEGER REFERENCES operateurs(operateur_id),
        radio            TEXT NOT NULL,   -- 2G | 3G | 4G
        lon              REAL NOT NULL,
        lat              REAL NOT NULL,
        portee_km        REAL,
        adm2_pcode       TEXT REFERENCES territoires(adm2_pcode),
        source           TEXT NOT NULL
    );

    -- 5. Table des Points de Vente E-money (OSM)
    CREATE TABLE IF NOT EXISTS points_vente_emoney (
        pdv_id           TEXT PRIMARY KEY,
        type_pdv         TEXT NOT NULL,   -- Agent mobile money | Banque | ATM
        operateur_id     INTEGER REFERENCES operateurs(operateur_id),
        lon              REAL NOT NULL,
        lat              REAL NOT NULL,
        adm2_pcode       TEXT REFERENCES territoires(adm2_pcode),
        source           TEXT NOT NULL
    );

    -- 6. Table des Indicateurs par Territoire (Le cœur de Power BI !)
    CREATE TABLE IF NOT EXISTS indicateurs_territoire (
        adm2_pcode           TEXT PRIMARY KEY REFERENCES territoires(adm2_pcode),
        date_calcul          TEXT NOT NULL,
        population           REAL,
        nb_antennes          INTEGER,
        antennes_10k         REAL,
        nb_agents            INTEGER,
        agents_10k           REAL,
        pct_pop_zone_blanche REAL,
        dist_moy_agent_km    REAL,
        classe               TEXT     -- Bien couvert | À renforcer | Zone blanche
    );

    -- 7. Journal d'exécution (Pour l'automatisation Semaine 2)
    CREATE TABLE IF NOT EXISTS journal_execution (
        execution_id     INTEGER PRIMARY KEY AUTOINCREMENT,
        horodatage       TEXT NOT NULL,
        statut           TEXT NOT NULL,   -- OK | ERREUR
        message          TEXT
    );

    -- Index pour accélérer Power BI et les jointures
    CREATE INDEX IF NOT EXISTS idx_antennes_terr ON antennes(adm2_pcode);
    CREATE INDEX IF NOT EXISTS idx_pdv_terr ON points_vente_emoney(adm2_pcode);
    CREATE INDEX IF NOT EXISTS idx_terr_prov ON territoires(adm1_pcode);
    """

    # Exécution du script SQL global
    cursor.executescript(script_sql)

    conn.commit()
    conn.close()
    print("ok Base de données 'observatoire.db' et toutes les tables ont été créées avec succès !")

# Lancement de la fonction
creer_base_de_donnees()


# ### Étape 2 : Initialisation des données de référence (Seeding)
# 
# Ce bloc de code permet d'insérer les données de base (provinces et territoires de test) dans notre base SQLite. 
# * **Pourquoi cette étape ?** Pour que nos futures tables (antennes et points de vente) puissent s'y rattacher via les clés étrangères sans provoquer d'erreur.
# * **Bonne pratique :** Utilisation de `INSERT OR IGNORE` et d'une gestion d'erreurs (`try/except`) pour rendre le script exécutable plusieurs fois sans risque de doublons.

# In[2]:


import sqlite3

# ==========================================
# ÉTAPE 1 : Connexion à la base de données
# ==========================================
# On se connecte au fichier SQLite créé par le premier script
conn = sqlite3.connect("observatoire.db")
cursor = conn.cursor()

# Activer explicitement les clés étrangères (bonne pratique SQLite)
cursor.execute("PRAGMA foreign_keys = ON;")


# ==========================================
# ÉTAPE 2 : Définition des données de référence
# ==========================================
# Pour l'instant, on prépare un jeu de données minimal et propre 
# pour tester notre base (ex: Kinshasa et le Haut-Katanga).

provinces_data = [
    ("CD10", "Kinshasa", 15000000),
    ("CD71", "Haut-Katanga", 5500000)
]

territoires_data = [
    ("CD1001", "Ville de Kinshasa", "CD10", "Kinshasa", 9965, 15000000),
    ("CD7101", "Lubumbashi", "CD71", "Haut-Katanga", 747, 2500000)
]


# ==========================================
# ÉTAPE 3 : Insertion sécurisée dans les tables
# ==========================================
try:
    # 3.1. On remplit d'abord la table parente (provinces)
    # INSERT OR IGNORE évite de planter si les données existent déjà
    cursor.executemany("""
        INSERT OR IGNORE INTO provinces (adm1_pcode, province, population) 
        VALUES (?, ?, ?)
    """, provinces_data)

    # 3.2. Ensuite, on remplit la table fille (territoires)
    cursor.executemany("""
        INSERT OR IGNORE INTO territoires (adm2_pcode, territoire, adm1_pcode, province, superficie_km2, population) 
        VALUES (?, ?, ?, ?, ?, ?)
    """, territoires_data)

    # Validation des changements dans la base de données
    conn.commit()
    print("ok Données de référence (Provinces et Territoires) insérées avec succès !")

except Exception as e:
    # En cas de problème, on annule pour garder une base propre
    conn.rollback()
    print(f" Erreur lors de l'insertion : {e}")

finally:
    # Fermeture systématique de la connexion
    conn.close()


# ### Étape 3 : Initialisation de la table des opérateurs télécoms (Standard MCC/MNC)
# 
# Ce bloc de code insère les opérateurs mobiles actifs en RDC en utilisant leurs identifiants techniques universels (MCC/MNC).
# * **Standardisation :** L'indicatif pays de la RDC est le `630`. Chaque opérateur possède un code réseau unique (`01` pour Vodacom, `02` pour Orange, `03` pour Africell, `04` pour Airtel).
# * **Idempotence :** Utilisation de `INSERT OR IGNORE` pour sécuriser l'exécution multiple.

# In[3]:


import sqlite3

# ==========================================
# ÉTAPE 3 : Insertion / vérification des opérateurs télécoms (MCC/MNC)
# ==========================================
conn = sqlite3.connect("observatoire.db")
cursor = conn.cursor()
cursor.execute("PRAGMA foreign_keys = ON;")

# Les 4 vrais opérateurs de la RDC alignés sur les MNC OpenCelliD (1, 2, 86, 90)
operateurs_data = [
    (1, "Vodacom RDC", "63001"),
    (2, "Airtel RDC", "63002"),
    (86, "Orange RDC", "63086"),
    (90, "Africell RDC", "63090"),
]

try:
    # Nettoyage des éventuelles lignes parasites (63001..63004)
    cursor.execute("DELETE FROM operateurs WHERE operateur_id >= 63000;")

    # Insertion sécurisée avec les 3 colonnes exactes
    cursor.executemany(
        """
        INSERT OR IGNORE INTO operateurs (operateur_id, operateur, mnc)
        VALUES (?, ?, ?)
        """,
        operateurs_data,
    )

    conn.commit()
    print("Les opérateurs avec leurs codes MCC/MNC sont propres et à jour !")

except Exception as e:
    conn.rollback()
    print(f"Erreur lors de l'insertion des opérateurs : {e}")

finally:
    conn.close()


# ### Étape 4 : Initialisation du Journal d'Exécution (Traçabilité de l'ETL)
# 
# Ce bloc de code introduit la table `journal_execution` pour tracer l'activité de notre pipeline ETL.
# * **Pourquoi cette étape ?** Dans un projet professionnel, chaque exécution de script doit laisser une trace (date, statut de réussite, nombre de lignes traitées, messages d'erreur éventuels).
# * **Robustesse :** Cela permet d'auditer facilement le comportement du pipeline en cas de panne sur les gros volumes de données (antennes et points e-money).

# In[4]:


import sqlite3
from datetime import datetime

# ==========================================
# ÉTAPE 4 : Enregistrement d'un log d'exécution
# ==========================================
# Connexion à la base de données SQLite
conn = sqlite3.connect("observatoire.db")
cursor = conn.cursor()

# Activer les clés étrangères
cursor.execute("PRAGMA foreign_keys = ON;")

# Simulation d'un log pour l'initialisation des tables de référence
date_execution = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
statut = "SUCCES"
message = "Initialisation des tables de référence (Provinces, Territoires, Opérateurs) réussie."

try:
    # Insertion de l'événement dans le journal d'exécution
    cursor.execute("""
        INSERT INTO journal_execution (horodatage, statut, message)
        VALUES (?, ?, ?)
    """, (date_execution, statut, message))

    conn.commit()
    print(" Le journal d'exécution a enregistré le statut avec succès !")

except Exception as e:
    conn.rollback()
    print(f" Erreur lors de l'enregistrement du log : {e}")

finally:
    conn.close()


# ### Étape 5 : Implémentation du pattern d'ingestion résilient (Source -> Cache -> Synthétique)
# 
# Ce bloc de code met en place une fonction universelle de chargement des données adaptée aux environnements instables.
# * **Stratégie à 3 niveaux :** 
#   1. Tentative de téléchargement direct depuis la source en ligne.
#   2. En cas d'échec réseau, bascule sur le cache local (`data/raw/`).
#   3. En l'absence totale de fichiers, génération d'un jeu de données synthétique de secours (pour garantir la continuité des tests).
# * **Idempotence & Résilience :** Assure que le pipeline ETL ne s'arrête jamais brutalement.

# In[5]:


import os
import pandas as pd
import requests

# ==========================================
# ETAPE 5 : Fonction d'ingestion robuste et resiliente
# ==========================================

def generer_synthetique():
    """
    Fonction de repli ultime : 
    Genere un DataFrame minimal de test si aucune source ni cache n'est disponible.
    """
    print("[SYNTHETIC] Generation de donnees de secours pour le test...")
    data_secours = {
        "id": [1, 2],
        "nom": ["Test_A", "Test_B"],
        "statut": ["Actif", "Actif"]
    }
    return pd.DataFrame(data_secours)

def charger(url_ou_fonction, cache="data/raw/source_defaut.csv"):
    """
    Charge les donnees avec une strategie en cascade :
    1. Source en ligne -> 2. Cache local -> 3. Donnees synthetiques.
    """
    os.makedirs(os.path.dirname(cache), exist_ok=True)

    try:
        # 1. Tentative de recuperation depuis la source en ligne
        print("[INFO] Connexion a la source en ligne...")
        df = url_ou_fonction()

        # Sauvegarde automatique dans le cache local
        df.to_csv(cache, index=False)
        print(f"[SUCCESS] Donnees recuperees en ligne et mises en cache dans : '{cache}'")
        return df

    except Exception as e:
        print(f"[WARNING] Source en ligne indisponible ({e}). Passage au repli...")

        # 2. Repli sur le cache local si le fichier existe
        if os.path.exists(cache):
            print(f"[OFFLINE] Chargement depuis le cache local : '{cache}'")
            return pd.read_csv(cache)

        # 3. Repli ultime sur les donnees synthetiques
        return generer_synthetique()

# --- Test de la fonction ---
def source_fictive_en_ligne():
    # Provoque une erreur intentionnelle pour tester le systeme de secours
    raise ConnectionError("Pas de reseau Internet")

# Execution du test de chargement
df_teste = charger(source_fictive_en_ligne, cache="data/raw/test_cache.csv")
print("\nApercu du DataFrame charge :")
print(df_teste)


# ### Étape 6 : Ingestion et nettoyage des antennes relais (OpenCellID)
# 
# Ce bloc de code utilise notre fonction robuste `charger()` pour récupérer les données d'antennes, puis applique un pipeline de nettoyage Pandas spécifique au contexte de la RDC.
# * **Filtrage géographique :** On isole uniquement les données correspondant au pays (MCC `630`).
# * **Intégrité :** Nettoyage des coordonnées GPS et liaison avec la table des opérateurs via les codes MCC/MNC normalisés.

# In[6]:


import os
import pandas as pd

# ==========================================
# ETAPE 6 : Chargement du fichier local OpenCellID (RDC - MCC 630)
# ==========================================

def charger_antennes_local():
    """
    Lit directement le fichier .csv.gz de la RDC presente dans le dossier local data/raw/
    """
    chemin_fichier = "data/raw/630.csv.gz"

    if os.path.exists(chemin_fichier):
        print(f"[INFO] Lecture du fichier local : '{chemin_fichier}'...")
        # Pandas lit directement le fichier compresse .gz sans qu'il soit necessaire de le dezipper manuellement
        df = pd.read_csv(chemin_fichier, compression='gzip', low_memory=False)
        return df
    else:
        raise FileNotFoundError(f"[ERROR] Le fichier '{chemin_fichier}' est introuvable. Verifie qu'il est bien dans data/raw/")

# Utilisation de notre fonction robuste de l'etape 5
# Elle va trouver le fichier local immediatement et charger les donnees de la RDC
df_antennes_brut = charger(
    url_ou_fonction=charger_antennes_local,
    cache="data/raw/opencellid_630_cache.csv"
)

print(f"[SUCCESS] Fichier des antennes de la RDC charge avec succes. Nombre total de lignes : {len(df_antennes_brut)}")
print("\nApercu des premieres lignes :")
print(df_antennes_brut.head(3))


# compter les nombres des colonnes

# In[7]:


import pandas as pd

# On lit les 3 premieres lignes sans aucun nom de colonne (header=None) pour voir le contenu brut exact
chemin_fichier = "data/raw/630.csv.gz"
df_brut_test = pd.read_csv(chemin_fichier, compression='gzip', header=None, nrows=3)

print("Apercu brut pur :")
print(df_brut_test)


# 6.1. Nomer les en-tetes

# In[8]:


import os
import pandas as pd

# ==========================================
# ETAPE 6 : Inspection et nommage des colonnes OpenCellID (RDC - MCC 630) - Version 14 colonnes
# ==========================================

# 1. Les 14 noms officiels validés par ton inspection Excel
colonnes_opencellid_14 = [
    "radio", "mcc", "mnc", "lac", "cellid", "tac", 
    "longitude", "latitude", "range", "samples", 
    "changeable", "created", "updated", "extra"
]

# 2. Chemin vers le fichier local de la RDC
chemin_fichier = "data/raw/630.csv.gz"

if os.path.exists(chemin_fichier):
    print(f"[INFO] Lecture du fichier local : '{chemin_fichier}'...")

    # Lecture avec application des 14 noms officiels (header=None car pas d'en-tête dans le brut)
    df_inspection = pd.read_csv(
        chemin_fichier, 
        compression='gzip', 
        header=None,                  
        names=colonnes_opencellid_14,    
        low_memory=False
    )

    # 3. Affichage des informations d'inspection
    print(f"[INFO] Nombre total de colonnes : {df_inspection.shape[1]}")
    print(f"[INFO] Nombre total de lignes : {df_inspection.shape[0]}")
    print("\n[INFO] Apercu structure avec les 14 bons noms de colonnes :")
    print(df_inspection.head(3))

    # 4. Résumé des types de technologies présentes (GSM, UMTS, LTE...)
    print("\n[INFO] Repartition par technologie radio (colonne 'radio') :")
    print(df_inspection['radio'].value_counts())

else:
    print(f"[ERROR] Le fichier '{chemin_fichier}' est introuvable dans data/raw/")


# le script de nettoyage et d'insertion 100 % conforme à tes 4 règles, sans angles morts :
# 1. Avons-nous réellement appliqué les 4 filtres avant d'insérer ?
# Non, pas complètement, et c'est exactement pour cela que ça a planté.
# Dans le script de transformation que tu as exécuté :
# 
# Le filtre MCC (630) était présent.
# 
# Le nettoyage des coordonnées GPS basiques (dropna) était présent.
# 
# Mais il manquait les deux points les plus critiques :
# 
# Le filtrage strict des MNC par rapport à tes opérateurs initialisés en base : Dans ton script d'initialisation des opérateurs, tu avais mis les codes (63001, 63002, etc.) ou les MNC (1, 2, 86, 90), mais le code d'insertion envoyait df_propre['mnc'].astype(int) directement dans operateur_id. Si un opérateur avec le MNC 99 ou un opérateur non inscrit dans ta table operateurs arrivait, la contrainte de clé étrangère (FOREIGN KEY REFERENCES operateurs(operateur_id)) rejetait tout le bloc avec l'erreur Execution failed !
# 
# La gestion des doublons sur la clé primaire (antenne_id) : Si le fichier OpenCellID contenait deux lignes avec exactement le même lac et le même cellid, la base levait une erreur UNIQUE constraint failed, faisant tout échouer.
# 
# 2. Le vrai problème de cohérence entre le fichier brut et la base
# Il y a un piège mortel dans la structure que nous avions définie au début :
# 
# Dans ta table operateurs, tu as défini operateur_id en tant qu'entier (ou texte selon les scripts) avec des valeurs comme 1, 2, 86, 90 ou les codes complets 63001.
# 
# Dans le fichier brut OpenCellID, la colonne mnc renvoie des chiffres simples (1 pour Vodacom, 2 pour Airtel, etc.). Si la table operateurs n'a pas exactement la même correspondance, la base de données bloque l'insertion par mesure de sécurité (ce qui est le rôle normal d'une clé étrangère).
# 
# 3. Comment régler ce problème de manière propre, définitive et chirurgicale ?
# Plutôt que d'utiliser to_sql de Pandas qui cache les erreurs SQL précises, il faut faire un nettoyage rigoureux en Python, filtrer uniquement les opérateurs valides, et insérer ligne par ligne (ou par paquets sécurisés) avec des instructions SQL explicites.

# diagonstic erreur de refu

# gestion d erreur 

# In[9]:


import sqlite3
import pandas as pd

conn = sqlite3.connect("observatoire.db")
cursor = conn.cursor()

# 1. Vérifions ce qu'il y a dans la table opérateurs
cursor.execute("SELECT operateur_id, operateur, mnc FROM operateurs;")
print("--- OPÉRATEURS EN BASE ---")
print(cursor.fetchall())

# 2. Testons l'insertion d'une seule ligne manuellement pour voir l'erreur exacte
try:
    cursor.execute("""
        INSERT INTO antennes (antenne_id, operateur_id, radio, lon, lat, portee_km, source)
        VALUES ('TEST-1', 1, 'GSM', 15.29, -4.30, 1.0, 'OpenCellID')
    """)
    conn.commit()
    print("\n[OK] Ligne de test insérée avec succès !")
    # Nettoyage du test
    cursor.execute("DELETE FROM antennes WHERE antenne_id = 'TEST-1';")
    conn.commit()
except Exception as e:
    print(f"\n[ERREUR BLOQUANTE EXACTE] : {e}")

conn.close()


# Il faut d'abord alimenter la table operateurs avec les bons IDs (1, 2, 86, 90) pour que les clés étrangères matchent parfaitement avec les données d'OpenCellID.
# 
# Exécute ce script pour corriger et peupler les opérateurs, puis lancer l'insertion des antennes en une seule fois :

# In[10]:


import sqlite3
import pandas as pd

conn = sqlite3.connect("observatoire.db")
cursor = conn.cursor()
cursor.execute("PRAGMA foreign_keys = ON;")

# 1. On remplit la table operateurs avec les IDs exacts correspondant aux MNC d'OpenCellID (1, 2, 86, 90)
operateurs_fixes = [
    (1, "Vodacom RDC", "63001"),
    (2, "Airtel RDC", "63002"),
    (86, "Orange RDC", "63086"),
    (90, "Africell RDC", "63090")
]

cursor.executemany("""
    INSERT OR REPLACE INTO operateurs (operateur_id, operateur, mnc)
    VALUES (?, ?, ?)
""", operateurs_fixes)
conn.commit()
print("[SUCCESS] Table 'operateurs' mise à jour avec les bons IDs !")

# 2. Maintenant, on traite et on insère les antennes proprement
chemin_fichier = "data/raw/630.csv.gz"
colonnes_opencellid_14 = [
    "radio", "mcc", "mnc", "lac", "cellid", "tac", 
    "longitude", "latitude", "range", "samples", 
    "changeable", "created", "updated", "extra"
]

df = pd.read_csv(chemin_fichier, compression='gzip', header=None, names=colonnes_opencellid_14, low_memory=False)

# Filtres stricts RDC et opérateurs connus
df = df[df['mcc'] == 630].copy()
df = df[df['mnc'].isin([1, 2, 86, 90])].copy()
df = df.dropna(subset=['latitude', 'longitude', 'cellid', 'lac', 'mnc'])
df = df[
    (df['latitude'] >= -14.0) & (df['latitude'] <= 5.5) &
    (df['longitude'] >= 12.0) & (df['longitude'] <= 31.0)
]

print(f"[INFO] {len(df)} lignes prêtes pour l'insertion.")

succes = 0
erreurs = 0

for _, row in df.iterrows():
    antenne_id = f"{row['radio']}-{row['mcc']}-{row['mnc']}-{row['lac']}-{row['cellid']}"
    operateur_id = int(row['mnc'])
    radio = str(row['radio'])
    lon = float(row['longitude'])
    lat = float(row['latitude'])
    portee_km = float(row['range']) / 1000.0 if pd.notnull(row['range']) else 0.0
    source = 'OpenCellID'

    try:
        cursor.execute("""
            INSERT OR IGNORE INTO antennes (antenne_id, operateur_id, radio, lon, lat, portee_km, source)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (antenne_id, operateur_id, radio, lon, lat, portee_km, source))

        if cursor.rowcount > 0:
            succes += 1
    except Exception as ex:
        erreurs += 1

conn.commit()
conn.close()

print(f"[SUCCESS] Terminé ! {succes} antennes insérées avec succès, {erreurs} erreurs.")


# Script d'inspection et d'audit de la qualité des données

# In[11]:


import os
import json
import pandas as pd

# Chemin vers le fichier JSON brut
CHEMIN_JSON = "data/raw/osm_emoney_rdc.json"

def inspecter_qualite_donnees_osm():
    if not os.path.exists(CHEMIN_JSON):
        print(f"[ERREUR] Le fichier '{CHEMIN_JSON}' est introuvable.")
        return

    print("==================================================")
    print("      AUDIT ET INSPECTION DU FICHIER JSON OSM     ")
    print("==================================================\n")

    with open(CHEMIN_JSON, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # 1. Structure globale du JSON
    print(f"[1] Clés principales du JSON : {list(data.keys())}")
    elements = data.get('elements', [])
    print(f"[1] Nombre total d'éléments dans 'elements' : {len(elements)}\n")

    if not elements:
        print("[AVERTISSEMENT] Le fichier JSON ne contient aucun élément dans 'elements'.")
        return

    # 2. Analyse des types d'éléments (node, way, relation)
    types_elements = pd.Series([el.get('type') for el in elements]).value_counts()
    print("[2] Répartition des types d'éléments OSM :")
    print(types_elements.to_string())
    print("-" * 50)

    # 3. Extraction et inspection des tags
    tags_list = []
    nodes_sans_coords = 0

    for el in elements:
        if el.get('type') == 'node':
            if 'lat' not in el or 'lon' not in el:
                nodes_sans_coords += 1
                continue

            tags = el.get('tags', {})
            tags_list.append({
                'id': el.get('id'),
                'lat': el.get('lat'),
                'lon': el.get('lon'),
                'amenity': tags.get('amenity', 'NON SPÉCIFIÉ'),
                'shop': tags.get('shop', 'NON SPÉCIFIÉ'),
                'operator': tags.get('operator', 'NON SPÉCIFIÉ'),
                'name': tags.get('name', 'NON SPÉCIFIÉ')
            })

    df_inspect = pd.DataFrame(tags_list)

    print(f"[3] Coordonnées GPS : {len(df_inspect)} nodes avec lat/lon valides. ({nodes_sans_coords} sans coords)")
    print("-" * 50)

    # 4. Distribution des valeurs 'amenity'
    print("[4] Top 10 des valeurs du tag 'amenity' :")
    print(df_inspect['amenity'].value_counts().head(10).to_string())
    print("-" * 50)

    # 5. Distribution des valeurs 'shop'
    print("[5] Top 10 des valeurs du tag 'shop' :")
    print(df_inspect['shop'].value_counts().head(10).to_string())
    print("-" * 50)

    # 6. Distribution des valeurs 'operator' (Tracabilité Mobile Money)
    print("[6] Top 15 des valeurs du tag 'operator' (Opérateurs identifiés) :")
    print(df_inspect['operator'].value_counts().head(15).to_string())
    print("-" * 50)

    # 7. Échantillon de 5 lignes brutes
    print("[7] Aperçu de 5 lignes d'enregistrements extraits :")
    print(df_inspect[['id', 'amenity', 'shop', 'operator', 'lat', 'lon']].head(5).to_string())
    print("==================================================")

# Lancement du diagnostic
inspecter_qualite_donnees_osm()


# In[12]:


import os
import json
import pandas as pd

CHEMIN_JSON = "data/raw/osm_emoney_rdc.json"

def convertir_json_en_tableau():
    if not os.path.exists(CHEMIN_JSON):
        print(f"[ERREUR] Le fichier '{CHEMIN_JSON}' est introuvable.")
        return

    print("[INFO] Chargement et conversion du fichier JSON en tableau...")
    with open(CHEMIN_JSON, 'r', encoding='utf-8') as f:
        data = json.load(f)

    elements = data.get('elements', [])
    lignes = []

    for el in elements:
        if el.get('type') == 'node':
            tags = el.get('tags', {})
            lignes.append({
                'id_osm': el.get('id'),
                'latitude': el.get('lat'),
                'longitude': el.get('lon'),
                'amenity': tags.get('amenity', 'N/A'),
                'shop': tags.get('shop', 'N/A'),
                'name': tags.get('name', 'N/A'),
                'operator': tags.get('operator', 'N/A')
            })

    # Création du DataFrame Pandas (le tableau de données)
    df = pd.DataFrame(lignes)

    # Configuration de pandas pour afficher toutes les colonnes sans les couper
    pd.set_option('display.max_columns', None)
    pd.set_option('display.width', 1000)

    print("\n================ APERÇU DU TABLEAU (10 premières lignes) ================")
    print(df.head(10).to_string(index=False))
    print("==========================================================================")
    print(f"[INFO] Nombre total de lignes dans le tableau : {len(df)}")

    # Optionnel : Sauvegarde en CSV pour l'ouvrir dans Excel si tu le souhaites
    chemin_csv = "data/raw/apercu_osm_tableau.csv"
    df.to_csv(chemin_csv, index=False, encoding='utf-8-sig')
    print(f"[SUCCESS] Un export CSV a été généré ici pour consultation dans Excel : '{chemin_csv}'")

# Lancement de la conversion
convertir_json_en_tableau()


# Ce script gère l'extraction, la transformation et le chargement (ETL) des données financières et télécoms brutes issues d'OpenStreetMap (osm_finance_rdc.json). Il applique un filtrage rigoureux pour ne retenir que les infrastructures conformes au cahier des charges de l'Observatoire (Banques, ATM, Marchés, Agents Mobile Money et Boutiques téléphoniques) tout en purgeant la base de données locale (observatoire.db) pour éviter les doublons.

# In[13]:


import os
import json
import sqlite3
import pandas as pd

# ==========================================
# SCRIPT ETL : Infrastructure Financière & E-Money (Filtré & Global)
# ==========================================

CHEMIN_JSON = "data/raw/osm_emoney_rdc.json"
DB_PATH = "observatoire.db"

def executer_etl_finance_filtre():
    if not os.path.exists(CHEMIN_JSON):
        print(f"[ERROR] Le fichier '{CHEMIN_JSON}' est introuvable dans data/raw/.")
        return

    print("[INFO] 1. Chargement et analyse du fichier JSON...")
    with open(CHEMIN_JSON, 'r', encoding='utf-8') as f:
        data = json.load(f)

    elements = data.get('elements', [])
    print(f"[INFO] Nombre total d'éléments bruts dans le fichier : {len(elements)}")

    records = []
    exclus_count = 0

    for el in elements:
        if el.get('type') == 'node' and 'lat' in el and 'lon' in el:
            tags = el.get('tags', {})
            amenity = tags.get('amenity', '')
            shop = tags.get('shop', '')
            name = tags.get('name', '').lower()
            operator_tag = tags.get('operator', '').lower()

            texte_combinaison = f"{operator_tag} {name} {amenity} {shop}".lower()

            # 2. Filtrage strict basé sur les catégories utiles du brief
            type_pdv = None
            if amenity == 'mobile_money_agent':
                type_pdv = 'Agent mobile money'
            elif shop == 'mobile_phone':
                type_pdv = 'Boutique téléphonique'
            elif amenity == 'bank':
                type_pdv = 'Banque'
            elif amenity == 'atm':
                type_pdv = 'ATM'
            elif amenity == 'marketplace':
                type_pdv = 'Marché'
            else:
                # On écarte tout ce qui n'a pas de tag financier/télécom pertinent (les N/A)
                exclus_count += 1
                continue

            pdv_id = f"osm_node_{el.get('id')}"
            lat = el.get('lat')
            lon = el.get('lon')

            # 3. Détection de l'opérateur télécom si applicable
            operateur_id = None
            if 'vodacom' in texte_combinaison or 'mpesa' in texte_combinaison or 'm-pesa' in texte_combinaison:
                operateur_id = 1
            elif 'airtel' in texte_combinaison:
                operateur_id = 2
            elif 'orange' in texte_combinaison:
                operateur_id = 86
            elif 'africell' in texte_combinaison:
                operateur_id = 90

            records.append({
                'pdv_id': pdv_id,
                'type_pdv': type_pdv,
                'operateur_id': operateur_id,
                'lon': lon,
                'lat': lat,
                'adm2_pcode': None, # Rempli par jointure spatiale ultérieurement
                'source': 'OpenStreetMap'
            })

    df_pdv = pd.DataFrame(records)

    # Filtrage géographique strict (Bounding box RDC)
    df_pdv = df_pdv.dropna(subset=['lat', 'lon'])
    df_pdv = df_pdv[
        (df_pdv['lat'] >= -14.0) & (df_pdv['lat'] <= 5.5) &
        (df_pdv['lon'] >= 12.0) & (df_pdv['lon'] <= 31.0)
    ]

    print(f"[INFO] Éléments non pertinents (N/A ou hors scope) exclus : {exclus_count}")
    print(f"[INFO] Éléments financiers et télécoms valides retenus : {len(df_pdv)}")
    print("\n--- Répartition par type d'infrastructure ---")
    print(df_pdv['type_pdv'].value_counts().to_string())
    print("-" * 45)

    if len(df_pdv) == 0:
        print("[AVERTISSEMENT] Aucun enregistrement valide trouvé après filtrage.")
        return

    # 4. Connexion à SQLite, réinitialisation de la table et insertion sécurisée
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")

    # Vidage de la table pour repartir sur une base propre avec ce nouveau lot
    cursor.execute("DELETE FROM points_vente_emoney;")
    print("[INFO] Table 'points_vente_emoney' vidée de ses anciennes données.")

    succes = 0
    erreurs = 0

    for _, row in df_pdv.iterrows():
        try:
            cursor.execute("""
                INSERT INTO points_vente_emoney (pdv_id, type_pdv, operateur_id, lon, lat, adm2_pcode, source)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                row['pdv_id'],
                row['type_pdv'],
                row['operateur_id'],
                row['lon'],
                row['lat'],
                row['adm2_pcode'],
                row['source']
            ))
            succes += 1
        except Exception:
            erreurs += 1

    conn.commit()
    conn.close()

    print(f"[SUCCESS] Chargement réussi : {succes} enregistrements insérés, {erreurs} erreurs.")

# Lancement de l'ETL filtré
executer_etl_finance_filtre()


# HDX
# ce petit script Python d'inspection avec la bibliothèque geopandas pour vérifier que le fichier est sain, voir les colonnes disponibles et identifier le fameux code territorial (adm2_pcode) :

# In[14]:


shp_files = [
    nom for nom in os.listdir("data/raw/cod_admin_boundaries")
    if nom.lower().endswith(".shp")
]

shp_files


# 

# In[15]:


import geopandas as gpd

provinces = gpd.read_file("data/raw/cod_admin_boundaries/cod_admin1.shp")
territoires = gpd.read_file("data/raw/cod_admin_boundaries/cod_admin2.shp")

print("Provinces :", len(provinces))
print("Unités de niveau 2 :", len(territoires))

territoires.head()


# 

# In[16]:


territoires.columns.tolist()


# In[17]:


import sqlite3

conn = sqlite3.connect("observatoire.db")
cursor = conn.cursor()

# On récupère tous les noms et leurs codes pour voir comment OCHA les a écrits
cursor.execute("SELECT adm2_pcode, territoire FROM territoires ORDER BY territoire;")
lignes = cursor.fetchall()

print(f"Total des entités dans la base : {len(lignes)}")
print("\n--- Aperçu des premiers noms ---")
for pcode, nom in lignes[:25]:  # Affiche les 25 premiers par ordre alphabétique
    print(f"[{pcode}] -> {nom}")

conn.close()


# In[18]:


territoires[
    ["adm2_name", "adm2_pcode", "adm1_name", "adm1_pcode", "area_sqkm"]
].head(15)


# In[19]:


import os
import sqlite3
import geopandas as gpd

# ==========================================
# SCRIPT ETL : Chargement des Limites Administratives (ADM1 & ADM2)
# ==========================================

# Correction des chemins exacts avec le sous-dossier validé
CHEMIN_ADM1 = "data/raw/cod_admin_boundaries/cod_admin1.shp"
CHEMIN_ADM2 = "data/raw/cod_admin_boundaries/cod_admin2.shp"
DB_PATH = "observatoire.db"

def charger_donnees_administratives():
    print("[INFO] Chargement des couches géographiques administratives...")

    if not os.path.exists(CHEMIN_ADM1) or not os.path.exists(CHEMIN_ADM2):
        print("[ERREUR] Les fichiers shapefile ADM1 ou ADM2 sont introuvables dans data/raw/cod_admin_boundaries/.")
        return

    # Lecture des polygones avec GeoPandas
    gdf_prov = gpd.read_file(CHEMIN_ADM1)
    gdf_terr = gpd.read_file(CHEMIN_ADM2)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")

    # 1. Insertion des Provinces (Table 'provinces')
    print(f"[INFO] Traitement et insertion de {len(gdf_prov)} provinces...")
    for _, row in gdf_prov.iterrows():
        pcode = row.get('adm1_pcode')
        name = row.get('adm1_name')

        if pcode and name:
            # Respect strict des vraies colonnes de ta table : adm1_pcode et province
            cursor.execute("""
                INSERT OR IGNORE INTO provinces (adm1_pcode, province)
                VALUES (?, ?)
            """, (pcode, name))

    # 2. Insertion des Territoires / Communes (Table 'territoires')
    print(f"[INFO] Traitement et insertion de {len(gdf_terr)} territoires/communes...")
    for _, row in gdf_terr.iterrows():
        adm2_pcode = row.get('adm2_pcode')
        territoire_nom = row.get('adm2_name')
        adm1_pcode = row.get('adm1_pcode')
        province_nom = row.get('adm1_name')
        superficie = row.get('area_sqkm')  # Récupération de la superficie du shapefile

        if adm2_pcode and territoire_nom:
            # Respect strict des colonnes de ta table : adm2_pcode, territoire, adm1_pcode, province, superficie_km2
            cursor.execute("""
                INSERT OR IGNORE INTO territoires (adm2_pcode, territoire, adm1_pcode, province, superficie_km2)
                VALUES (?, ?, ?, ?, ?)
            """, (adm2_pcode, territoire_nom, adm1_pcode, province_nom, superficie))

    conn.commit()
    conn.close()
    print("[SUCCESS] Données administratives chargées avec succès et conformes au schéma dans SQLite !")

# Lancement sécurisé de l'ETL administratif
charger_donnees_administratives()


# Voici le script propre, sécurisé et auditable. Il ne détruit rien : il ajoute la colonne type_entite, identifie les villes de manière rigoureuse, classe le reste en "Territoire", et t'affiche le compte exact pour que tu puisses vérifier que l'on tombe bien sur 145 territoires et 20 villes (pour un total de 165).
# 
# Le script de classification validé
# Crée ou mets à jour ton script de classification (par exemple classifier_entites.py)

# In[20]:


import sqlite3

DB_PATH = "observatoire.db"

# Liste officielle des villes (entités urbaines de niveau Admin 2 dans les données OCHA RDC)
VILLES_DRC = [
    "Kinshasa", "Lubumbashi", "Kolwezi", "Likasi", "Kisangani", 
    "Mbuji-Mayi", "Kananga", "Bukavu", "Goma", "Kindu", 
    "Matadi", "Boma", "Kikwit", "Mbandaka", "Bandundu", 
    "Isiro", "Bunia", "Gbadolite", "Gemena", "Kalemie", 
    "Kamina", "Kabinda", "Tshikapa", "Uvira", "Baraka", "Butembo"
]

def classifier_territoires_et_villes():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # 1. S'assurer que la colonne 'type_entite' existe
    try:
        cursor.execute("ALTER TABLE territoires ADD COLUMN type_entite TEXT DEFAULT 'Territoire';")
        print("[INFO] Colonne 'type_entite' créée avec succès.")
    except sqlite3.OperationalError:
        print("[INFO] La colonne 'type_entite' existe déjà dans la table.")

    # 2. Par défaut, on initialise tout le monde à 'Territoire' (les 145)
    cursor.execute("UPDATE territoires SET type_entite = 'Territoire';")

    # 3. On met à jour les entités qui correspondent à la liste des Villes
    placeholders = ','.join(['?'] * len(VILLES_DRC))
    query = f"""
        UPDATE territoires 
        SET type_entite = 'Ville' 
        WHERE territoire IN ({placeholders});
    """
    cursor.execute(query, VILLES_DRC)
    conn.commit()

    # 4. Vérification et comptage exact
    cursor.execute("SELECT type_entite, COUNT(*) FROM territoires GROUP BY type_entite;")
    resultats = cursor.fetchall()

    print("\n" + "="*40)
    print(" RÉSULTAT DE LA CLASSIFICATION ADMIN 2 ")
    print("="*40)
    total = 0
    for type_e, count in resultats:
        print(f"-> {type_e}s : {count} entités")
        total += count
    print(f"Total général : {total} entités")
    print("="*40)

    # Afficher les villes détectées pour vérification visuelle
    cursor.execute("SELECT adm2_pcode, territoire FROM territoires WHERE type_entite = 'Ville' ORDER BY territoire;")
    villes_trouvees = cursor.fetchall()
    print("\nListe des Villes identifiées dans ta base :")
    for pcode, nom in villes_trouvees:
        print(f"  - [{pcode}] {nom}")

    conn.close()

if __name__ == "__main__":
    classifier_territoires_et_villes()


# In[21]:


import requests
import pandas as pd

# Utilisation de ton vrai compte GeoNames personnel
USERNAME = "sarahbeatrice" 
URL = f"http://api.geonames.org/searchJSON?country=CD&featureClass=P&maxRows=50&username={USERNAME}"

def extraire_et_analyser_geonames():
    print(f"[INFO] Interrogation de l'API GeoNames avec le compte '{USERNAME}'...")

    try:
        response = requests.get(URL)
        response.raise_for_status()
        data = response.json()

        localites = data.get("geonames", [])
        print(f"[SUCCESS] {len(localites)} localités récupérées avec succès !")

        if localites:
            df = pd.DataFrame(localites)
            colonnes_utiles = ['name', 'lat', 'lng', 'population', 'fcode']
            df_filtre = df[[col for col in colonnes_utiles if col in df.columns]]

            print("\n[INFO] Aperçu des 5 premières localités et de leur population :")
            print(df_filtre.head())

            return df_filtre
        else:
            print("[ATTENTION] 0 localité retournée. Vérifie bien que l'option 'Free Web Services' est activée dans ton profil sur le site de GeoNames.")
            return None

    except Exception as e:
        print(f"[ERREUR] Échec de la requête API : {e}")
        return None

# Lancement de l'extraction
df_geonames = extraire_et_analyser_geonames()


# In[22]:


import requests
import pandas as pd

# Configuration
USERNAME = "sarahbeatrice"
URL = f"http://api.geonames.org/searchJSON?country=CD&featureClass=P&maxRows=1000&username={USERNAME}"

def extraire_geonames_brut():
    print(f"[INFO] Interrogation de l'API GeoNames avec le compte '{USERNAME}' (max 1000 lignes)...")

    try:
        response = requests.get(URL)
        response.raise_for_status()
        data = response.json()

        # Récupération de la liste brute
        localites = data.get("geonames", [])
        print(f"[SUCCESS] {len(localites)} localités récupérées de l'API.")

        if localites:
            # Transformation en DataFrame Pandas pour inspection
            df = pd.DataFrame(localites)

            # Affichage des colonnes disponibles et d'un petit aperçu
            print("\n[INFO] Colonnes disponibles reçues de l'API :")
            print(list(df.columns))

            colonnes_utiles = ['name', 'lat', 'lng', 'population', 'fcode']
            df_apercu = df[[col for col in colonnes_utiles if col in df.columns]]

            print("\n[INFO] Aperçu des 5 premières lignes :")
            print(df_apercu.head())

            return df
        else:
            print("[ATTENTION] 0 localité retournée.")
            return None

    except Exception as e:
        print(f"[ERREUR] Échec de la requête API : {e}")
        return None

# Lancement de l'extraction brute
df_brut = extraire_geonames_brut()


# 

# In[23]:


import os
import requests
import pandas as pd

# ==========================================
# Ingestion résiliente de l'API GeoNames avec Cache
# ==========================================

USERNAME = "sarahbeatrice"
URL = f"http://api.geonames.org/searchJSON?country=CD&featureClass=P&maxRows=1000&username={USERNAME}"
CACHE_PATH = "data/raw/geonames_rdc_cache.csv"

def extraire_geonames_ligne():
    """Fonction qui va chercher les données en ligne via l'API"""
    print("[INFO] Connexion à l'API GeoNames en ligne...")
    response = requests.get(URL, timeout=10)
    response.raise_for_status()
    data = response.json()

    localites = data.get("geonames", [])
    if not localites:
        raise ValueError("Aucune localité retournée par l'API.")

    return pd.DataFrame(localites)

def charger_donnees_geonames_avec_cache(url_ou_fonction, cache=CACHE_PATH):
    """
    Stratégie en cascade : 
    1. Source en ligne -> 2. Cache local -> 3. Secours
    """
    os.makedirs(os.path.dirname(cache), exist_ok=True)

    try:
        # 1. Tentative de récupération en ligne
        df = url_ou_fonction()

        # Sauvegarde automatique dans le cache local
        df.to_csv(cache, index=False)
        print(f"[SUCCESS] Données GeoNames récupérées en ligne et mises en cache dans : '{cache}'")
        return df

    except Exception as e:
        print(f"[WARNING] Source en ligne indisponible ({e}). Passage au repli...")

        # 2. Repli sur le cache local si le fichier existe
        if os.path.exists(cache):
            print(f"[OFFLINE] Chargement depuis le cache local : '{cache}'")
            return pd.read_csv(cache)

        # 3. Repli ultime si rien n'est disponible
        print("[ERREUR CRITIQUE] Aucune source en ligne ni de cache disponible.")
        return pd.DataFrame()

# --- Exécution de l'ingestion résiliente ---
df_geonames = charger_donnees_geonames_avec_cache(extraire_geonames_ligne)

print(f"\n[INFO] Données prêtes. Nombre de lignes chargées : {len(df_geonames)}")
if not df_geonames.empty:
    print(df_geonames[['name', 'lat', 'lng', 'population']].head())


# La suite logique : La Jointure Spatiale et l'Mise à Jour de la Base
# Maintenant que nos données démographiques et géographiques sont sécurisées dans le cache, nous allons écrire le script final qui va :
# 
# Charger ce cache GeoNames sous forme de points géographiques (GeoDataFrame).
# 
# Charger le fichier Shapefile des territoires (cod_admin2.shp).
# 
# Effectuer la jointure spatiale (Point-in-Polygon) pour attribuer chaque localité à son territoire (adm2_pcode).
# 
# Sommer les populations par territoire et mettre à jour la colonne population de ta table SQLite territoires.

# DIAGNOSTIC

# In[24]:


import sqlite3
import pandas as pd

# 1. Extrait de la table 'territoires' dans SQLite
conn = sqlite3.connect("observatoire.db")
df_territoires = pd.read_sql_query("SELECT * FROM territoires LIMIT 10;", conn)
total_territoires = pd.read_sql_query("SELECT COUNT(*) as total FROM territoires;", conn).iloc[0]['total']
territoires_null = pd.read_sql_query("SELECT COUNT(*) as nulls FROM territoires WHERE population IS NULL OR population = 0;", conn).iloc[0]['nulls']
conn.close()

print(f"=== DIAGNOSTIC TABLE TERRITOIRES ===")
print(f"Total territoires dans SQLite : {total_territoires}")
print(f"Territoires sans population (NULL ou 0) : {territoires_null}")
print("\nAperçu de la table territoires (10 premières lignes) :")
print(df_territoires[['adm2_pcode', 'territoire', 'population']] if 'territoire' in df_territoires.columns else df_territoires.head())

# 2. Extrait du cache GeoNames
print("\n=== DIAGNOSTIC CACHE GEONAMES ===")
if pd.io.common.file_exists("data/raw/geonames_rdc_cache.csv"):
    df_geo = pd.read_csv("data/raw/geonames_rdc_cache.csv")
    print(f"Total localités dans le cache GeoNames : {len(df_geo)}")
    print("\nAperçu du cache GeoNames (5 premières lignes) :")
    print(df_geo[['name', 'lat', 'lng', 'population']].head())
else:
    print("Fichier data/raw/geonames_rdc_cache.csv introuvable.")


# In[25]:


import json
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point

# 1. Charger ton JSON GeoNames brut
with open("data/raw/geonames_brut_rdc.json", "r", encoding="utf-8") as f:
    data = json.load(f)

df_loc = pd.DataFrame(data["geonames"])
df_loc['lat'] = pd.to_numeric(df_loc['lat'])
df_loc['lng'] = pd.to_numeric(df_loc['lng'])
df_loc['population'] = pd.to_numeric(df_loc['population'], errors='coerce').fillna(0)

# 2. Convertir en points géographiques
gdf_points = gpd.GeoDataFrame(
    df_loc, 
    geometry=[Point(xy) for xy in zip(df_loc['lng'], df_loc['lat'])], 
    crs="EPSG:4326"
)

# 3. Charger les territoires OCHA
gdf_territoires = gpd.read_file("data/raw/cod_admin_boundaries/cod_admin2.shp")

# 4. Faire le test de jointure spatiale
gdf_join = gpd.sjoin(gdf_points, gdf_territoires, how="inner", predicate="within")
pop_res = gdf_join.groupby('adm2_pcode')['population'].sum().reset_index()

# 5. Résultat immédiat
territoires_combles = (pop_res['population'] > 0).sum()
print(f"\n>>> RÉSULTAT DU TEST : {territoires_combles} territoires sur 165 ont trouvé une population avec ce JSON.\n")


# N'ayant ps eu toutes le données sur population avec geoname, jai utliser worlpop

# In[26]:


raster_path = "data/raw/worldpop/COD_population_v4_4_gridded/COD_Population_v4_4_gridded.tif"


# le fichier s'est ouvert et les métadonnées sont passées avec succès !
# 
# Tu vois que le raster fait 22 888 par 22 433 pixels, soit plus de 514 millions de pixels pour toute la RDC. C'est exactement pour cela que Matplotlib a planté avec une MemoryError : il a essayé de charger d'un coup plus de 3,8 Go de mémoire vive pour dessiner chaque pixel en haute définition à l'écran.
# 
# De plus, le fait que tu voies nan (Not a Number) pour le min et max est tout à fait normal sur ce type de fichier : les zones en dehors des frontières de la RDC (comme l'océan ou les pays voisins) sont codées comme des valeurs nulles ou vides.
# 
# La solution : Réduire la résolution pour la visualisation (Downsampling)
# Pour afficher la carte sans saturer ta RAM, on va demander à rasterio de lire le fichier à une résolution réduite (par exemple en divisant la taille par 10 ou 20). Cela suffit largement pour avoir un aperçu visuel propre et rapide.
# 
# Voici ton script corrigé et optimisé pour éviter le crash mémoire :

# In[27]:


import rasterio
import rasterio.plot
import matplotlib.pyplot as plt

raster_path = "data/raw/worldpop/COD_population_v4_4_gridded/COD_Population_v4_4_gridded.tif"

with rasterio.open(raster_path) as src:
    print("--- INFORMATIONS DU FICHIER TIF ---")
    print(f"Dimensions d'origine : {src.width} x {src.height} pixels")

    # On réduit la taille par un facteur 10 pour l'affichage (évite le plantage RAM)
    factor = 10
    new_width = int(src.width / factor)
    new_height = int(src.height / factor)

    # Lecture d'une version allégée
    population_data = src.read(
        1,
        out_shape=(new_height, new_width),
        resampling=rasterio.enums.Resampling.average
    )

# Affichage sécurisé de la carte allégée
# plt.figure(figsize=(10, 10))
# plt.imshow(population_data, cmap='inferno', vmax=20) 
# plt.colorbar(label="Population moyenne par pixel réduit")
# plt.title("Aperçu allégé de la grille WorldPop RDC v4.4")
# plt.xlabel("Pixels X (compressés)")
# plt.ylabel("Pixels Y (compressés)")
# plt.show()


# ### 🌍 Étape : Extraction des populations WorldPop (Admin 2) et mise à jour de SQLite
# 
# Ce script permet de :
# 1. Charger les géométries des entités administratives de niveau 2 (territoires et villes) depuis le fichier Shapefile (`cod_admin2.shp`).
# 2. Calculer la population totale de chaque entité en extrayant et additionnant les pixels du raster WorldPop (`.tif`) via des statistiques zonales (`rasterstats`).
# 3. Mettre à jour automatiquement la base de données SQLite (`observatoire.db`) en faisant correspondre chaque entité par son code unique (`adm2_pcode`).

# In[28]:


import sqlite3
import geopandas as gpd
from rasterstats import zonal_stats

# 1. Chemins 100% validés par tes retours
db_path = "observatoire.db"
raster_path = "data/raw/worldpop/COD_population_v4_4_gridded/COD_Population_v4_4_gridded.tif"
admin2_shapefile = "data/raw/cod_admin_boundaries/cod_admin2.shp"

print("--- 1. CHARGEMENT DES GÉOMÉTRIES (ADMIN 2) ---")
gdf = gpd.read_file(admin2_shapefile)
print(f"Nombre d'entités chargées : {len(gdf)} (Attendu : 163)")

print("--- 2. CALCUL DES STATISTIQUES ZONALES (WORLDPOP) ---")
# zonal_stats va extraire et sommer les pixels pour chaque polygone
stats = zonal_stats(
    gdf, 
    raster_path, 
    stats="sum",
    all_touched=True
)

# Sécurisation : si la somme est None (zone hors raster), on met 0
gdf['population_calculee'] = [s['sum'] if s is not None and s.get('sum') is not None else 0 for s in stats]

print("--- 3. MISE À JOUR DE LA BASE DE DONNÉES SQLITE ---")
conn = sqlite3.connect(db_path)
cursor = conn.cursor()
cursor.execute("PRAGMA foreign_keys = ON;")

mises_a_jour = 0

for index, row in gdf.iterrows():
    # Utilisation rigoureuse de 'adm2_pcode' (confirmé par ton print)
    pcode = row.get('adm2_pcode')
    population = row['population_calculee']

    if pcode:
        cursor.execute("""
            UPDATE territoires 
            SET population = ? 
            WHERE adm2_pcode = ?
        """, (population, pcode))
        mises_a_jour += 1

conn.commit()
conn.close()

print(f"Succès total ! {mises_a_jour} entités ont été mises à jour dans la base SQLite.")


# ### 🌍 Extraction des populations WorldPop (Provinces - Admin 1) et mise à jour de SQLite
# 
# Ce script permet de :
# 1. Charger les géométries des 26 provinces depuis le fichier Shapefile (`cod_admin1.shp`).
# 2. Calculer la population totale de chaque province en extrayant et additionnant les pixels du raster WorldPop (`.tif`) via des statistiques zonales (`rasterstats`).
# 3. Mettre à jour automatiquement la table `provinces` de la base SQLite (`observatoire.db`) en faisant correspondre chaque province par son code unique (`adm1_pcode`).

# In[29]:


import sqlite3
import geopandas as gpd
from rasterstats import zonal_stats

# 1. Chemins validés pour le niveau 1 (Provinces)
db_path = "observatoire.db"
raster_path = "data/raw/worldpop/COD_population_v4_4_gridded/COD_Population_v4_4_gridded.tif"
admin1_shapefile = "data/raw/cod_admin_boundaries/cod_admin1.shp"

print("--- 1. CHARGEMENT DES GÉOMÉTRIES (ADMIN 1 - PROVINCES) ---")
gdf_prov = gpd.read_file(admin1_shapefile)
print(f"Nombre de provinces chargées : {len(gdf_prov)} (Attendu : 26)")

print("--- 2. CALCUL DES STATISTIQUES ZONALES (WORLDPOP) ---")
# zonal_stats extrait et somme les pixels pour chaque polygone de province
stats_prov = zonal_stats(
    gdf_prov, 
    raster_path, 
    stats="sum",
    all_touched=True
)

# Sécurisation : si la somme est None, on attribue 0
gdf_prov['population_calculee'] = [s['sum'] if s is not None and s.get('sum') is not None else 0 for s in stats_prov]

print("--- 3. MISE À JOUR DE LA TABLE PROVINCES DANS SQLITE ---")
conn = sqlite3.connect(db_path)
cursor = conn.cursor()
cursor.execute("PRAGMA foreign_keys = ON;")

mises_a_jour_prov = 0

for index, row in gdf_prov.iterrows():
    # Utilisation rigoureuse de la clé primaire Admin 1 : 'adm1_pcode'
    pcode = row.get('adm1_pcode')
    population = row['population_calculee']

    if pcode:
        cursor.execute("""
            UPDATE provinces 
            SET population = ? 
            WHERE adm1_pcode = ?
        """, (population, pcode))
        mises_a_jour_prov += 1

conn.commit()
conn.close()

print(f"Succès total ! {mises_a_jour_prov} provinces ont été mises à jour dans la base SQLite.")


# In[30]:


import sqlite3
import geopandas as gpd
from rasterstats import zonal_stats

db_path = "observatoire.db"
raster_path = "data/raw/worldpop/COD_population_v4_4_gridded/COD_Population_v4_4_gridded.tif"
admin2_shapefile = "data/raw/cod_admin_boundaries/cod_admin2.shp"

# 1. Charger le Shapefile et filtrer spécifiquement pour Lubumbashi (CD7101)
gdf = gpd.read_file(admin2_shapefile)
lubumbashi_gdf = gdf[gdf['adm2_pcode'] == 'CD7101'].copy()

if len(lubumbashi_gdf) == 0:
    print("Erreur : Le code CD7101 est introuvable dans le shapefile.")
else:
    # 2. Calculer sa population WorldPop
    stats = zonal_stats(lubumbashi_gdf, raster_path, stats="sum", all_touched=True)
    pop_lubumbashi = stats[0]['sum'] if stats[0] and stats[0].get('sum') is not None else 0

    row = lubumbashi_gdf.iloc[0]
    nom = row.get('adm2_name')
    adm1_pcode = row.get('adm1_pcode')
    province = row.get('adm1_name')
    superficie = row.get('area_sqkm')
    type_entite = "Ville"  # C'est une ville

    # 3. Réinsérer Lubumbashi dans la table territoires
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
        INSERT OR REPLACE INTO territoires (adm2_pcode, territoire, adm1_pcode, province, superficie_km2, population, type_entite)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, ('CD7101', nom, adm1_pcode, province, superficie, pop_lubumbashi, type_entite))

    conn.commit()

    # Vérification du nouveau compte total
    cursor.execute("SELECT COUNT(*) FROM territoires;")
    total = cursor.fetchone()[0]

    conn.close()

    print(f"Succès ! Lubumbashi ({nom}) a été rétabli avec {pop_lubumbashi:,.0f} habitants.")
    print(f"Nouveau nombre total d'entités dans la table territoires : {total}")


# ### 🗺️ Rattrapage spatial : Attribution des `adm2_pcode` aux Antennes
# Ce script utilise les coordonnées géographiques (`lon`, `lat`) des antennes pour déterminer à quel territoire (`adm2_pcode`) elles appartiennent par intersection spatiale, puis met à jour la base SQLite.

# In[31]:


import sqlite3
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point

db_path = "observatoire.db"
admin2_shapefile = "data/raw/cod_admin_boundaries/cod_admin2.shp"

print("--- 1. CHARGEMENT DES TERRITOIRES ---")
gdf_admin2 = gpd.read_file(admin2_shapefile)

print("--- 2. CHARGEMENT DES ANTENNES DEPUIS SQLITE ---")
conn = sqlite3.connect(db_path)
query = "SELECT antenne_id, lon, lat FROM antennes;"
df_antennes = pd.read_sql(query, conn)
conn.close()

print(f"Nombre d'antennes à traiter : {len(df_antennes)}")

# Conversion en GeoDataFrame (WGS84 / EPSG:4326)
geometry = [Point(xy) for xy in zip(df_antennes['lon'], df_antennes['lat'])]
gdf_antennes = gpd.GeoDataFrame(df_antennes, geometry=geometry, crs="EPSG:4326")

# S'assurer que le shapefile est dans le même SCR
if gdf_admin2.crs != gdf_antennes.crs:
    gdf_admin2 = gdf_admin2.to_crs(gdf_antennes.crs)

print("--- 3. JOINTURE SPATIALE (POINT IN POLYGON) ---")
joined = gpd.sjoin(gdf_antennes, gdf_admin2[['adm2_pcode', 'geometry']], how="left", predicate="within")

print("--- 4. MISE À JOUR DE LA TABLE ANTENNES DANS SQLITE ---")
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

mises_a_jour = 0
for index, row in joined.iterrows():
    antenne_id = row['antenne_id']
    pcode = row.get('adm2_pcode')

    if pd.notna(pcode):
        cursor.execute("""
            UPDATE antennes 
            SET adm2_pcode = ? 
            WHERE antenne_id = ?
        """, (pcode, antenne_id))
        mises_a_jour += 1

conn.commit()
conn.close()

print(f"Succès ! {mises_a_jour} antennes ont reçu leur adm2_pcode.")


# ### 🗺️ Attribution spatiale des `adm2_pcode` aux Points de Vente (E-Money)
# Ce script utilise les coordonnées géographiques (`lon`, `lat`) de la table des points de vente e-money pour leur attribuer par intersection spatiale (Point-in-Polygon) leur territoire de rattachement (`adm2_pcode`) dans SQLite.

# In[32]:


import sqlite3
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point

db_path = "observatoire.db"
admin2_shapefile = "data/raw/cod_admin_boundaries/cod_admin2.shp"

print("--- 1. CHARGEMENT DES TERRITOIRES ---")
gdf_admin2 = gpd.read_file(admin2_shapefile)

print("--- 2. CHARGEMENT DES POINTS DE VENTE DEPUIS SQLITE ---")
conn = sqlite3.connect(db_path)
# On sélectionne l'identifiant unique et les coordonnées
query = "SELECT pdv_id, lon, lat FROM points_vente_emoney;"
df_pdv = pd.read_sql(query, conn)
conn.close()

print(f"Nombre de points de vente à traiter : {len(df_pdv)}")

# Conversion en GeoDataFrame (WGS84 / EPSG:4326)
geometry = [Point(xy) for xy in zip(df_pdv['lon'], df_pdv['lat'])]
gdf_pdv = gpd.GeoDataFrame(df_pdv, geometry=geometry, crs="EPSG:4326")

# S'assurer que le shapefile est dans le même SCR
if gdf_admin2.crs != gdf_pdv.crs:
    gdf_admin2 = gdf_admin2.to_crs(gdf_pdv.crs)

print("--- 3. JOINTURE SPATIALE (POINT IN POLYGON) ---")
joined = gpd.sjoin(gdf_pdv, gdf_admin2[['adm2_pcode', 'geometry']], how="left", predicate="within")

print("--- 4. MISE À JOUR DE LA TABLE POINTS DE VENTE DANS SQLITE ---")
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

mises_a_jour_pdv = 0
for index, row in joined.iterrows():
    pdv_id = row['pdv_id']
    pcode = row.get('adm2_pcode')

    if pd.notna(pcode):
        cursor.execute("""
            UPDATE points_vente_emoney 
            SET adm2_pcode = ? 
            WHERE pdv_id = ?
        """, (pcode, pdv_id))
        mises_a_jour_pdv += 1

conn.commit()
conn.close()

print(f"Succès ! {mises_a_jour_pdv} points de vente e-money ont reçu leur adm2_pcode.")


# control radio

# In[33]:


import sqlite3
import pandas as pd

db_path = "observatoire.db"
conn = sqlite3.connect(db_path)

# Voir les colonnes et un échantillon de la table antennes
query = "SELECT antenne_id, operateur_id, radio, portee_km FROM antennes LIMIT 10;"
df_antennes_tech = pd.read_sql(query, conn)

# Voir les technologies uniques présentes dans toute la table
query_unique = "SELECT DISTINCT radio, COUNT(*) as total FROM antennes GROUP BY radio;"
df_unique = pd.read_sql(query_unique, conn)

conn.close()

print("--- ÉCHANTILLON ANTENNES ---")
print(df_antennes_tech)
print("\n--- RÉPARTITION DES TECHNOLOGIES (RADIO) ---")
print(df_unique)


# ### 📶 Standardisation des Technologies Radio (Antennes)
# Harmonisation des dénominations techniques de la table `antennes` pour la direction :
# * **GSM** $\rightarrow$ **2G**
# * **UMTS** $\rightarrow$ **3G**
# * **LTE** $\rightarrow$ **4G**
# 
# *Note : Les coordonnées géographiques (longitude, latitude) et la portée de couverture (`portee_km`) sont conservées à l'identique pour préserver l'intégrité de la géolocalisation.*

# In[34]:


import sqlite3

# Chemin vers la base de données SQLite
db_path = "observatoire.db"

# Connexion à la base de données
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Ajout de la colonne 'generation' si elle n'existe pas encore
try:
    cursor.execute("ALTER TABLE antennes ADD COLUMN generation TEXT;")
except sqlite3.OperationalError:
    pass  # La colonne existe déjà

# Mise à jour des libellés de technologies pour le reporting de direction
cursor.execute("UPDATE antennes SET generation = '2G' WHERE radio = 'GSM';")
cursor.execute("UPDATE antennes SET generation = '3G' WHERE radio = 'UMTS';")
cursor.execute("UPDATE antennes SET generation = '4G' WHERE radio = 'LTE';")

# Validation et fermeture
conn.commit()
conn.close()

print("Mise à jour des générations d'antennes effectuée avec succès.")


# ### 📏 Nettoyage et Arrondi de la Portée des Antennes (`portee_km`)
# Harmonisation des valeurs de portée des antennes (`portee_km`) en arrondissant les distances à l'unité (sans décimales superflues) pour garantir un affichage propre dans les rapports de direction, sans perturber la structure de la base de données.

# In[35]:


import sqlite3

# Chemin vers la base de données SQLite
db_path = "observatoire.db"

# Connexion à la base de données
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Arrondir la colonne 'portee_km' à 0 décimale pour éliminer les chiffres après la virgule
cursor.execute("UPDATE antennes SET portee_km = ROUND(portee_km, 0);")

# Validation et fermeture de la connexion
conn.commit()
conn.close()

print("Arrondi de la portée des antennes (portee_km) effectué avec succès.")


# ### 👥 Nettoyage et Arrondi de la Population dans la Table `provinces`
# Harmonisation des données démographiques de la table `provinces` en arrondissant les valeurs de population à l'entier le plus proche (suppression des décimales issues des extractions raster WorldPop) pour garantir des indicateurs de direction clairs et professionnels.

# In[36]:


import sqlite3

# Chemin vers la base de données SQLite
db_path = "observatoire.db"

# Connexion à la base de données
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Arrondir la colonne population à 0 décimale (valeurs entières)
cursor.execute("UPDATE provinces SET population = ROUND(population, 0);")

# Validation et fermeture de la connexion
conn.commit()
conn.close()

print("Arrondi de la population des provinces effectué avec succès.")


# ### 📐 Standardisation Géographique et Démographique de la Table `territoires`
# Ajustement professionnel des métriques pour les rapports exécutifs :
# * **Superficie (`superficie_kmcarre`)** : Arrondie à **2 décimales** (standard cartographique et topographique pour les superficies).
# * **Population (`population`)** : Arrondie à l'**entier strict** (0 décimale) pour éliminer les décimales issues des interpolations raster WorldPop.

# In[37]:


import sqlite3

# Chemin vers la base de données SQLite
db_path = "observatoire.db"

# Connexion à la base de données
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 1. Arrondir la superficie à 2 décimales (en utilisant la colonne exacte superficie_km2)
cursor.execute("UPDATE territoires SET superficie_km2 = ROUND(superficie_km2, 2);")

# 2. Arrondir la population à l'entier (0 décimale)
cursor.execute("UPDATE territoires SET population = ROUND(population, 0);")

# Validation et fermeture de la connexion
conn.commit()
conn.close()

print("Mise à jour et formatage des superficies (km²) et de la population des territoires effectués avec succès.")


# netoyage base

# In[38]:


import sqlite3

db_path = "observatoire.db"
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# Suppression de la table créée par erreur pour nettoyer la base
cursor.execute("DROP TABLE IF EXISTS indicateurs;")

conn.commit()
conn.close()

print("Nettoyage effectué : la table 'indicateurs' erronée a été supprimée. Ta base est propre.")


# ### 📋 Analyse et Alignement de la table `indicateurs_territoire`
# Pour répondre parfaitement à tes **4 KPI stratégiques** pour la direction (densités, zones blanches, distance moyenne, et mix technologique), analysons la structure actuelle et les ajouts nécessaires :
# 
# 1. **Ce qui est déjà prêt dans ta table :**
#    * `adm2_pcode`, `date_calcul`, `population`, `nb_antennes`, `antennes_10k`, `nb_agents`, `agents_10k`, `pct_pop_zone_blanche`, `dist_moy_agent_km`, `classe`.
# 2. **Ce qu'il faut impérativement ajouter pour ton KPI n°4 (Mix 2G/3G/4G par province/territoire) :**
#    * Ta table actuelle ne sépare pas les technologies. Pour que tu puisses faire des visualisations lourdes et propres sur la 2G, la 3G et la 4G, nous allons ajouter **3 colonnes indispensables** :
#      * `nb_antennes_2g` (nombre d'antennes 2G)
#      * `nb_antennes_3g` (nombre d'antennes 3G)
#      * `nb_antennes_4g` (nombre d'antennes 4G)
#    * *Pourquoi ?* Sans ces colonnes, impossible de ventiler la technologie pour la direction. Rien n'est supprimé, on vient simplement enrichir ta table officielle.

# In[39]:


import sqlite3

# Chemin vers la base de données SQLite
db_path = "observatoire.db"

# Connexion à la base de données
conn = sqlite3.connect(db_path)
cursor = conn.cursor()

# 1. Vérification des colonnes existantes dans 'indicateurs_territoire'
cursor.execute("PRAGMA table_info(indicateurs_territoire);")
colonnes_existantes = [col[1] for col in cursor.fetchall()]
print(f"Colonnes actuelles : {colonnes_existantes}")

# 2. Ajout sécurisé des colonnes manquantes pour le mix technologique (2G, 3G, 4G)
colonnes_a_ajouter = [
    ("nb_antennes_2g", "INTEGER DEFAULT 0"),
    ("nb_antennes_3g", "INTEGER DEFAULT 0"),
    ("nb_antennes_4g", "INTEGER DEFAULT 0")
]

for col_nom, col_type in colonnes_a_ajouter:
    if col_nom not in colonnes_existantes:
        cursor.execute(f"ALTER TABLE indicateurs_territoire ADD COLUMN {col_nom} {col_type};")
        print(f"-> Colonne pertinente ajoutée : '{col_nom}'")
    else:
        print(f"-> La colonne '{col_nom}' est déjà présente.")

conn.commit()
conn.close()

print("\nStructure de 'indicateurs_territoire' validée et prête pour recevoir l'ensemble de nos données !")


# ### 🔒 Garantie d'Intégrité Relationnelle & Chargement des Données Brutes
# * **Impact relationnel : 0 %** : Ajouter de simples colonnes de comptage (`nb_antennes_2g`, etc.) en fin de table n'altère aucune relation (`FOREIGN KEY`), ne touche à aucune clé primaire, et n'affecte pas les autres tables (`territoires`, `antennes`, etc.). C'est une extension purement additive.
# * **Étape de chargement brut (Sans calcul complexe)** : Avant de calculer les ratios ou les distances, nous allons charger dans `indicateurs_territoire` la structure de base par territoire : population, totaux d'antennes, d'agents, et ventilation technologique par jointure directe, sans fioritures.

# In[40]:


import sqlite3
import pandas as pd
from datetime import datetime

# Chemin vers la base de données SQLite
db_path = "observatoire.db"
date_calcul_str = datetime.now().strftime('%Y-%m-%d')

# Connexion à la base de données
conn = sqlite3.connect(db_path)

# Requête de jointure et d'agrégation brute (incluant le mix technologique 2G/3G/4G)
query = """
    SELECT 
        t.adm2_pcode,
        COALESCE(t.population, 0) as population,
        COUNT(DISTINCT a.antenne_id) as nb_antennes,
        SUM(CASE WHEN a.generation = '2G' THEN 1 ELSE 0 end) as nb_antennes_2g,
        SUM(CASE WHEN a.generation = '3G' THEN 1 ELSE 0 end) as nb_antennes_3g,
        SUM(CASE WHEN a.generation = '4G' THEN 1 ELSE 0 end) as nb_antennes_4g,
        COUNT(DISTINCT p.pdv_id) as nb_agents
    FROM territoires t
    LEFT JOIN antennes a ON t.adm2_pcode = a.adm2_pcode
    LEFT JOIN points_vente_emoney p ON t.adm2_pcode = p.adm2_pcode
    GROUP BY t.adm2_pcode, t.population;
"""

df_brut = pd.read_sql(query, conn)

# Ajout des champs de date et des colonnes de calcul en attente (valeurs par défaut à 0 ou neutres)
df_brut['date_calcul'] = date_calcul_str
df_brut['antennes_10k'] = 0.0
df_brut['agents_10k'] = 0.0
df_brut['pct_pop_zone_blanche'] = 0.0
df_brut['dist_moy_agent_km'] = 0.0
df_brut['classe'] = 'Standard'

cursor = conn.cursor()

# Vidage propre de la table pour un chargement propre
cursor.execute("DELETE FROM indicateurs_territoire;")

# Insertion des données brutes chargées par jointure
inseres = 0
for _, row in df_brut.iterrows():
    cursor.execute("""
        INSERT INTO indicateurs_territoire (
            adm2_pcode, date_calcul, population, nb_antennes, 
            nb_antennes_2g, nb_antennes_3g, nb_antennes_4g,
            nb_agents, antennes_10k, agents_10k, 
            pct_pop_zone_blanche, dist_moy_agent_km, classe
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
    """, (
        row['adm2_pcode'],
        row['date_calcul'],
        row['population'],
        row['nb_antennes'],
        int(row['nb_antennes_2g']),
        int(row['nb_antennes_3g']),
        int(row['nb_antennes_4g']),
        row['nb_agents'],
        row['antennes_10k'],
        row['agents_10k'],
        row['pct_pop_zone_blanche'],
        row['dist_moy_agent_km'],
        row['classe']
    ))
    inseres += 1

conn.commit()
conn.close()

print(f"Chargement brut réussi : {inseres} territoires injectés avec leurs données de base et la ventilation technologique (2G/3G/4G).")


# ### 📡 Étape 2 : Calcul du KPI des Zones Blanches (`pct_pop_zone_blanche`)
# Évaluation de la proportion de la population vivant dans des zones blanches (définies par une distance supérieure à 5 km d'une antenne relais).

# In[41]:


import sqlite3
import pandas as pd

db_path = "observatoire.db"
conn = sqlite3.connect(db_path)

# Exemple de script pour le calcul des zones blanches 
# (À adapter selon tes couches spatiales / géodonnées exactes)

cursor = conn.cursor()

# Exemple de mise à jour (valeur provisoire ou calcul spatial à intégrer ici)
cursor.execute("""
    UPDATE indicateurs_territoire 
    SET pct_pop_zone_blanche = 0.0;
""")

conn.commit()
conn.close()

print("Étape des zones blanches initialisée.")


# ### 📊 KPI 1 : Calcul des densités d'infrastructures pour 10 000 habitants
# Calcul des ratios normalisés `antennes_10k` et `agents_10k` par territoire pour évaluer la couverture relative par rapport à la population résidente.

# In[42]:


import sqlite3
import pandas as pd

db_path = "observatoire.db"
conn = sqlite3.connect(db_path)

query = "SELECT adm2_pcode, population, nb_antennes, nb_agents FROM indicateurs_territoire;"
df = pd.read_sql(query, conn)

df['antennes_10k'] = df.apply(
    lambda row: round((row['nb_antennes'] / row['population'] * 10000), 2) if row['population'] > 0 else 0.0, 
    axis=1
)

df['agents_10k'] = df.apply(
    lambda row: round((row['nb_agents'] / row['population'] * 10000), 2) if row['population'] > 0 else 0.0, 
    axis=1
)

cursor = conn.cursor()
for _, row in df.iterrows():
    cursor.execute("""
        UPDATE indicateurs_territoire 
        SET antennes_10k = ?, agents_10k = ?
        WHERE adm2_pcode = ?;
    """, (row['antennes_10k'], row['agents_10k'], row['adm2_pcode']))

conn.commit()
conn.close()


# CORRECTION KPI1

# In[43]:


import sqlite3
import pandas as pd

db_path = "observatoire.db"
conn = sqlite3.connect(db_path)

query = "SELECT adm2_pcode, population, nb_antennes, nb_agents FROM indicateurs_territoire;"
df = pd.read_sql(query, conn)

def calcul_densite(compte, pop):
    if pd.isna(pop) or pop <= 0:
        return None
    val = 0 if pd.isna(compte) else compte
    return round((float(val) / float(pop)) * 10000.0, 2)

df["antennes_10k"] = df.apply(
    lambda row: calcul_densite(row["nb_antennes"], row["population"]),
    axis=1,
)

df["agents_10k"] = df.apply(
    lambda row: calcul_densite(row["nb_agents"], row["population"]),
    axis=1,
)

cursor = conn.cursor()
for row in df.itertuples():
    nb_ant = int(row.nb_antennes) if pd.notna(row.nb_antennes) else 0
    nb_agt = int(row.nb_agents) if pd.notna(row.nb_agents) else 0
    ant_10k = None if pd.isna(row.antennes_10k) else float(row.antennes_10k)
    agt_10k = None if pd.isna(row.agents_10k) else float(row.agents_10k)

    cursor.execute(
        """
        UPDATE indicateurs_territoire
        SET nb_antennes = ?,
            antennes_10k = ?,
            nb_agents = ?,
            agents_10k = ?
        WHERE adm2_pcode = ?;
        """,
        (nb_ant, ant_10k, nb_agt, agt_10k, row.adm2_pcode),
    )

conn.commit()
conn.close()
print("KPI 1 mis à jour : 0.0 conservé quand antennes/agents = 0 avec population valide.")


# affichage base

# In[44]:


import sqlite3
import pandas as pd

conn = sqlite3.connect("observatoire.db")

query = """
SELECT 
    adm2_pcode,
    population,
    nb_antennes,
    antennes_10k,
    nb_agents,
    agents_10k
FROM indicateurs_territoire
ORDER BY adm2_pcode;
"""

df_res = pd.read_sql(query, conn)
conn.close()

# Affichage complet de toutes les lignes et colonnes dans Jupyter / console
pd.set_option("display.max_rows", None)
pd.set_option("display.max_columns", None)
pd.set_option("display.width", 1000)

print(df_res)


# In[45]:


import sqlite3
import pandas as pd

db_path = "observatoire.db"
conn = sqlite3.connect(db_path)

query = "SELECT adm2_pcode, population, nb_antennes, nb_agents FROM indicateurs_territoire;"
df = pd.read_sql(query, conn)

def calcul_densite(compte, pop):
    if pd.isna(pop) or pop <= 0 or pd.isna(compte):
        return None
    return round((float(compte) / float(pop)) * 10000.0, 2)

df["antennes_10k"] = df.apply(
    lambda row: calcul_densite(row["nb_antennes"], row["population"]),
    axis=1,
)

df["agents_10k"] = df.apply(
    lambda row: calcul_densite(row["nb_agents"], row["population"]),
    axis=1,
)

cursor = conn.cursor()
for row in df.itertuples():
    nb_ant = int(row.nb_antennes) if pd.notna(row.nb_antennes) else 0
    nb_agt = int(row.nb_agents) if pd.notna(row.nb_agents) else 0
    ant_10k = None if pd.isna(row.antennes_10k) else float(row.antennes_10k)
    agt_10k = None if pd.isna(row.agents_10k) else float(row.agents_10k)

    cursor.execute(
        """
        UPDATE indicateurs_territoire
        SET nb_antennes = ?,
            antennes_10k = ?,
            nb_agents = ?,
            agents_10k = ?
        WHERE adm2_pcode = ?;
        """,
        (nb_ant, ant_10k, nb_agt, agt_10k, row.adm2_pcode),
    )

conn.commit()
conn.close()
print("KPI 1 mis à jour avec NULL si population absente ou nulle.")


# kpi2

# In[46]:


# kpi2
import sqlite3
import time
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.transform import xy
from rasterio.warp import transform as warp_transform
from shapely import Point, STRtree
from sklearn.neighbors import BallTree

# =====================================================
# PARAMETRES
# =====================================================

DB_PATH = "observatoire.db"
RASTER_TIF_PATH = r"data\raw\worldpop\COD_population_v4_4_gridded\COD_Population_v4_4_gridded.tif"
ADM2_SHP_PATH = r"data\raw\cod_admin_boundaries\cod_admin2.shp"

SEUIL_DISTANCE_KM = 5.0
RAYON_TERRE_KM = 6371.0
LOG_EVERY_N_BLOCKS = 250


def trouver_colonne_adm2(gdf: gpd.GeoDataFrame) -> str:
    mapping = {c.lower(): c for c in gdf.columns}
    for candidat in ("adm2_pcode", "admin2pcode", "adm2code", "pcode"):
        if candidat in mapping:
            return mapping[candidat]
    raise ValueError(f"Colonne code ADM2 introuvable. Colonnes : {list(gdf.columns)}")


t0 = time.perf_counter()

# =====================================================
# 1. CHARGEMENT TERRITOIRES, POLYGONES ADM2 ET ANTENNES
# =====================================================

conn = sqlite3.connect(DB_PATH)

territoires = pd.read_sql("SELECT adm2_pcode FROM territoires;", conn)
territoires["adm2_pcode"] = territoires["adm2_pcode"].astype(str).str.strip()
codes_territoires = sorted(territoires["adm2_pcode"].dropna().unique())
set_codes = set(codes_territoires)

adm2 = gpd.read_file(ADM2_SHP_PATH)
col_code = trouver_colonne_adm2(adm2)

adm2 = adm2[[col_code, "geometry"]].rename(columns={col_code: "adm2_pcode"}).copy()
adm2["adm2_pcode"] = adm2["adm2_pcode"].astype(str).str.strip()
adm2 = adm2[adm2["adm2_pcode"].isin(set_codes) & adm2.geometry.notna()].copy()

if adm2.crs is None:
    conn.close()
    raise ValueError("Le shapefile ADM2 n'a pas de CRS défini.")

adm2 = adm2.to_crs("EPSG:4326").dissolve(by="adm2_pcode", as_index=False)
adm2["geometry"] = adm2.geometry.buffer(0)

if adm2.empty:
    conn.close()
    raise ValueError("Aucun polygone ADM2 ne correspond aux codes de la base.")

# Indexation entière des territoires pour bincount rapide
code_to_idx = {code: i for i, code in enumerate(codes_territoires)}
geoms_adm2 = adm2["geometry"].to_numpy()
geom_to_code_idx = np.array([code_to_idx[c] for c in adm2["adm2_pcode"]], dtype=np.int64)
arbre_adm2 = STRtree(geoms_adm2)

antennes = pd.read_sql(
    """
    SELECT lon, lat
    FROM antennes
    WHERE lon IS NOT NULL
      AND lat IS NOT NULL
      AND lon BETWEEN -180 AND 180
      AND lat BETWEEN -90 AND 90;
    """,
    conn,
)

a_des_antennes = len(antennes) > 0
arbre_antennes = None
if a_des_antennes:
    coords_ant_rad = np.radians(antennes[["lat", "lon"]].to_numpy(dtype=np.float64))
    arbre_antennes = BallTree(coords_ant_rad, metric="haversine")


# =====================================================
# 2. CALCUL PAR FENETRES OPTIMISE (STRTREE + BINCOUNT)
# =====================================================

n_terr = len(codes_territoires)
acc_nb_pixels = np.zeros(n_terr, dtype=np.int64)
acc_pop_totale = np.zeros(n_terr, dtype=np.float64)
acc_pop_hors_5km = np.zeros(n_terr, dtype=np.float64)

pixels_affectes = 0
pixels_non_affectes = 0
pixels_multi_affectes = 0
nb_blocs_vus = 0

minx, miny, maxx, maxy = adm2.total_bounds

with rasterio.open(RASTER_TIF_PATH) as src:
    if src.crs is None:
        conn.close()
        raise ValueError("Le raster de population n'a pas de CRS défini.")

    crs_src = src.crs
    est_4326 = crs_src.to_string() == "EPSG:4326"
    nodata = src.nodata
    windows = list(src.block_windows(1))
    total_windows = len(windows)

    for _, fenetre in windows:
        nb_blocs_vus += 1
        if nb_blocs_vus % LOG_EVERY_N_BLOCKS == 0:
            elapsed = time.perf_counter() - t0
            print(f"Progression fenêtres : {nb_blocs_vus}/{total_windows} ({elapsed:.1f}s)")

        if est_4326:
            wb = src.window_bounds(fenetre)
            if wb[2] < minx or wb[0] > maxx or wb[3] < miny or wb[1] > maxy:
                continue

        bloc = src.read(1, window=fenetre, masked=True)
        masque = (~np.ma.getmaskarray(bloc)) & np.isfinite(bloc.data) & (bloc.data > 0)
        if nodata is not None and np.isfinite(nodata):
            masque = masque & (bloc.data != nodata)

        lignes, cols = np.where(masque)
        if len(lignes) == 0:
            continue

        pops = np.asarray(bloc.data[lignes, cols], dtype=np.float64)
        xs, ys = xy(src.window_transform(fenetre), lignes, cols, offset="center")
        xs = np.asarray(xs, dtype=np.float64)
        ys = np.asarray(ys, dtype=np.float64)

        if not est_4326:
            lons, lats = warp_transform(crs_src, "EPSG:4326", xs.tolist(), ys.tolist())
            lons = np.asarray(lons, dtype=np.float64)
            lats = np.asarray(lats, dtype=np.float64)
        else:
            lons, lats = xs, ys

        dans_emprise = (lons >= minx) & (lons <= maxx) & (lats >= miny) & (lats <= maxy)
        if not dans_emprise.any():
            continue

        lons = lons[dans_emprise]
        lats = lats[dans_emprise]
        pops = pops[dans_emprise]

        pts = np.array([Point(float(lo), float(la)) for lo, la in zip(lons, lats)], dtype=object)
        # query retourne deux tableaux : [indices_points, indices_geometries]
        idx_pts, idx_geoms = arbre_adm2.query(pts, predicate="within")

        if len(idx_pts) == 0:
            pixels_non_affectes += len(pts)
            continue

        # Détection et exclusion des points touchant plusieurs polygones pour unicité stricte
        counts_par_pt = np.bincount(idx_pts, minlength=len(pts))
        multi_pts = np.where(counts_par_pt > 1)[0]
        if len(multi_pts) > 0:
            pixels_multi_affectes += int(np.sum(counts_par_pt[multi_pts] - 1))
            masque_unique = counts_par_pt[idx_pts] == 1
            idx_pts = idx_pts[masque_unique]
            idx_geoms = idx_geoms[masque_unique]

        if len(idx_pts) == 0:
            pixels_non_affectes += len(pts)
            continue

        pixels_affectes += len(idx_pts)
        pixels_non_affectes += len(pts) - len(idx_pts)

        terr_idx = geom_to_code_idx[idx_geoms]
        pops_aff = pops[idx_pts]
        lats_aff = lats[idx_pts]
        lons_aff = lons[idx_pts]

        if a_des_antennes:
            coords_pix_rad = np.radians(np.column_stack([lats_aff, lons_aff]))
            dist_rad, _ = arbre_antennes.query(coords_pix_rad, k=1)
            dist_km = dist_rad[:, 0] * RAYON_TERRE_KM
            pops_hors_5 = np.where(dist_km > SEUIL_DISTANCE_KM, pops_aff, 0.0)
        else:
            pops_hors_5 = np.zeros_like(pops_aff)

        acc_nb_pixels += np.bincount(terr_idx, minlength=n_terr)
        acc_pop_totale += np.bincount(terr_idx, weights=pops_aff, minlength=n_terr)
        acc_pop_hors_5km += np.bincount(terr_idx, weights=pops_hors_5, minlength=n_terr)


# =====================================================
# 3. MISE A JOUR SQLITE ET CONTROLES DE COHERENCE
# =====================================================

cursor = conn.cursor()
nb_calcules = 0
nb_null = 0

for i, code in enumerate(codes_territoires):
    nb_pix = int(acc_nb_pixels[i])
    pop_tot = float(acc_pop_totale[i])
    pop_hors_5 = float(acc_pop_hors_5km[i])

    if not a_des_antennes or nb_pix == 0 or pop_tot <= 0.0:
        pct_zb = None
        nb_null += 1
    else:
        pct_brut = (pop_hors_5 / pop_tot) * 100.0
        pct_zb = round(float(np.clip(pct_brut, 0.0, 100.0)), 2)
        nb_calcules += 1

    cursor.execute(
        """
        UPDATE indicateurs_territoire
        SET pct_pop_zone_blanche = ?
        WHERE adm2_pcode = ?;
        """,
        (pct_zb, code),
    )

conn.commit()

assert float(acc_pop_hors_5km.sum()) <= float(acc_pop_totale.sum()) + 1e-6

df_verif = pd.read_sql("SELECT pct_pop_zone_blanche FROM indicateurs_territoire;", conn)
conn.close()

valeurs_non_nulles = df_verif["pct_pop_zone_blanche"].dropna()
assert ((valeurs_non_nulles >= 0.0) & (valeurs_non_nulles <= 100.0)).all()

duree_totale = time.perf_counter() - t0
print(f"\nTerminé en {duree_totale:.1f}s")
print(f"Territoires calculés : {nb_calcules} | Territoires NULL : {nb_null}")
print(f"Pixels affectés : {pixels_affectes} | Non affectés : {pixels_non_affectes} | Multi-affectés exclus : {pixels_multi_affectes}")
print(f"Population raster rattachée : {acc_pop_totale.sum():,.2f} | Population > 5 km : {acc_pop_hors_5km.sum():,.2f}")


# kpi3

# In[47]:


# KPI3
import sqlite3
import time
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.transform import xy
from rasterio.warp import transform as warp_transform
from shapely import Point, STRtree
from sklearn.neighbors import BallTree

# =====================================================
# PARAMETRES
# =====================================================

DB_PATH = "observatoire.db"
RASTER_TIF_PATH = r"data\raw\worldpop\COD_population_v4_4_gridded\COD_Population_v4_4_gridded.tif"
ADM2_SHP_PATH = r"data\raw\cod_admin_boundaries\cod_admin2.shp"

RAYON_TERRE_KM = 6371.0
LOG_EVERY_N_BLOCKS = 250


def trouver_colonne_adm2(gdf: gpd.GeoDataFrame) -> str:
    """Identifie la colonne du code ADM2 quel que soit la casse."""
    mapping = {c.lower(): c for c in gdf.columns}
    for candidat in ("adm2_pcode", "admin2pcode", "adm2code", "pcode"):
        if candidat in mapping:
            return mapping[candidat]
    raise ValueError(f"Colonne code ADM2 introuvable. Colonnes : {list(gdf.columns)}")


t0 = time.perf_counter()

# =====================================================
# 1. CHARGEMENT TERRITOIRES, POLYGONES ADM2 ET AGENTS E-MONEY
# =====================================================

conn = sqlite3.connect(DB_PATH)

territoires = pd.read_sql("SELECT adm2_pcode FROM territoires;", conn)
territoires["adm2_pcode"] = territoires["adm2_pcode"].astype(str).str.strip()
codes_territoires = sorted(territoires["adm2_pcode"].dropna().unique())
set_codes = set(codes_territoires)

adm2 = gpd.read_file(ADM2_SHP_PATH)
col_code = trouver_colonne_adm2(adm2)

adm2 = adm2[[col_code, "geometry"]].rename(columns={col_code: "adm2_pcode"}).copy()
adm2["adm2_pcode"] = adm2["adm2_pcode"].astype(str).str.strip()
adm2 = adm2[adm2["adm2_pcode"].isin(set_codes) & adm2.geometry.notna()].copy()

if adm2.crs is None:
    conn.close()
    raise ValueError("Le shapefile ADM2 n'a pas de CRS défini.")

adm2 = adm2.to_crs("EPSG:4326").dissolve(by="adm2_pcode", as_index=False)
adm2["geometry"] = adm2.geometry.buffer(0)

if adm2.empty:
    conn.close()
    raise ValueError("Aucun polygone ADM2 ne correspond aux codes de la base.")

code_to_idx = {code: i for i, code in enumerate(codes_territoires)}
geoms_adm2 = adm2["geometry"].to_numpy()
geom_to_code_idx = np.array([code_to_idx[c] for c in adm2["adm2_pcode"]], dtype=np.int64)
arbre_adm2 = STRtree(geoms_adm2)

# Chargement des points de vente / agents e-money valides (tous territoires confondus)
agents = pd.read_sql(
    """
    SELECT lon, lat
    FROM points_vente_emoney
    WHERE lon IS NOT NULL
      AND lat IS NOT NULL
      AND lon BETWEEN 11.0 AND 32.0
      AND lat BETWEEN -14.0 AND 6.0;
    """,
    conn,
)

a_des_agents = len(agents) > 0
arbre_agents = None
if a_des_agents:
    coords_agents_rad = np.radians(agents[["lat", "lon"]].to_numpy(dtype=np.float64))
    arbre_agents = BallTree(coords_agents_rad, metric="haversine")


# =====================================================
# 2. CALCUL PAR FENETRES (STRTREE + BALLTREE + BINCOUNT)
# =====================================================

n_terr = len(codes_territoires)
acc_nb_pixels = np.zeros(n_terr, dtype=np.int64)
acc_pop_totale = np.zeros(n_terr, dtype=np.float64)
acc_pop_x_dist = np.zeros(n_terr, dtype=np.float64)

pixels_affectes = 0
pixels_non_affectes = 0
pixels_multi_affectes = 0
nb_blocs_vus = 0

minx, miny, maxx, maxy = adm2.total_bounds

with rasterio.open(RASTER_TIF_PATH) as src:
    if src.crs is None:
        conn.close()
        raise ValueError("Le raster de population n'a pas de CRS défini.")

    crs_src = src.crs
    est_4326 = crs_src.to_string() == "EPSG:4326"
    nodata = src.nodata
    windows = list(src.block_windows(1))
    total_windows = len(windows)

    for _, fenetre in windows:
        nb_blocs_vus += 1
        if nb_blocs_vus % LOG_EVERY_N_BLOCKS == 0:
            elapsed = time.perf_counter() - t0
            print(f"Progression fenêtres : {nb_blocs_vus}/{total_windows} ({elapsed:.1f}s)")

        if est_4326:
            wb = src.window_bounds(fenetre)
            if wb[2] < minx or wb[0] > maxx or wb[3] < miny or wb[1] > maxy:
                continue

        bloc = src.read(1, window=fenetre, masked=True)
        masque = (~np.ma.getmaskarray(bloc)) & np.isfinite(bloc.data) & (bloc.data > 0)
        if nodata is not None and np.isfinite(nodata):
            masque = masque & (bloc.data != nodata)

        lignes, cols = np.where(masque)
        if len(lignes) == 0:
            continue

        pops = np.asarray(bloc.data[lignes, cols], dtype=np.float64)
        xs, ys = xy(src.window_transform(fenetre), lignes, cols, offset="center")
        xs = np.asarray(xs, dtype=np.float64)
        ys = np.asarray(ys, dtype=np.float64)

        if not est_4326:
            lons, lats = warp_transform(crs_src, "EPSG:4326", xs.tolist(), ys.tolist())
            lons = np.asarray(lons, dtype=np.float64)
            lats = np.asarray(lats, dtype=np.float64)
        else:
            lons, lats = xs, ys

        dans_emprise = (lons >= minx) & (lons <= maxx) & (lats >= miny) & (lats <= maxy)
        if not dans_emprise.any():
            continue

        lons = lons[dans_emprise]
        lats = lats[dans_emprise]
        pops = pops[dans_emprise]

        pts = np.array([Point(float(lo), float(la)) for lo, la in zip(lons, lats)], dtype=object)
        idx_pts, idx_geoms = arbre_adm2.query(pts, predicate="within")

        if len(idx_pts) == 0:
            pixels_non_affectes += len(pts)
            continue

        counts_par_pt = np.bincount(idx_pts, minlength=len(pts))
        multi_pts = np.where(counts_par_pt > 1)[0]
        if len(multi_pts) > 0:
            pixels_multi_affectes += int(np.sum(counts_par_pt[multi_pts] - 1))
            masque_unique = counts_par_pt[idx_pts] == 1
            idx_pts = idx_pts[masque_unique]
            idx_geoms = idx_geoms[masque_unique]

        if len(idx_pts) == 0:
            pixels_non_affectes += len(pts)
            continue

        pixels_affectes += len(idx_pts)
        pixels_non_affectes += len(pts) - len(idx_pts)

        terr_idx = geom_to_code_idx[idx_geoms]
        pops_aff = pops[idx_pts]
        lats_aff = lats[idx_pts]
        lons_aff = lons[idx_pts]

        if a_des_agents:
            coords_pix_rad = np.radians(np.column_stack([lats_aff, lons_aff]))
            dist_rad, _ = arbre_agents.query(coords_pix_rad, k=1)
            dist_km = dist_rad[:, 0] * RAYON_TERRE_KM
            pop_x_dist = pops_aff * dist_km
        else:
            pop_x_dist = np.zeros_like(pops_aff)

        acc_nb_pixels += np.bincount(terr_idx, minlength=n_terr)
        acc_pop_totale += np.bincount(terr_idx, weights=pops_aff, minlength=n_terr)
        acc_pop_x_dist += np.bincount(terr_idx, weights=pop_x_dist, minlength=n_terr)


# =====================================================
# 3. MISE A JOUR SQLITE ET CONTROLES DE COHERENCE
# =====================================================

cursor = conn.cursor()
nb_calcules = 0
nb_null = 0

for i, code in enumerate(codes_territoires):
    nb_pix = int(acc_nb_pixels[i])
    pop_tot = float(acc_pop_totale[i])
    somme_ponderee = float(acc_pop_x_dist[i])

    if not a_des_agents or nb_pix == 0 or pop_tot <= 0.0 or not np.isfinite(somme_ponderee):
        dist_moy = None
        nb_null += 1
    else:
        dist_moy = round(somme_ponderee / pop_tot, 2)
        nb_calcules += 1

    cursor.execute(
        """
        UPDATE indicateurs_territoire
        SET dist_moy_agent_km = ?
        WHERE adm2_pcode = ?;
        """,
        (dist_moy, code),
    )

conn.commit()

df_verif = pd.read_sql("SELECT dist_moy_agent_km FROM indicateurs_territoire;", conn)
conn.close()

valeurs_non_nulles = df_verif["dist_moy_agent_km"].dropna()
assert (valeurs_non_nulles >= 0.0).all(), "Distance moyenne négative détectée."

duree_totale = time.perf_counter() - t0
print(f"\nTerminé en {duree_totale:.1f}s")
print(f"Agents e-money valides chargés : {len(agents)}")
print(f"Territoires calculés : {nb_calcules} | Territoires NULL : {nb_null}")
print(f"Pixels affectés : {pixels_affectes} | Non affectés : {pixels_non_affectes} | Multi-affectés exclus : {pixels_multi_affectes}")
if acc_pop_totale.sum() > 0 and a_des_agents:
    dist_globale = acc_pop_x_dist.sum() / acc_pop_totale.sum()
    print(f"Distance moyenne pondérée globale (pixels rattachés) : {dist_globale:.2f} km")


# kpi4

# In[48]:


import sqlite3
import pandas as pd

DB_PATH = "observatoire.db"

GEN_MAP = {
    "2G": "2G",
    "GSM": "2G",
    "2.5G": "2G",
    "GPRS": "2G",
    "EDGE": "2G",
    "3G": "3G",
    "UMTS": "3G",
    "WCDMA": "3G",
    "HSPA": "3G",
    "4G": "4G",
    "LTE": "4G",
    "LTE-A": "4G",
    "5G": "5G",
    "NR": "5G",
}


def normaliser_generation(row) -> str | None:
    gen_raw = str(row.get("generation") or "").strip().upper()
    if gen_raw in GEN_MAP:
        return GEN_MAP[gen_raw]
    if gen_raw in ("2G", "3G", "4G"):
        return gen_raw

    radio_raw = str(row.get("radio") or "").strip().upper()
    if radio_raw in GEN_MAP:
        return GEN_MAP[radio_raw]
    return None


conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# 1. Récupération des provinces (depuis la table des 26 provinces si présente, sinon via territoires)
tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table';")}

prov_table = None
for cand in ("provinces", "indicateurs_province", "stats_province", "mix_techno_province"):
    if cand in tables:
        prov_table = cand
        break

if prov_table:
    provinces_df = pd.read_sql(f"SELECT * FROM {prov_table};", conn)
else:
    provinces_df = pd.read_sql("SELECT DISTINCT adm1_pcode, province FROM territoires;", conn)

col_adm1 = next((c for c in provinces_df.columns if c.lower() == "adm1_pcode"), None)
if col_adm1 is None:
    conn.close()
    raise ValueError("Colonne adm1_pcode introuvable pour les provinces.")

provinces_df[col_adm1] = provinces_df[col_adm1].astype(str).str.strip()
liste_provinces = sorted(provinces_df[col_adm1].dropna().unique())

# 2. Mapping adm2_pcode -> adm1_pcode via territoires
terr_df = pd.read_sql("SELECT adm2_pcode, adm1_pcode FROM territoires;", conn)
terr_df["adm2_pcode"] = terr_df["adm2_pcode"].astype(str).str.strip()
terr_df["adm1_pcode"] = terr_df["adm1_pcode"].astype(str).str.strip()
map_adm2_to_adm1 = dict(zip(terr_df["adm2_pcode"], terr_df["adm1_pcode"]))

# 3. Chargement et nettoyage des antennes (sans toucher à classe ni aux KPI 1-3)
ant_df = pd.read_sql("SELECT * FROM antennes;", conn)
if "antenne_id" in ant_df.columns:
    ant_df = ant_df.drop_duplicates(subset=["antenne_id"]).copy()

ant_df["adm2_pcode"] = ant_df["adm2_pcode"].astype(str).str.strip()
ant_df["adm1_pcode"] = ant_df["adm2_pcode"].map(map_adm2_to_adm1)
ant_df["gen_norm"] = ant_df.apply(normaliser_generation, axis=1)

valides = ant_df[
    ant_df["adm1_pcode"].isin(set(liste_provinces)) & ant_df["gen_norm"].isin(["2G", "3G", "4G"])
].copy()

# 4. Calcul des parts 2G / 3G / 4G par province
resultats = []
for code_prov in liste_provinces:
    sous = valides[valides["adm1_pcode"] == code_prov]
    n_2g = int((sous["gen_norm"] == "2G").sum())
    n_3g = int((sous["gen_norm"] == "3G").sum())
    n_4g = int((sous["gen_norm"] == "4G").sum())
    total = n_2g + n_3g + n_4g

    if total == 0:
        pct_2g = None
        pct_3g = None
        pct_4g = None
    else:
        pct_2g = round((n_2g / total) * 100.0, 2)
        pct_3g = round((n_3g / total) * 100.0, 2)
        pct_4g = round((n_4g / total) * 100.0, 2)

    resultats.append(
        {
            "adm1_pcode": code_prov,
            "nb_2g": n_2g,
            "nb_3g": n_3g,
            "nb_4g": n_4g,
            "total_2g_3g_4g": total,
            "pct_2g": pct_2g,
            "pct_3g": pct_3g,
            "pct_4g": pct_4g,
        }
    )

df_kpi4 = pd.DataFrame(resultats)

# 5. Écriture dans une table dédiée ou mise à jour des colonnes si présentes dans prov_table
if prov_table:
    cols_exist = {r[1] for r in cur.execute(f"PRAGMA table_info({prov_table});")}
    for col_name, sql_type in [
        ("pct_2g", "REAL"),
        ("pct_3g", "REAL"),
        ("pct_4g", "REAL"),
        ("nb_2g", "INTEGER"),
        ("nb_3g", "INTEGER"),
        ("nb_4g", "INTEGER"),
    ]:
        if col_name not in cols_exist:
            cur.execute(f"ALTER TABLE {prov_table} ADD COLUMN {col_name} {sql_type};")

    for row in resultats:
        cur.execute(
            f"""
            UPDATE {prov_table}
            SET pct_2g = ?, pct_3g = ?, pct_4g = ?, nb_2g = ?, nb_3g = ?, nb_4g = ?
            WHERE {col_adm1} = ?;
            """,
            (
                row["pct_2g"],
                row["pct_3g"],
                row["pct_4g"],
                row["nb_2g"],
                row["nb_3g"],
                row["nb_4g"],
                row["adm1_pcode"],
            ),
        )
else:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS kpi4_mix_techno_province (
            adm1_pcode TEXT PRIMARY KEY,
            nb_2g INTEGER,
            nb_3g INTEGER,
            nb_4g INTEGER,
            total_2g_3g_4g INTEGER,
            pct_2g REAL,
            pct_3g REAL,
            pct_4g REAL
        );
        """
    )
    for row in resultats:
        cur.execute(
            """
            INSERT INTO kpi4_mix_techno_province
                (adm1_pcode, nb_2g, nb_3g, nb_4g, total_2g_3g_4g, pct_2g, pct_3g, pct_4g)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(adm1_pcode) DO UPDATE SET
                nb_2g = excluded.nb_2g,
                nb_3g = excluded.nb_3g,
                nb_4g = excluded.nb_4g,
                total_2g_3g_4g = excluded.total_2g_3g_4g,
                pct_2g = excluded.pct_2g,
                pct_3g = excluded.pct_3g,
                pct_4g = excluded.pct_4g;
            """,
            (
                row["adm1_pcode"],
                row["nb_2g"],
                row["nb_3g"],
                row["nb_4g"],
                row["total_2g_3g_4g"],
                row["pct_2g"],
                row["pct_3g"],
                row["pct_4g"],
            ),
        )

conn.commit()
conn.close()

print(df_kpi4.to_string(index=False))


# In[49]:


from pathlib import Path

racine = Path(".")
fichiers_geo = list(racine.rglob("*.shp")) + list(racine.rglob("*.gpkg")) + list(racine.rglob("*.geojson"))
fichiers_tif = list(racine.rglob("*.tif"))

print("Couches géographiques trouvées :")
for f in fichiers_geo:
    print(" -", f)

print("\nFichiers raster (.tif) trouvés :")
for t in fichiers_tif:
    print(" -", t)


# classe

# In[50]:


import sqlite3
import numpy as np
import pandas as pd

DB_PATH = "observatoire.db"

# =====================================================
# PARAMETRES DE LA REGLE METIER (CALIBRATION OBSERVATOIRE)
# =====================================================

SEUILS_CLASSE = {
    "zone_blanche_pct_min": 40.0,     # pct_pop_zone_blanche > 40.0 (%)
    "zone_blanche_ant_10k_max": 0.5,  # antennes_10k < 0.5 (pour 10 000 hab.)
    "bien_couvert_ant_10k_min": 2.0,  # antennes_10k >= 2.0 (pour 10 000 hab.)
    "bien_couvert_agt_10k_min": 0.10, # agents_10k >= 0.10 (pour 10 000 hab.)
    "bien_couvert_zb_pct_max": 20.0,  # pct_pop_zone_blanche <= 20.0 (%)
}


def est_valeur_manquante(val) -> bool:
    """Retourne True si la valeur est None, NaN ou non finie."""
    if val is None:
        return True
    try:
        if pd.isna(val):
            return True
        return not np.isfinite(float(val))
    except (TypeError, ValueError):
        return True


def classer_territoire(
    antennes_10k,
    agents_10k,
    pct_pop_zone_blanche,
    seuils: dict = SEUILS_CLASSE,
) -> str:
    """Classe un territoire selon la règle métier et les valeurs manquantes."""
    if (
        est_valeur_manquante(antennes_10k)
        or est_valeur_manquante(agents_10k)
        or est_valeur_manquante(pct_pop_zone_blanche)
    ):
        return "Non classé"

    ant_10k = float(antennes_10k)
    agt_10k = float(agents_10k)
    zb_pct = float(pct_pop_zone_blanche)

    if (
        zb_pct > seuils["zone_blanche_pct_min"]
        or ant_10k < seuils["zone_blanche_ant_10k_max"]
    ):
        return "Zone blanche"

    if (
        ant_10k >= seuils["bien_couvert_ant_10k_min"]
        and agt_10k >= seuils["bien_couvert_agt_10k_min"]
        and zb_pct <= seuils["bien_couvert_zb_pct_max"]
    ):
        return "Bien couvert"

    return "À renforcer"


def mettre_a_jour_classe(
    db_path: str = DB_PATH,
    seuils: dict = SEUILS_CLASSE,
) -> pd.DataFrame:
    """Calcule 'classe' et met à jour indicateurs_territoire dans SQLite."""
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        df = pd.read_sql(
            """
            SELECT adm2_pcode, antennes_10k, agents_10k, pct_pop_zone_blanche
            FROM indicateurs_territoire;
            """,
            conn,
        )

        df["classe"] = [
            classer_territoire(
                r.antennes_10k,
                r.agents_10k,
                r.pct_pop_zone_blanche,
                seuils=seuils,
            )
            for r in df.itertuples(index=False)
        ]

        cur.executemany(
            """
            UPDATE indicateurs_territoire
            SET classe = ?
            WHERE adm2_pcode = ?;
            """,
            list(zip(df["classe"], df["adm2_pcode"])),
        )
        conn.commit()

        verif = pd.read_sql(
            """
            SELECT classe, COUNT(*) AS nb_territoires
            FROM indicateurs_territoire
            GROUP BY classe
            ORDER BY nb_territoires DESC;
            """,
            conn,
        )
    finally:
        conn.close()

    print("Répartition enregistrée dans indicateurs_territoire :")
    print(verif.to_string(index=False))
    return df


if __name__ == "__main__":
    mettre_a_jour_classe()


# ### Journalisation d'exécution (SQLite + CSV) et sortie JSON pour n8n
# 
# Cette étape :
# 1. Insère l'exécution (`horodatage`, `statut`, `message`) dans la table `journal_execution` de `observatoire.db` ;
# 2. Ajoute la même ligne dans `journal_execution.csv` ;
# 3. Affiche un JSON résumé (`territoires`, `zones_blanches`, `statut`) exploitable par **n8n** une fois le notebook exporté en `.py`.

# In[53]:


import csv
import json
import sqlite3
from datetime import datetime
from pathlib import Path

# Compatible Jupyter Notebook (où __file__ n'existe pas) ET script .py
BASE_DIR = Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd()
DB_PATH = str(BASE_DIR / "observatoire.db")
JOURNAL_CSV = BASE_DIR / "journal_execution.csv"


def enregistrer_journal_complet(
    message: str,
    statut: str = "SUCCES",
    db_path: str = DB_PATH,
    csv_path: Path = JOURNAL_CSV,
) -> dict:
    """
    Enregistre l'execution dans :
    1. La table SQLite 'journal_execution' (horodatage, statut, message)
    2. Le fichier CSV 'journal_execution.csv' (horodatage, statut, message)
    Retourne un dictionnaire pret pour la sortie JSON n8n.
    """
    horodatage = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1. Insertion dans la table SQLite journal_execution
    conn = sqlite3.connect(db_path)
    try:
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys = ON;")
        cursor.execute(
            """
            INSERT INTO journal_execution (horodatage, statut, message)
            VALUES (?, ?, ?);
            """,
            (horodatage, statut, message),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    # 2. Ajout dans le fichier journal_execution.csv
    nouveau_fichier = not csv_path.exists()
    with csv_path.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if nouveau_fichier:
            writer.writerow(["horodatage", "statut", "message"])
        writer.writerow([horodatage, statut, message])

    return {
        "horodatage": horodatage,
        "statut": statut,
        "message": message,
    }


def finaliser_et_sortir_json_n8n(
    message: str = "Execution ETL terminee avec succes.",
    statut: str = "SUCCES",
    db_path: str = DB_PATH,
) -> None:
    """
    Enregistre le log (SQLite + CSV), lit les comptages cles dans observatoire.db
    et affiche un JSON propre sur stdout pour n8n.
    """
    log_info = enregistrer_journal_complet(
        message=message,
        statut=statut,
        db_path=db_path,
        csv_path=JOURNAL_CSV,
    )

    total_territoires = 0
    zones_blanches = 0
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM indicateurs_territoire;")
        total_territoires = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM indicateurs_territoire WHERE classe = 'Zone blanche';")
        zones_blanches = cur.fetchone()[0]
        conn.close()
    except Exception:
        pass

    print(
        json.dumps(
            {
                "horodatage": log_info["horodatage"],
                "statut": log_info["statut"],
                "message": log_info["message"],
                "territoires": total_territoires,
                "zones_blanches": zones_blanches,
            },
            ensure_ascii=False,
        )
    )


# Appel de la fonction qui crée le journal_execution.csv

# In[ ]:


finaliser_et_sortir_json_n8n(
    message="Test creation journal_execution.csv et table SQLite",
    statut="SUCCES",
)

print("Fichier créé ? :", JOURNAL_CSV.exists())
print(JOURNAL_CSV.read_text(encoding="utf-8"))

