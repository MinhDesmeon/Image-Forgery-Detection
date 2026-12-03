# Hệ thống Phát hiện Ảnh Chỉnh sửa

Ứng dụng web (Flask + OpenCV) phân tích ảnh JPG/PNG để phát hiện dấu hiệu bị chỉnh sửa,
kết hợp nhiều kỹ thuật pháp y ảnh số và xuất bản đồ phân tích trực quan.

## Kỹ thuật sử dụng
- **ELA** (Error Level Analysis): phát hiện vùng có mức nén khác biệt
- **Noise analysis**: phân tích độ biến thiên nhiễu theo từng khối
- **Clone detection**: tìm vùng bị sao chép bằng so khớp khối DCT
- **JPEG Ghost**: kiểm tra dấu vết nén JPEG nhiều lần ở các mức chất lượng
- **Metadata (EXIF)**: phát hiện phần mềm chỉnh sửa như Photoshop, GIMP

Kết quả gồm điểm bất thường, mức kết luận (Xác thực / Đáng nghi ngờ / Bị chỉnh sửa),
lý do chi tiết và bản đồ phân tích 8 kênh.

## Cách chạy bằng Docker
```bash
docker build -t forgery-app .
docker run -d -p 5000:5000 --name web-forgery forgery-app
```
Mở trình duyệt: http://localhost:5000

## Cách chạy không dùng Docker
Yêu cầu Python 3.10 hoặc 3.11.
```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements.txt
python app.py
```
Mở trình duyệt: http://localhost:5000

## Cấu trúc
- `app.py`: server Flask và API `/api/analyze`
- `analyzer.py`: các thuật toán phân tích ảnh
- `templates/index.html`: giao diện web
- `Dockerfile`: đóng gói ứng dụng

## Lưu ý
Đây là công cụ phân tích dựa trên heuristic, phục vụ học tập và tham khảo. Kết quả có thể
sai (nhận nhầm ảnh nén nhiều lần là ảnh chỉnh sửa, hoặc bỏ sót chỉnh sửa tinh vi),
không dùng làm bằng chứng pháp lý.

## Tác giả
[MinhDesmeon](https://github.com/MinhDesmeon)