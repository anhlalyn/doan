# -*- coding: utf-8 -*-
import base64
import os
import pickle
import sys
import threading
import time

import cv2
import easyocr
import numpy as np
import requests
from PyQt5.QtCore import QThread, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QBrush, QColor, QFont, QImage, QPixmap
from PyQt5.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QListWidget,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from ultralytics import YOLO

from config import Config
from modules.plate_utils import build_plate_candidates

MODEL_PATH = Config.MODEL_PATH
API_BASE_URL = "http://127.0.0.1:5000/api"
SERVER_URL = f"{API_BASE_URL}/receive_plate"
FORCE_OPEN_URL = f"{API_BASE_URL}/force-open"
FORCE_CLOSE_URL = f"{API_BASE_URL}/force-close"
UPDATE_PARKING_URL = f"{API_BASE_URL}/update-parking"
HISTORY_URL = f"{API_BASE_URL}/history/get_all_logs"
CAMERA_SETTINGS_URL = f"{API_BASE_URL}/camera-settings"
CAPTURE_DIR = os.path.join("static", "captures")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SLOT_FILE_CANDIDATES = [
    os.path.join(BASE_DIR, "parking_slots.pkl"),
    os.path.join(BASE_DIR, "modules", "parking_slots.pkl"),
]


class LatestFrameCapture:
    def __init__(self, source):
        self.cap = self._open_capture(source)
        self.frame = None
        self.ok = False
        self.running = self.cap.isOpened()
        self.lock = threading.Lock()
        self.thread = None

    def _open_capture(self, source):
        if isinstance(source, str) and source.startswith(("http://", "https://", "rtsp://")):
            cap = cv2.VideoCapture(source, cv2.CAP_FFMPEG)
            if not cap.isOpened():
                cap = cv2.VideoCapture(source)
        else:
            cap = cv2.VideoCapture(source)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        return cap

    def is_opened(self):
        return self.cap.isOpened()

    def start(self):
        if self.running:
            self.thread = threading.Thread(target=self._reader, daemon=True)
            self.thread.start()
        return self

    def _reader(self):
        while self.running:
            ok, frame = self.cap.read()
            with self.lock:
                self.ok = ok
                if ok:
                    self.frame = frame
            if not ok:
                time.sleep(0.02)

    def read(self):
        with self.lock:
            if self.frame is None:
                return False, None
            return self.ok, self.frame.copy()

    def release(self):
        self.running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=0.5)
        self.cap.release()


def parse_camera_source(value):
    source = str(value).strip()
    if source.isdigit():
        return int(source)
    return source


def load_camera_sources():
    defaults = {
        "camera_detection": Config.CAM_DETECTION,
        "camera_monitor": Config.CAM_MONITOR,
    }
    try:
        response = requests.get(CAMERA_SETTINGS_URL, timeout=2)
        response.raise_for_status()
        data = response.json().get("data") or {}
        return {
            "camera_detection": parse_camera_source(data.get("camera_detection", defaults["camera_detection"])),
            "camera_monitor": parse_camera_source(data.get("camera_monitor", defaults["camera_monitor"])),
        }
    except (requests.RequestException, ValueError):
        return defaults


def normalize_parking_slots(pos_list):
    valid_slots = []
    for pos in pos_list or []:
        if len(pos) != 4:
            continue

        x, y, w, h = pos
        if w <= 0 or h <= 0:
            continue

        valid_slots.append((x, y, w, h))
    return valid_slots


def load_parking_slots():
    last_error = None
    for slot_path in SLOT_FILE_CANDIDATES:
        try:
            with open(slot_path, "rb") as file:
                pos_list = normalize_parking_slots(pickle.load(file))
            if pos_list:
                print(f"Loaded {len(pos_list)} slots from: {slot_path}")
                return pos_list
        except Exception as exc:
            last_error = exc

    for slot_path in SLOT_FILE_CANDIDATES:
        try:
            with open(slot_path, "rb") as file:
                pos_list = normalize_parking_slots(pickle.load(file))
            print(f"Loaded {len(pos_list)} slots from: {slot_path}")
            return pos_list
        except Exception as exc:
            last_error = exc

    raise FileNotFoundError(f"KhÃ´ng thá»ƒ táº£i parking_slots.pkl: {last_error}")


class AIThread(QThread):
    change_pixmap_signal = pyqtSignal(np.ndarray)
    plate_signal = pyqtSignal(str)
    status_signal = pyqtSignal(str)

    def __init__(self, camera_source=None):
        super().__init__()
        self.camera_source = Config.CAM_DETECTION if camera_source is None else camera_source
        self.model = YOLO(MODEL_PATH)
        self.reader = easyocr.Reader(["en"], gpu=Config.OCR_GPU)
        self.last_sent_plate = ""
        self.last_sent_at = 0.0
        self.last_plate_seen_at = 0.0
        self.ready_state_emitted = False
        self.plate_candidates = []
        self.min_confidence_frames = 5
        self.max_candidate_buffer = 12
        self.same_plate_cooldown_seconds = 2.5
        self.ready_after_missing_seconds = 1.0
        self.frame_index = 0
        self.last_detect_boxes = []
        self.last_ocr_signature = None
        self.last_ocr_result = None
        self._running = True
        os.makedirs(CAPTURE_DIR, exist_ok=True)

    def normalize_plate_text(self, text):
        candidates = build_plate_candidates(text)
        return candidates[0] if candidates else None

    def build_ocr_variants(self, plate_crop):
        enlarged = cv2.resize(
            plate_crop,
            None,
            fx=2.5,
            fy=2.5,
            interpolation=cv2.INTER_LANCZOS4,
        )
        gray = cv2.cvtColor(enlarged, cv2.COLOR_BGR2GRAY)
        denoised = cv2.bilateralFilter(gray, 9, 75, 75)
        equalized = cv2.equalizeHist(denoised)
        otsu = cv2.threshold(
            equalized,
            0,
            255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU,
        )[1]
        adaptive = cv2.adaptiveThreshold(
            equalized,
            255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31,
            11,
        )
        inverted_otsu = cv2.bitwise_not(otsu)
        inverted_adaptive = cv2.bitwise_not(adaptive)
        variants = [gray, equalized, denoised, otsu, adaptive, inverted_otsu, inverted_adaptive]
        return variants[:max(Config.OCR_VARIANT_LIMIT, 5)]

    def score_crop_quality(self, plate_crop):
        gray = cv2.cvtColor(plate_crop, cv2.COLOR_BGR2GRAY)
        sharpness = cv2.Laplacian(gray, cv2.CV_64F).var()
        height, width = gray.shape[:2]
        area_score = min((width * height) / 12000.0, 1.5)
        ratio = width / max(height, 1)
        ratio_bonus = 0.8 if 2.0 <= ratio <= 6.5 else 0.2
        return (sharpness / 150.0) + area_score + ratio_bonus

    def get_ocr_box_metrics(self, result):
        try:
            box = result[0]
            xs = [point[0] for point in box]
            ys = [point[1] for point in box]
            width = max(xs) - min(xs)
            height = max(ys) - min(ys)
            return {
                "x": sum(xs) / len(xs),
                "y": sum(ys) / len(ys),
                "width": width,
                "height": height,
            }
        except Exception:
            return {"x": 0.0, "y": 0.0, "width": 0.0, "height": 0.0}

    def group_ocr_lines(self, ocr_results):
        sortable = []
        for result in ocr_results:
            if len(result) < 3:
                continue
            metrics = self.get_ocr_box_metrics(result)
            sortable.append({
                "text": str(result[1]),
                "confidence": float(result[2]),
                "metrics": metrics,
            })

        if not sortable:
            return []

        sortable.sort(key=lambda item: (item["metrics"]["y"], item["metrics"]["x"]))
        median_height = float(np.median([max(item["metrics"]["height"], 1.0) for item in sortable]))
        line_threshold = max(12.0, median_height * 0.65)
        lines = []

        for item in sortable:
            matched_line = None
            for line in lines:
                if abs(item["metrics"]["y"] - line["y"]) <= line_threshold:
                    matched_line = line
                    break
            if matched_line is None:
                matched_line = {"y": item["metrics"]["y"], "items": []}
                lines.append(matched_line)
            matched_line["items"].append(item)
            matched_line["y"] = sum(part["metrics"]["y"] for part in matched_line["items"]) / len(matched_line["items"])

        for line in lines:
            line["items"].sort(key=lambda item: item["metrics"]["x"])
        lines.sort(key=lambda line: line["y"])
        return lines

    def collect_ocr_text_candidates(self, ocr_results):
        text_candidates = []
        for result in ocr_results:
            if len(result) < 3:
                continue
            text_candidates.append({
                "raw": str(result[1]),
                "confidence": float(result[2]),
                "combined": False,
            })

        lines = self.group_ocr_lines(ocr_results)
        if lines:
            line_texts = ["".join(item["text"] for item in line["items"]) for line in lines]
            all_items = [item for line in lines for item in line["items"]]
            avg_confidence = sum(item["confidence"] for item in all_items) / max(len(all_items), 1)
            text_candidates.extend([
                {"raw": "".join(line_texts), "confidence": avg_confidence, "combined": True},
                {"raw": " ".join(line_texts), "confidence": avg_confidence, "combined": True},
            ])

        return text_candidates

    def read_best_plate_from_crop(self, plate_crop):
        crop_signature = self.build_crop_signature(plate_crop)
        if self.can_reuse_ocr(crop_signature):
            return self.last_ocr_result

        best_result = None
        crop_quality = self.score_crop_quality(plate_crop)
        for variant in self.build_ocr_variants(plate_crop):
            try:
                ocr_results = self.reader.readtext(
                    variant,
                    detail=1,
                    allowlist="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-.",
                    paragraph=False,
                    decoder="beamsearch",
                    width_ths=1.2,
                    link_threshold=0.3,
                    low_text=0.25,
                    text_threshold=0.45,
                )
            except Exception:
                continue

            for raw_candidate in self.collect_ocr_text_candidates(ocr_results):
                for normalized_text in build_plate_candidates(raw_candidate["raw"]):
                    confidence = raw_candidate["confidence"]
                    combined_bonus = 1.5 if raw_candidate["combined"] else 0.0
                    length_bonus = min(len(normalized_text), 10) * 0.15
                    score = (confidence * 10.0) + crop_quality + combined_bonus + length_bonus
                    if best_result is None or score > best_result["score"]:
                        best_result = {
                            "text": normalized_text,
                            "score": score,
                            "confidence": confidence,
                            "image": plate_crop.copy(),
                        }

        self.last_ocr_signature = crop_signature
        self.last_ocr_result = best_result
        return best_result

    def build_crop_signature(self, plate_crop):
        thumb = cv2.resize(plate_crop, (32, 16), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(thumb, cv2.COLOR_BGR2GRAY)
        return gray

    def can_reuse_ocr(self, crop_signature):
        if self.last_ocr_signature is None or self.last_ocr_result is None:
            return False
        diff = cv2.absdiff(crop_signature, self.last_ocr_signature)
        similarity = 1.0 - (float(np.mean(diff)) / 255.0)
        return similarity >= Config.PLATE_CHANGE_THRESHOLD

    def get_detection_boxes(self, frame):
        should_detect = (
            self.frame_index % Config.DETECTION_FRAME_SKIP == 0
            or not self.last_detect_boxes
        )
        if should_detect:
            results = self.model(
                frame,
                verbose=False,
                conf=Config.MODEL_CONFIDENCE,
                imgsz=Config.MODEL_IMAGE_SIZE,
                max_det=Config.MODEL_MAX_DETECTIONS,
            )
            boxes = []
            for result in results:
                for box in result.boxes.xyxy.tolist():
                    boxes.append(tuple(map(int, box)))
            boxes.sort(key=lambda item: (item[2] - item[0]) * (item[3] - item[1]), reverse=True)
            self.last_detect_boxes = boxes[:Config.MODEL_MAX_DETECTIONS]
        return self.last_detect_boxes

    def choose_final_candidate(self):
        if len(self.plate_candidates) < self.min_confidence_frames:
            return None

        grouped = {}
        for candidate in self.plate_candidates:
            grouped.setdefault(candidate["text"], []).append(candidate)

        best_text = None
        best_group_score = -1.0
        for text, candidates in grouped.items():
            if len(candidates) < 3:
                continue
            total_score = sum(item["score"] for item in candidates)
            group_score = total_score + (len(candidates) * 2.0)
            if group_score > best_group_score:
                best_group_score = group_score
                best_text = text

        if not best_text:
            return None

        best_candidate = max(grouped[best_text], key=lambda item: item["score"])
        return {
            "text": best_text,
            "image": best_candidate["image"],
            "score": best_candidate["score"],
            "count": len(grouped[best_text]),
        }

    def reset_candidates(self):
        self.plate_candidates = []
        self.last_ocr_signature = None
        self.last_ocr_result = None

    def can_send_plate(self, plate_text):
        now = time.time()
        if plate_text != self.last_sent_plate:
            return True
        return (now - self.last_sent_at) >= self.same_plate_cooldown_seconds

    def reset_ready_state(self):
        self.last_sent_plate = ""
        self.last_sent_at = 0.0
        if not self.ready_state_emitted:
            self.status_signal.emit("Há»‡ thá»‘ng: Sáºµn sÃ ng nháº­n diá»‡n")
            self.ready_state_emitted = True

    def build_status_message(self, plate_text, data):
        action = (data.get("type") or data.get("status") or "").strip()
        if action == "entry_member":
            return f"Xe thÃ¡ng vÃ o: {plate_text}"
        if action == "pending_rfid":
            return f"Xe vÃ o, chá» quÃ©t tháº»: {plate_text}"
        if action == "pending_rfid_exit":
            return f"Xe ra, chá» quÃ©t tháº»: {plate_text}"
        if action == "exit":
            return f"Xe Ä‘Ã£ ra: {plate_text}"
        if action == "entry":
            return f"Xe vÃ£ng lai vÃ o: {plate_text}"
        if action == "full":
            return "BÃ£i xe Ä‘Ã£ Ä‘áº§y"
        return f"Gá»­i thÃ nh cÃ´ng: {plate_text}"

    def run(self):
        cap = cv2.VideoCapture(self.camera_source)
        if not cap.isOpened():
            self.status_signal.emit("Lá»—i: KhÃ´ng má»Ÿ Ä‘Æ°á»£c camera AI")
            return

        while self._running:
            ret, frame = cap.read()
            if not ret:
                continue

            self.frame_index += 1
            boxes = self.get_detection_boxes(frame)
            plate_in_frame = False

            for x1, y1, x2, y2 in boxes:
                plate_in_frame = True
                self.last_plate_seen_at = time.time()
                self.ready_state_emitted = False
                cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 0), 2)

                if self.frame_index % Config.OCR_INTERVAL_FRAMES != 0:
                    continue

                pad_x = max(8, int((x2 - x1) * 0.08))
                pad_y = max(8, int((y2 - y1) * 0.12))
                crop_y1 = max(0, y1 - pad_y)
                crop_y2 = min(frame.shape[0], y2 + pad_y)
                crop_x1 = max(0, x1 - pad_x)
                crop_x2 = min(frame.shape[1], x2 + pad_x)
                plate_crop = frame[crop_y1:crop_y2, crop_x1:crop_x2]
                if plate_crop.size == 0:
                    continue

                best_read = self.read_best_plate_from_crop(plate_crop)
                if best_read:
                    self.plate_candidates.append(best_read)
                    self.plate_candidates = self.plate_candidates[-self.max_candidate_buffer:]
                    self.status_signal.emit(
                        f"PhÃ¢n tÃ­ch biá»ƒn sá»‘: {len(self.plate_candidates)}/{self.min_confidence_frames}"
                    )

            final_candidate = self.choose_final_candidate()
            if final_candidate:
                if self.can_send_plate(final_candidate["text"]):
                    status_message = self.send_to_server(
                        final_candidate["text"],
                        final_candidate["image"],
                    )
                    self.last_sent_plate = final_candidate["text"]
                    self.last_sent_at = time.time()
                    self.plate_signal.emit(final_candidate["text"])
                    confirm_message = (
                        f"ÄÃ£ xÃ¡c nháº­n {final_candidate['text']} "
                        f"tá»« {final_candidate['count']} khung hÃ¬nh"
                    )
                    if status_message:
                        self.status_signal.emit(f"{confirm_message} | {status_message}")
                    else:
                        self.status_signal.emit(confirm_message)
                self.reset_candidates()
            elif not plate_in_frame:
                self.reset_candidates()
                if (
                    self.last_sent_plate
                    and (time.time() - self.last_plate_seen_at) >= self.ready_after_missing_seconds
                ):
                    self.reset_ready_state()

            self.change_pixmap_signal.emit(frame)

        cap.release()

    def send_to_server(self, plate_text, plate_img):
        _, buffer = cv2.imencode(".jpg", plate_img)
        image_b64 = base64.b64encode(buffer.tobytes()).decode("utf-8")
        try:
            response = requests.post(
                SERVER_URL,
                json={"plate": plate_text, "image": image_b64},
                timeout=3,
            )
            data = {}
            try:
                data = response.json()
            except ValueError:
                pass

            if response.ok:
                return self.build_status_message(plate_text, data)
            else:
                message = data.get("msg") or data.get("message") or response.text
                return f"Lá»—i server {response.status_code}: {message}"
        except requests.RequestException:
            return "Lá»—i: KhÃ´ng káº¿t ná»‘i Ä‘Æ°á»£c server"

    def stop(self):
        self._running = False


class MonitorThread(QThread):
    frame_signal = pyqtSignal(np.ndarray)

    def __init__(self, camera_source=None):
        super().__init__()
        self.camera_source = Config.CAM_MONITOR if camera_source is None else camera_source
        self._running = True
        self.occupied_threshold = 500
        self.stable_frames_required = 3
        self.api_send_interval_seconds = 1.0
        self.last_api_send_at = 0.0
        self.last_api_payload = None
        self.roi_transform = np.eye(3, dtype=np.float32)
        self.roi_tracking_ok = False
        self.roi_tracking_message = "ROI: dang lay moc"
        self.min_tracking_matches = 18
        self.max_tracking_failures = 20
        self.tracking_failures = 0
        self.reference_keypoints = None
        self.reference_descriptors = None
        self.orb = cv2.ORB_create(nfeatures=1800, fastThreshold=12)
        self.matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
        try:
            self.pos_list = load_parking_slots()
            self.slot_states = [False] * len(self.pos_list)
            self.slot_pending_states = [False] * len(self.pos_list)
            self.slot_pending_counts = [0] * len(self.pos_list)
        except Exception as exc:
            print("Lá»—i táº£i file pkl:", exc)
            self.pos_list = []
            self.slot_states = []
            self.slot_pending_states = []
            self.slot_pending_counts = []

    def send_slot_status(self):
        if not self.pos_list:
            return

        payload = [
            {
                "id": index + 1,
                "status": "Full" if is_occupied else "Empty",
            }
            for index, is_occupied in enumerate(self.slot_states)
        ]
        now = time.time()
        payload_changed = payload != self.last_api_payload
        if not payload_changed and now - self.last_api_send_at < self.api_send_interval_seconds:
            return

        try:
            requests.post(UPDATE_PARKING_URL, json={"slots": payload}, timeout=0.35)
            self.last_api_payload = payload
            self.last_api_send_at = now
        except requests.RequestException:
            pass

    def prepare_tracking_gray(self, gray):
        return cv2.equalizeHist(gray)

    def set_tracking_reference(self, gray):
        track_gray = self.prepare_tracking_gray(gray)
        keypoints, descriptors = self.orb.detectAndCompute(track_gray, None)
        if descriptors is None or len(keypoints) < self.min_tracking_matches:
            self.reference_keypoints = None
            self.reference_descriptors = None
            self.roi_tracking_ok = False
            self.roi_tracking_message = "ROI: khong du diem moc"
            return

        self.reference_keypoints = keypoints
        self.reference_descriptors = descriptors
        self.roi_transform = np.eye(3, dtype=np.float32)
        self.roi_tracking_ok = True
        self.roi_tracking_message = "ROI: da khoa moc"
        self.tracking_failures = 0

    def update_roi_transform(self, gray):
        if self.reference_descriptors is None:
            self.set_tracking_reference(gray)
            return

        track_gray = self.prepare_tracking_gray(gray)
        keypoints, descriptors = self.orb.detectAndCompute(track_gray, None)
        if descriptors is None or len(keypoints) < self.min_tracking_matches:
            self.mark_tracking_failed("ROI: thieu diem bam")
            return

        matches = self.matcher.knnMatch(self.reference_descriptors, descriptors, k=2)
        good_matches = []
        for pair in matches:
            if len(pair) != 2:
                continue
            first, second = pair
            if first.distance < 0.75 * second.distance:
                good_matches.append(first)

        if len(good_matches) < self.min_tracking_matches:
            self.mark_tracking_failed("ROI: mat bam")
            return

        ref_points = np.float32(
            [self.reference_keypoints[match.queryIdx].pt for match in good_matches]
        ).reshape(-1, 1, 2)
        cur_points = np.float32(
            [keypoints[match.trainIdx].pt for match in good_matches]
        ).reshape(-1, 1, 2)

        matrix, inliers = cv2.findHomography(ref_points, cur_points, cv2.RANSAC, 4.0)
        inlier_count = int(inliers.sum()) if inliers is not None else 0
        if matrix is None or inlier_count < self.min_tracking_matches:
            self.mark_tracking_failed("ROI: homography yeu")
            return

        self.roi_transform = matrix.astype(np.float32)
        self.roi_tracking_ok = True
        self.roi_tracking_message = f"ROI: dang bam ({inlier_count})"
        self.tracking_failures = 0

    def mark_tracking_failed(self, message):
        self.tracking_failures += 1
        self.roi_tracking_ok = False
        if self.tracking_failures > self.max_tracking_failures:
            self.roi_transform = np.eye(3, dtype=np.float32)
            self.roi_tracking_message = f"{message} - ve lai ROI"
        else:
            self.roi_tracking_message = f"{message} - giu khung cu"

    def get_tracked_slot_polygon(self, pos, frame_shape):
        x, y, w, h = pos
        corners = np.float32(
            [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]
        ).reshape(-1, 1, 2)
        transformed = cv2.perspectiveTransform(corners, self.roi_transform).reshape(-1, 2)

        height, width = frame_shape[:2]
        if not np.isfinite(transformed).all():
            return None

        transformed[:, 0] = np.clip(transformed[:, 0], 0, width - 1)
        transformed[:, 1] = np.clip(transformed[:, 1], 0, height - 1)
        polygon = np.round(transformed).astype(np.int32)
        if abs(cv2.contourArea(polygon)) < 20:
            return None
        return polygon

    def count_slot_edges(self, processed_frame, polygon):
        mask = np.zeros(processed_frame.shape[:2], dtype=np.uint8)
        cv2.fillConvexPoly(mask, polygon, 255)
        slot_pixels = cv2.bitwise_and(processed_frame, processed_frame, mask=mask)
        return cv2.countNonZero(slot_pixels)

    def run(self):
        cap = LatestFrameCapture(self.camera_source)
        if not cap.is_opened():
            return
        cap.start()

        while self._running:
            ret, frame = cap.read()
            if not ret:
                time.sleep(0.02)
                continue

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            self.update_roi_transform(gray)
            blur = cv2.GaussianBlur(gray, (3, 3), 1)
            img_canny = cv2.Canny(blur, 80, 160)
            kernel = np.ones((3, 3), np.uint8)
            img_dilate = cv2.dilate(img_canny, kernel, iterations=1)

            occupied_counter = 0
            for index, pos in enumerate(self.pos_list):
                polygon = self.get_tracked_slot_polygon(pos, frame.shape)
                if polygon is None:
                    continue

                count = self.count_slot_edges(img_dilate, polygon)
                detected_occupied = count > self.occupied_threshold

                if detected_occupied != self.slot_pending_states[index]:
                    self.slot_pending_states[index] = detected_occupied
                    self.slot_pending_counts[index] = 1
                else:
                    self.slot_pending_counts[index] += 1

                if (
                    self.slot_pending_counts[index] >= self.stable_frames_required
                    and self.slot_states[index] != self.slot_pending_states[index]
                ):
                    self.slot_states[index] = self.slot_pending_states[index]

                is_occupied = self.slot_states[index]
                if is_occupied:
                    color = (0, 255, 0)
                    status_text = "CO XE"
                    occupied_counter += 1
                else:
                    color = (0, 0, 255)
                    status_text = "TRONG"

                text_x = int(polygon[:, 0].min())
                text_y = int(polygon[:, 1].min())
                text_bottom = int(polygon[:, 1].max())
                cv2.polylines(frame, [polygon], True, color, 2)
                cv2.putText(
                    frame,
                    f"O {index + 1}: {status_text}",
                    (text_x, text_y + 20),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.45,
                    color,
                    2,
                )
                cv2.putText(
                    frame,
                    f"C:{count}",
                    (text_x, text_bottom - 5),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.4,
                    (255, 255, 255),
                    1,
                )

            self.send_slot_status()

            cv2.putText(
                frame,
                f"CO XE: {occupied_counter}/{len(self.pos_list)}",
                (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                (255, 255, 0),
                2,
            )
            cv2.putText(
                frame,
                self.roi_tracking_message,
                (20, 75),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.65,
                (0, 255, 255) if self.roi_tracking_ok else (0, 165, 255),
                2,
            )
            self.frame_signal.emit(frame)

        cap.release()

    def stop(self):
        self._running = False


class ParkingDashboard(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SMART PARKING AI - PHAN ÄÃŒNH LUYá»†N")
        self.setGeometry(40, 40, 1480, 860)
        self.setStyleSheet("background-color: #101827; color: white;")
        self.camera_sources = load_camera_sources()

        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(16)

        left_side = QVBoxLayout()
        layout.addLayout(left_side, 3)
        left_side.setSpacing(14)

        header = QLabel("TRUNG TÃ‚M GIÃM SÃT AI - BÃŒNH DÆ¯Æ NG UNIVERSITY")
        header.setFont(QFont("Arial", 19, QFont.Bold))
        header.setStyleSheet("color: #3B82F6; margin-bottom: 6px;")
        left_side.addWidget(header)

        cam_grid = QGridLayout()
        cam_grid.setHorizontalSpacing(14)
        cam_grid.setVerticalSpacing(14)
        left_side.addLayout(cam_grid)

        self.ai_cam_label = QLabel("ÄANG Táº¢I CAMERA AI...")
        self.ai_cam_label.setMinimumSize(880, 500)
        self.ai_cam_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.ai_cam_label.setAlignment(Qt.AlignCenter)
        self.ai_cam_label.setStyleSheet(
            "background: #030712; border: 2px solid #1F2937; border-radius: 12px;"
        )
        cam_grid.addWidget(
            self.build_frame("CAMERA AI NHáº¬N DIá»†N", self.ai_cam_label),
            0,
            0,
        )

        self.mon_cam_label = QLabel("ÄANG Táº¢I CAMERA GIÃM SÃT...")
        self.mon_cam_label.setMinimumSize(420, 500)
        self.mon_cam_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.mon_cam_label.setAlignment(Qt.AlignCenter)
        self.mon_cam_label.setStyleSheet(
            "background: #030712; border: 2px solid #1F2937; border-radius: 12px;"
        )
        cam_grid.addWidget(
            self.build_frame("GIÃM SÃT TOÃ€N Cáº¢NH", self.mon_cam_label),
            0,
            1,
        )
        cam_grid.setColumnStretch(0, 7)
        cam_grid.setColumnStretch(1, 4)

        ctrl_frame = QFrame()
        ctrl_frame.setStyleSheet("background: #111827; border-radius: 15px;")
        ctrl_layout = QGridLayout(ctrl_frame)
        ctrl_layout.setContentsMargins(18, 18, 18, 18)
        ctrl_layout.setHorizontalSpacing(12)
        ctrl_layout.setVerticalSpacing(12)

        buttons = [
            ("Má»ž Cá»”NG KHáº¨N Cáº¤P", "#EF4444", self.force_open),
            ("ÄÃ“NG Cá»”NG", "#F59E0B", self.force_close),
            ("LÃ€M Má»šI Há»† THá»NG", "#10B981", self.sync_web),
        ]
        for index, (text, color, handler) in enumerate(buttons):
            button = QPushButton(text)
            button.setStyleSheet(
                f"background: {color}; color: white; font-weight: bold; padding: 14px; border-radius: 10px;"
            )
            button.setMinimumHeight(52)
            button.clicked.connect(handler)
            if index < 2:
                ctrl_layout.addWidget(button, 0, index)
            else:
                ctrl_layout.addWidget(button, 1, 0, 1, 2)

        right_side = QVBoxLayout()
        layout.addLayout(right_side, 1)
        right_side.setSpacing(14)

        self.plate_lbl = QLabel("---")
        self.plate_lbl.setAlignment(Qt.AlignCenter)
        self.plate_lbl.setStyleSheet(
            "background: #FBBF24; color: black; font-size: 42px; font-weight: 900; border-radius: 12px; min-height: 120px; padding: 12px;"
        )
        right_side.addWidget(self.build_frame("Káº¾T QUáº¢ Má»šI NHáº¤T", self.plate_lbl))
        right_side.addWidget(ctrl_frame)

        self.hist_list = QListWidget()
        self.hist_list.setStyleSheet(
            "background: #111827; border: none; font-size: 14px; padding: 10px; border-radius: 10px;"
        )
        right_side.addWidget(self.build_frame("NHáº¬T KÃ NHáº¬N DIá»†N", self.hist_list))

        self.history_table = QTableWidget(0, 6)
        self.history_table.setHorizontalHeaderLabels(
            ["BIá»‚N Sá»", "VÃ€O", "RA", "LOáº I", "PHÃ"]
        )
        self.history_table.setHorizontalHeaderLabels(
            ["BIá»‚N Sá»", "LOáº I", "GIá»œ VÃ€O", "GIá»œ RA", "THá»œI LÆ¯á»¢NG", "PHÃ"]
        )
        self.history_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.history_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.history_table.setFocusPolicy(Qt.NoFocus)
        self.history_table.setAlternatingRowColors(False)
        self.history_table.setShowGrid(False)
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.verticalHeader().setDefaultSectionSize(48)
        self.history_table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.history_table.horizontalHeader().setStretchLastSection(True)
        self.history_table.setColumnWidth(0, 145)
        self.history_table.setColumnWidth(1, 105)
        self.history_table.setColumnWidth(2, 175)
        self.history_table.setColumnWidth(3, 175)
        self.history_table.setColumnWidth(4, 125)
        self.history_table.setMinimumHeight(320)
        self.history_table.setStyleSheet(
            """
            QTableWidget {
                background: #111827;
                color: #E5E7EB;
                border: none;
                border-radius: 10px;
                font-size: 13px;
                selection-background-color: #2563EB;
                selection-color: white;
            }
            QHeaderView::section {
                background: #0F172A;
                color: #93C5FD;
                border: none;
                border-bottom: 1px solid #334155;
                padding: 10px 8px;
                font-weight: bold;
            }
            QTableWidget::item {
                padding: 8px;
                border-bottom: 1px solid #263244;
            }
            QTableWidget::item:selected {
                background: #2563EB;
                color: white;
            }
            """
        )
        left_side.addWidget(self.build_frame("Lá»ŠCH Sá»¬ XE RA / VÃ€O", self.history_table))

        self.stat_lbl = QLabel("Há»‡ thá»‘ng: Sáºµn sÃ ng")
        self.stat_lbl.setWordWrap(True)
        self.stat_lbl.setStyleSheet(
            "background: #111827; color: #D1D5DB; font-size: 13px; padding: 12px; border-radius: 10px;"
        )
        right_side.addWidget(self.stat_lbl)
        right_side.addStretch(1)

        self.ai_thread = AIThread(self.camera_sources["camera_detection"])
        self.ai_thread.change_pixmap_signal.connect(self.update_ai_frame)
        self.ai_thread.plate_signal.connect(self.update_plate_res)
        self.ai_thread.status_signal.connect(self.update_status_text)
        self.ai_thread.start()

        self.mon_thread = MonitorThread(self.camera_sources["camera_monitor"])
        self.mon_thread.frame_signal.connect(self.update_mon_frame)
        self.mon_thread.start()

        self.history_timer = QTimer(self)
        self.history_timer.timeout.connect(self.load_vehicle_history)
        self.history_timer.start(5000)
        self.load_vehicle_history()

    def build_frame(self, title, widget):
        frame = QFrame()
        frame.setStyleSheet("background: #1F2937; border-radius: 14px;")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)
        label = QLabel(title)
        label.setFont(QFont("Arial", 10, QFont.Bold))
        label.setStyleSheet("color: #60A5FA;")
        layout.addWidget(label)
        layout.addWidget(widget)
        return frame

    def update_ai_frame(self, img):
        self.ai_cam_label.setPixmap(self.to_pixmap(img, self.ai_cam_label))

    def update_mon_frame(self, img):
        self.mon_cam_label.setPixmap(self.to_pixmap(img, self.mon_cam_label))

    def to_pixmap(self, img, target_label):
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        qimg = QImage(
            rgb.data,
            rgb.shape[1],
            rgb.shape[0],
            rgb.shape[1] * 3,
            QImage.Format_RGB888,
        )
        target_width = max(target_label.width(), 1)
        target_height = max(target_label.height(), 1)
        scaled = QPixmap.fromImage(qimg).scaled(
            target_width,
            target_height,
            Qt.KeepAspectRatioByExpanding,
            Qt.SmoothTransformation,
        )
        crop_x = max((scaled.width() - target_width) // 2, 0)
        crop_y = max((scaled.height() - target_height) // 2, 0)
        return scaled.copy(crop_x, crop_y, target_width, target_height)

    def update_plate_res(self, plate):
        self.plate_lbl.setText(plate)
        self.hist_list.insertItem(0, f"[{time.strftime('%H:%M:%S')}] {plate}")
        QTimer.singleShot(800, self.load_vehicle_history)

    def format_money(self, value):
        try:
            amount = int(float(value or 0))
        except (TypeError, ValueError):
            amount = 0
        return f"{amount:,}".replace(",", ".") + " VND"

    def format_vehicle_type(self, vehicle_type):
        if vehicle_type == "MEMBER":
            return "Xe thÃ¡ng"
        if vehicle_type == "GUEST":
            return "VÃ£ng lai"
        return vehicle_type or "---"

    def format_history_time(self, value):
        if not value:
            return "Dang trong bai"
        parts = str(value).split(" ", 1)
        if len(parts) == 2:
            return f"{parts[0]}\n{parts[1]}"
        return str(value)

    def build_history_rows(self, logs):
        rows = []
        for log in logs[:30]:
            vehicle_type = log.get("vehicle_type")
            fee_text = "Goi thang"
            if vehicle_type == "GUEST":
                fee_text = self.format_money(log.get("parking_fee"))

            rows.append({
                "plate": log.get("plate_number") or "---",
                "type": self.format_vehicle_type(vehicle_type),
                "entry": self.format_history_time(log.get("entry_time")),
                "exit": self.format_history_time(log.get("exit_time")),
                "duration": log.get("duration_text") or "---",
                "fee": fee_text,
                "vehicle_type": vehicle_type,
                "is_inside": not bool(log.get("exit_time")),
            })
        return rows

        for log in logs[:30]:
            vehicle_type = log.get("vehicle_type")
            fee_text = "GÃ³i thÃ¡ng"
            if vehicle_type == "GUEST":
                fee_text = self.format_money(log.get("parking_fee"))

            rows.append(
                [
                    log.get("plate_number") or "---",
                    log.get("entry_time") or "---",
                    log.get("exit_time") or "Äang trong bÃ£i",
                    self.format_vehicle_type(vehicle_type),
                    fee_text,
                ]
            )
        return rows

    def set_table_item(self, row, col, text, color=None, background=None, bold=False):
        item = QTableWidgetItem(str(text))
        item.setTextAlignment(Qt.AlignCenter)
        if color:
            item.setForeground(QBrush(color))
        if background:
            item.setBackground(QBrush(background))
        if bold:
            font = item.font()
            font.setBold(True)
            item.setFont(font)
        self.history_table.setItem(row, col, item)

    def render_history_row(self, row_index, row_data):
        is_inside = row_data["is_inside"]
        vehicle_type = row_data["vehicle_type"]
        base_bg = QColor("#172033") if row_index % 2 == 0 else QColor("#111827")
        if is_inside:
            base_bg = QColor("#2A2436")

        muted = QColor("#CBD5E1")
        type_color = QColor("#38BDF8") if vehicle_type == "MEMBER" else QColor("#FBBF24")
        fee_color = QColor("#A7F3D0") if vehicle_type == "MEMBER" else QColor("#FDE68A")
        exit_color = QColor("#F59E0B") if is_inside else muted

        values = [
            ("plate", QColor("#F8FAFC"), True),
            ("type", type_color, True),
            ("entry", muted, False),
            ("exit", exit_color, is_inside),
            ("duration", muted, False),
            ("fee", fee_color, True),
        ]
        for col_index, (key, color, bold) in enumerate(values):
            self.set_table_item(
                row_index,
                col_index,
                row_data[key],
                color=color,
                background=base_bg,
                bold=bold,
            )

    def load_vehicle_history(self):
        try:
            response = requests.get(HISTORY_URL, timeout=2)
            response.raise_for_status()
            logs = response.json()
        except (requests.RequestException, ValueError):
            self.history_table.setRowCount(1)
            self.set_table_item(0, 0, "KhÃ´ng káº¿t ná»‘i Ä‘Æ°á»£c lá»‹ch sá»­")
            for col in range(1, self.history_table.columnCount()):
                self.set_table_item(0, col, "---")
            return

        if not isinstance(logs, list) or not logs:
            self.history_table.setRowCount(1)
            self.set_table_item(0, 0, "ChÆ°a cÃ³ dá»¯ liá»‡u")
            for col in range(1, self.history_table.columnCount()):
                self.set_table_item(0, col, "---")
            return

        rows = self.build_history_rows(logs)
        self.history_table.setRowCount(len(rows))
        for row_index, row_data in enumerate(rows):
            self.render_history_row(row_index, row_data)

    def update_status_text(self, text):
        self.stat_lbl.setText(f"Tráº¡ng thÃ¡i: {text}")

    def force_open(self):
        try:
            requests.post(FORCE_OPEN_URL, timeout=3)
            self.update_status_text("ÄÃ£ gá»­i lá»‡nh má»Ÿ cá»•ng")
        except requests.RequestException:
            self.update_status_text("Lá»—i: KhÃ´ng gá»­i Ä‘Æ°á»£c lá»‡nh má»Ÿ cá»•ng")

    def force_close(self):
        try:
            requests.post(FORCE_CLOSE_URL, timeout=3)
            self.update_status_text("ÄÃ£ gá»­i lá»‡nh Ä‘Ã³ng cá»•ng")
        except requests.RequestException:
            self.update_status_text("Lá»—i: KhÃ´ng gá»­i Ä‘Æ°á»£c lá»‡nh Ä‘Ã³ng cá»•ng")

    def sync_web(self):
        try:
            requests.get(f"{API_BASE_URL}/stats", timeout=3)
            self.update_status_text("ÄÃ£ Ä‘á»“ng bá»™ tráº¡ng thÃ¡i web")
        except requests.RequestException:
            self.update_status_text("Lá»—i: Web backend khÃ´ng pháº£n há»“i")

    def closeEvent(self, event):
        self.ai_thread.stop()
        self.mon_thread.stop()
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ParkingDashboard()
    window.show()
    sys.exit(app.exec_())


