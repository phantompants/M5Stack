// Host test: g++ -std=c++17 -I../src test_motion.cpp && ./a.out
#include <cassert>
#include <cstdio>
#include "motion.h"
using namespace motion;

int main() {
  Mapper m;
  assert(isZero(m.update(0, 0, 1, 0, false, 0)));          // flat at rest
  Axes a = m.update(0, 0.5f, 0.866f, 0, false, 10);        // 30 deg roll
  assert(a.ry > 0 && !a.rx && !a.tx);                      // rotates
  assert(m.update(0, 0, 1, 200, false, 20).ty == AXIS_MAX); // twist zooms
  assert(isZero(m.update(0, 0, 1, 10, false, 30)));        // twist deadzone

  assert(isZero(m.update(0, 0.5f, 0.866f, 0, true, 100))); // too soon to pan
  a = m.update(0, 0.5f, 0.866f, 0, true, 500);
  assert(m.panning() && a.tx > 0 && !a.ry);                // hold pans
  m.update(0, 0, 1, 0, false, 600);
  assert(!m.panning());

  m.update(0, 0.5f, 0.866f, 0, true, 700);                 // click while tilted
  assert(isZero(m.update(0, 0.5f, 0.866f, 0, false, 800))); // new neutral
  puts("all tests passed");
}
