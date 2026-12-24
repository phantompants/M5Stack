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
  puts("all tests passed");
}
