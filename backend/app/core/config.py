"""Configuración de la aplicación.

Se lee de las variables de entorno y, si existe, del archivo `.env` de la raíz
del proyecto: el mismo que usa Docker Compose para crear la base de datos.
`.env` está fuera de Git; `.env.example` documenta las variables.
"""

import base64
import binascii
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,      # Un error de configuración no enseña las contraseñas.
    )

    postgres_user: str
    postgres_password: SecretStr
    postgres_db: str
    postgres_test_db: str
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    # Solo para las pruebas de punta a punta (T34): la API y el trabajador trabajan
    # sobre la base de datos de tests, la que las pruebas borran y vuelven a crear.
    # Lo pone scripts/e2e_backend.py; nunca en .env.
    use_test_database: bool = False

    # D15: archivos originales de cada carga, en {empresa}/{carga}/. Por defecto en
    # el disco, en storage/ (fuera de Git). Con STORAGE_BACKEND=s3, en un bucket
    # compatible con S3 (tarea E10): la API y los trabajadores pueden estar en
    # máquinas distintas.
    storage_backend: Literal["local", "s3"] = "local"
    storage_dir: Path = ROOT_DIR / "storage"
    s3_endpoint_url: str | None = None      # Vacío: AWS S3. En local: http://localhost:8333.
    s3_bucket: str = "insightflow"
    s3_access_key: str | None = None
    s3_secret_key: SecretStr | None = None
    s3_region: str = "us-east-1"

    # Copias de seguridad (D65), con scripts/backup.py. PG_TOOLS: de dónde salen pg_dump y
    # pg_restore; "docker", del contenedor db de docker-compose; "local", del PATH.
    backup_dir: Path = ROOT_DIR / "backups"
    pg_tools: Literal["docker", "local"] = "docker"

    # Usuario de desarrollo (D33): lo crea scripts/seed_dev.py con esta contraseña,
    # para entrar en la aplicación en local. La contraseña va solo en .env.
    dev_user_email: str = "dev@insightflow.local"
    dev_user_password: SecretStr | None = None

    # La cookie de sesión solo viaja por HTTPS (T33). Obligatorio al desplegar con HTTPS;
    # en local, sin HTTPS, tiene que ser false o el navegador no la enviaría.
    cookie_secure: bool = False

    # Intentos de login fallidos por dirección IP cada 15 minutos (T40), en cada proceso
    # de la API. Detrás de un proxy, uvicorn necesita saber de cuál fiarse
    # (--forwarded-allow-ips) o todos los usuarios parecerán la misma dirección.
    login_max_failures_per_ip: int = Field(30, ge=1)

    # Cuenta compartida de una demo pública (D66): solo consulta, aunque su rol permita más.
    shared_account_email: str | None = None

    # Clave con la que se cifran los secretos de la verificación en dos pasos (D95). Sin ella
    # no se ofrece. Si se pierde o se cambia, quien la tenía activada solo puede entrar con un
    # código de recuperación.
    two_factor_key: SecretStr | None = None

    # Clave con la que se cifran las claves de las tiendas conectadas (D141). Sin ella no se
    # ofrecen las conexiones. Si se pierde o se cambia, hay que volver a conectarlas.
    connections_key: SecretStr | None = None

    # Registro abierto (D94): que cualquiera se cree una cuenta de prueba desde la web. Necesita
    # el correo configurado. Y cuántas se pueden pedir por hora desde una dirección IP, en cada
    # proceso de la API (como LOGIN_MAX_FAILURES_PER_IP).
    signup_enabled: bool = False
    signup_max_per_ip: int = Field(10, ge=1)

    # Dirección de la web, para los enlaces de los correos (D59).
    app_url: str = "http://localhost:5173"

    # Correo (D59). Con SMTP_HOST, por ese servidor. Con MAIL_DIR, cada correo se
    # escribe en un archivo (desarrollo y pruebas). Sin ninguna, no se envía nada.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_security: Literal["starttls", "ssl", "none"] = "starttls"
    smtp_user: str | None = None
    smtp_password: SecretStr | None = None
    mail_from: str | None = None            # Remitente, como InsightFlow <no-reply@…>.
    mail_dir: Path | None = None

    # A quién se avisa por correo cuando la API o el trabajador fallan (D148). Sin ella, a nadie.
    errors_to: str | None = None

    # Registros (tarea E1): "json" al desplegar, "text" para leerlos en desarrollo.
    log_level: str = "INFO"
    log_format: Literal["json", "text"] = "text"

    # Hilos para atender peticiones en cada proceso de la API (tarea E8). Más
    # procesos: uvicorn --workers N.
    api_threads: int = Field(40, ge=1)

    # Conexiones a PostgreSQL por proceso (tarea E9): como mucho
    # DB_POOL_SIZE + DB_MAX_OVERFLOW. DB_PGBOUNCER: la aplicación va detrás de
    # PgBouncer en modo transacción.
    db_pool_size: int = Field(5, ge=1)
    db_max_overflow: int = Field(10, ge=0)
    db_pool_timeout: float = Field(30, gt=0)
    db_pgbouncer: bool = False

    # D25: cuotas de importación por empresa (tarea E6).
    import_max_processing_per_company: int = Field(2, ge=1)
    import_max_unfinished_per_company: int = Field(10, ge=1)

    @model_validator(mode="after")
    def _test_database_is_separate(self) -> "Settings":
        if self.postgres_test_db == self.postgres_db:
            raise ValueError(
                "POSTGRES_TEST_DB tiene que ser distinta de POSTGRES_DB: "
                "los tests borran y crean tablas")
        return self

    @model_validator(mode="after")
    def _mail_is_complete(self) -> "Settings":
        # Mejor no arrancar que descubrirlo cuando alguien necesita el correo.
        if self.smtp_host:
            if not self.mail_from:
                raise ValueError("con SMTP_HOST hace falta MAIL_FROM, el remitente de los correos")
            if self.smtp_user and not self.smtp_password:
                raise ValueError("con SMTP_USER hace falta SMTP_PASSWORD")
            if self.smtp_user and self.smtp_security == "none":
                raise ValueError("SMTP_SECURITY=none enviaría la contraseña del correo sin cifrar")
        if self.errors_to and not (self.smtp_host or self.mail_dir):
            raise ValueError("con ERRORS_TO hace falta el correo (SMTP_HOST y MAIL_FROM, o MAIL_DIR para probar)")
        if self.signup_enabled and not (self.smtp_host or self.mail_dir):
            raise ValueError("con SIGNUP_ENABLED=true hace falta el correo (SMTP_HOST y MAIL_FROM, o "
                             "MAIL_DIR para probar): cada cuenta se confirma con un enlace que llega por él")
        return self

    @model_validator(mode="after")
    def _encryption_keys_are_valid(self) -> "Settings":
        for name in ("two_factor_key", "connections_key"):
            if (key := getattr(self, name)) is None:
                continue
            text = key.get_secret_value().strip()
            if not text:                    # «TWO_FACTOR_KEY=» es no tenerla.
                setattr(self, name, None)
                continue
            try:
                valid = len(base64.b64decode(text, altchars=b"-_", validate=True)) == 32
            except (binascii.Error, ValueError):
                valid = False
            if not valid:
                raise ValueError(f"{name.upper()} no es una clave válida: genérala con la orden que "
                                 "hay en .env.example")
        return self

    def _url(self, database: str) -> URL:
        # URL.create escapa los caracteres especiales de la contraseña.
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=database,
        )

    @property
    def database_url(self) -> URL:
        """La base de datos con la que trabaja la aplicación."""
        return self._url(self.postgres_test_db if self.use_test_database else self.postgres_db)

    @property
    def test_database_url(self) -> URL:
        return self._url(self.postgres_test_db)


@lru_cache
def get_settings() -> Settings:
    return Settings()
