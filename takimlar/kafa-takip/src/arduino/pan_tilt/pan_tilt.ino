/*
 * Kafa tepesi takip robotu - pan/tilt servo sürücüsü (Arduino Uno/Nano/Mega)
 *
 * T3 Gemstone O1 üzerindeki uygulama (src/uygulama.py) USB seri port üzerinden
 * satır satır komut gönderir (115200 baud):
 *   D<yaw>,<pitch>   servoları bu kadar derece döndür (göreli)      ör. D-1.25,0.40
 *   A<yaw>,<pitch>   servoları merkez + bu açıya getir (mutlak)      ör. A12.0,-5.5
 *   N                hedef yok: olduğu yerde kal
 *   C                merkeze dön
 * Her komuta "OK <pan> <tilt>" ile yanıt verir.
 *
 * Bağlantı:
 *   Yaw (pan) servosu sinyal  -> D9
 *   Pitch (tilt) servosu sinyal -> D10
 *   Servoların + ucu harici 5-6 V beslemeye (Arduino'nun 5 V pininden değil!),
 *   harici beslemenin GND'si Arduino GND'sine bağlanır.
 */
#include <Servo.h>

const int YAW_PIN = 9;
const int PITCH_PIN = 10;

// Merkez ve mekanik sınırlar (derece). Düzeneğinize göre ayarlayın.
const float YAW_MERKEZ = 90.0, YAW_MIN = 10.0, YAW_MAX = 170.0;
const float PITCH_MERKEZ = 90.0, PITCH_MIN = 45.0, PITCH_MAX = 135.0;

Servo yawServo, pitchServo;
float yaw = YAW_MERKEZ, pitch = PITCH_MERKEZ;
char satir[32];
byte uzunluk = 0;

float sinirla(float x, float lo, float hi) { return x < lo ? lo : (x > hi ? hi : x); }

void uygula() {
  yaw = sinirla(yaw, YAW_MIN, YAW_MAX);
  pitch = sinirla(pitch, PITCH_MIN, PITCH_MAX);
  // writeMicroseconds, write()'tan daha ince adım verir (yaklaşık 0,1 derece)
  yawServo.writeMicroseconds(map((long)(yaw * 10), 0, 1800, 544, 2400));
  pitchServo.writeMicroseconds(map((long)(pitch * 10), 0, 1800, 544, 2400));
}

void komutIsle(char *s) {
  char tur = s[0];
  if (tur == 'D' || tur == 'A') {
    char *virgul = strchr(s + 1, ',');
    if (!virgul) return;
    *virgul = '\0';
    float a = atof(s + 1), b = atof(virgul + 1);
    if (tur == 'D') { yaw += a; pitch += b; }
    else { yaw = YAW_MERKEZ + a; pitch = PITCH_MERKEZ + b; }
  } else if (tur == 'C') {
    yaw = YAW_MERKEZ; pitch = PITCH_MERKEZ;
  } else if (tur != 'N') {
    return;
  }
  uygula();
  Serial.print(F("OK ")); Serial.print(yaw, 1); Serial.print(' '); Serial.println(pitch, 1);
}

void setup() {
  Serial.begin(115200);
  yawServo.attach(YAW_PIN);
  pitchServo.attach(PITCH_PIN);
  uygula();
  Serial.println(F("HAZIR"));
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (uzunluk > 0) {
        satir[uzunluk] = '\0';
        komutIsle(satir);
        uzunluk = 0;
      }
    } else if (uzunluk < sizeof(satir) - 1) {
      satir[uzunluk++] = c;
    } else {
      uzunluk = 0;  // bozuk satır: at
    }
  }
}
