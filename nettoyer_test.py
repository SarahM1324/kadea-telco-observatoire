import sqlite3

conn = sqlite3.connect("observatoire.db")
cursor = conn.cursor()

# Supprimer les entrées de test qui n'ont rien à faire là
cursor.execute("DELETE FROM territoires WHERE adm2_pcode IN ('CD1001', 'CD7101');")
conn.commit()

# Afficher le nouveau compte exact par type
cursor.execute("SELECT type_entite, COUNT(*) FROM territoires GROUP BY type_entite;")
for row in cursor.fetchall():
    print(f"-> {row[0]}s : {row[1]} entités")

conn.close()