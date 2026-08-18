#!/usr/bin/env python3
"""A stand-in for a Tello, so VitaTello can be developed without a drone.

Speaks enough of the Tello SDK 2.0 text protocol to exercise the parts of
VitaTello that talk to it: it answers commands on UDP 8889 and streams state
packets to UDP 8890, exactly like the real thing.

Run it next to Vita3K (built with -DTELLO_IP=127.0.0.1) to iterate on the
control and telemetry code on a PC, or on a laptop on the same network as a
real Vita to test the actual hardware without anything that can fly away.

    python3 tools/fake_tello.py            # listen on every interface
    python3 tools/fake_tello.py -v         # log every rc packet too

Nothing here is a flight simulator - the state it reports is just plausible
enough to tell whether telemetry parsing works.
"""

import argparse
import socket
import sys
import threading
import time

STATE_PORT = 8890
# The real drone stops responding if it hears nothing for 15 seconds.
COMMAND_TIMEOUT = 15.0


class Drone:
    """The pretend drone's state, shared between the command and state threads."""

    def __init__(self, battery):
        self.lock = threading.Lock()
        self.start = time.monotonic()
        self.battery = float(battery)
        self.in_sdk_mode = False
        self.flying = False
        self.height = 0        # cm
        self.speed_limit = 100  # cm/s, what "speed 100" sets
        self.rc = (0, 0, 0, 0)
        self.last_command = 0.0
        self.client = None  # address of whoever is currently controlling us

    def elapsed(self):
        return time.monotonic() - self.start

    def tick(self, dt):
        """Advance the simulation by dt seconds. Call with the lock held."""
        # Flying costs more battery than sitting on the floor.
        self.battery = max(0.0, self.battery - (0.05 if self.flying else 0.01) * dt)

        if self.flying:
            # Throttle is the third rc channel, -100..100.
            self.height = max(20, min(300, self.height + self.rc[2] * 0.3 * dt))
        elif self.height > 0:
            self.height = max(0, self.height - 60 * dt)

    def state_packet(self):
        """The semicolon-separated blob the drone broadcasts to port 8890."""
        fields = [
            ("pitch", 0), ("roll", 0), ("yaw", 0),
            ("vgx", self.rc[1]), ("vgy", self.rc[0]), ("vgz", self.rc[2]),
            ("templ", 60), ("temph", 62),
            ("tof", int(self.height) + 10),
            ("h", int(self.height)),
            ("bat", int(self.battery)),
            ("baro", round(100.0 + self.height / 100.0, 2)),
            ("time", int(self.elapsed())),
            ("agx", 0.00), ("agy", 0.00), ("agz", -1000.00),
        ]
        return ";".join(f"{k}:{v}" for k, v in fields) + ";"


def handle(drone, command, log_rc):
    """Return the reply for one command, or None to stay silent like the drone does."""
    with drone.lock:
        drone.last_command = time.monotonic()

        if command == "command":
            drone.in_sdk_mode = True
            return "ok"

        # Everything else is ignored until "command" puts the drone in SDK mode.
        if not drone.in_sdk_mode:
            print(f"  ! {command!r} before 'command' - a real Tello would ignore this")
            return None

        if command.startswith("rc "):
            try:
                channels = tuple(int(v) for v in command.split()[1:])
            except ValueError:
                return "error"
            if len(channels) != 4 or any(abs(v) > 100 for v in channels):
                return "error"
            drone.rc = channels
            if log_rc:
                print(f"  rc {channels}")
            return None  # the real drone never acknowledges rc

        if command == "takeoff":
            drone.flying = True
            drone.height = 80
            return "ok"

        if command == "land":
            drone.flying = False
            return "ok"

        if command == "emergency":
            drone.flying = False
            drone.height = 0
            drone.rc = (0, 0, 0, 0)
            return "ok"

        if command.startswith("speed "):
            try:
                value = int(command.split()[1])
            except (IndexError, ValueError):
                return "error"
            if not 10 <= value <= 100:
                return "error"
            drone.speed_limit = value
            return "ok"

        # Queries answer with a bare value rather than "ok".
        queries = {
            "battery?": lambda: str(int(drone.battery)),
            "speed?": lambda: str(drone.speed_limit),
            "time?": lambda: str(int(drone.elapsed())),
            "height?": lambda: f"{int(drone.height)}dm",
            "tof?": lambda: f"{int(drone.height) + 10}mm",
            "wifi?": lambda: "90",
            "sdk?": lambda: "20",
            "sn?": lambda: "FAKE0TELLO0001",
        }
        if command in queries:
            return queries[command]()

        print(f"  ? unknown command {command!r}")
        return "error"


def stream_state(sock, drone, rate, stop):
    """Push state packets at the client, the way the drone does while powered on."""
    interval = 1.0 / rate
    client = None
    last = time.monotonic()

    while not stop.is_set():
        time.sleep(interval)
        now = time.monotonic()
        dt, last = now - last, now

        with drone.lock:
            drone.tick(dt)
            # The drone only talks to whoever most recently talked to it, and
            # gives up once the control link goes quiet.
            if drone.in_sdk_mode and now - drone.last_command < COMMAND_TIMEOUT:
                client, packet = drone.client, drone.state_packet()
            else:
                client, packet = None, None

        if client and packet:
            try:
                sock.sendto(packet.encode(), (client, STATE_PORT))
            except OSError as err:
                print(f"  ! could not send state to {client}:{STATE_PORT}: {err}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="0.0.0.0", help="address to listen on (default: all)")
    parser.add_argument("--port", type=int, default=8889, help="command port (default: 8889)")
    parser.add_argument("--battery", type=int, default=87, help="starting battery %% (default: 87)")
    parser.add_argument("--state-rate", type=float, default=10.0,
                        help="state packets per second (default: 10)")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="log every rc packet instead of summarising them")
    args = parser.parse_args()

    drone = Drone(args.battery)

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((args.host, args.port))
    except OSError as err:
        sys.exit(f"cannot listen on {args.host}:{args.port}: {err}")

    print(f"fake Tello listening on {args.host}:{args.port}, "
          f"state to :{STATE_PORT} at {args.state_rate:g} Hz")
    print("point VitaTello at this address with cmake -DTELLO_IP=... -DTELLO_PORT=...\n")

    stop = threading.Event()
    streamer = threading.Thread(target=stream_state, args=(sock, drone, args.state_rate, stop),
                                daemon=True)
    streamer.start()

    rc_since_report = 0
    last_report = time.monotonic()

    try:
        while True:
            data, addr = sock.recvfrom(2048)
            command = data.decode("utf-8", "replace").strip("\r\n\0 \t")
            if not command:
                continue

            with drone.lock:
                if drone.client != addr[0]:
                    print(f"* control link from {addr[0]}")
                    drone.client = addr[0]

            is_rc = command.startswith("rc ")
            if not is_rc:
                print(f"< {command}")

            reply = handle(drone, command, args.verbose)
            if reply is not None:
                sock.sendto(reply.encode(), addr)
                print(f"> {reply}")

            # rc arrives ~10x a second, so report a rate instead of every packet.
            if is_rc and not args.verbose:
                rc_since_report += 1
                now = time.monotonic()
                if now - last_report >= 5.0:
                    with drone.lock:
                        channels = drone.rc
                    print(f"  rc {rc_since_report / (now - last_report):.1f}/s, last {channels}")
                    rc_since_report, last_report = 0, now
    except KeyboardInterrupt:
        print("\nlanding")
    finally:
        stop.set()
        sock.close()


if __name__ == "__main__":
    main()
