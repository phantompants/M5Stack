// AtomS3 as a USB 3D mouse.
#include <M5Unified.h>
#include "USB.h"
#include "USBHID.h"
#include <Preferences.h>
#include "motion.h"

// Report 1: translation. Report 2: rotation. Six signed 16-bit axes in total.
static const uint8_t DESCRIPTOR[] = {
  0x05, 0x01, 0x09, 0x08, 0xA1, 0x01,
    0xA1, 0x00, 0x85, 0x01,
      0x16, 0xA2, 0xFE, 0x26, 0x5E, 0x01,   // -350..350
      0x09, 0x30, 0x09, 0x31, 0x09, 0x32,
      0x75, 0x10, 0x95, 0x03, 0x81, 0x02,
    0xC0,
    0xA1, 0x00, 0x85, 0x02,
      0x09, 0x33, 0x09, 0x34, 0x09, 0x35,
      0x75, 0x10, 0x95, 0x03, 0x81, 0x02,
    0xC0,
  0xC0
};

class SpaceMouse : public USBHIDDevice {
 public:
  SpaceMouse() { hid_.addDevice(this, sizeof(DESCRIPTOR)); }
  void begin() { hid_.begin(); }
  bool ready() { return hid_.ready(); }
  void send(const motion::Axes& a) {
    int16_t t[3] = {a.tx, a.ty, a.tz};
    int16_t r[3] = {a.rx, a.ry, a.rz};
    hid_.SendReport(1, t, sizeof(t));
    hid_.SendReport(2, r, sizeof(r));
  }
  uint16_t _onGetDescriptor(uint8_t* dst) override {
    memcpy(dst, DESCRIPTOR, sizeof(DESCRIPTOR));
    return sizeof(DESCRIPTOR);
  }
 private:
  USBHID hid_;
};

static SpaceMouse mouse;
static motion::Mapper mapper;
static motion::Level level;
static Preferences prefs;
static float up[3] = {0, 0, 1};   // accelerometer at the last still moment
static float bias[3] = {0, 0, 0};

static void show(const char* text, uint16_t colour) {
  M5.Display.fillScreen(colour);
  M5.Display.setTextColor(TFT_WHITE, colour);
  M5.Display.drawCenterString(text, M5.Display.width() / 2, M5.Display.height() / 2 - 8);
}

static void calibrateGyro() {
  show("Keep still", TFT_MAROON);
  delay(500);
  float sum[3] = {0, 0, 0}, acc[3] = {0, 0, 0};
  int n = 0;
  for (int i = 0; i < 200; i++) {
    if (M5.Imu.update()) {
      auto g = M5.Imu.getImuData().gyro;
      auto a = M5.Imu.getImuData().accel;
      sum[0] += g.x; sum[1] += g.y; sum[2] += g.z;
      acc[0] += a.x; acc[1] += a.y; acc[2] += a.z; n++;
    }
    delay(5);
  }
  for (int i = 0; i < 3; i++) bias[i] = n ? sum[i] / n : 0;
  if (n) for (int i = 0; i < 3; i++) up[i] = acc[i] / n;
}

void setup() {
  M5.begin();
  M5.Display.setTextSize(2);
#ifdef USE_3DCONNEXION_ID
  USB.VID(0x256F);
  USB.PID(0xC631);
  USB.manufacturerName("3Dconnexion");
  USB.productName("SpaceMouse Pro Wireless (cabled)");
#endif
  mouse.begin();
  USB.begin();
  if (!M5.Imu.isEnabled()) {
    show("No IMU", TFT_RED);
    while (true) delay(1000);
  }
  calibrateGyro();
  // The saved level. Flat until it has been set.
  prefs.begin("mouse");
  level.set(prefs.getFloat("ux", 0), prefs.getFloat("uy", 0), prefs.getFloat("uz", 1));
  show("Rotate", TFT_NAVY);
}

void loop() {
  static int mode = 0;   // 0 rotate, 1 pan, 2 paused
  static bool wasMoving = false;
  static uint32_t last = 0;

  M5.update();
  if (millis() - last < 16 || !M5.Imu.update()) return;
  last = millis();

  auto d = M5.Imu.getImuData();
  float x = d.gyro.x - bias[0], y = d.gyro.y - bias[1], z = d.gyro.z - bias[2];
  level.apply(x, y, z);
  motion::Axes a = mapper.update(x, y, z, M5.BtnA.isPressed(), last);

  if (mapper.takeReset()) {
    if (mouse.ready()) mouse.send(motion::Axes());
    wasMoving = false;
    calibrateGyro();
    level.set(up[0], up[1], up[2]);
    prefs.putFloat("ux", up[0]);
    prefs.putFloat("uy", up[1]);
    prefs.putFloat("uz", up[2]);
    show("Level set", TFT_DARKGREEN);
    delay(700);
    mode = -1;   // redraw
    return;
  }

  int now = mapper.paused() ? 2 : mapper.panning() ? 1 : 0;
  if (now != mode) {
    mode = now;
    if (mode == 2)      show("Paused", TFT_DARKGREY);
    else if (mode == 1) show("Pan", TFT_DARKGREEN);
    else                show("Rotate", TFT_NAVY);
  }

  // Send while moving, plus one all-zero report to stop.
  bool moving = !motion::isZero(a);
  if ((moving || wasMoving) && mouse.ready()) {
    mouse.send(a);
    wasMoving = moving;
  }
}
