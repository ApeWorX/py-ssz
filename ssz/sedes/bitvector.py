from collections.abc import (
    Sequence,
)
from typing import (
    Any,
)

from eth_typing import (
    Hash32,
)
from eth_utils import (
    to_tuple,
)

from ssz.exceptions import (
    DeserializationError,
    SerializationError,
)
from ssz.sedes.basic import (
    BitfieldCompositeSedes,
)
from ssz.typing import (
    CacheObj,
)
from ssz.utils import (
    get_serialized_bytearray,
    merkleize,
    merkleize_with_cache,
    pack_bits,
)

BytesOrByteArray = bytes | bytearray


class Bitvector(BitfieldCompositeSedes[BytesOrByteArray, bytes]):
    def __init__(self, bit_count: int) -> None:
        if bit_count < 1:
            raise ValueError(
                f"Bitvector must have a size of 1 or greater, got {bit_count}"
            )
        self.bit_count = bit_count

    #
    # Size
    #
    is_fixed_sized = True

    def get_fixed_size(self):
        return (self.bit_count + 7) // 8

    #
    # Serialization
    #
    def serialize(self, value: Sequence[bool]) -> bytes:
        if len(value) != self.bit_count:
            raise SerializationError(
                f"Cannot serialize length {len(value)} bit array as "
                f"Bitvector[{self.bit_count}]"
            )
        return bytes(get_serialized_bytearray(value, self.bit_count, extra_byte=False))

    #
    # Deserialization
    #
    @to_tuple
    def deserialize(self, data: bytes) -> bytes:
        if len(data) > (self.bit_count + 7) // 8:
            raise DeserializationError(
                f"Cannot deserialize length {len(data)} bytes data as "
                f"Bitvector[{self.bit_count}]"
            )

        # The bits above `bit_count` in the last byte are padding and must be zero.
        padding_bit_count = -self.bit_count % 8
        last_byte = data[(self.bit_count - 1) // 8]
        if padding_bit_count and last_byte >> (8 - padding_bit_count):
            raise DeserializationError(
                f"Cannot deserialize bytes data as Bitvector[{self.bit_count}] "
                f"as padding bits are set [{last_byte}]"
            )

        for bit_index in range(self.bit_count):
            yield bool((data[bit_index // 8] >> bit_index % 8) % 2)

    #
    # Tree hashing
    #
    def get_hash_tree_root(self, value: Sequence[bool]) -> bytes:
        return merkleize(pack_bits(value), limit=self.chunk_count)

    def get_hash_tree_root_and_leaves(
        self, value: Sequence[bool], cache: CacheObj
    ) -> tuple[Hash32, CacheObj]:
        return merkleize_with_cache(
            pack_bits(value), cache=cache, limit=self.chunk_count
        )

    @property
    def chunk_count(self) -> int:
        return (self.bit_count + 255) // 256

    def get_sedes_id(self) -> str:
        return f"{self.__class__.__name__}{self.bit_count}"

    #
    # Equality and hashing
    #
    def __hash__(self) -> int:
        return hash((hash(Bitvector), hash(self.bit_count)))

    def __eq__(self, other: Any) -> bool:
        return isinstance(other, Bitvector) and other.bit_count == self.bit_count
