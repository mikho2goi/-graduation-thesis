import os
#os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
import pyodbc
from flask import Flask, jsonify, request
import numpy as np
import faiss
from tensorflow.keras.applications.vgg16 import VGG16, preprocess_input
from tensorflow.keras.preprocessing import image
from tensorflow.keras.models import Model
from PIL import Image
from gensim.models import Word2Vec
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

db = pyodbc.connect(
    'DRIVER={ODBC Driver 17 for SQL Server};'
    'SERVER=DESKTOP-RFCUOJM\SQLEXPRESS;'  # Replace with your SQL Server address
    'DATABASE=WebThoiTrang;'
    'Trusted_Connection=yes;'   # Replace with your database name
    'UID=DESKTOP-3SIJQJU;'  # Replace with your username
    'PWD='  # Replace with your password
)
base_model = VGG16(weights='imagenet')
model = Model(inputs=base_model.input, outputs=base_model.get_layer('fc1').output)

image_embedding_dim = 4096
imageIndex = faiss.IndexFlatL2(image_embedding_dim)

text_embedding_dim = 100
textIndex = faiss.IndexFlatL2(text_embedding_dim)

product_data = []


def get_image_embedding(img_url):
    full_path = img_url
    img = Image.open(full_path).resize((224, 224)).convert('RGB')

    img_data = np.expand_dims(image.img_to_array(img), axis=0)
    img_data = preprocess_input(img_data)

    embedding = model.predict(img_data)
    return embedding.flatten()

# @app.route('/sync_images', methods=['GET'])
# def sync_images():
#     cursor = db.cursor(dictionary=True)
#     cursor.execute("SELECT Masp, Anhbia FROM dbo.SanPham")
#     products = cursor.fetchall()

#     for product in products:
#         try:
#             embedding = get_image_embedding("assets/images/" + product["img"])
#             imageIndex.add(np.array([embedding]).astype('float32'))
#             product_data.append({"id": product["id"], "img": product["img"], "embedding": embedding})
            
#         except Exception as e:
#             print(f"Failed to process image for product {product['id']}: {e}")

#     return jsonify({"message": "Images synced successfully"}), 200

@app.route('/sync_images', methods=['GET'])
def sync_images():
    cursor = db.cursor()
    cursor.execute("SELECT Masp, Anhbia FROM dbo.SanPham")
    columns = [column[0] for column in cursor.description]
    products = cursor.fetchall()

    # Convert the result into a list of dictionaries
    products = [dict(zip(columns, row)) for row in products]

    for product in products:
        try:
            embedding = get_image_embedding("assets/images/" + product["Anhbia"])  # Assuming 'Anhbia' is the image column
            imageIndex.add(np.array([embedding]).astype('float32'))
            product_data.append({"id": product["Masp"], "img": product["Anhbia"], "embedding": embedding})
            
        except Exception as e:
            print(f"Failed to process image for product {product['Masp']}: {e}")

    return jsonify({"message": "Images synced successfully"}), 200
    

@app.route('/search_image', methods=['POST'])
def search_image():
    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
    
    file = request.files['file']
    img = Image.open(file).resize((224, 224)).convert('RGB')
    img_data = np.expand_dims(image.img_to_array(img), axis=0)
    img_data = preprocess_input(img_data)
    
    query_embedding = model.predict(img_data).flatten()
    D, I = imageIndex.search(np.array([query_embedding]), k=5)

    results = [{"product_id": product_data[i]["id"], "img": product_data[i]["img"], "distance": float(dist)} for i, dist in zip(I[0], D[0])]
    
    print(results)
    return jsonify({"results": results}), 200

app.run(debug=False)