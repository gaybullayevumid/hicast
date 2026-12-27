# This script allows to search for EShare devices in the network. Because not
# all devices will send back the MAGIC name, as suggested in the protocol.
# You can proof this by installing the ESharePro test version on an Android
# device - there it's 'ECloudBox516Pro'.

# Full answer from Android ESharePro test version:
# Answer from 192.168.2.163:48689
# Text: 'ECloudBox516Pro:EShare-6155:8121:25123:56789:sn=0x103001bf'
# Raw data (Hex): 45436c6f7564426f7835313650726f3a4553686172652d363135353a383132313a32353132333a35363738393a736e3d30783130333030316266

import socket
import struct
import time

PORT = 48689
MAGIC = b"Hisense516Pro"
PROBE = (struct.pack(">5i", 0, 0, 0, len(MAGIC), 0) + MAGIC).ljust(50, b"\0")
SEARCH_SECONDS = 30

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

try:
    sock.bind(("", PORT))
except OSError as exc:
    print(f"Port {PORT} not available ({exc}); switching to a free port.")
    sock.bind(("", 0))

sock.settimeout(0.2)
print(f"Searching on UDP-Port {PORT}; local answering port: {sock.getsockname()[1]}")
print(f"Search is running for {SEARCH_SECONDS} seconds. Receiver and sender must be in the same WIFI network.")

end = time.monotonic() + SEARCH_SECONDS
next_probe = 0

try:
    while time.monotonic() < end:
        now = time.monotonic()
        if now >= next_probe:
            try:
                sock.sendto(PROBE, ("255.255.255.255", PORT))
            except OSError as exc:
                print(f"Send failed: {exc}")
            next_probe = now + 0.7

        try:
            data, (ip, source_port) = sock.recvfrom(2048)
        except socket.timeout:
            continue

        if data == PROBE:
            continue

        text = data.decode("utf-8", errors="replace").rstrip("\0").strip()
        print(f"\nAnswer from {ip}:{source_port}")
        print(f"Text: {text!r}")
        print(f"Raw data (Hex): {data.hex()}")

finally:
    sock.close()
