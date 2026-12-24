// Turns IMU readings and the button into 6 SpaceMouse axes. No Arduino code,
// so it can be tested on a PC.
#pragma once
#include <math.h>
#include <stdint.h>

namespace motion {

// Tune these to suit. Flip a sign if a movement goes the wrong way.
constexpr float TILT_DEADZONE_DEG = 6.0f;
constexpr float TILT_FULL_DEG     = 35.0f;
constexpr float TWIST_DEADZONE_DPS = 20.0f;
constexpr float TWIST_FULL_DPS     = 200.0f;
constexpr int   AXIS_MAX = 350;
constexpr uint32_t HOLD_MS = 300;   // shorter press = re-centre
constexpr float SIGN_ROLL = 1, SIGN_PITCH = 1, SIGN_TWIST = 1;

struct Axes { int16_t tx = 0, ty = 0, tz = 0, rx = 0, ry = 0, rz = 0; };

inline bool isZero(const Axes& a) {
  return !a.tx && !a.ty && !a.tz && !a.rx && !a.ry && !a.rz;
}

inline int16_t scale(float v, float dead, float full) {
  float m = fabsf(v);
  if (m <= dead) return 0;
  float k = (m - dead) / (full - dead);
  if (k > 1) k = 1;
  return (int16_t)lroundf(copysignf(k * AXIS_MAX, v));
}

class Mapper {
 public:
  bool panning() const { return panning_; }

  // accel in g, gyroZ in deg/s with bias already removed.
  Axes update(float ax, float ay, float az, float gyroZ, bool pressed, uint32_t now) {
    const float D = 57.29578f;
    float roll  = atan2f(ay, az) * D;
    float pitch = atan2f(-ax, sqrtf(ay * ay + az * az)) * D;

    if (!zeroed_) recentre(roll, pitch);
    if (pressed && !wasPressed_) pressedAt_ = now;
    if (!pressed && wasPressed_ && now - pressedAt_ < HOLD_MS) recentre(roll, pitch);
    panning_ = pressed && now - pressedAt_ >= HOLD_MS;
    wasPressed_ = pressed;

    int16_t r = scale(SIGN_ROLL * wrap(roll - roll0_), TILT_DEADZONE_DEG, TILT_FULL_DEG);
    int16_t p = scale(SIGN_PITCH * wrap(pitch - pitch0_), TILT_DEADZONE_DEG, TILT_FULL_DEG);
    int16_t t = scale(SIGN_TWIST * gyroZ, TWIST_DEADZONE_DPS, TWIST_FULL_DPS);

    Axes out;
    out.ty = t;                 // twist: zoom
    if (pressed && !panning_) return Axes();  // wait to see if it is a click
    if (panning_) { out.tx = r; out.tz = p; }
    else          { out.rx = p; out.ry = r; }
    return out;
  }

 private:
  void recentre(float roll, float pitch) { roll0_ = roll; pitch0_ = pitch; zeroed_ = true; }
  static float wrap(float d) {
    while (d > 180) d -= 360;
    while (d < -180) d += 360;
    return d;
  }
  float roll0_ = 0, pitch0_ = 0;
  bool zeroed_ = false, wasPressed_ = false, panning_ = false;
  uint32_t pressedAt_ = 0;
};

}  // namespace motion
