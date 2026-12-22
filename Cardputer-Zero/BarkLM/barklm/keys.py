"""Key presses from evdev, adapted from ../JP226-GPS-IMU-Logger-CP0/jp226cp0/keys.py.

Returns Linux key names such as "KEY_SPACE". Not tested on the device.
"""

from __future__ import annotations


class EvdevKeys:
    """Non-blocking key presses from every input device that has a space bar."""

    def __init__(self):
        from evdev import InputDevice, ecodes, list_devices  # device only
        self._ecodes = ecodes
        self.devices = []
        for path in list_devices():
            try:
                dev = InputDevice(path)
                if ecodes.KEY_SPACE in dev.capabilities().get(ecodes.EV_KEY, []):
                    self.devices.append(dev)
                else:
                    dev.close()
            except OSError:
                pass

    def poll(self) -> list:
        """Names of keys pressed since the last call (key-down only)."""
        import select
        pressed: list = []
        if not self.devices:
            return pressed
        ready, _, _ = select.select([d.fd for d in self.devices], [], [], 0)
        for dev in self.devices:
            if dev.fd in ready:
                try:
                    for ev in dev.read():
                        if ev.type == self._ecodes.EV_KEY and ev.value == 1:
                            name = self._ecodes.KEY.get(ev.code, f"KEY_{ev.code}")
                            pressed.append(name[0] if isinstance(name, (list, tuple)) else name)
                except BlockingIOError:
                    pass
        return pressed

    def close(self) -> None:
        for dev in self.devices:
            try:
                dev.close()
            except OSError:
                pass
