"""The shared photo storage: local folder, and R2 with a fake client.

The R2 backend has never talked to a real bucket.
"""

import io

import pytest

from lguitou_api.storage import LocalStorage, R2Storage, image_key, storage_from_env

KEY = image_key(7, "ab" + "0" * 62, "jpg")


class ClientError(Exception):
    """The shape of botocore.exceptions.ClientError."""

    def __init__(self, code):
        super().__init__(f"https://account-secret.example/{code}")
        self.response = {"Error": {"Code": code}}


class FakeClient:
    def __init__(self):
        self.objects: dict[tuple[str, str], bytes] = {}
        self.types: dict[str, str] = {}
        self.error: Exception | None = None

    def _check(self, bucket, key, *, must_exist):
        if self.error:
            raise self.error
        if must_exist and (bucket, key) not in self.objects:
            raise ClientError("NoSuchKey")

    def put_object(self, *, Bucket, Key, Body, ContentType):
        self._check(Bucket, Key, must_exist=False)
        self.objects[Bucket, Key] = Body
        self.types[Key] = ContentType

    def get_object(self, *, Bucket, Key):
        self._check(Bucket, Key, must_exist=True)
        return {"Body": io.BytesIO(self.objects[Bucket, Key])}

    def head_object(self, *, Bucket, Key):
        self._check(Bucket, Key, must_exist=False)
        if (Bucket, Key) not in self.objects:
            raise ClientError("404")

    def delete_object(self, *, Bucket, Key):
        self._check(Bucket, Key, must_exist=False)
        self.objects.pop((Bucket, Key), None)


@pytest.fixture(params=["local", "r2"])
def storage(request, tmp_path):
    if request.param == "local":
        return LocalStorage(tmp_path)
    return R2Storage(FakeClient(), "bucket-test")


def test_both_backends_behave_the_same(storage):
    assert not storage.exists(KEY)
    with pytest.raises(FileNotFoundError):
        storage.get(KEY)
    storage.delete(KEY)

    storage.put(KEY, b"synthetic")

    assert storage.exists(KEY) and storage.get(KEY) == b"synthetic"
    storage.delete(KEY)
    assert not storage.exists(KEY)


@pytest.mark.parametrize("operation", ["get", "exists", "delete", "put"])
@pytest.mark.parametrize("bad", ["../secret", "7/ab/../../x.jpg", "", KEY + "/.."])
def test_both_backends_refuse_other_keys(storage, operation, bad):
    arguments = (bad, b"x") if operation == "put" else (bad,)

    with pytest.raises(ValueError):
        getattr(storage, operation)(*arguments)


@pytest.mark.parametrize("operation", ["get", "exists", "delete", "put"])
def test_a_bucket_failure_is_an_os_error_without_the_address(operation):
    client = FakeClient()
    client.error = ClientError("AccessDenied")
    arguments = (KEY, b"x") if operation == "put" else (KEY,)

    with pytest.raises(OSError) as raised:
        getattr(R2Storage(client, "bucket-test"), operation)(*arguments)

    assert not isinstance(raised.value, FileNotFoundError)
    assert "account-secret" not in str(raised.value)


def test_the_content_type_follows_the_file_name():
    client = FakeClient()

    R2Storage(client, "bucket-test").put(KEY, b"x")

    assert client.types == {KEY: "image/jpeg"}


@pytest.mark.parametrize("value", [{}, {"IMAGE_STORAGE": ""}, {"IMAGE_STORAGE": " Local "}])
def test_local_is_the_default(tmp_path, value):
    chosen = storage_from_env(tmp_path, value)

    assert isinstance(chosen, LocalStorage) and chosen.root == tmp_path


def test_r2_without_its_settings_is_refused(tmp_path):
    with pytest.raises(ValueError, match="R2_SECRET_ACCESS_KEY"):
        storage_from_env(tmp_path, {"IMAGE_STORAGE": "r2", "R2_BUCKET": "b"})


def test_an_unknown_storage_is_refused(tmp_path):
    with pytest.raises(ValueError, match="IMAGE_STORAGE"):
        storage_from_env(tmp_path, {"IMAGE_STORAGE": "s3"})
