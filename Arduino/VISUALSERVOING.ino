#include <Servo.h>

Servo servo_2;  // Base rotation
Servo servo_3;  // Joint
Servo servo_1;  // Reach/extension

void setup() {
  Serial.begin(115200);
  servo_2.attach(2);
  servo_3.attach(3);
  servo_1.attach(1);
  Serial.println("Arduino Ready");
}

void loop() {
  if (Serial.available()) {
    String input = Serial.readStringUntil('\n');
    Serial.print("Received: ");
    Serial.println(input);

    int commaIndex = input.indexOf(',');
    if (commaIndex > 0) {
      String x_str = input.substring(0, commaIndex);
      String y_str = input.substring(commaIndex + 1);

      int x = x_str.toInt();
      int y = y_str.toInt();

      float normX = float(x) / 1919.0;
      float normY = float(y) / 1079.0;

      // --- Safe angle ranges ---
      int angle_base = constrain(map(int(normX * 1000), 0, 1000, 40, 140), 40, 140);
      int angle_joint = constrain(map(int((1.0 - normY) * 1000), 0, 1000, 50, 130), 50, 130);

      float dx = normX - 0.5;
      float dy = normY - 0.5;
      float distance = sqrt(dx * dx + dy * dy);  // max ~0.707

      // Map distance to a moderate extension range (e.g., 90 to 130 only)
      int angle_reach = constrain(map(int(distance * 1000), 0, 707, 90, 130), 90, 130);

      // --- Write to servos ---
      servo_2.write(angle_base);
      servo_3.write(angle_joint);
      servo_1.write(angle_reach);

      Serial.print("Angles -> Base: ");
      Serial.print(angle_base);
      Serial.print(", Joint: ");
      Serial.print(angle_joint);
      Serial.print(", Reach: ");
      Serial.println(angle_reach);
    } else {
      Serial.println("Error: no comma found in input");
    }
  }
}
  