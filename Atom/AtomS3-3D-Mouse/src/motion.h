// Turns gyro readings and the button into 6 SpaceMouse axes. No Arduino code,
// so it can be tested on a PC.
//
// The model follows the movement: axes are proportional to how fast the device
// is turning, so it turns as you turn the device and stops when you stop.
#pragma once
#include <math.h>
#include <stdint.h>

namespace motion {

// Tune these to suit. Flip a sign if a movement goes the wrong way.
constexpr float DEADZONE_DPS = 3.0f;    // ignores sensor noise and shake
constexpr float FULL_DPS     = 150.0f;  // turning speed that gives full output
constexpr int   AXIS_MAX = 350;
constexpr uint32_t HOLD_MS = 150;       // ignore the bump from pressing
constexpr uint32_t CLICK_MS = 300;     // longest press that counts as a click
constexpr uint32_t DOUBLE_MS = 400;    // longest gap between clicks
constexpr float SIGN_X = 1, SIGN_Y = 1, SIGN_Z = 1;

struct Axes { int16_t tx = 0, ty = 0, tz = 0, rx = 0, ry = 0, rz = 0; };

inline bool isZero(const Axes& a) {
  return !a.tx && !a.ty && !a.tz && !a.rx && !a.ry && !a.rz;
}

inline int16_t scale(float v) {
  float m = fabsf(v);
  if (m <= DEADZONE_DPS) return 0;
  float k = (m - DEADZONE_DPS) / (FULL_DPS - DEADZONE_DPS);
  if (k > 1) k = 1;
  return (int16_t)lroundf(copysignf(k * AXIS_MAX, v));
}

// Rotates gyro readings so that Z is true vertical, whatever angle the screen is
// held at. Set it from the accelerometer while the device is still.
class Level {
 public:
  void set(float ax, float ay, float az) {
    float n = sqrtf(ax * ax + ay * ay + az * az);
    if (n < 0.5f) return;                 // no usable reading
    ux_ = ax / n; uy_ = ay / n; uz_ = az / n;
  }
  // Shortest rotation that takes the measured "up" to +Z.
  void apply(float& x, float& y, float& z) const {
    if (uz_ < -0.999f) { y = -y; z = -z; return; }   // face down
    float vx = uy_, vy = -ux_;            // up x (0,0,1)
    float k = (vx * x + vy * y) / (1 + uz_);
    float nx = x * uz_ + vy * z + vx * k;
    float ny = y * uz_ - vx * z + vy * k;
    float nz = z * uz_ + vx * y - vy * x;
    x = nx; y = ny; z = nz;
  }
 private:
  float ux_ = 0, uy_ = 0, uz_ = 1;
};

class Mapper {
 public:
  bool panning() const { return panning_; }
  bool paused() const { return paused_; }
  // True once after three quick clicks: set the current angle as level.
  bool takeReset() { bool r = reset_; reset_ = false; return r; }

  // gyro in deg/s with bias already removed.
  Axes update(float gx, float gy, float gz, bool pressed, uint32_t now) {
    if (pressed && !wasPressed_) pressedAt_ = now;
    if (!pressed && wasPressed_) released(now);
    if (!pressed && clicks_ && now - clickedAt_ > DOUBLE_MS) act();
    wasPressed_ = pressed;
    panning_ = !paused_ && pressed && now - pressedAt_ >= HOLD_MS;

    Axes out;
    if (paused_ || (pressed && !panning_)) return out;
    int16_t x = scale(SIGN_X * gx), y = scale(SIGN_Y * gy), z = scale(SIGN_Z * gz);
    if (panning_) { out.tx = y; out.tz = x; out.ty = z; }  // pan, twist zooms
    else          { out.rx = x; out.ry = y; out.rz = z; }  // rotate
    return out;
  }

 private:
  // Count quick clicks. Two = pause or resume, three = set level.
  void released(uint32_t now) {
    if (now - pressedAt_ > CLICK_MS) { clicks_ = 0; return; }
    if (clicks_ && pressedAt_ - clickedAt_ > DOUBLE_MS) act();
    clicks_++;
    clickedAt_ = now;
  }
  void act() {
    if (clicks_ == 2) paused_ = !paused_;
    else if (clicks_ >= 3) reset_ = true;
    clicks_ = 0;
  }
  bool paused_ = false, reset_ = false;
  int clicks_ = 0;
  uint32_t clickedAt_ = 0;
  bool wasPressed_ = false, panning_ = false;
  uint32_t pressedAt_ = 0;
};

}  // namespace motion
