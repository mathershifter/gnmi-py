# Quality exceptions

## Generated protobuf coverage

- **Check and scope:** CI measures `gnmi` with pytest-cov and enforces at least 90% line coverage. `.coveragerc` omits only generated protobuf and gRPC modules matching `gnmi/protos/*_pb2.py` and `gnmi/protos/*_pb2_grpc.py`; application modules are all included.
- **Why the generated files are omitted:** They contain code emitted by protoc, including descriptor setup branches that do not run with the active protobuf runtime and RPC stubs for unused services. Line coverage of those generated implementation details does not measure the maintained client logic.
- **Risk and compensating checks:** The raw full-package report, with generated files included, measured 89.16% on Python 3.12 (330 passed, 3 skipped). All 223 uncovered statements are in generated files. RPC, message encoding, and decoding behavior is exercised through the client tests and an in-process gNMI server. No application code is excluded.
- **Owner and review condition:** Project maintainer. Reassess the omission if generated modules gain maintained handwritten code or if the project adopts coverage tooling that can measure generated outputs meaningfully.

## Descriptor field defaults and Ruff RUF009

- **Check and scope:** `RUF009` is suppressed inline on descriptor-valued dataclass fields in `gnmi/models/get.py`, `gnmi/models/notification.py`, `gnmi/models/set.py`, `gnmi/models/subscription.py`, `gnmi/models/subscription_list.py`, `gnmi/models/update.py`, `gnmi/models/update_result.py`, `gnmi/models/value.py`, and `tests/test_descriptor.py`.
- **Why the suppression is required:** These instances must be created in the class body so Python calls their `__set_name__` hooks. Replacing them with `dataclasses.field(default_factory=...)` would stop the descriptors from binding to their field names and break assignment coercion.
- **Risk and compensating checks:** The lint rule cannot distinguish these intentional descriptors from mutable dataclass defaults. Descriptor and model tests verify conversion and round-trip behavior; other RUF009 findings remain enabled.
- **Owner and removal condition:** Project maintainer. Remove the suppressions if descriptor-backed fields are replaced by standard dataclass fields or if Ruff gains a descriptor-aware alternative.

## Accepted Decimal64 value-domain exception (Ruff TRY004)

- **Status and scope:** This is an accepted, narrow `TRY004` suppression on the `ValueError` raised for non-finite values in `Decimal64.exponent` in `gnmi/models/value.py`; it is not an open quality gap.
- **Why it is appropriate:** A non-finite `Decimal` has a special, non-integer exponent. `ValueError` describes a valid input value that `Decimal64` cannot represent.
- **Risk and compensating checks:** Ruff cannot infer this value-domain constraint from the exponent check. Decimal value tests cover NaN and infinity for `digits`, `precision`, and `exponent`.
- **Owner and review condition:** Project maintainer. Keep the suppression while non-finite values remain outside the `Decimal64` contract; reconsider it if Ruff recognizes this distinction or the contract changes.
