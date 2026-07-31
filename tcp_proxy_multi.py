"""
Multi-port TCP proxy for the local Windows + Docker Desktop + VMware setup.

Docker Desktop (WSL2 backend) forwards published container ports to the Windows
loopback (127.0.0.1) via a low-level mechanism that (a) does NOT serve other host
interfaces such as the VMnet8 IP 192.168.22.1, and (b) still reserves the port so a
proxy cannot bind the same number. So we publish each container on an ALTERNATE host
port (e.g. 18092) and let this proxy own the STANDARD port (8092) on all interfaces,
forwarding to the container's alternate loopback port. The VMware guest then reaches
the-agent-company.com:8092 (-> 192.168.22.1:8092 -> proxy -> 127.0.0.1:18092).

Reddit keeps using tcp_proxy_9999.py (9999 -> 9998); this script covers the
TheAgentCompany services. Run both if you evaluate Reddit and the others.
"""

import socket
import threading

# Listen on all interfaces (incl. VMnet8 192.168.22.1) so the guest can reach us.
LISTEN_HOST = "0.0.0.0"
TARGET_HOST = "127.0.0.1"
BUFFER_SIZE = 65536

# (listen_port, target_port): guest hits LISTEN_HOST:listen_port, we forward to the
# container's alternate published port on 127.0.0.1:target_port.
#   8092 OwnCloud   -> container republished on 18092
#   3000 RocketChat -> container republished on 18000
#   6379 Redis      -> container republished on 16379
FORWARD_PORTS = [
    (8092, 18092),
    (3000, 18000),
    (6379, 16379),
]


def forward(source, destination):
    """Pump data one direction until the socket closes."""
    try:
        while True:
            data = source.recv(BUFFER_SIZE)
            if not data:
                break
            destination.sendall(data)
    except (ConnectionResetError, BrokenPipeError, OSError):
        pass
    finally:
        for sock in (source, destination):
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def handle_client(client_socket, client_addr, target_port):
    """Bridge a single accepted connection to 127.0.0.1:target_port."""
    target_socket = None
    try:
        target_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        target_socket.connect((TARGET_HOST, target_port))

        t1 = threading.Thread(target=forward, args=(client_socket, target_socket), daemon=True)
        t2 = threading.Thread(target=forward, args=(target_socket, client_socket), daemon=True)
        t1.start()
        t2.start()
        t1.join()
        t2.join()
    except Exception as e:
        print(f"[{target_port}][{client_addr}] error: {e}")
    finally:
        client_socket.close()
        if target_socket is not None:
            target_socket.close()


def serve_port(listen_port, target_port):
    """Listen on LISTEN_HOST:listen_port and proxy to 127.0.0.1:target_port."""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        server.bind((LISTEN_HOST, listen_port))
    except OSError as e:
        print(f"[!] cannot bind {LISTEN_HOST}:{listen_port} -> {e}")
        return
    server.listen(100)
    print(f"[*] proxy {LISTEN_HOST}:{listen_port} -> {TARGET_HOST}:{target_port}")

    while True:
        client_socket, client_addr = server.accept()
        threading.Thread(
            target=handle_client,
            args=(client_socket, client_addr, target_port),
            daemon=True,
        ).start()


def main():
    print(f"[*] Multi-port TCP proxy on {LISTEN_HOST} for {FORWARD_PORTS}")
    print("[*] Press Ctrl+C to stop")
    threads = []
    for listen_port, target_port in FORWARD_PORTS:
        t = threading.Thread(target=serve_port, args=(listen_port, target_port), daemon=True)
        t.start()
        threads.append(t)

    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        print("\n[*] shutting down proxy...")


if __name__ == "__main__":
    main()
