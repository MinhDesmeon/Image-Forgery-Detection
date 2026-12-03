from flask import Flask, render_template, request, jsonify
import os
from werkzeug.utils import secure_filename
from analyzer import process_image_for_web

app = Flask(__name__)
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/analyze', methods=['POST'])
def analyze_api():
    if 'file' not in request.files:
        return jsonify({"error": "Không tìm thấy file ảnh"}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "Chưa chọn file"}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        try:
            result_data = process_image_for_web(filepath, app.config['UPLOAD_FOLDER'])
            return jsonify({"success": True, "data": result_data})
        except Exception as e:
            return jsonify({"error": str(e)}), 500
            
    return jsonify({"error": "Định dạng file không hợp lệ"}), 400

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)