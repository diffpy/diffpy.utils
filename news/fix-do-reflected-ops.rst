**Added:**

* <news item>

**Changed:**

* <news item>

**Deprecated:**

* <news item>

**Removed:**

* <news item>

**Fixed:**

* Fixed ``DiffractionObject`` subtraction and division when the scalar is on the left-hand side, such as ``10 - my_do`` and ``2 / my_do``, which returned ``my_do - 10`` and ``my_do / 2``.
* Fixed ``DiffractionObject.dump`` to raise a ``ValueError`` that lists the allowed xtypes when the xtype is invalid, in place of an ``UnboundLocalError``.

**Security:**

* <news item>
