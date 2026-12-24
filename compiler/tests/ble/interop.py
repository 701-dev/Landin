"""Connect a Landin central to two successive BlueZ ATT bearers on Linux."""

import socket
import subprocess
import sys


def exchange(client, executable, value_handle):
    local, remote = socket.socketpair(type=socket.SOCK_SEQPACKET)
    with local, remote, subprocess.Popen([executable], stdin=remote) as peer:
        remote.close()
        local.settimeout(5)
        try:
            for opcode in (6, 8, 4, 18):
                length = client.stdout.read(1)
                if not length:
                    raise RuntimeError("central stopped before subscription")
                request = client.stdout.read(length[0])
                if request[0] != opcode:
                    raise ValueError(request.hex())
                if opcode == 18 and request != bytes([18, value_handle + 1, 0, 1, 0]):
                    raise ValueError(f"wrong subscription write {request.hex()}")
                local.sendall(request)
                response = local.recv(248)
                print(request.hex(), response.hex())
                client.stdin.write(bytes([len(response)]) + response)
                client.stdin.flush()
            notification = local.recv(248)
            print("notification", notification.hex())
            if notification[:3] != bytes([27, value_handle, 0]):
                raise ValueError("missing notification")
            local.close()
            client.stdin.write(bytes([len(notification)]) + notification + b"\0")
            client.stdin.flush()
            if peer.wait(timeout=5):
                raise RuntimeError("peer failed")
        finally:
            if peer.poll() is None:
                peer.kill()


with subprocess.Popen([sys.argv[1]], stdin=subprocess.PIPE, stdout=subprocess.PIPE) as central:
    try:
        exchange(central, sys.argv[2], 13)
        exchange(central, sys.argv[3], 14)
        if central.wait(timeout=5) != 42:
            raise RuntimeError("central failed")
    finally:
        if central.poll() is None:
            central.kill()
