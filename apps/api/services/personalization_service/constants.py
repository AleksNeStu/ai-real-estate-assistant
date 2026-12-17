"""The constants the personalization service works with."""

# The currency the catalogue is priced in. A budget in another currency
# cannot be compared with the catalogue's prices, and there is no rate
# source here - so such a budget is IGNORED, never converted by a guess.
CATALOGUE_CURRENCY = "PLN"

# How much a DECLARED like adds - a liked feature weighs like a favourite.
DECLARED_LIKE_CITY_BOOST = 0.2
DECLARED_LIKE_TYPE_BOOST = 0.2
DECLARED_LIKE_AMENITY_BOOST = 0.1

# The weight a liked LISTING adds - the listing itself, and not every flat
# of its kind.
DECLARED_LIKE_LISTING_BOOST = 0.3
