# Quality exceptions

## Mypy baseline

- **Check and scope:** `uv run --locked --group dev --with mypy mypy .`; the check reports 45 errors across `gnmi/api.py`, `gnmi/cli.py`, `gnmi/decorator.py`, `gnmi/formatters/json.py`, `gnmi/models/{configuration,encoding,target,value}.py`, `docs/conf.py`, and `tests/{conftest,test_descriptor,test_env,test_models_value,test_target}.py`.
- **Why it cannot pass yet:** The findings combine incomplete annotations in existing model and CLI code, untyped optional dependencies, and tests that deliberately exercise invalid runtime inputs. Fixing them safely needs a separate typing pass across those modules.
- **Risk and compensating checks:** Static type errors may hide incompatible calls. Ruff lint and formatting, the full pytest suite, and independent code review remain enabled; mypy is not currently a CI gate.
- **Owner and removal condition:** Project maintainer. Triage errors by module and enable `mypy .` in CI when it passes without blanket suppressions.

## Coverage below 90 percent

- **Check and scope:** `uv run --locked --group test --all-extras pytest --cov=gnmi --cov-report=term-missing --cov-report=xml --cov-fail-under=84.01 tests/`; the latest local run measured 84.71% on Python 3.12 (275 passed, 3 skipped). The last recorded GitHub Actions run measured 84.14% (260 passed, 3 skipped). The threshold preserves the original 84.01% baseline while allowing observed environment variation.
- **Why it is below target:** The measured package includes generated protobuf and gRPC modules as well as application code. Several generated modules have no direct test coverage, and application branches remain uncovered in `gnmi/models/value.py`, `gnmi/models/set.py`, `gnmi/models/update_result.py`, and `gnmi/formatters/output.py`.
- **Risk and compensating checks:** The current threshold preserves the measured baseline and prevents regressions. Generated code is not excluded from the report. The test suite covers the client RPC and serialization behavior through an in-process gNMI server.
- **Owner and removal condition:** Project maintainer. Add tests for the named application branches and relevant generated serialization paths; raise the threshold as coverage increases and remove this exception at 90% total coverage.

## Descriptor field defaults and Ruff RUF009

- **Check and scope:** `RUF009` is suppressed inline on descriptor-valued dataclass fields in `gnmi/models/get.py`, `gnmi/models/notification.py`, `gnmi/models/set.py`, `gnmi/models/subscription.py`, `gnmi/models/subscription_list.py`, `gnmi/models/update.py`, `gnmi/models/update_result.py`, and `tests/test_descriptor.py`.
- **Why the suppression is required:** These instances must be created in the class body so Python calls their `__set_name__` hooks. Replacing them with `dataclasses.field(default_factory=...)` would stop the descriptors from binding to their field names and break assignment coercion.
- **Risk and compensating checks:** The lint rule cannot distinguish these intentional descriptors from mutable dataclass defaults. Descriptor and model tests verify conversion and round-trip behavior; other RUF009 findings remain enabled.
- **Owner and removal condition:** Project maintainer. Remove the suppressions if descriptor-backed fields are replaced by standard dataclass fields or if Ruff gains a descriptor-aware alternative.

## Decimal64 value error and Ruff TRY004

- **Check and scope:** `TRY004` is suppressed only on `Decimal64.exponent` in `gnmi/models/value.py`.
- **Why the suppression is required:** A non-finite Decimal has an unsupported exponent value; `ValueError` describes that invalid value. It is not an input type error.
- **Risk and compensating checks:** Ruff cannot infer the distinction from the `Decimal` exponent check. Decimal value tests and the full test suite cover the supported conversion behavior.
- **Owner and removal condition:** Project maintainer. Remove the suppression if the validation is expressed in a way Ruff recognizes or the exception contract changes.
