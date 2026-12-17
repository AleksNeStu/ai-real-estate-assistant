"""The constants the hybrid agent shares."""

# What a failed stream says. The chunk travels to the browser, so it carries
# a sentence a reader can act on - never the provider's own error text, which
# names the quota, the account and the request id.
STREAM_FAILURE_MESSAGE = "The assistant is temporarily unavailable. Please retry in a moment."
