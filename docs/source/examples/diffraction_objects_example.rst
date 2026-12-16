.. _Diffraction Objects Example:

:tocdepth: -1

Diffraction Objects Example
###########################

This example will demonstrate how to use the functions in the ``diffpy.utils.diffraction_objects`` module
to create a ``DiffractionObject`` instance and analyze your diffraction data using relevant functions.

To create a ``DiffractionObject``, you need to specify the type of the independent variable
(referred to as ``xtype``, e.g., one of ``q``, ``tth``, or ``d``),
the ``xarray`` of the ``x`` values, and a ``yarray`` of the corresponding intensity values.
It is strongly encouraged to specify the ``wavelength`` in order to access
most of the other functionalities in the class.
Additionally, you can specify the type of your scattering experiment using the ``scat_quantity`` parameter,
the name of your diffraction object using the ``name`` parameter,
and a ``metadata`` dictionary containing relevant information about the data. Here's an example:

.. code-block:: python

    import numpy as np
    from diffpy.utils.diffraction_objects import DiffractionObject

    x = np.array([0.12, 0.24, 0.31, 0.4])  # independent variable (e.g., q)
    y = np.array([10, 20, 40, 60])  # intensity values
    metadata = {
        "sample": "rock salt from the beach",
        "composition": "NaCl",
        "temperature": "300 K,",
        "experimenters": ["Phil", "Sally"]
    }

    my_do = DiffractionObject(
         xarray=x,
         yarray=y,
         xtype="q",
         wavelength=1.54,
         scat_quantity="x-ray",
         name="beach_rock_salt_1",
         metadata=metadata
    )

By creating a ``DiffractionObject`` instance, you store not only the diffraction data
but also all the associated information for analysis.

``DiffractionObject`` automatically populates the ``xarray`` onto each of ``q``, ``tth``, and ``d``-spacing.
Let's say you want to plot your data vs. Q.  To do this you would type

.. code-block:: python

    import matplotlib.pyplot as plt

    plt.plot(my_do.on_q()[0], my_do.on_q()[1])

and to plot the same data vs. two-theta type

.. code-block:: python

    plt.plot(my_do.on_tth()[0], my_do.on_tth()[1])

These methods return the x-axis values and the corresponding intensities.

We can also accomplish the same thing by passing the xtype as a string to the ``on_xtype()`` method,
i.e.,

.. code-block:: python

    data_on_q = my_do.on_xtype("q")
    data_on_tth = my_do.on_xtype("tth")
    data_on_d = my_do.on_xtype("d")
    plt.plot(data_on_d[0], data_on_d[1])

This makes it very easy to compare a diffraction pattern that was measured or calculated
on one ``xtype`` with one that was measured or calculated on another. Download the
:download:`calculated ceria pattern <example_data/CeO2_dspacing.xy>` (d-spacing and intensity)
and the :download:`measured ceria pattern <example_data/CeO2_mean_q.chi>` (Q and intensity)
into your working directory. Read both files and plot the patterns against Q:

.. code-block:: python

    xcalc, ycalc = np.loadtxt("CeO2_dspacing.xy", unpack=True)
    xmeas, ymeas = np.loadtxt("CeO2_mean_q.chi", unpack=True)
    calculated = DiffractionObject(xcalc, ycalc, "d")
    measured = DiffractionObject(xmeas, ymeas, "q", wavelength=0.1)
    fig, ax = plt.subplots()
    ax.plot(*calculated.on_q(), label="Calculated")
    ax.plot(*measured.on_q(), label="Measured")
    ax.set(xlabel="Q (Å⁻¹)", ylabel="Intensity (arbitrary units)")
    ax.legend()
    plt.show()

The intensities are on different scales. Both patterns have a peak near
Q = 2.015 inverse angstroms. Use ``scale_to()`` to match the measured intensity
to the calculated intensity at the nearest sample in each pattern:

.. code-block:: python

    q_peak = 2.015
    scaled_measured = measured.scale_to(calculated, q=q_peak)
    fig, ax = plt.subplots()
    ax.plot(*calculated.on_q(), label="Calculated")
    ax.plot(*scaled_measured.on_q(), label="Scaled measurement")
    ax.set(xlabel="Q (Å⁻¹)", ylabel="Intensity (arbitrary units)")
    ax.legend()
    plt.show()

The ``scale_to()`` method returns a new ``DiffractionObject`` which we can assign to a new
variable and make use of.

The default behavior is to align the objects based on the maximal value of each diffraction object.

.. code-block:: python

    scaled_measured = measured.scale_to(calculated)

If this doesn't give the desirable results, you can specify an ``xtype=value`` to scale
based on the closest x-value in both objects. For example:

.. code-block:: python

    scaled_measured = measured.scale_to(calculated, q=q_peak)

For convenience, you can also apply an offset to the scaled new diffraction object with the optional
``offset`` argument, for example,

.. code-block:: python

    scaled_and_offset_measured = measured.scale_to(calculated, q=q_peak, offset=0.5)

DiffractionObject convenience functions
---------------------------------------

1. create a copy of a diffraction object using the ``copy`` method
   when you want to preserve the original data while working with a modified version.

.. code-block:: python

    copy_of_calculated = calculated.copy()

2. test the equality of two diffraction objects.  For example,

.. code-block:: python

    copy_of_calculated == calculated

will return ``True``.

3. make arithmetic operations on the intensities of diffraction objects.
For example, you can do scalar operations on a single diffraction object,
which will modify the intensity values (``yarrays``) without affecting other properties:

.. code-block:: python

    increased_intensity = my_do + 5      # Increases the intensities by 5
    decreased_intensity = my_do - 1      # Decreases the intensities by 1
    doubled_object = 2 * my_do           # Double the intensities
    reduced_intensity = my_do / 2        # Halves the intensities

You can also do binary operations between two diffraction objects, as long as they are on the same ``q/tth/d-array``.
The operation will apply to the intensity values, while other properties
(such as ``xarrays``, ``xtype``, and ``metadata``) will be inherited
from the left-hand side diffraction object (``my_do``).
For example:

.. code-block:: python

    copy_of_my_do = my_do.copy()
    sum_object = my_do + copy_of_my_do            # Sum the intensities
    subtract_scaled = my_do - 5 * copy_of_my_do   # Subtract five times the copy
    multiplied_object = my_do * copy_of_my_do     # Multiply the intensities
    divided_object = my_do / copy_of_my_do        # Divide the intensities

You cannot perform operations between diffraction objects and incompatible types.
For example, attempting to add a diffraction object and a string will raise an error:

.. code-block:: python

    my_do + "string_value"       # This will raise an error

4. get the value of the DiffractionObject at a given point in one of the xarrays

.. code-block:: python

    angle_index = my_do.get_array_index(xvalue=3.5, xtype="tth")
    intensity_near_angle = my_do.on_tth()[1][angle_index]

If you do not specify an ``xtype``, it will default to the ``xtype`` used when creating the ``DiffractionObject``.
For example, if you have created a ``DiffractionObject`` such as ``my_do`` with ``xtype="q"``,
you can find its closest index for ``q=0.25`` by typing either of the following:

.. code-block:: python

    index = my_do.get_array_index(xvalue=0.25) # no xtype passed, defaults to the input Q axis
    index = my_do.get_array_index(xvalue=0.25, xtype="q") # explicitly choose an xtype to specify a value

5. The ``dump`` function saves the diffraction data and relevant information to an xy format file with headers
(widely used chi format used, for example, by Fit2D and diffpy.  These files can be read by ``load_data()``
in ``diffpy.utils.parsers``).

You can choose which of the data axes (``q``, ``tth``, or ``d``) to export, with ``q`` as the default.

.. code-block:: python

    file = "diffraction_data.chi"
    my_do.dump(file, xtype="q")

In the saved file ``diffraction_data.chi``,
relevant metadata are also written in the header (``username``, ``name``, ``scattering quantity``, ``metadata``, etc.).
The datetime when the DiffractionObject was created and the version of the
software (see the Section on ``get_package_info()`` for more information)
is automatically recorded as well.
The diffraction data is saved as two columns: the ``q`` values and corresponding intensity values.
This ensures your diffraction data, along with all other information,
is properly documented and saved for future reference.
