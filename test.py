import csv
from datetime import datetime
from pathlib import Path

JOURNAL_PATH = Path("journal_execution.csv")

def log_execution(entree: str, resultat: str, statut: str = "OK") -> None:
    fichier_existe = JOURNAL_PATH.exists()
    with JOURNAL_PATH.open("a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not fichier_existe:
            writer.writerow(["date", "entree", "resultat", "statut"])
        writer.writerow([
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            entree,
            resultat,
            statut,
        ])
        