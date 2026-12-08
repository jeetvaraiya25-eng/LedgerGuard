"""Normalize PostgreSQL URLs without logging credentials."""

from urllib.parse import parse_qsl, unquote

from sqlalchemy.engine import URL

class DatabaseURLError(ValueError):
    """The configured database URL cannot be used safely.

    The message is a fixed explanation. It never includes the URL, user, or password.
    """

    def __init__(self, message: str = "DATABASE_URL is invalid.") -> None:
        super().__init__(message)

    def __repr__(self) -> str:
        return f"DatabaseURLError({self.args[0]!r})" if self.args else "DatabaseURLError()"


_POSTGRES_SCHEMES = {"postgresql", "postgres", "postgresql+psycopg", "postgres+psycopg"}
_WEAK_SSL_MODES = {"", "disable", "allow", "prefer"}


def sqlalchemy_database_url(raw_url: str) -> URL:
    """Return a psycopg URL with an encrypted connection required.

    Passwords are unquoted and handed to SQLAlchemy, which encodes them again.
    Existing query parameters are kept. A missing or weaker sslmode becomes
    ``require``. ``verify-ca`` and ``verify-full`` are preserved.
    """
    raw = raw_url.strip()
    if "://" not in raw:
        raise DatabaseURLError("DATABASE_URL must include a scheme.")
    scheme, remainder = raw.split("://", 1)
    if scheme.lower() not in _POSTGRES_SCHEMES:
        raise DatabaseURLError("DATABASE_URL must use PostgreSQL.")
    if "@" not in remainder:
        raise DatabaseURLError("DATABASE_URL must include a host.")

    userinfo, hostpart = remainder.rsplit("@", 1)
    if ":" not in userinfo:
        raise DatabaseURLError("DATABASE_URL must include a user and password.")
    username, password = userinfo.split(":", 1)
    query = ""
    if "?" in hostpart:
        hostpart, query = hostpart.split("?", 1)
    if "/" not in hostpart:
        raise DatabaseURLError("DATABASE_URL must include a database name.")
    hostport, database = hostpart.split("/", 1)
    database = unquote(database.strip())
    if not database:
        raise DatabaseURLError("DATABASE_URL must include a database name.")
    host, port = _split_host_port(hostport)

    params = dict(parse_qsl(query, keep_blank_values=True))
    sslmode = params.get("sslmode", "")
    if sslmode not in {"require", "verify-ca", "verify-full"}:
        if sslmode not in _WEAK_SSL_MODES and sslmode not in {"require", "verify-ca", "verify-full"}:
            raise DatabaseURLError("DATABASE_URL uses an unknown sslmode.")
        params["sslmode"] = "require"

    try:
        return URL.create(
            drivername="postgresql+psycopg",
            username=unquote(username),
            password=unquote(password),
            host=host,
            port=port,
            database=database,
            query=params,
        )
    except Exception:
        raise DatabaseURLError("DATABASE_URL could not be normalized.") from None


def _split_host_port(hostport: str) -> tuple[str, int]:
    if hostport.startswith("["):
        if "]" not in hostport:
            raise DatabaseURLError("DATABASE_URL has an invalid host.")
        host, _, port_text = hostport[1:].partition("]")
        if port_text.startswith(":"):
            return host, _port(port_text[1:])
        if port_text:
            raise DatabaseURLError("DATABASE_URL has an invalid host.")
        return host, 5432
    if hostport.count(":") > 1:
        raise DatabaseURLError("DATABASE_URL has an invalid host.")
    if ":" not in hostport:
        return hostport, 5432
    host, port_text = hostport.rsplit(":", 1)
    if not host:
        raise DatabaseURLError("DATABASE_URL has an invalid host.")
    return host, _port(port_text)


def _port(value: str) -> int:
    try:
        port = int(value)
    except ValueError:
        raise DatabaseURLError("DATABASE_URL has an invalid port.") from None
    if port < 1 or port > 65535:
        raise DatabaseURLError("DATABASE_URL has an invalid port.")
    return port
