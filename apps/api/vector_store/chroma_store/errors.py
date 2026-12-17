"""The two failures the vector store reports.

A catalogue that could not be written and a catalogue that could not be read
are not the same answer as a catalogue that holds nothing, so both are
raised instead of being logged and swallowed.
"""


class VectorStoreWriteError(RuntimeError):
    """The catalogue could not be written.

    A batch that fails to reach the collection used to be logged and skipped,
    so a write that landed only in part was read as a write that landed. The
    caller could not tell "the catalogue holds nothing" from "the catalogue
    could not be written", and a test that read a listing back saw an empty
    collection instead of a failure. The failure is the answer now: the
    listings that did land are in the cache, and the caller is told that the
    rest did not.
    """


class VectorStoreUnavailable(RuntimeError):
    """The catalogue could not be read.

    The read used to answer an empty list when the collection failed, which
    is the same answer the collection gives when it holds nothing. A caller
    that cannot tell the two apart offers a visitor an empty catalogue and
    calls it the truth.
    """
