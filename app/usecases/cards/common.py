from app.domain.abstractions.repositories import AbstractCardRepository
from app.domain.entities.cards import CardEntity
from app.domain.exceptions.cards import CardNotFoundException


def get_card_or_raise(card_repo: AbstractCardRepository, card_id: int, user_id: int) -> CardEntity:
    """Another user's card is reported as missing, never as forbidden"""
    card = card_repo.fetch_one(card_id=card_id, user_id=user_id)
    if not card:
        raise CardNotFoundException(f"Card with id {card_id} not found")
    return card
