import datetime
import uuid
from ast import literal_eval
from copy import deepcopy
from numbers import Real
from pathlib import Path

import numpy as np

from diffpy.utils.parsers import load_data
from diffpy.utils.tools import get_package_info
from diffpy.utils.transforms import (
    d_to_q,
    d_to_tth,
    q_to_d,
    q_to_tth,
    tth_to_d,
    tth_to_q,
)
from diffpy.utils.validators import is_number

QQUANTITIES = ["q"]
ANGLEQUANTITIES = ["angle", "tth", "twotheta", "2theta"]
DQUANTITIES = ["d", "dspace"]
XQUANTITIES = ANGLEQUANTITIES + DQUANTITIES + QQUANTITIES
XUNITS = [
    "degrees",
    "radians",
    "rad",
    "deg",
    "inv_angs",
    "inv_nm",
    "nm-1",
    "A-1",
]

x_values_not_equal_emsg = (
    "The two objects have different values in x arrays "
    "(my_do.all_arrays[:, [1, 2, 3]]). "
    "Please ensure the x values of the two objects are identical by "
    "re-instantiating the DiffractionObject with the correct x value inputs."
)

invalid_add_type_emsg = (
    "You may only add a DiffractionObject with another DiffractionObject or "
    "a scalar value. "
    "Please rerun by adding another DiffractionObject instance or a "
    "scalar value. e.g., my_do_1 + my_do_2 or my_do + 10 or 10 + my_do"
)


def _xtype_wmsg(xtype):
    return (
        f"I don't know how to handle the xtype, '{xtype}'. "
        f"Please rerun specifying an xtype from {*XQUANTITIES, }"
    )


def _setter_wmsg(attribute):
    return (
        f"Direct modification of attribute '{attribute}' is not allowed. "
        f"Please use 'input_data' to modify '{attribute}'.",
    )


def _parse_metadata_value(key, text):
    """Restore the timestamp and literal values written by dump()."""
    try:
        if key == "creation_time":
            value = datetime.datetime.fromisoformat(text)
        else:
            value = literal_eval(text)
    except (SyntaxError, TypeError, ValueError):
        value = text
    return value


def _load_header(filepath):
    """Read object fields as text and keep user metadata separate."""
    fields = {}
    metadata = {}
    with Path(filepath).open(encoding="utf-8") as stream:
        for line in stream:
            columns = line.split(maxsplit=2)
            if len(columns) >= 2 and all(map(is_number, columns[:2])):
                break
            line = line.lstrip().removeprefix("#")
            key, separator, text = line.partition("=")
            key = key.strip()
            if not separator or not key:
                continue
            # dump() writes the four fields first. Repeated keys belong
            # to the user's metadata, even when the first value is empty.
            if (
                key in ("name", "wavelength", "xtype", "scat_quantity")
                and key not in fields
            ):
                fields[key] = text.strip()
            else:
                metadata[key] = _parse_metadata_value(key, text.strip())
    return fields, metadata


class DiffractionObject:
    """Class for storing and manipulating diffraction data.

    DiffractionObject stores data produced from X-ray, neutron,
    and electron scattering experiments. The object can transform
    between different scattering quantities such as q (scattering vector),
    2θ (two-theta angle), and d (interplanar spacing), and perform various
    operations like scaling, addition, subtraction, and comparison for equality
    between diffraction objects.

    Attributes
    ----------
    scat_quantity : str
        The type of scattering experiment (e.g., "x-ray", "neutron"). Default
        is an empty string "".
    wavelength : float
        The wavelength of the incoming beam, specified in angstroms (Å).
        Default is none.
    name: str
        The name or label for the scattering data. Default is an empty string
        "".
    qmin : float
        The minimum q value.
    qmax : float
        The maximum q value.
    tthmin : float
        The minimum two-theta value.
    tthmax : float
        The maximum two-theta value.
    dmin : float
        The minimum d-spacing value.
    dmax : float
        The maximum d-spacing value.
    """

    def __init__(
        self,
        xarray=None,
        yarray=None,
        xtype=None,
        wavelength=None,
        scat_quantity="",
        name="",
        metadata=None,
    ):
        """Initialize a DiffractionObject instance.

        Parameters
        ----------
        xarray : ``ndarray``, optional
            The independent variable array containing "q", "tth", or "d" values.
            Omit both arrays to read them later with ``load()``.
        yarray : ``ndarray``, optional
            The dependent variable array corresponding to intensity values.
        xtype : str, optional
            The type of the independent variable. Required when supplying
            arrays. Otherwise, ``load()`` can read it from the file header.
        wavelength : float, ``optional``, default is None.
            The wavelength of the incoming beam, specified in angstroms (Å)
        scat_quantity : str, ``optional``, default is an empty string "".
            The type of scattering experiment (e.g., "x-ray", "neutron").
        name : str, ``optional``, default is an empty string "".
            The name or label for the scattering data.
        metadata : dict, optional
            The additional metadata associated with the diffraction object.
            If omitted or None, a new empty dictionary is used.

        Examples
        --------
        Create a DiffractionObject for X-ray scattering data:
        >>> import numpy as np
        >>> from diffpy.utils.diffraction_objects import DiffractionObject
        ...
        >>> x = np.array([0.12, 0.24, 0.31, 0.4])  # independent variable (e.g., q)  # noqa: E501
        >>> y = np.array([10, 20, 40, 60])  # intensity values
        >>> metadata = {
        ...     "sample": "rock salt from the beach",
        ...     "composition": "NaCl",
        ...     "temperature": "300 K,",
        ...     "experimenters": "Phill, Sally"
        ... }
        >>> do = DiffractionObject(
        ...     xarray=x,
        ...     yarray=y,
        ...     xtype="q",
        ...     wavelength=1.54,
        ...     scat_quantity="x-ray",
        ...     name="beach_rock_salt_1",
        ...     metadata=metadata
        ... )
        >>> print(do.metadata)
        """

        if metadata is None:
            metadata = {}
        self._uuid = uuid.uuid4()
        self._input_data(
            xarray, yarray, xtype, wavelength, scat_quantity, name, metadata
        )

    def _input_data(
        self, xarray, yarray, xtype, wavelength, scat_quantity, name, metadata
    ):
        if xtype is not None and xtype not in XQUANTITIES:
            raise ValueError(_xtype_wmsg(xtype))
        if xarray is None and yarray is None:
            self._all_arrays = np.empty((0, 4))
        elif xarray is None or yarray is None or xtype is None:
            raise TypeError(
                "The diffraction data are incomplete. Please provide "
                "'xarray', 'yarray' and 'xtype' together or omit both "
                "arrays to use load()."
            )
        elif len(xarray) != len(yarray):
            raise ValueError(
                "'xarray' and 'yarray' are different lengths.  They must "
                "correspond to each other and have the same length. "
                "Please re-initialize 'DiffractionObject'"
                "with valid 'xarray' and 'yarray's"
            )
        else:
            self._set_arrays(xarray, yarray, xtype, wavelength)
        self.scat_quantity = scat_quantity
        self.wavelength = wavelength
        self.metadata = metadata
        self.name = name
        self._input_xtype = xtype
        self._set_min_max_xarray()

    def __eq__(self, other):
        if not isinstance(other, DiffractionObject):
            return NotImplemented
        self_attributes = [
            key for key in self.__dict__ if not key.startswith("_")
        ]
        other_attributes = [
            key for key in other.__dict__ if not key.startswith("_")
        ]
        if not sorted(self_attributes) == sorted(other_attributes):
            return False
        for key in self_attributes:
            value = getattr(self, key)
            other_value = getattr(other, key)
            if isinstance(value, float):
                if (
                    not (value is None and other_value is None)
                    and (value is None)
                    or (other_value is None)
                    or not np.isclose(value, other_value, rtol=1e-5)
                ):
                    return False
            elif isinstance(value, list) and all(
                isinstance(i, np.ndarray) for i in value
            ):
                if not all(
                    np.allclose(i, j, rtol=1e-5)
                    for i, j in zip(value, other_value)
                ):
                    return False
            else:
                if value != other_value:
                    return False
        return True

    def __add__(self, other):
        """Add a scalar value or another DiffractionObject to the yarray
        of the DiffractionObject.

        Parameters
        ----------
        other : DiffractionObject, int, or float
            The item to be added. If `other` is a scalar value, this value
            will be added to each element of the yarray of this
            DiffractionObject instance. If `other` is another DiffractionObject
            , the yarrays of the two DiffractionObjects will be combined
            element -wise. The result is a new DiffractionObject instance,
            representing the addition and using the xarray from the left-hand
            side DiffractionObject.

        Returns
        -------
        DiffractionObject
            The new DiffractionObject instance with modified yarray values.
            This instance is a deep copy of the original with the additions
            applied.

        Raises
        ------
        ValueError
            Raised when the xarrays of two DiffractionObject instances are
            not equal.
        TypeError
            Raised when `other` is not an instance of DiffractionObject, int,
            or float.

        Examples
        --------
        Add a scalar value to the yarray of a DiffractionObject instance:
        >>> new_do = my_do + 10.1
        >>> new_do = 10.1 + my_do

        Combine the yarrays of two DiffractionObject instances:
        >>> new_do = my_do_1 + my_do_2
        """

        self._check_operation_compatibility(other)
        summed_do = deepcopy(self)
        if isinstance(other, (int, float)):
            summed_do._all_arrays[:, 0] += other
        if isinstance(other, DiffractionObject):
            summed_do._all_arrays[:, 0] += other.all_arrays[:, 0]
        return summed_do

    __radd__ = __add__

    def __sub__(self, other):
        """Subtract scalar value or another DiffractionObject to the
        yarray of the DiffractionObject.

        This method behaves similarly to the `__add__` method, but performs
        subtraction instead of addition. For details on parameters, returns
        , and exceptions, refer to the documentation for `__add__`.

        Examples
        --------
        Subtract a scalar value from the yarray of a DiffractionObject
        instance:
        >>> new_do = my_do - 10.1

        Subtract the yarrays of two DiffractionObject instances:
        >>> new_do = my_do_1 - my_do_2
        """

        self._check_operation_compatibility(other)
        subtracted_do = deepcopy(self)
        if isinstance(other, (int, float)):
            subtracted_do._all_arrays[:, 0] -= other
        if isinstance(other, DiffractionObject):
            subtracted_do._all_arrays[:, 0] -= other.all_arrays[:, 0]
        return subtracted_do

    def __rsub__(self, other):
        """Subtract the yarray of this DiffractionObject from a scalar
        value.

        This method is called when the scalar is on the left-hand side of
        the operator. For details on parameters, returns, and exceptions,
        refer to the documentation for `__add__`.

        Examples
        --------
        Subtract the yarray of a DiffractionObject instance from a scalar
        value:
        >>> new_do = 10.1 - my_do
        """
        self._check_operation_compatibility(other)
        subtracted_do = deepcopy(self)
        subtracted_do._all_arrays[:, 0] = other - self.all_arrays[:, 0]
        return subtracted_do

    def __mul__(self, other):
        """Multiply a scalar value or another DiffractionObject with the
        yarray of this DiffractionObject.

        This method behaves similarly to the `__add__` method, but performs
        multiplication instead of addition. For details on parameters,
        returns, and exceptions, refer to the documentation for `__add__`.

        Examples
        --------
        Multiply a scalar value with the yarray of a DiffractionObject
        instance:
        >>> new_do = my_do * 3.5

        Multiply the yarrays of two DiffractionObject instances:
        >>> new_do = my_do_1 * my_do_2
        """

        self._check_operation_compatibility(other)
        multiplied_do = deepcopy(self)
        if isinstance(other, (int, float)):
            multiplied_do._all_arrays[:, 0] *= other
        if isinstance(other, DiffractionObject):
            multiplied_do._all_arrays[:, 0] *= other.all_arrays[:, 0]
        return multiplied_do

    __rmul__ = __mul__

    def __truediv__(self, other):
        """Divide the yarray of this DiffractionObject by a scalar value
        or another DiffractionObject.

        This method behaves similarly to the `__add__` method, but performs
        division instead of addition. For details on parameters, returns,
        and exceptions, refer to the documentation for `__add__`.

        Examples
        --------
        Divide the yarray of a DiffractionObject instance by a scalar value:
        >>> new_do = my_do / 2.0

        Divide the yarrays of two DiffractionObject instances:
        >>> new_do = my_do_1 / my_do_2
        """
        self._check_operation_compatibility(other)
        divided_do = deepcopy(self)
        if isinstance(other, (int, float)):
            divided_do._all_arrays[:, 0] /= other
        if isinstance(other, DiffractionObject):
            divided_do._all_arrays[:, 0] /= other.all_arrays[:, 0]
        return divided_do

    def __rtruediv__(self, other):
        """Divide a scalar value by the yarray of this DiffractionObject.

        This method is called when the scalar is on the left-hand side of
        the operator. For details on parameters, returns, and exceptions,
        refer to the documentation for `__add__`.

        Examples
        --------
        Divide a scalar value by the yarray of a DiffractionObject instance:
        >>> new_do = 2.0 / my_do
        """
        self._check_operation_compatibility(other)
        divided_do = deepcopy(self)
        divided_do._all_arrays[:, 0] = other / self.all_arrays[:, 0]
        return divided_do

    def _check_operation_compatibility(self, other):
        if not isinstance(other, (DiffractionObject, int, float)):
            raise TypeError(invalid_add_type_emsg)
        if isinstance(other, DiffractionObject):
            if self.all_arrays.shape != other.all_arrays.shape:
                raise ValueError(x_values_not_equal_emsg)
            if not np.allclose(
                self.all_arrays[:, [1, 2, 3]], other.all_arrays[:, [1, 2, 3]]
            ):
                raise ValueError(x_values_not_equal_emsg)

    @property
    def all_arrays(self):
        """The 2D array containing `xarray` and `yarray` values.

        Returns
        -------
        ``ndarray``
            The shape (len(data), 4) 2D array with columns containing the `
            yarray` (intensity) and the `xarray` values in q, tth, and d.

        Examples
        --------
        To access specific arrays individually, use these slices:

        >>> my_do.all_arrays[:, 0]  # yarray
        >>> my_do.all_arrays[:, 1]  # xarray in q
        >>> my_do.all_arrays[:, 2]  # xarray in tth
        >>> my_do.all_arrays[:, 3]  # xarray in d
        """
        return self._all_arrays

    @all_arrays.setter
    def all_arrays(self, _):
        raise AttributeError(_setter_wmsg("all_arrays"))

    @property
    def input_xtype(self):
        """The type of the independent variable in `xarray`.

        Returns
        -------
        input_xtype : str
            The type of `xarray`, which must be one of ``{*XQUANTITIES}``.
        """
        return self._input_xtype

    @input_xtype.setter
    def input_xtype(self, _):
        raise AttributeError(_setter_wmsg("input_xtype"))

    @property
    def uuid(self):
        """The unique identifier for the DiffractionObject instance.

        Returns
        -------
        uuid : ``UUID``
            The unique identifier of the DiffractionObject instance.
        """
        return self._uuid

    @uuid.setter
    def uuid(self, _):
        raise AttributeError(_setter_wmsg("uuid"))

    def get_array_index(self, xvalue, xtype=None):
        f"""Return the index of the closest value in the array associated with
        the specified xtype and the value provided.

        Parameters
        ----------
        xvalue : float
            The value of the xtype to find the closest index for.
        xtype : str, optional
            The type of the independent variable in `xarray`. Must be one
            of {*XQUANTITIES, }. Default is {self._input_xtype}

        Returns
        -------
        index : int
            The index of the closest value in the array associated with the
            specified xtype and the value provided.
        """
        if xtype is None:
            xtype = self._input_xtype
            if xtype is None:
                raise ValueError(
                    "The array is empty. Please load diffraction data first."
                )
        xarray = self.on_xtype(xtype)[0]
        if len(xarray) == 0:
            raise ValueError(
                f"The '{xtype}' array is empty. "
                "Please ensure it is initialized."
            )
        index = (np.abs(xarray - xvalue)).argmin()
        return index

    def _set_arrays(self, xarray, yarray, xtype, wavelength):
        # Keep the previous data until all axis conversions succeed.
        arrays = np.empty((len(xarray), 4))
        arrays[:, 0] = yarray
        if xtype.lower() in QQUANTITIES:
            arrays[:, 1] = xarray
            arrays[:, 2] = q_to_tth(xarray, wavelength)
            arrays[:, 3] = q_to_d(xarray)
        elif xtype.lower() in ANGLEQUANTITIES:
            arrays[:, 2] = xarray
            arrays[:, 1] = tth_to_q(xarray, wavelength)
            arrays[:, 3] = tth_to_d(xarray, wavelength)
        elif xtype.lower() in DQUANTITIES:
            arrays[:, 3] = xarray
            arrays[:, 1] = d_to_q(xarray)
            arrays[:, 2] = d_to_tth(xarray, wavelength)
        self._all_arrays = arrays

    def _set_min_max_xarray(self):
        self.qmin = np.nanmin(self._all_arrays[:, 1], initial=np.inf)
        self.qmax = np.nanmax(self._all_arrays[:, 1], initial=0.0)
        self.tthmin = np.nanmin(self._all_arrays[:, 2], initial=np.inf)
        self.tthmax = np.nanmax(self._all_arrays[:, 2], initial=0.0)
        self.dmin = np.nanmin(self._all_arrays[:, 3], initial=np.inf)
        self.dmax = np.nanmax(self._all_arrays[:, 3], initial=0.0)

    def _get_original_array(self):
        if self._input_xtype in QQUANTITIES:
            return self.on_q(), "q"
        elif self._input_xtype in ANGLEQUANTITIES:
            return self.on_tth(), "tth"
        elif self._input_xtype in DQUANTITIES:
            return self.on_d(), "d"

    def on_q(self):
        """Return the tuple of two 1D numpy arrays containing q and y
        data.

        Returns
        -------
        (q-array, y-array) : tuple of ``ndarray``
            The tuple containing two 1D numpy arrays with q and y data
        """
        return [self.all_arrays[:, 1], self.all_arrays[:, 0]]

    def on_tth(self):
        """Return the tuple of two 1D numpy arrays containing tth and y
        data.

        Returns
        -------
        (tth-array, y-array) : tuple of ``ndarray``
            The tuple containing two 1D numpy arrays with tth and y data
        """
        return [self.all_arrays[:, 2], self.all_arrays[:, 0]]

    def on_d(self):
        """Return the tuple of two 1D numpy arrays containing d and y
        data.

        Returns
        -------
        (d-array, y-array) : tuple of ``ndarray``
            The tuple containing two 1D numpy arrays with d and y data
        """
        return [self.all_arrays[:, 3], self.all_arrays[:, 0]]

    def scale_to(
        self, target_diff_object, q=None, tth=None, d=None, offset=None
    ):
        """Return a new diffraction object which is the current object
        but rescaled in y to the target.

        By default, if `q`, `tth`, or `d` are not provided, scaling is
        based on the max intensity from each object. Otherwise, y-value in
        the target at the closest specified x-value will be used as the
        factor to scale to. The entire array is scaled by this factor so
        that one object places on top of the other at that point. If
        multiple values of `q`, `tth`, or `d` are provided, an error will
        be raised.

        Parameters
        ----------
        target_diff_object: DiffractionObject
            The diffraction object you want to scale the current one onto.

        q, tth, d : float, ``optional``, default is None
            The value of the x-array where you want the curves to line up
            vertically. Specify a value on one of the allowed grids, q, tth,
            or d), e.g., q=10.

        offset : float, ``optional``, default is None
            The offset to add to the scaled y-values.

        Returns
        -------
        scaled_do : DiffractionObject
            The rescaled DiffractionObject as a new object.
        """
        if offset is None:
            offset = 0
        scaled_do = self.copy()
        count = sum([q is not None, tth is not None, d is not None])
        if count > 1:
            raise ValueError(
                "You must specify none or exactly one of 'q', 'tth', or 'd'. "
                "Please provide either none or one value."
            )

        if count == 0:
            q_target_max = max(target_diff_object.on_q()[1])
            q_self_max = max(self.on_q()[1])
            scaled_do._all_arrays[:, 0] = (
                scaled_do._all_arrays[:, 0] * q_target_max / q_self_max
                + offset
            )
            return scaled_do

        xtype = "q" if q is not None else "tth" if tth is not None else "d"
        data = self.on_xtype(xtype)
        target = target_diff_object.on_xtype(xtype)

        xvalue = q if xtype == "q" else tth if xtype == "tth" else d

        xindex_data = (np.abs(data[0] - xvalue)).argmin()
        xindex_target = (np.abs(target[0] - xvalue)).argmin()
        scaled_do._all_arrays[:, 0] = (
            data[1] * target[1][xindex_target] / data[1][xindex_data] + offset
        )
        return scaled_do

    def on_xtype(self, xtype):
        """Return a tuple of two 1D numpy arrays containing x and y
        data.

        Parameters
        ----------
        xtype : str
            The type of quantity for the independent variable chosen from
            ``{*XQUANTITIES, }``

        Raises
        ------
        ValueError
            Raised when the specified xtype is not among ``{*XQUANTITIES, }``

        Returns
        -------
        (xarray, yarray) : tuple of ``ndarray``
            The tuple containing two 1D numpy arrays with x and y data for
            the specified xtype.
        """
        axis = str(xtype).lower()
        if axis in ANGLEQUANTITIES:
            return self.on_tth()
        elif axis in QQUANTITIES:
            return self.on_q()
        elif axis in DQUANTITIES:
            return self.on_d()
        else:
            raise ValueError(_xtype_wmsg(xtype))

    def load(self, filepath):
        """Load diffraction data and header fields from a text file.

        The first two columns give the independent variable and intensity.
        The header supplies ``xtype``, ``wavelength``, ``name`` and
        ``scat_quantity``. Other fields are stored in ``metadata``. Settings
        and metadata supplied on the object take precedence.

        Parameters
        ----------
        filepath : str or ``pathlib.Path``
            The path to the diffraction data file.

        Returns
        -------
        DiffractionObject
            The same object with the loaded data and metadata.

        Raises
        ------
        ValueError
            If the object already contains data, the axis or data columns
            are missing or invalid, or a supplied wavelength is invalid.

        Warns
        -----
        UserWarning
            If no wavelength is available for conversion to or from
            two-theta.
        """
        if self.all_arrays.size:
            raise ValueError(
                "This DiffractionObject already contains data. Please create "
                "a new DiffractionObject to load another file."
            )
        data = load_data(filepath, minrows=1, usecols=(0, 1), ndmin=2)
        if not data.size:
            raise ValueError(
                "No diffraction data were found. Please provide a file "
                "with two numeric columns for the axis and intensity."
            )
        fields, metadata = _load_header(filepath)
        package_info = self.metadata.get(
            "package_info", metadata.get("package_info", {})
        )
        if not isinstance(package_info, dict):
            raise ValueError(
                "The 'package_info' header is invalid. Please provide a "
                "dictionary of package names and versions or remove the field."
            )
        xtype = self.input_xtype or fields.get("xtype")
        if not xtype:
            raise ValueError(
                "No 'xtype' was specified. Please supply the axis, "
                "for example DiffractionObject(xtype='q').load(filepath)."
            )
        wavelength = self.wavelength
        if wavelength is None:
            text = fields.get("wavelength")
            if text and text != "None":
                wavelength = float(text) if is_number(text) else text
        if wavelength is not None and (
            not isinstance(wavelength, Real)
            or not np.isfinite(wavelength)
            or wavelength <= 0
        ):
            raise ValueError(
                "The wavelength must be a positive, finite number. "
                "Please check the file header or specify a valid wavelength."
            )
        self._input_data(
            data[:, 0],
            data[:, 1],
            xtype,
            wavelength,
            self.scat_quantity or fields.get("scat_quantity", ""),
            self.name or fields.get("name", ""),
            self.metadata,
        )
        for key, value in metadata.items():
            self.metadata.setdefault(key, value)
        return self

    def dump(self, filepath, xtype=None):
        """Dump the xarray and yarray of the diffraction object to a
        two-column file, with the associated information included in the
        header.

        Parameters
        ----------
        filepath : str
            The filepath where the diffraction object will be dumped
        xtype : str, ``optional``, default is q
            The type of quantity for the independent variable chosen from
            ``{*XQUANTITIES, }``

        Raises
        ------
        ValueError
            Raised when the specified xtype is not among ``{*XQUANTITIES, }``

        Examples
        --------
        To save a diffraction object to a file named "diffraction_data.chi"
        in the current directory with the independent variable 'q':

        >>> file = "diffraction_data.chi"
        >>> do.dump(file, xtype="q")

        To save the diffraction data to a file in a subfolder `output`:

        >>> file = "./output/diffraction_data.chi"
        >>> do.dump(file, xtype="q")

        To save the diffraction data with a different independent variable,
        such as 'tth':

        >>> file = "diffraction_data_tth.chi"
        >>> do.dump(file, xtype="tth")
        """
        if xtype is None:
            xtype = "q"
        if xtype in QQUANTITIES:
            data_to_save = np.column_stack((self.on_q()[0], self.on_q()[1]))
        elif xtype in ANGLEQUANTITIES:
            data_to_save = np.column_stack(
                (self.on_tth()[0], self.on_tth()[1])
            )
        elif xtype in DQUANTITIES:
            data_to_save = np.column_stack((self.on_d()[0], self.on_d()[1]))
        else:
            raise ValueError(_xtype_wmsg(xtype))
        self.metadata.update(
            get_package_info("diffpy.utils", metadata=self.metadata)
        )
        self.metadata["creation_time"] = datetime.datetime.now()

        with open(filepath, "w") as f:
            f.write(
                f"[DiffractionObject]\n"
                f"name = {self.name}\n"
                f"wavelength = {self.wavelength}\n"
                f"xtype = {xtype}\n"
                f"scat_quantity = {self.scat_quantity}\n"
            )
            for key, value in self.metadata.items():
                # Quote strings that would otherwise be read as literals.
                if (
                    isinstance(value, str)
                    and _parse_metadata_value(key, value.strip()) != value
                ):
                    value = repr(value)
                f.write(f"{key} = {value}\n")
            f.write("\n#### start data\n")
            np.savetxt(f, data_to_save, delimiter=" ")

    def copy(self):
        """Create a deep copy of the DiffractionObject instance.

        Returns
        -------
        DiffractionObject
            The new instance of DiffractionObject, which is a deep copy of
            the current instance.
        """
        return deepcopy(self)
