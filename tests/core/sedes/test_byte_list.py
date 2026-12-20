import pytest

from ssz.exceptions import (
    DeserializationError,
    SerializationError,
)
from ssz.sedes import (
    ByteList,
)


def test_byte_list_max_length_errors_and_sedes_id():
    sedes = ByteList(4)
    assert sedes.get_sedes_id() == "ByteList4"
    with pytest.raises(SerializationError, match="ByteList4"):
        sedes.serialize(b"12345")
    with pytest.raises(DeserializationError, match="ByteList4"):
        sedes.deserialize(b"12345")
