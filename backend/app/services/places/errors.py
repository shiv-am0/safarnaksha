"""Errors from place search, mapped to problem+json responses (core/errors.py)."""

from http import HTTPStatus

from app.core.errors import AppError


class PlaceNotFoundError(AppError):
    status_code = HTTPStatus.NOT_FOUND
    title = "Place not found"


class PlacesLimitReachedError(AppError):
    """Our daily cap or Google's daily quota is used up; it resets the next day."""

    status_code = HTTPStatus.SERVICE_UNAVAILABLE
    title = "Daily place-search limit reached"


class PlacesUnavailableError(AppError):
    """Google didn't answer, or answered with an error we can't fix by retrying."""

    status_code = HTTPStatus.BAD_GATEWAY
    title = "Place search is unavailable"


class MissingPlacesKeyError(RuntimeError):
    """USE_FAKE_PROVIDERS=false without GOOGLE_PLACES_API_KEY: refuse to start."""
