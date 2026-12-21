import sqlite3
import numpy as np
import pandas as pd

DB_PATH = "observatoire.db"

# =====================================================
# PARAMETRES DE LA REGLE METIER (MODIFIABLES ICI)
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
    """
    Applique la règle métier Kadea Telco :
    1. 'Non classé' si au moins un indicateur est manquant (NULL / NaN)
    2. 'Zone blanche' si pct_pop_zone_blanche > 40.0 OU antennes_10k < 0.5
    3. 'Bien couvert' si antennes_10k >= 2.0 ET agents_10k >= 0.10 ET pct_pop_zone_blanche <= 20.0
    4. 'À renforcer' dans les autres cas valides
    """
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


def executer_classification(db_path: str = DB_PATH, seuils: dict = SEUILS_CLASSE) -> pd.DataFrame:
    """Met à jour la colonne 'classe' dans indicateurs_territoire et retourne l'aperçu."""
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

        for row in df[["adm2_pcode", "classe"]].itertuples(index=False):
            cur.execute(
                """
                UPDATE indicateurs_territoire
                SET classe = ?
                WHERE adm2_pcode = ?;
                """,
                (row.classe, row.adm2_pcode),
            )

        conn.commit()
    finally:
        conn.close()

    return df


if __name__ == "__main__":
    df_res = executer_classification()
    print("Répartition des classes :")
    print(df_res["classe"].value_counts(dropna=False).to_string())