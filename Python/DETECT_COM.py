from ultralytics import YOLO
import cv2
import os
import serial
import time
from collections import deque

# ===== CONFIGURATION ===== #
MODEL_PATH = "/Users/mac/Documents/DEEP LEARNING 500 FINAL YEAR PROJECT/best (1).pt"
CLASS_NAMES = ['roller', 'block']
SERIAL_PORT = '/dev/cu.usbserial-14210'
BAUD_RATE = 115200
CAMERA_INDEX = 1
CONFIDENCE_THRESHOLD = 0.8
OUTPUT_FOLDER = "detections"
PROCESS_INTERVAL = 0.1  # allow processing every 100ms (for smoother moving average)
COOLDOWN_DURATION = 2   # seconds before next send
MOVING_AVERAGE_SIZE = 5

# ===== INITIALIZE ===== #
model = YOLO(MODEL_PATH)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)
arduino = serial.Serial(port=SERIAL_PORT, baudrate=BAUD_RATE, timeout=1)
time.sleep(2)
cap = cv2.VideoCapture(CAMERA_INDEX)

x_buffer = deque(maxlen=MOVING_AVERAGE_SIZE)
y_buffer = deque(maxlen=MOVING_AVERAGE_SIZE)
last_sent_time = 0
last_sent_x, last_sent_y = None, None
frame_count = 0
last_processed_time = 0

def send_data_to_arduino(x, y):
    try:
        # Clamp coordinates to camera resolution boundaries
        x_int = int(max(0, min(1920, x)))  # Assuming 640 width
        y_int = int(max(0, min(1080, y)))  # Assuming 480 height
        message = f"{x_int},{y_int}\n"
        arduino.write(message.encode())
        print(f"📤 Sent to Arduino: {message.strip()}")  # Print sent message for debug

        time.sleep(0.1)
        if arduino.in_waiting:
            response = arduino.readline().decode(errors='ignore').strip()
            print(f"📥 Arduino replied: {response}")
    except Exception as e:
        print(f"❌ Error sending data: {e}")


# ===== MAIN LOOP ===== #
while True:
    ret, frame = cap.read()
    if not ret:
        print("❌ Camera error.")
        break

    current_time = time.time()
    if current_time - last_processed_time < PROCESS_INTERVAL:
        continue
    last_processed_time = current_time

    results = model.predict(source=frame, conf=CONFIDENCE_THRESHOLD, verbose=False)
    boxes = results[0].boxes.xyxy.cpu().numpy()
    confs = results[0].boxes.conf.cpu().numpy()
    classes = results[0].boxes.cls.cpu().numpy()

    output_path = os.path.join(OUTPUT_FOLDER, f"frame_{frame_count:05d}.txt")
    with open(output_path, 'w') as f:
        for box, conf, cls_id in zip(boxes, confs, classes):
            x1, y1, x2, y2 = box
            class_id = int(cls_id)
            class_name = CLASS_NAMES[class_id] if class_id < len(CLASS_NAMES) else f"Class {class_id}"

            # Calculate center coordinates
            centerX = (x1 + x2) / 2
            centerY = (y1 + y2) / 2

            f.write(f"class: {class_name} conf: {conf:.2f} bbox: ({x1:.1f}, {y1:.1f}, {x2:.1f}, {y2:.1f})\n")

            # Draw detection
            cv2.rectangle(frame, (int(x1), int(y1)), (int(x2), int(y2)), (255, 255, 0), 2)
            label = f"{class_name}: {conf:.2f}"
            cv2.putText(frame, label, (int(x1), int(y1) - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

            if class_name == 'roller':
                x_buffer.append(centerX)
                y_buffer.append(centerY)

                if len(x_buffer) >= 3:  # Only process when buffer is reasonably filled
                    avg_x = sum(x_buffer) / len(x_buffer)
                    avg_y = sum(y_buffer) / len(y_buffer)

                    # Draw the smoothed center
                    cv2.circle(frame, (int(avg_x), int(avg_y)), 10, (255, 0, 0), 2)

                    # Cooldown + threshold before sending
                    if (current_time - last_sent_time >= COOLDOWN_DURATION and
                        (last_sent_x is None or abs(avg_x - last_sent_x) > 10 or abs(avg_y - last_sent_y) > 10)):
                        
                        print(f"🎯 Sending smoothed center: ({avg_x:.1f}, {avg_y:.1f})")
                        send_data_to_arduino(avg_x, avg_y)
                        last_sent_time = current_time
                        last_sent_x, last_sent_y = avg_x, avg_y

    cv2.imshow("Real-Time Detection", frame)
    frame_count += 1

    if cv2.waitKey(1) & 0xFF == ord('q'):
        print("👋 Exiting...")
        break

# ===== CLEANUP ===== #
cap.release()
cv2.destroyAllWindows()
arduino.close()
