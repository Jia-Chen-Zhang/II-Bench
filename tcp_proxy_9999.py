"""
TCP Proxy: listens on 0.0.0.0:9999 and forwards to 127.0.0.1:9998.

Docker Desktop (WSL2 backend) binds container ports to Windows localhost
only, so the VMware VM on VMnet8 cannot reach 192.168.22.1:9999 directly.
This proxy bridges VMnet8 traffic into the local Docker container.
"""

import socket
import threading
import sys

LISTEN_HOST = "0.0.0.0"
LISTEN_PORT = 9999
TARGET_HOST = "127.0.0.1"
TARGET_PORT = 9998
BUFFER_SIZE = 65536


def forward(source, destination, direction):
    """Forward data from source socket to destination socket."""
    try:
        while True:
            data = source.recv(BUFFER_SIZE)
            if not data:
                break
            destination.sendall(data)
    except (ConnectionResetError, BrokenPipeError, OSError):
        pass
    finally:
        try:
            source.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        try:
            destination.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass


def handle_client(client_socket, client_addr):
    """Accept a client connection and proxy it to the target."""
    target_socket = None
    try:
        target_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        target_socket.connect((TARGET_HOST, TARGET_PORT))
        print(f"[{client_addr}] connected -> {TARGET_HOST}:{TARGET_PORT}")

        t1 = threading.Thread(
            target=forward, args=(client_socket, target_socket, "C->T"), daemon=True
        )
        t2 = threading.Thread(
            target=forward, args=(target_socket, client_socket, "T->C"), daemon=True
        )
        t1.start()
        t2.start()
        t1.join()
        t2.join()
    except Exception as e:
        print(f"[{client_addr}] error: {e}")
    finally:
        client_socket.close()
        if target_socket is not None:
            target_socket.close()
        print(f"[{client_addr}] closed")


def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((LISTEN_HOST, LISTEN_PORT))
    server.listen(100)
    print(f"[*] TCP proxy listening on {LISTEN_HOST}:{LISTEN_PORT}")
    print(f"[*] Forwarding to {TARGET_HOST}:{TARGET_PORT}")
    print("[*] Press Ctrl+C to stop")

    try:
        while True:
            client_socket, client_addr = server.accept()
            print(f"[+] connection from {client_addr}")
            thread = threading.Thread(
                target=handle_client, args=(client_socket, client_addr), daemon=True
            )
            thread.start()
    except KeyboardInterrupt:
        print("\n[*] shutting down proxy...")
    finally:
        server.close()


if __name__ == "__main__":
    main()
