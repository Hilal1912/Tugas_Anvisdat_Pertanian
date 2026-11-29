import mysql.connector
import random
import numpy as np

# Koneksi ke MySQL
db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="", # Sesuaikan jika MySQL kamu memakai password
    database="db_pertanian"
)
cursor = db.cursor()

# Kosongkan tabel terlebih dahulu agar tidak dobel saat dijalankan ulang
cursor.execute("TRUNCATE TABLE produksi_pertanian")

komoditas_list = ['Padi', 'Jagung', 'Kedelai', 'Cabai', 'Bawang Merah']
wilayah_list = ['Cirebon', 'Indramayu', 'Majalengka', 'Kuningan', 'Subang']
tahun_list = [2021, 2022, 2023, 2024, 2025]

# Faktor produktivitas dasar per komoditas (Ton per Hektar)
faktor_komoditas = {
    'Padi': 5.5,
    'Jagung': 6.0,
    'Kedelai': 1.8,
    'Cabai': 8.5,
    'Bawang Merah': 10.2
}

data_batch = []

for _ in range(1000):
    komoditas = random.choice(komoditas_list)
    wilayah = random.choice(wilayah_list)
    tahun = random.choice(tahun_list)
    
    luas_lahan = round(random.uniform(1.0, 50.0), 2)          # 1 - 50 Ha
    pupuk = round(luas_lahan * random.uniform(150, 300), 2)   # 150 - 300 Kg/Ha
    curah_hujan = round(random.uniform(100.0, 400.0), 2)      # 100 - 400 mm
    
    # Rumus realistis hasil panen + sedikit noise acak
    base_yield = faktor_komoditas[komoditas]
    hasil_panen = (
        (luas_lahan * base_yield) + 
        (pupuk * 0.002) + 
        (curah_hujan * 0.01) + 
        np.random.normal(0, 2.5)
    )
    hasil_panen = max(0.5, round(hasil_panen, 2)) # Pastikan tidak negatif
    
    data_batch.append((komoditas, wilayah, tahun, luas_lahan, pupuk, curah_hujan, hasil_panen))

sql = """
INSERT INTO produksi_pertanian 
(komoditas, wilayah, tahun, luas_lahan, pupuk, curah_hujan, hasil_panen) 
VALUES (%s, %s, %s, %s, %s, %s, %s)
"""

cursor.executemany(sql, data_batch)
db.commit()

print(f"Berhasil memasukkan {cursor.rowcount} data simulasi pertanian ke MySQL!")
cursor.close()
db.close()