from app.config import BaseConfig


class TestConfig(BaseConfig):
    SQL_SERVER_HOST = "db-host"
    SQL_SERVER_PORT = 51433
    SQL_SERVER_DATABASE = "supermarket_test"
    SQL_SERVER_USERNAME = "test_user"
    SQL_SERVER_PASSWORD = "test_password"
    SQL_SERVER_DRIVER = "ODBC Driver 18 for SQL Server"


def test_odbc_connection_string_includes_trust_server_certificate_when_enabled():
    class TrustingConfig(TestConfig):
        SQL_SERVER_TRUST_SERVER_CERTIFICATE = True

    connection_string = TrustingConfig.build_odbc_connection_string()

    assert "TrustServerCertificate=yes" in connection_string
    assert "SERVER=tcp:db-host,51433" in connection_string


def test_odbc_connection_string_omits_trust_server_certificate_when_disabled():
    class StrictConfig(TestConfig):
        SQL_SERVER_TRUST_SERVER_CERTIFICATE = False

    connection_string = StrictConfig.build_odbc_connection_string()

    assert "TrustServerCertificate=" not in connection_string
    assert "SERVER=tcp:db-host,51433" in connection_string
