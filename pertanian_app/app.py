from flask import Flask, render_template, request, redirect, url_for, jsonify
import mysql.connector
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from xgboost import XGBRegressor
from sklearn.preprocessing import OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import r2_score, mean_squared_error

app = Flask(__name__)

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="", # Sesuaikan jika memakai password
        database="db_pertanian"
    )

# Variabel global untuk menyimpan kedua model & metrik evaluasinya
rf_pipeline = None
xgb_pipeline = None
metrics = {
    'rf_r2': 0.0, 'rf_rmse': 0.0,
    'xgb_r2': 0.0, 'xgb_rmse': 0.0
}

def train_ml_models(df):
    global rf_pipeline, xgb_pipeline, metrics
    if len(df) < 20:
        return
    
    X = df[['komoditas', 'wilayah', 'tahun', 'luas_lahan', 'pupuk', 'curah_hujan']]
    y = df['hasil_panen']
    
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    preprocessor = ColumnTransformer(
        transformers=[
            ('cat', OneHotEncoder(handle_unknown='ignore'), ['komoditas', 'wilayah'])
        ],
        remainder='passthrough'
    )
    
    # 1. Pipeline Random Forest Regressor
    rf_pipeline = Pipeline(steps=[
        ('preprocessor', preprocessor),
        ('regressor', RandomForestRegressor(n_estimators=100, random_state=42))
    ])
    rf_pipeline.fit(X_train, y_train)
    rf_pred = rf_pipeline.predict(X_test)
    
    # 2. Pipeline XGBoost Regressor
    xgb_pipeline = Pipeline(steps=[
        ('preprocessor', preprocessor),
        ('regressor', XGBRegressor(n_estimators=100, learning_rate=0.1, random_state=42))
    ])
    xgb_pipeline.fit(X_train, y_train)
    xgb_pred = xgb_pipeline.predict(X_test)
    
    # Simpan skor evaluasi (R2 & RMSE)
    metrics['rf_r2'] = round(r2_score(y_test, rf_pred) * 100, 2)
    metrics['rf_rmse'] = round(np.sqrt(mean_squared_error(y_test, rf_pred)), 2)
    metrics['xgb_r2'] = round(r2_score(y_test, xgb_pred) * 100, 2)
    metrics['xgb_rmse'] = round(np.sqrt(mean_squared_error(y_test, xgb_pred)), 2)

@app.route('/')
def index():
    conn = get_db_connection()
    df = pd.read_sql("SELECT * FROM produksi_pertanian ORDER BY id DESC", conn)
    conn.close()
    
    train_ml_models(df)
    
    bar_data = df.groupby('komoditas')['hasil_panen'].sum().round(2).to_dict()
    pie_data = df.groupby('wilayah')['hasil_panen'].sum().round(2).to_dict()
    line_data = df.groupby('tahun')['hasil_panen'].mean().round(2).sort_index().to_dict()
    
    counts, bin_edges = np.histogram(df['hasil_panen'], bins=10)
    hist_labels = [f"{round(bin_edges[i], 1)} - {round(bin_edges[i+1], 1)} Ton" for i in range(len(counts))]
    hist_values = counts.tolist()
    
    records = df.head(20).to_dict(orient='records')
    
    return render_template(
        'index.html',
        records=records,
        total_data=len(df),
        metrics=metrics,
        bar_labels=list(bar_data.keys()),
        bar_values=list(bar_data.values()),
        pie_labels=list(pie_data.keys()),
        pie_values=list(pie_data.values()),
        line_labels=[str(k) for k in line_data.keys()],
        line_values=list(line_data.values()),
        hist_labels=hist_labels,
        hist_values=hist_values
    )

# --- ROUTE CRUD TETAP SAMA (/add, /update/<id>, /delete/<id>) ---
@app.route('/add', methods=['POST'])
def add_data():
    conn = get_db_connection()
    cursor = conn.cursor()
    sql = "INSERT INTO produksi_pertanian (komoditas, wilayah, tahun, luas_lahan, pupuk, curah_hujan, hasil_panen) VALUES (%s, %s, %s, %s, %s, %s, %s)"
    cursor.execute(sql, (
        request.form['komoditas'], request.form['wilayah'], int(request.form['tahun']),
        float(request.form['luas_lahan']), float(request.form['pupuk']),
        float(request.form['curah_hujan']), float(request.form['hasil_panen'])
    ))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('index'))

@app.route('/update/<int:id>', methods=['POST'])
def update_data(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    sql = "UPDATE produksi_pertanian SET komoditas=%s, wilayah=%s, tahun=%s, luas_lahan=%s, pupuk=%s, curah_hujan=%s, hasil_panen=%s WHERE id=%s"
    cursor.execute(sql, (
        request.form['komoditas'], request.form['wilayah'], int(request.form['tahun']),
        float(request.form['luas_lahan']), float(request.form['pupuk']),
        float(request.form['curah_hujan']), float(request.form['hasil_panen']), id
    ))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('index'))

@app.route('/delete/<int:id>')
def delete_data(id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM produksi_pertanian WHERE id = %s", (id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('index'))

# API PREDICT: Mengembalikan prediksi dari Random Forest & XGBoost sekaligus
@app.route('/predict', methods=['POST'])
def predict():
    data = request.json
    input_df = pd.DataFrame([{
        'komoditas': data['komoditas'],
        'wilayah': data['wilayah'],
        'tahun': int(data['tahun']),
        'luas_lahan': float(data['luas_lahan']),
        'pupuk': float(data['pupuk']),
        'curah_hujan': float(data['curah_hujan'])
    }])
    
    pred_rf = rf_pipeline.predict(input_df)[0]
    pred_xgb = xgb_pipeline.predict(input_df)[0]
    
    return jsonify({
        'prediksi_rf': round(max(0, float(pred_rf)), 2),
        'prediksi_xgb': round(max(0, float(pred_xgb)), 2)
    })

if __name__ == '__main__':
    app.run(debug=True)