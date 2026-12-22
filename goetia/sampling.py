"""Keep generated inputs independent of where this tool is installed.

Hypothesis collects numbers and strings from the source of every loaded module that is not under
site-packages, and sometimes draws them as inputs. Run from a source checkout, this tool's own files
count as such modules; installed, they do not. The same contract and candidate then met different
inputs, and sometimes got different verdicts, depending on where the tool lived.

pin() switches that collection off for the current process, so inputs depend on the contract, the
trial count and the Hypothesis version, which is what an installed copy already did.

Hypothesis has no setting for this, so pin() replaces one of its internal functions. The Hypothesis
version is pinned by this package; if the function is ever missing, pin() raises instead of letting
the dependence come back unnoticed.

Call it before the first draw in any process that draws. This file has no imports from the package,
so the trial runner can load it by path.
"""


def pin():
    import hypothesis.internal.conjecture.providers as providers

    if not callable(getattr(providers, "_get_local_constants", None)) or not hasattr(providers, "Constants"):
        raise RuntimeError("This Hypothesis version has no local-constants collection to switch off; "
                           "goetia/sampling.py needs updating before inputs can be trusted to repeat.")
    nothing = providers.Constants()
    providers._get_local_constants = lambda: nothing
