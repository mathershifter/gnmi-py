Models
======

Get request options
-------------------

``Session.get`` and ``AsyncSession.get`` accept three options for shaping a
Get request beyond its paths, prefix, and data type:

* ``encoding`` selects the requested response encoding. It defaults to
  ``Encoding.JSON`` and accepts an ``Encoding`` value, its name as a string
  (for example, ``"json-ietf"``), or the corresponding integer enum value.
  Available encodings are ``JSON``, ``JSON_IETF``, ``BYTES``, ``PROTO``, and
  ``ASCII``. A target may support only some encodings; inspect
  ``session.capabilities().supported_encodings`` to see what it advertises.
* ``models`` is a list of ``ModelData`` values identifying schema models sent
  in the request's ``use_models`` field. Each value contains a ``name``,
  ``organization``, and ``version``; the list defaults to empty.
  To see which models a target advertises, inspect
  ``session.capabilities().supported_models``.
* ``extensions`` is a list of ``gnmi.protos.gnmi_ext_pb2.Extension`` protobuf
  messages passed in the Get request's extension field. It defaults to an
  empty list; populate it only when using an extension understood by the
  target.

For example, using the reusable synchronous session API:

.. code-block:: python

   from gnmi import Session
   from gnmi.models import Encoding, ModelData

   models = [
       ModelData(
           name="MODEL_NAME",
           organization="ORGANIZATION",
           version="VERSION",
       )
   ]

   with Session("router.example:9339", insecure=True) as session:
       response = session.get(
           ["/interfaces"],
           encoding=Encoding.JSON_IETF,
           models=models,
       )

The top-level ``gnmi.api.get`` and ``gnmi.api.aget`` convenience helpers also
accept ``encoding``, but do not expose ``models`` or ``extensions``. Use
``Session.get`` or ``AsyncSession.get`` when those fields are needed.

Get response decoding
---------------------

``GetResponse.decode`` preserves the response's notifications in
``GetResponse.notifications`` and its extension messages in
``GetResponse.extension``. Each decoded ``Notification`` retains its
``atomic`` flag; when true, apply that notification's updates and deletes as
one unit.

The legacy ``GetResponse.error`` field is also decoded when present, but the
``Error`` model is deprecated in favor of the gRPC status returned with the
RPC. Decoding a populated field constructs the deprecated ``Error`` model and
normally emits a ``DeprecationWarning``; with ``GNMIP_NO_DEPRECATED`` enabled,
it raises ``GnmiDeprecationError`` instead. Normal RPC failures are raised as
gRPC errors by ``Session.get`` and ``AsyncSession.get``.

Other response models retain the metadata carried by their protobufs:

* ``SetResponse`` preserves its optional ``message`` and extensions.
* ``SubscribeResponse`` exposes exactly one of ``update``, ``sync_response``,
  or ``error``; the other two fields are ``None``. Extensions are preserved,
  and an explicitly selected ``sync_response=False`` remains distinguishable
  from an unset response variant. The top-level ``subscribe`` and ``asubscribe``
  helpers yield notifications and skip other variants; use
  ``Session.subscribe`` or ``AsyncSession.subscribe`` to inspect sync and
  in-band error responses.
* ``UpdateResult`` preserves its timestamp and optional error message.
* ``CapabilityResponse`` preserves extensions.

The legacy error fields use the deprecated ``Error`` model and follow the same
warning behavior described above.

Decimal values
--------------

The deprecated ``Decimal64`` model and ``Value`` protobuf encoding preserve a
finite decimal's coefficient, nonzero sign, and scale. Conversion does not
pass through a binary float, so values retain their exact representation
within the gNMI ``Decimal64`` integer limits. ``Value.to_json()`` still
converts ``Decimal`` values to ``float`` for JSON output.

Positive ``Decimal`` exponents are normalized into the coefficient because
the protobuf precision field is unsigned; the numeric value remains exact,
but exponent notation is not retained.

Model types
-----------

.. automodule:: gnmi.models
    :inherited-members:
