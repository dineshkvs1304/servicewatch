from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

from app.monitoring.network import NetworkMonitor
from app.services.network_service import evaluate_health


class UnavailableHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.send_response(503)
        self.end_headers()
        self.wfile.write(b"Service temporarily unavailable")


def main() -> None:
    server = HTTPServer(
        ("127.0.0.1", 0),
        UnavailableHandler,
    )

    port = server.server_port

    thread = Thread(
        target=server.serve_forever,
        daemon=True,
    )

    thread.start()

    try:
        monitor = NetworkMonitor()

        tcp = monitor.check_tcp("127.0.0.1", port)

        http = monitor.check_http(f"http://127.0.0.1:{port}")

        print("=== APPLICATION FAILURE TEST ===")
        print(f"TCP reachable: {tcp.success}")
        print(f"HTTP available: {http.success}")
        print(f"HTTP status: {http.status_code}")
        print(f"Failure type: {http.failure_type}")

        overall = evaluate_health(
            "healthy",
            http,
        )

        print(f"Combined health: {overall}")

        assert tcp.success
        assert not http.success
        assert http.status_code == 503
        assert overall == "degraded"

        print("Application failure detected successfully.")

    finally:
        server.shutdown()
        server.server_close()
        thread.join()


if __name__ == "__main__":
    main()
