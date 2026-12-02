import itertools

import pytest
from eth_utils import (
    decode_hex,
    encode_hex,
)

import ssz
from ssz.exceptions import (
    DeserializationError,
)
from ssz.hashable_list import (
    HashableList,
)
from ssz.hashable_vector import (
    HashableVector,
)
from ssz.sedes import (
    Bitlist,
    Bitvector,
    ByteList,
    ByteVector,
    Container,
    List,
    UInt,
    Vector,
    bytes32,
    uint8,
    uint256,
)


@pytest.mark.parametrize(
    ("value", "serialized"),
    (
        ((), "0x"),
        ((0xAA,), "0xaa"),
        ((0xAA, 0xBB, 0xCC), "0xaabbcc"),
        ((0xAA,) * 256, "0x" + "aa" * 256),
        pytest.param(
            (0xAA,) * (256**2 - 1),
            "0x" + "aa" * (256**2 - 1),
            id="large_list",  # Add explicit, shorter test ID
        ),
    ),
)
def test_list(value, serialized):
    sedes = List(uint8, 2**32)
    assert encode_hex(ssz.encode(value, sedes)) == serialized
    decoded = ssz.decode(decode_hex(serialized), sedes)
    assert isinstance(decoded, HashableList)
    assert tuple(decoded) == value
    assert decoded.sedes == sedes


def test_invalid_serialized_list():
    # ensure that an improperly read offset (not enough bytes) does not
    # incorrectly register as an empty list due to mis-interpreting the failed
    # stream read as the stream having been empty.
    data = decode_hex("0x0001")
    sedes = List(List(uint8, 2**32), 2**32)
    with pytest.raises(DeserializationError):
        ssz.decode(data, sedes=sedes)


@pytest.mark.parametrize(
    ("value", "serialized"), (((0xAA,), "0xaa"), ((0xAA, 0xBB, 0xCC), "0xaabbcc"))
)
def test_tuple_of_static_sized_entries(value, serialized):
    sedes = Vector(uint8, len(value))
    assert encode_hex(ssz.encode(value, sedes)) == serialized
    decoded = ssz.decode(decode_hex(serialized), sedes)
    assert isinstance(decoded, HashableVector)
    assert tuple(decoded) == value
    assert decoded.sedes == sedes


@pytest.mark.parametrize(
    ("value", "serialized"),
    (
        (((),), "0x04000000"),
        (((0xAA,),), "0x04000000aa"),
        (((0xAA, 0xBB, 0xCC),), "0x04000000aabbcc"),
        (((), (), ()), "0x0c0000000c0000000c000000"),
        (
            ((0xAA,), (0xBB, 0xCC), (0xDD, 0xEE, 0xFF)),
            "0x0c0000000d0000000f000000aabbccddeeff",
        ),
    ),
)
def test_list_of_dynamic_sized_entries(value, serialized):
    sedes = Vector(List(uint8, 2**32), len(value))
    assert encode_hex(ssz.encode(value, sedes)) == serialized
    decoded = ssz.decode(decode_hex(serialized), sedes)
    assert isinstance(decoded, HashableVector)
    assert tuple(tuple(element) for element in decoded) == value
    assert decoded.sedes == sedes


@pytest.mark.parametrize(
    ("value", "serialized"), (((0xAA,), "0xaa"), ((0xAA, 0xBB, 0xCC), "0xaabbcc"))
)
def test_container_of_static_sized_fields(value, serialized):
    sedes = Container(tuple(itertools.repeat(uint8, len(value))))

    assert encode_hex(ssz.encode(value, sedes)) == serialized
    assert ssz.decode(decode_hex(serialized), sedes) == value


@pytest.mark.parametrize(
    ("fields", "value", "serialized"),
    (
        ((List(uint8, 2**32),), ((),), "0x04000000"),
        ((List(uint8, 2**32),), ((0xAA, 0xBB),), "0x04000000aabb"),
        (
            (uint8, List(uint8, 2**32)),
            (0xAA, (0xBB, 0xCC)),
            "0xaa05000000bbcc",
        ),
        (
            (List(uint8, 2**32), uint8),
            ((0xAA, 0xBB), 0xCC),
            "0x05000000ccaabb",
        ),
        (
            (List(uint8, 2**32), List(uint8, 2**32)),
            ((0xAA, 0xBB), (0xCC, 0xDD)),
            "0x080000000a000000aabbccdd",
        ),
    ),
)
def test_container_of_dynamic_sized_fields(fields, value, serialized):
    sedes = Container(fields)

    assert encode_hex(ssz.encode(value, sedes)) == serialized
    decoded = ssz.decode(decode_hex(serialized), sedes)
    pure_decoded = tuple(
        tuple(element) if isinstance(element, HashableList) else element
        for element in decoded
    )
    assert pure_decoded == value


@pytest.mark.parametrize(
    ("sedes", "id"),
    (
        (List(uint8, 2), "List(UInt8,2)"),
        (Vector(uint8, 2), "Vector(UInt8,2)"),
        (Container((uint8, bytes32)), "UInt8,ByteVector32"),
        (Container((uint8, List(uint8, 2))), "UInt8,List(UInt8,2)"),
        (
            Vector(Container((uint8, List(uint8, 2))), 2),
            "Vector(UInt8,List(UInt8,2),2)",
        ),
    ),
)
def test_get_sedes_id(sedes, id):
    assert sedes.get_sedes_id() == id


@pytest.mark.parametrize(
    ("sedes1", "sedes2"),
    (
        (List(uint8, 2), List(uint8, 2)),
        (Vector(uint8, 2), Vector(uint8, 2)),
        (Container((uint8, List(uint8, 2))), Container((UInt(8), List(UInt(8), 2)))),
        (Container([uint8, uint8]), Container((uint8, uint8))),
    ),
)
def test_eq(sedes1, sedes2):
    assert sedes1 == sedes1
    assert sedes2 == sedes2
    assert sedes1 == sedes2
    assert hash(sedes1) == hash(sedes2)


@pytest.mark.parametrize(
    ("sedes1", "sedes2"),
    (
        (List(uint8, 2), List(uint8, 3)),
        (List(uint8, 2), List(uint256, 2)),
        (Vector(uint8, 2), Vector(uint8, 3)),
        (Vector(uint8, 2), Vector(uint256, 3)),
        (List(uint8, 2), Vector(uint8, 2)),
        (Container((uint8, List(uint8, 2))), Container((uint8, List(uint8, 3)))),
    ),
)
def test_neq(sedes1, sedes2):
    assert sedes1 != sedes2
    assert hash(sedes1) != hash(sedes2)


@pytest.mark.parametrize(
    ("sedes_type", "element_type", "length", "is_valid"),
    (
        (List, uint8, 0, True),
        (List, uint8, -1, False),
        (Vector, uint8, 1, True),
        (Vector, uint8, 0, False),
    ),
)
def test_homogeneous_sequence_length_boundary(
    sedes_type, element_type, length, is_valid
):
    if is_valid:
        sedes_type(element_type, length)
    else:
        with pytest.raises(ValueError):
            sedes_type(element_type, length)


@pytest.mark.parametrize(
    ("sedes_type", "length", "is_valid"),
    (
        (ByteList, 0, True),
        (ByteList, -1, False),
        (ByteVector, 1, True),
        (ByteVector, 0, False),
    ),
)
def test_byte_sequence_length_boundary(sedes_type, length, is_valid):
    if is_valid:
        sedes_type(length)
    else:
        with pytest.raises(ValueError):
            sedes_type(length)


@pytest.mark.parametrize(
    ("sedes_type", "length", "is_valid"),
    (
        (Bitlist, 0, True),
        (Bitlist, -1, False),
        (Bitvector, 1, True),
        (Bitvector, 0, False),
    ),
)
def test_bitfield_length_boundary(sedes_type, length, is_valid):
    if is_valid:
        sedes_type(length)
    else:
        with pytest.raises(ValueError):
            sedes_type(length)


@pytest.mark.parametrize(
    ("sedes", "serialized"),
    (
        # A first offset of zero points into the offset table of a list.
        (List(ByteList(4), 4), "0x00000000"),
        (List(ByteList(4), 4), "0x00000000deadbeef"),
        # A first offset past the end of the offset table of a vector.
        (Vector(ByteList(4), 2), "0x0c0000000c00000000000000"),
        # A first offset past the end of the fixed size part of a container.
        (Container((uint8, List(uint8, 4))), "0x016400000002"),
        (Container((uint8, List(uint8, 4))), "0x010000000002"),
        (Container((List(uint8, 4), List(uint8, 4))), "0x6c0000006d0000000102"),
    ),
)
def test_first_offset_must_follow_fixed_part(sedes, serialized):
    with pytest.raises(DeserializationError):
        ssz.decode(decode_hex(serialized), sedes=sedes)
