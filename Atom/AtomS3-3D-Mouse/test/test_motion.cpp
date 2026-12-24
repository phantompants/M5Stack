// Host test: g++ -std=c++17 -I../src test_motion.cpp && ./a.out
#include <cassert>
#include <cstdio>
#include "motion.h"
using namespace motion;

int main() {
  Mapper m;
  assert(isZero(m.update(0, 0, 0, false, 0)));         // still
  assert(isZero(m.update(2, -2, 2, false, 10)));       // noise
  Axes a = m.update(60, 0, 0, false, 20);
  assert(a.rx > 0 && !a.ry && !a.tx);                  // follows a tilt
  assert(m.update(0, 0, -500, false, 30).rz == -AXIS_MAX);
  assert(isZero(m.update(0, 0, 0, false, 40)));        // stops when you stop

  assert(isZero(m.update(60, 0, 0, true, 100)));       // press bump ignored
  a = m.update(60, 40, 90, true, 300);
  assert(m.panning() && a.tz > 0 && a.tx > 0 && a.ty > 0 && !a.rx);
  m.update(0, 0, 0, false, 400);
  assert(!m.panning());
  // double-click pauses, and again resumes
  m.update(0, 0, 0, true, 1000);  m.update(0, 0, 0, false, 1100);
  assert(!m.paused());
  m.update(0, 0, 0, true, 1250);  m.update(0, 0, 0, false, 1350);
  m.update(0, 0, 0, false, 1800);
  assert(m.paused() && isZero(m.update(90, 0, 0, false, 1900)));
  m.update(0, 0, 0, true, 2000);
  assert(isZero(m.update(90, 0, 0, true, 2400)) && !m.panning());  // no pan when paused
  m.update(0, 0, 0, false, 2500);
  m.update(0, 0, 0, true, 3000);  m.update(0, 0, 0, false, 3100);
  m.update(0, 0, 0, true, 3900);  m.update(0, 0, 0, false, 4000);  // too slow
  m.update(0, 0, 0, false, 4050);
  assert(m.paused());
  m.update(0, 0, 0, true, 4100);  m.update(0, 0, 0, false, 4200);
  m.update(0, 0, 0, false, 4700);
  assert(!m.paused() && m.update(90, 0, 0, false, 4800).rx > 0);
  // triple-click asks for a level reset and does not pause
  for (uint32_t t = 5000; t < 5600; t += 200) {
    m.update(0, 0, 0, true, t);
    m.update(0, 0, 0, false, t + 80);
  }
  m.update(0, 0, 0, false, 6000);
  assert(m.takeReset() && !m.takeReset() && !m.paused());
  Level l;                                   // flat: unchanged
  float x = 1, y = 2, z = 3;
  l.apply(x, y, z);
  assert(x == 1 && y == 2 && z == 3);
  l.set(0, 0.8660254f, 0.5f);                // screen 60 degrees from flat
  x = 0; y = 86.60254f; z = 50;              // turning about true vertical
  l.apply(x, y, z);
  assert(fabsf(x) < 0.01f && fabsf(y) < 0.01f && fabsf(z - 100) < 0.01f);
  l.set(1, 0, 0);                            // on its side
  x = 7; y = 0; z = 0;
  l.apply(x, y, z);
  assert(fabsf(z - 7) < 0.01f);
  puts("all tests passed");
}
