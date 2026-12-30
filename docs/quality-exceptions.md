# Quality exceptions

## Generated protobuf coverage

- **Check and scope:** CI measures `gnmi` with pytest-cov and enforces at least 90% line coverage. `.coveragerc` omits only generated protobuf and gRPC modules matching `gnmi/protos/*_pb2.py` and `gnmi/protos/*_pb2_grpc.py`; application modules are all included.
- **Why the generated files are omitted:** They contain code emitted by protoc, including descriptor setup branches that do not run with the active protobuf runtime and RPC stubs for unused services. Line coverage of those generated implementation details does not measure the maintained client logic.
- **Risk and compensating checks:** The raw full-package report, with generated files included, measured 89.14% on Python 3.12 (334 passed, 3 skipped). Of 225 uncovered statements, 223 are in generated files; application modules have two defensive branches that are unreachable with valid inputs. RPC, message encoding, and decoding behavior is exercised through the client tests and an in-process gNMI server. No application code is excluded.
- **Owner and review condition:** Project maintainer. Reassess the omission if generated modules gain maintained handwritten code or if the project adopts coverage tooling that can measure generated outputs meaningfully.

## Descriptor field defaults and Ruff RUF009

- **Check and scope:** `RUF009` is suppressed inline on descriptor-valued dataclass fields in `gnmi/models/get.py`, `gnmi/models/notification.py`, `gnmi/models/set.py`, `gnmi/models/subscription.py`, `gnmi/models/subscription_list.py`, `gnmi/models/update.py`, `gnmi/models/update_result.py`, `gnmi/models/value.py`, and `tests/test_descriptor.py`.
- **Why the suppression is required:** These instances must be created in the class body so Python calls their `__set_name__` hooks. Replacing them with `dataclasses.field(default_factory=...)` would stop the descriptors from binding to their field names and break assignment coercion.
- **Risk and compensating checks:** The lint rule cannot distinguish these intentional descriptors from mutable dataclass defaults. Descriptor and model tests verify conversion and round-trip behavior; other RUF009 findings remain enabled.
- **Owner and removal condition:** Project maintainer. Remove the suppressions if descriptor-backed fields are replaced by standard dataclass fields or if Ruff gains a descriptor-aware alternative.

## Decimal64 value error and Ruff TRY004

- **Check and scope:** `TRY004` is suppressed only on `Decimal64.exponent` in `gnmi/models/value.py`.
- **Why the suppression is required:** A non-finite Decimal has an unsupported exponent value; `ValueError` describes that invalid value. It is not an input type error.
- **Risk and compensating checks:** Ruff cannot infer the distinction from the `Decimal` exponent check. Decimal value tests and the full test suite cover the supported conversion behavior.
- **Owner and removal condition:** Project maintainer. Remove the suppression if the validation is expressed in a way Ruff recognizes or the exception contract changes.
