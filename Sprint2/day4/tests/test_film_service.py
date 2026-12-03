"""
Unit Tests for FilmService.

Verifies domain business rules in isolation:
- Preventing duplicate films with the same title.
- Preventing soft delete of a film that has active reviews.
- Allowing soft delete when active review count is 0.
- Raising custom domain exceptions with verified resource identifiers.
- Parametrizing deterministic cache key generation and filter parameters.

All tests run without requiring a database, Redis, or running network services.
"""

import uuid
from typing import Optional
from unittest.mock import AsyncMock, patch

import pytest

from app.exceptions.domain_exceptions import (
    FilmAlreadyExistsError,
    FilmHasActiveReviewsError,
    FilmNotFoundError,
)
from app.models.film import Film
from app.services.film_service import FilmService


# ==============================================================================
# BUSINESS RULE: PREVENT DUPLICATE FILM TITLES
# ==============================================================================

@pytest.mark.unit
async def test_add_film_raises_when_duplicate_title_exists(
    mock_db: AsyncMock,
    sample_film: Film,
):
    """Business Rule: A film with the same title cannot be created twice."""
    payload = {
        "title": "Interstellar",
        "release_year": 2014,
        "genre": "Sci-Fi",
        "director": "Christopher Nolan",
    }

    with patch("app.services.film_service.FilmDAO.get_film_by_title", new_callable=AsyncMock) as mock_get_by_title:
        mock_get_by_title.return_value = sample_film  # Duplicate film with title exists

        with pytest.raises(FilmAlreadyExistsError) as exc_info:
            await FilmService.add_film(db=mock_db, film_data=payload)

        assert exc_info.value.title == "Interstellar"
        assert "already exists" in exc_info.value.message


@pytest.mark.unit
async def test_add_film_succeeds_when_title_is_unique(
    mock_db: AsyncMock,
    sample_film: Film,
):
    """Business Rule: Film creation persists record and invalidates cache when title is unique."""
    payload = {
        "title": "Oppenheimer",
        "release_year": "2023",
        "genre": "Biography, Drama",
        "director": "Christopher Nolan",
    }
    created_film = Film(
        id=uuid.uuid4(),
        title="Oppenheimer",
        release_year=2023,
        genre="Biography, Drama",
        director="Christopher Nolan",
    )

    with patch("app.services.film_service.FilmDAO.get_film_by_title", new_callable=AsyncMock) as mock_get_by_title, \
         patch("app.services.film_service.FilmDAO.create_film", new_callable=AsyncMock) as mock_create, \
         patch("app.services.film_service.FilmService.invalidate_film_cache", new_callable=AsyncMock) as mock_invalidate:

        mock_get_by_title.return_value = None  # No duplicate
        mock_create.return_value = created_film

        result = await FilmService.add_film(db=mock_db, film_data=payload)

        # assert result.title == "Oppenheimer"
        assert result.release_year == 2023  

        mock_create.assert_awaited_once_with(mock_db, payload)
        mock_invalidate.assert_awaited_once()


# ==============================================================================
# BUSINESS RULE: FILM SOFT DELETE & ACTIVE REVIEW PROTECTION
# ==============================================================================

@pytest.mark.unit
async def test_soft_remove_film_rejects_when_has_active_reviews(
    mock_db: AsyncMock,
    sample_film: Film,
):
    """Business Rule: A film cannot be soft-deleted while it has active reviews."""
    with patch("app.services.film_service.FilmDAO.get_film_by_id", new_callable=AsyncMock) as mock_get_film, \
         patch("app.services.film_service.ReviewDAO.count_reviews_for_film", new_callable=AsyncMock) as mock_count:

        mock_get_film.return_value = sample_film
        mock_count.return_value = 3  # Film has 3 active reviews

        with pytest.raises(FilmHasActiveReviewsError) as exc_info:
            await FilmService.soft_remove_film(db=mock_db, film_id=sample_film.id)

        assert exc_info.value.film_id == sample_film.id
        assert exc_info.value.active_review_count == 3
        assert "Cannot soft delete film" in exc_info.value.message


@pytest.mark.unit
async def test_soft_remove_film_succeeds_when_no_active_reviews(
    mock_db: AsyncMock,
    sample_film: Film,
):
    """Business Rule: Film with 0 active reviews can be safely soft-deleted."""
    with patch("app.services.film_service.FilmDAO.get_film_by_id", new_callable=AsyncMock) as mock_get_film, \
         patch("app.services.film_service.ReviewDAO.count_reviews_for_film", new_callable=AsyncMock) as mock_count, \
         patch("app.services.film_service.FilmDAO.soft_delete_film", new_callable=AsyncMock) as mock_soft_delete, \
         patch("app.services.film_service.FilmService.invalidate_film_cache", new_callable=AsyncMock) as mock_invalidate:

        mock_get_film.return_value = sample_film
        mock_count.return_value = 0  # 0 reviews
        mock_soft_delete.return_value = True

        result = await FilmService.soft_remove_film(db=mock_db, film_id=sample_film.id)

        assert result is True
        mock_soft_delete.assert_awaited_once_with(mock_db, sample_film.id)
        mock_invalidate.assert_awaited_once()


@pytest.mark.unit
async def test_retrieve_film_raises_when_not_found(mock_db: AsyncMock):
    """Business Rule: Retrieving a non-existent film raises FilmNotFoundError."""
    missing_film_id = uuid.uuid4()

    with patch("app.services.film_service.FilmDAO.get_film_by_id", new_callable=AsyncMock) as mock_get_film:
        mock_get_film.return_value = None

        with pytest.raises(FilmNotFoundError) as exc_info:
            await FilmService.retrieve_film(db=mock_db, film_id=missing_film_id)

        assert exc_info.value.film_id == missing_film_id


# ==============================================================================
# PARAMETRIZED TESTS: DETERMINISTIC CACHE KEYS & FILTER COMBINATIONS
# ==============================================================================

@pytest.mark.unit
@pytest.mark.parametrize(
    "genre, from_year, to_year, director, page, page_size, expected_key",
    [
        (
            "Sci-Fi", 2010, 2020, "Nolan", 1, 10,
            "films:list:genre=sci-fi:from=2010:to=2020:dir=nolan:p=1:s=10"
        ),
        (
            None, None, None, None, 1, 10,
            "films:list:genre=*:from=*:to=*:dir=*:p=1:s=10"
        ),
        (
            "Drama", 1994, None, None, 2, 25,
            "films:list:genre=drama:from=1994:to=*:dir=*:p=2:s=25"
        ),
        (
            None, None, 2000, "Spielberg", 1, 5,
            "films:list:genre=*:from=*:to=2000:dir=spielberg:p=1:s=5"
        ),
        (
            "  Action  ", 2015, 2024, "  MILLER  ", 3, 50,
            "films:list:genre=action:from=2015:to=2024:dir=miller:p=3:s=50"
        ),
    ],
    ids=["full_filter", "no_filter", "genre_and_from_year", "to_year_and_director", "whitespace_normalization"],
)
def test_build_list_cache_key_parametrized(
    genre: Optional[str],
    from_year: Optional[int],
    to_year: Optional[int],
    director: Optional[str],
    page: int,
    page_size: int,
    expected_key: str,
):
    """Parametrized Test: Verifies deterministic, normalized Redis cache key generation across filter permutations."""
    result = FilmService._build_list_cache_key(
        genre=genre,
        from_year=from_year,
        to_year=to_year,
        director=director,
        page=page,
        page_size=page_size,
    )
    assert result == expected_key
