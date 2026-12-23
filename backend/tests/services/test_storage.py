"""Almacenamiento de los archivos originales: disco local o S3 (etapa E, tarea E10).

Los mismos tests se ejecutan contra los dos. El de S3 usa el servidor compatible
con S3 de docker-compose (SeaweedFS), en un bucket propio que se borra al
terminar: si no responde, fallan con un mensaje que lo explica.
"""

import uuid
from pathlib import Path

import pytest
from boto3.exceptions import RetriesExceededError
from botocore.exceptions import ClientError, EndpointConnectionError

from app.core.config import get_settings
from app.services.storage import (LocalStorage, S3Storage, StorageUnavailable, as_storage,
                                  s3_client)

pytestmark = pytest.mark.s3


@pytest.fixture(params=["local", "s3"])
def storage(request, tmp_path):
    if request.param == "local":
        return LocalStorage(tmp_path / "storage")
    client, bucket = request.getfixturevalue("s3_bucket")
    prefix = f"{uuid.uuid4().hex}/"         # Cada test, su propia «carpeta» del bucket.
    return _Prefixed(S3Storage(client, bucket), prefix)


class _Prefixed:
    """El almacenamiento S3 de la sesión, limitado a un prefijo por test."""

    def __init__(self, inner, prefix):
        self.inner, self.prefix = inner, prefix

    def __getattr__(self, name):
        method = getattr(self.inner, name)
        return lambda key, *args, **kwargs: method(self.prefix + key, *args, **kwargs)

    def keys(self, prefix):
        return [k.removeprefix(self.prefix) for k in self.inner.keys(self.prefix + prefix)]


@pytest.fixture
def source(tmp_path) -> Path:
    path = tmp_path / "ventas.csv"
    path.write_bytes(b"fecha;importe\n2025-01-02;10,50\n")
    return path


def test_a_saved_file_can_be_read_back(storage, source):
    storage.save("empresa/carga/original.csv", source)

    with storage.local_copy("empresa/carga/original.csv") as copy:
        assert copy.read_bytes() == source.read_bytes()
        assert copy.suffix == ".csv"


def test_keys_lists_what_is_under_a_prefix(storage, source):
    storage.save("empresa/carga-1/original.csv", source)
    storage.save("empresa/carga-2/original.xlsx", source)

    assert storage.keys("empresa/carga-1/") == ["empresa/carga-1/original.csv"]
    assert storage.keys("empresa/carga-3/") == []


def test_deleting_a_prefix_removes_only_that_batch(storage, source):
    storage.save("empresa/carga-1/original.csv", source)
    storage.save("empresa/carga-2/original.csv", source)

    storage.delete_prefix("empresa/carga-1/")
    storage.delete_prefix("empresa/no-existe/")        # No es un error.

    assert storage.keys("empresa/carga-1/") == []
    assert storage.keys("empresa/carga-2/") == ["empresa/carga-2/original.csv"]


def test_a_missing_file_cannot_be_read(storage):
    with pytest.raises(FileNotFoundError):
        with storage.local_copy("empresa/carga/original.csv"):
            pass


def test_where_says_where_a_batch_lives(tmp_path):
    assert LocalStorage(tmp_path).where("a/b/") == str(tmp_path / "a" / "b")
    assert S3Storage(None, "cubo").where("a/b/") == "s3://cubo/a/b/"


def test_a_path_means_local_disk(tmp_path):
    storage = as_storage(tmp_path)
    assert isinstance(storage, LocalStorage)
    assert as_storage(storage) is storage


def test_the_s3_server_refuses_wrong_credentials(s3_bucket):
    # Si el servidor no pidiera clave, los demás tests de S3 no probarían la autenticación.
    from pydantic import SecretStr

    _, bucket = s3_bucket
    wrong = get_settings().model_copy(update={"s3_secret_key": SecretStr("no-es-la-clave")})
    with pytest.raises(StorageUnavailable, match="InvalidAccessKeyId|SignatureDoesNotMatch|AccessDenied"):
        S3Storage(s3_client(wrong), bucket).keys("")


@pytest.mark.parametrize("error", [
    EndpointConnectionError(endpoint_url="http://s3.example"),
    RetriesExceededError(TimeoutError("a medias")),
    ClientError({"Error": {"Code": "503", "Message": "SlowDown"}}, "GetObject")])
def test_a_storage_that_does_not_respond_is_not_a_missing_file(error):
    class Down:
        def fail(self, *_, **__):
            raise error

        get_paginator = download_file = fail

    storage = S3Storage(Down(), "cubo")

    with pytest.raises(StorageUnavailable, match="no responde"):
        storage.keys("e/c/")
    with pytest.raises(StorageUnavailable, match="no responde"):
        with storage.local_copy("e/c/original.csv"):
            pass


def test_an_error_while_reading_the_copy_is_not_the_storage(storage, source):
    storage.save("e/c/original.csv", source)

    with pytest.raises(OSError, match="del que lee"):
        with storage.local_copy("e/c/original.csv"):
            raise OSError("del que lee")


def test_a_file_that_s3_refuses_to_delete_is_an_error():
    # S3 responde 200 y dice dentro qué claves no ha borrado: sin mirarlo, la carga constaría
    # como borrada con el archivo del cliente todavía en el bucket.
    class Refuses:
        def get_paginator(self, _):
            return self

        def paginate(self, **_):
            return [{"Contents": [{"Key": "e/c/original.csv"}, {"Key": "e/c/otro.csv"}]}]

        def delete_objects(self, **_):
            return {"Errors": [{"Key": "e/c/original.csv", "Code": "AccessDenied", "Message": "no"}]}

    with pytest.raises(OSError, match="1 archivo.*e/c/original.csv.*AccessDenied"):
        S3Storage(Refuses(), "cubo").delete_prefix("e/c/")
