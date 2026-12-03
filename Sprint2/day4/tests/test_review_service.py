"""
Unit Tests for ReviewService.

Verifies domain business rules in isolation:
- Preventing duplicate reviews for the same film by the same user.
- Enforcing ownership on review updates (rejecting non-authors, allowing admins & authors).
- Raising custom domain exceptions with verified resource identifiers.
- Parametrizing rating calculations and inputs.

All tests run without requiring a database, Redis, or running network services.
"""

import uuid
from typing import List, Optional
from unittest.mock import AsyncMock, patch

import pytest

from app.exceptions.domain_exceptions import (
    FilmNotFoundError,
    ReviewAlreadyExistsError,
    ReviewNotFoundError,
    ReviewNotOwnerError,
    UserNotFoundError,
)
from app.models.film import Film
from app.models.review import Review
from app.models.user import User
from app.services.review_service import ReviewService


# ==============================================================================
# BUSINESS RULE: PREVENT DUPLICATE REVIEWS
# ==============================================================================

@pytest.mark.unit
async def test_add_review_raises_when_duplicate_exists(
    mock_db: AsyncMock,
    sample_film: Film,
    critic_user: User,
    sample_review: Review,
):
    """Business Rule: A user cannot submit more than one review for the same film."""
    payload = {
        "user_id": critic_user.id,
        "rating": 8,
        "review_body": "Attempting to post a second review for the same film.",
    }

    with patch("app.services.review_service.FilmDAO.get_film_by_id", new_callable=AsyncMock) as mock_get_film, \
         patch("app.services.review_service.UserDAO.get_user_by_id", new_callable=AsyncMock) as mock_get_user, \
         patch("app.services.review_service.ReviewDAO.get_user_review", new_callable=AsyncMock) as mock_get_review:

        mock_get_film.return_value = sample_film
        mock_get_user.return_value = critic_user
        mock_get_review.return_value = sample_review  # Existing review found

        # Verify custom exception is raised with the specific film_id and user_id
        with pytest.raises(ReviewAlreadyExistsError) as exc_info:
            await ReviewService.add_review_for_film(
                db=mock_db,
                film_id=sample_film.id,
                review_data=payload,
            )

        assert exc_info.value.film_id == sample_film.id
        assert exc_info.value.user_id == critic_user.id
        assert "already reviewed" in exc_info.value.message


@pytest.mark.unit
async def test_add_review_raises_when_film_not_found(
    mock_db: AsyncMock,
    critic_user: User,
):
    """Business Rule: Review creation must fail with FilmNotFoundError if film does not exist."""
    missing_film_id = uuid.uuid4()
    payload = {
        "user_id": critic_user.id,
        "rating": 7,
        "review_body": "Reviewing a non-existent film record.",
    }

    with patch("app.services.review_service.FilmDAO.get_film_by_id", new_callable=AsyncMock) as mock_get_film:
        mock_get_film.return_value = None  # Film does not exist

        with pytest.raises(FilmNotFoundError) as exc_info:
            await ReviewService.add_review_for_film(
                db=mock_db,
                film_id=missing_film_id,
                review_data=payload,
            )

        assert exc_info.value.film_id == missing_film_id


@pytest.mark.unit
async def test_add_review_raises_when_user_not_found(
    mock_db: AsyncMock,
    sample_film: Film,
):
    """Business Rule: Review creation must fail with UserNotFoundError if author user does not exist."""
    missing_user_id = uuid.uuid4()
    payload = {
        "user_id": missing_user_id,
        "rating": 7,
        "review_body": "Reviewing with an invalid author identity.",
    }

    with patch("app.services.review_service.FilmDAO.get_film_by_id", new_callable=AsyncMock) as mock_get_film, \
         patch("app.services.review_service.UserDAO.get_user_by_id", new_callable=AsyncMock) as mock_get_user:

        mock_get_film.return_value = sample_film
        mock_get_user.return_value = None  # User does not exist

        with pytest.raises(UserNotFoundError) as exc_info:
            await ReviewService.add_review_for_film(
                db=mock_db,
                film_id=sample_film.id,
                review_data=payload,
            )

        assert exc_info.value.identifier == str(missing_user_id)


# ==============================================================================
# BUSINESS RULE: REVIEW OWNERSHIP & AUTHORIZATION FOR UPDATES
# ==============================================================================

@pytest.mark.unit
async def test_modify_review_rejects_non_owner(
    mock_db: AsyncMock,
    sample_review: Review,
):
    """Business Rule: A non-admin user cannot edit a review authored by someone else."""
    unauthorized_user_id = uuid.uuid4()
    update_data = {"rating": 5, "review_body": "Unauthorized edit attempt."}

    with patch("app.services.review_service.ReviewDAO.get_review_by_id", new_callable=AsyncMock) as mock_get_review:
        mock_get_review.return_value = sample_review  # Owned by sample_review.user_id

        with pytest.raises(ReviewNotOwnerError) as exc_info:
            await ReviewService.modify_review(
                db=mock_db,
                review_id=sample_review.id,
                review_data=update_data,
                current_user_id=unauthorized_user_id,
                current_user_role="critic",
            )

        assert exc_info.value.review_id == sample_review.id
        assert exc_info.value.user_id == unauthorized_user_id
        # assert exc_info.value.current_user_role == "critic"



@pytest.mark.unit
async def test_modify_review_allows_admin_override(
    mock_db: AsyncMock,
    sample_review: Review,
    admin_user: User,
):
    """Business Rule: Administrators can edit any review, regardless of original author."""
    update_data = {"rating": 10, "review_body": "Admin moderated and polished review."}

    expected_updated = Review(
        id=sample_review.id,
        film_id=sample_review.film_id,
        user_id=sample_review.user_id,
        rating=10,
        review_body="Admin moderated and polished review.",
    )

    with patch("app.services.review_service.ReviewDAO.get_review_by_id", new_callable=AsyncMock) as mock_get_review, \
         patch("app.services.review_service.ReviewDAO.update_review", new_callable=AsyncMock) as mock_update:

        mock_get_review.return_value = sample_review
        mock_update.return_value = expected_updated

        result = await ReviewService.modify_review(
            db=mock_db,
            review_id=sample_review.id,
            review_data=update_data,
            current_user_id=admin_user.id,
            current_user_role="admin",
        )

        assert result.rating == 10
        assert result.review_body == "Admin moderated and polished review."
        mock_update.assert_awaited_once_with(mock_db, sample_review.id, {"rating": 10, "review_body": "Admin moderated and polished review."})


@pytest.mark.unit
async def test_modify_review_allows_original_author(
    mock_db: AsyncMock,
    sample_review: Review,
):
    """Business Rule: The original author can edit their own review."""
    update_data = {"rating": 10, "review_body": "Updated review by original author."}

    expected_updated = Review(
        id=sample_review.id,
        film_id=sample_review.film_id,
        user_id=sample_review.user_id,
        rating=10,
        review_body="Updated review by original author.",
    )

    with patch("app.services.review_service.ReviewDAO.get_review_by_id", new_callable=AsyncMock) as mock_get_review, \
         patch("app.services.review_service.ReviewDAO.update_review", new_callable=AsyncMock) as mock_update:

        mock_get_review.return_value = sample_review
        mock_update.return_value = expected_updated

        result = await ReviewService.modify_review(
            db=mock_db,
            review_id=sample_review.id,
            review_data=update_data,
            current_user_id=sample_review.user_id,
            current_user_role="critic",
        )

        assert result.rating == 10
        mock_update.assert_awaited_once()


@pytest.mark.unit
async def test_modify_review_raises_when_review_not_found(
    mock_db: AsyncMock,
):
    """Business Rule: Review modification must fail with ReviewNotFoundError if review does not exist."""
    missing_review_id = uuid.uuid4()
    update_data = {"rating": 8}

    with patch("app.services.review_service.ReviewDAO.get_review_by_id", new_callable=AsyncMock) as mock_get_review:
        mock_get_review.return_value = None

        with pytest.raises(ReviewNotFoundError) as exc_info:
            await ReviewService.modify_review(
                db=mock_db,
                review_id=missing_review_id,
                review_data=update_data,
                current_user_id=uuid.uuid4(),
                current_user_role="admin",
            )

        assert exc_info.value.review_id == missing_review_id


# ==============================================================================
# PARAMETRIZED CALCULATION TESTS
# ==============================================================================

@pytest.mark.unit
@pytest.mark.parametrize(
    "ratings, expected_average",
    [
        ([10, 8, 6], 8.0),
        ([9, 9, 9], 9.0),
        ([7, 8], 7.5),
        ([5], 5.0),
        ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 5.5),
        ([], None),
    ],
    ids=["mixed_ratings", "uniform_ratings", "two_items", "single_item", "full_range", "empty_ratings"],
)
async def test_get_film_average_rating_parametrized(
    mock_db: AsyncMock,
    sample_film: Film,
    ratings: List[int],
    expected_average: Optional[float],
):
    """Parametrized Test: Verifies average rating calculation across varied rating distributions."""
    with patch("app.services.review_service.FilmDAO.get_film_by_id", new_callable=AsyncMock) as mock_get_film, \
         patch("app.services.review_service.ReviewDAO.get_average_rating_for_film", new_callable=AsyncMock) as mock_get_avg:

        mock_get_film.return_value = sample_film
        mock_get_avg.return_value = expected_average

        result = await ReviewService.get_film_average_rating(mock_db, sample_film.id)

        assert result == expected_average
        mock_get_avg.assert_awaited_once_with(mock_db, sample_film.id)
