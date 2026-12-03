import os
import io
import numpy as np
import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

try:
    from PIL.ExifTags import TAGS
    HAS_EXIF = True
except ImportError:
    HAS_EXIF = False

def ela_analysis(image_path: str, quality: int = 90, amplify: int = 20) -> dict:
    orig = Image.open(image_path).convert("RGB")
    buf = io.BytesIO()
    orig.save(buf, format="JPEG", quality=quality)
    buf.seek(0)
    recompressed = Image.open(buf).convert("RGB")
    orig_arr = np.array(orig, dtype=np.float32)
    comp_arr = np.array(recompressed, dtype=np.float32)
    diff = np.abs(orig_arr - comp_arr).mean(axis=2)
    avg_diff = diff.mean()
    threshold = avg_diff * 2.5
    ela_map = np.clip(diff * amplify, 0, 255).astype(np.uint8)
    hot_ratio = float((diff > threshold).sum()) / diff.size
    return {"ela_map": ela_map, "hot_ratio": hot_ratio, "avg_diff": avg_diff}

def noise_analysis(image_path: str, block_size: int = 16) -> dict:
    img = cv2.imread(image_path, cv2.IMREAD_GRAYSCALE)
    laplacian = cv2.Laplacian(img, cv2.CV_64F)
    noise_map = np.abs(laplacian)
    h, w = noise_map.shape
    rows, cols = h // block_size, w // block_size
    block_noises = []
    for r in range(rows):
        for c in range(cols):
            block = noise_map[r*block_size:(r+1)*block_size, c*block_size:(c+1)*block_size]
            block_noises.append(block.mean())
    block_noises = np.array(block_noises)
    b_avg, b_std = block_noises.mean(), block_noises.std()
    norm_var = b_std / (b_avg + 1e-6)
    nm_display = (noise_map / (noise_map.max() + 1e-6) * 255).astype(np.uint8)
    return {"noise_map": nm_display, "norm_var": float(norm_var), "b_avg": float(b_avg)}

def clone_detection(image_path: str, block_size: int = 16) -> dict:
    img = cv2.imread(image_path)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    h, w = gray.shape
    scale = 1.0
    if max(h, w) > 512:
        scale = 512 / max(h, w)
        gray = cv2.resize(gray, (int(w*scale), int(h*scale)))
        img_disp = cv2.resize(img, (int(w*scale), int(h*scale)))
    else:
        img_disp = img.copy()
    h, w = gray.shape
    step = block_size // 2
    features, positions = [], []
    for y in range(0, h - block_size, step):
        for x in range(0, w - block_size, step):
            block = gray[y:y+block_size, x:x+block_size]
            dct = cv2.dct(block)
            features.append(dct[:4, :4].flatten())
            positions.append((x, y))
    
    if len(features) < 2:
        return {"clone_map": img_disp, "n_pairs": 0}

    features, positions = np.array(features, dtype=np.float32), np.array(positions)
    idx = np.lexsort(features.T[::-1])
    features_sorted, positions_sorted = features[idx], positions[idx]
    
    clone_pairs = []
    min_dist = block_size * 2
    for i in range(len(features_sorted) - 1):
        if np.abs(features_sorted[i] - features_sorted[i+1]).max() < 0.5:
            p1, p2 = positions_sorted[i], positions_sorted[i+1]
            if np.sqrt((p1[0]-p2[0])**2 + (p1[1]-p2[1])**2) > min_dist:
                clone_pairs.append((tuple(p1), tuple(p2)))

    clone_map = img_disp.copy()
    drawn = set()
    for (x1,y1),(x2,y2) in clone_pairs[:40]:
        k1, k2 = (x1//block_size, y1//block_size), (x2//block_size, y2//block_size)
        if k1 not in drawn:
            cv2.rectangle(clone_map, (x1,y1), (x1+block_size, y1+block_size), (0,0,220), 1)
            drawn.add(k1)
        if k2 not in drawn:
            cv2.rectangle(clone_map, (x2,y2), (x2+block_size, y2+block_size), (0,0,220), 1)
            drawn.add(k2)
        cv2.line(clone_map, (x1+block_size//2, y1+block_size//2), (x2+block_size//2, y2+block_size//2), (0,0,180), 1)
    
    return {"clone_map": clone_map, "n_pairs": len(clone_pairs)}

def jpeg_ghost_detection(image_path: str, qualities=[60, 70, 80, 90]) -> dict:
    orig = Image.open(image_path).convert("RGB")
    orig_arr = np.array(orig, dtype=np.float32)
    ghost_maps, min_mean, best_quality = {}, float("inf"), qualities[0]
    for q in qualities:
        buf = io.BytesIO()
        orig.save(buf, format="JPEG", quality=q)
        buf.seek(0)
        recomp = np.array(Image.open(buf).convert("RGB"), dtype=np.float32)
        mse_map = ((orig_arr - recomp) ** 2).mean(axis=2)
        ghost_maps[q] = (mse_map / (mse_map.max() + 1e-6) * 255).astype(np.uint8)
        if mse_map.mean() < min_mean:
            min_mean, best_quality = mse_map.mean(), q
    return {"ghost_maps": ghost_maps, "best_quality": best_quality}

def metadata_analysis(image_path: str) -> dict:
    info = {"warnings": [], "software": None, "has_exif": False}
    try:
        img = Image.open(image_path)
        exif_data = img._getexif() if hasattr(img, '_getexif') else None
        if exif_data and HAS_EXIF:
            info["has_exif"] = True
            raw = {TAGS.get(k, str(k)): str(v)[:120] for k, v in exif_data.items()}
            soft = raw.get("Software", "")
            info["software"] = soft
            for tool in ["photoshop", "gimp", "lightroom", "snapseed", "vsco"]:
                if tool in soft.lower():
                    info["warnings"].append(f"Phần mềm chỉnh sửa trong EXIF: '{soft}'")
                    break
        else:
            info["warnings"].append("Không có EXIF – ảnh có thể đã bị lưu lại qua trình chỉnh sửa")
    except Exception as e:
        pass
    return info

def compute_verdict(ela_r, noise_r, clone_r) -> dict:
    score = 0
    reasons = []
    if ela_r["hot_ratio"] > 0.12: score += 3; reasons.append("ELA cao (>12% pixel lỗi)")
    elif ela_r["hot_ratio"] > 0.06: score += 1; reasons.append("ELA trung bình (>6% pixel lỗi)")
    
    if noise_r["norm_var"] > 1.5: score += 2; reasons.append(f"Noise variance cao ({noise_r['norm_var']:.2f})")
    elif noise_r["norm_var"] > 0.8: score += 1; reasons.append("Noise variance hơi bất thường")
    
    if clone_r["n_pairs"] > 20: score += 2; reasons.append(f"Clone: {clone_r['n_pairs']} cặp")
    elif clone_r["n_pairs"] > 8: score += 1; reasons.append(f"Clone: {clone_r['n_pairs']} cặp (ngưỡng thấp)")

    if score >= 5: verdict, label, conf = "FORGED", "Ảnh bị chỉnh sửa", 0.75 + min((score-5)/2, 1.0)*0.24
    elif score >= 2: verdict, label, conf = "SUSPICIOUS", "Đáng nghi ngờ", 0.40 + ((score-2)/3)*0.30
    else: verdict, label, conf = "AUTHENTIC", "Có vẻ xác thực", 0.85 - score*0.10
    
    return {"verdict": verdict, "label": label, "score": score, "reasons": reasons, "confidence": round(conf*100, 1)}

def visualize_results(image_path, ela_r, noise_r, clone_r, ghost_r, verdict_r, output_path):
    orig_bgr = cv2.imread(image_path)
    orig_rgb = cv2.cvtColor(orig_bgr, cv2.COLOR_BGR2RGB)
    fig = plt.figure(figsize=(16, 10))
    fig.patch.set_facecolor("#0f0f0f")
    axes = [fig.add_subplot(2, 4, i) for i in range(1, 9)]
    for ax in axes: ax.axis("off")

    axes[0].imshow(orig_rgb)
    axes[0].set_title("Anh goc", color="white")
    
    axes[1].imshow(cv2.cvtColor(cv2.applyColorMap(ela_r["ela_map"], cv2.COLORMAP_HOT), cv2.COLOR_BGR2RGB))
    axes[1].set_title(f"ELA ({ela_r['hot_ratio']*100:.1f}%)", color="white")
    
    axes[2].imshow(cv2.cvtColor(cv2.applyColorMap(noise_r["noise_map"], cv2.COLORMAP_OCEAN), cv2.COLOR_BGR2RGB))
    axes[2].set_title(f"Noise ({noise_r['norm_var']:.2f})", color="white")
    
    axes[3].imshow(cv2.cvtColor(clone_r["clone_map"], cv2.COLOR_BGR2RGB))
    axes[3].set_title(f"Clone ({clone_r['n_pairs']} pairs)", color="white")
    
    for i, (q, gmap) in enumerate(ghost_r["ghost_maps"].items()):
        axes[4+i].imshow(cv2.cvtColor(cv2.applyColorMap(gmap, cv2.COLORMAP_VIRIDIS), cv2.COLOR_BGR2RGB))
        axes[4+i].set_title(f"Ghost q={q}", color="white")

    plt.tight_layout()
    plt.savefig(output_path, dpi=100, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)

def process_image_for_web(image_path, output_folder):
    ela_r = ela_analysis(image_path)
    noise_r = noise_analysis(image_path)
    clone_r = clone_detection(image_path)
    ghost_r = jpeg_ghost_detection(image_path)
    meta_r = metadata_analysis(image_path)
    verdict_r = compute_verdict(ela_r, noise_r, clone_r)
    
    filename_only = os.path.splitext(os.path.basename(image_path))[0]
    report_name = f"{filename_only}_report.png"
    output_report_path = os.path.join(output_folder, report_name)
    
    visualize_results(image_path, ela_r, noise_r, clone_r, ghost_r, verdict_r, output_report_path)
    
    verdict_r["report_image_url"] = f"/static/uploads/{report_name}"
    verdict_r["reasons"].extend(meta_r["warnings"])
    return verdict_r