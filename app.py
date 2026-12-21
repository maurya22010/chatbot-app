from http.server import ThreadingHTTPServer
import ssl

from backend.config import get_settings, load_env
from backend.handler import ChatHandler


def main() -> None:
    load_env()
    settings = get_settings()
    server = ThreadingHTTPServer(("127.0.0.1", settings.port), ChatHandler)  # NOSONAR: bound to loopback; TLS enabled below when certs are configured

    scheme = "http"
    if settings.ssl_cert_file and settings.ssl_key_file:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certfile=settings.ssl_cert_file, keyfile=settings.ssl_key_file)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        scheme = "https"

    print(f"SparkAI running at {scheme}://127.0.0.1:{settings.port}")
    try:
        server.serve_forever()  # NOSONAR: loopback-only dev server unless TLS certs are configured
    except KeyboardInterrupt:
        print("\nServer stopped.")
        server.server_close()


if __name__ == "__main__":
    main()
