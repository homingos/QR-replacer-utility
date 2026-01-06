import cv2
import numpy as np
import os

def replace_qr(source_img_path, new_qr_path, output_path):
    # 1. Read source image normally
    img = cv2.imread(source_img_path)
    
    # 2. Read new QR with UNCHANGED flag to preserve Alpha Channel (Transparency)
    new_qr = cv2.imread(new_qr_path, cv2.IMREAD_UNCHANGED)
    
    if img is None or new_qr is None:
        print("Error: Could not read images.")
        return

    # Convert to grayscale for detection
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 3. Detect Old QR Code
    detector = cv2.QRCodeDetector()
    points = None
    
    strategies = [
        ("Standard Grayscale", gray),
        ("Adaptive Threshold", cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2)),
        ("Inverted", cv2.bitwise_not(gray)),
    ]

    for name, processed_img in strategies:
        try:
            data, points, _ = detector.detectAndDecode(processed_img)
            if points is not None:
                print(f"QR detected using strategy: {name}")
                break
        except Exception:
            continue

    if points is None:
        print("Error: No QR code detected in the source image.")
        return
    
    dst_points = points[0] 
    img_h, img_w, _ = img.shape

    # 4. Create Mask for Inpainting (The "Hole")
    mask = np.zeros((img_h, img_w), dtype=np.uint8)
    cv2.fillConvexPoly(mask, dst_points.astype(np.int32), 255)

    # 5. Inpaint (Heal) the background
    kernel = np.ones((5, 5), np.uint8) 
    mask_dilated = cv2.dilate(mask, kernel, iterations=2)
    
    # Remove the old QR and fill it with background texture
    img_inpainted = cv2.inpaint(img, mask_dilated, 5, cv2.INPAINT_TELEA)

    # 6. Prepare the New QR for Overlay
    qr_h, qr_w = new_qr.shape[:2]
    
    # Handle Transparency (Alpha Channel)
    if new_qr.shape[2] == 4:
        # Separate Color and Alpha
        qr_img = new_qr[:, :, :3]
        qr_alpha = new_qr[:, :, 3]
    else:
        # If no alpha, assume fully opaque
        qr_img = new_qr
        qr_alpha = np.ones((qr_h, qr_w), dtype=np.uint8) * 255

    # --- NEW: Dynamic Contrast Check ---
    # Analyze the brightness of the background area where the QR will go
    gray_background = cv2.cvtColor(img_inpainted, cv2.COLOR_BGR2GRAY)
    mean_brightness = cv2.mean(gray_background, mask=mask)[0]
    
    print(f"Background Brightness: {mean_brightness:.2f} (Threshold: 100)")

    # If background is dark (< 100), invert the QR colors to make it pop
    if mean_brightness < 100:
        print("Dark background detected. Inverting new QR code for visibility.")
        qr_img = cv2.bitwise_not(qr_img)
    # -----------------------------------

    # 7. Warp both the QR Image and the Alpha Channel
    src_points = np.array([[0, 0], [qr_w, 0], [qr_w, qr_h], [0, qr_h]], dtype=np.float32)
    matrix = cv2.getPerspectiveTransform(src_points, dst_points)
    
    warped_qr = cv2.warpPerspective(qr_img, matrix, (img_w, img_h))
    warped_alpha = cv2.warpPerspective(qr_alpha, matrix, (img_w, img_h))

    # 8. Alpha Blending (The "Sticker" Logic)
    # Normalize alpha to 0.0 - 1.0 range
    alpha = warped_alpha.astype(float) / 255.0
    alpha = cv2.merge([alpha, alpha, alpha]) # Make it 3 channels

    foreground = warped_qr.astype(float)
    background = img_inpainted.astype(float)

    # Perform the blend
    final_result = cv2.multiply(alpha, foreground) + cv2.multiply(1.0 - alpha, background)
    
    # 9. Save output
    cv2.imwrite(output_path, final_result.astype(np.uint8))
    print(f"Success! Saved to {output_path}")

if __name__ == "__main__":
    test_files = [
        "/Users/dave1725/Projects/flam-projects/qr-detector/images/6883737e1b10c71e71b8b5d4_425245002.jpeg",
        "/Users/dave1725/Projects/flam-projects/qr-detector/images/fnfubk0bv5uzq3dudw7ekewa.png",
        "/Users/dave1725/Projects/flam-projects/qr-detector/images/ko9hfzj883dg5qm9i0po7836.png",
        "/Users/dave1725/Projects/flam-projects/qr-detector/images/l78x0g3vh8yi1ndzquxqpwrq.jpeg",
        "/Users/dave1725/Projects/flam-projects/qr-detector/images/ukmt6jtupewo6yxd4ligjui9.png",
        "/Users/dave1725/Projects/flam-projects/qr-detector/images/xnr7c36sd91wpmgrcrzvohgv.png"]
    
    for test_file in test_files:
        try:
            replace_qr(test_file, "/Users/dave1725/Projects/flam-projects/qr-detector/qr-1.png", f"output_{os.path.basename(test_file)}")
        except Exception as e:
            print(f"Failed to process {test_file}: {e}")