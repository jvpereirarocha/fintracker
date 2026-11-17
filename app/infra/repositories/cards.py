from sqlalchemy import Select, exists, func, select
from sqlalchemy.orm import Session as SQLAlchemySession

from app.domain.abstractions.repositories import AbstractCardRepository
from app.domain.entities.cards import CardEntity, PartialUpdateCard, SaveCard
from app.infra.database.orm_card import CreditCard
from app.infra.database.orm_invoice import Invoice


class AdapterCardRepo(AbstractCardRepository):
    """Every query is scoped by user_id: another user's card behaves as missing"""

    def __init__(self, session: SQLAlchemySession) -> None:
        self.session = session

    @staticmethod
    def _cards_of(user_id: int) -> Select[tuple[CreditCard]]:
        return select(CreditCard).where(CreditCard.user_id == user_id)

    @staticmethod
    def _to_entity(card: CreditCard) -> CardEntity:
        return CardEntity(
            card_id=card.card_id,
            user_id=card.user_id,
            account_id=card.account_id,
            name=card.name,
            last_four_digits=card.last_four_digits,
            closing_day=card.closing_day,
            due_day=card.due_day,
            credit_limit=card.credit_limit,
        )

    def _get_card_dao(self, card_id: int, user_id: int) -> CreditCard:
        """It doesn't check if the card exists; the use case does"""
        query = self._cards_of(user_id).where(CreditCard.card_id == card_id)
        return self.session.execute(query).scalar_one()

    def save(self, new_card: SaveCard, user_id: int) -> CardEntity:
        card = CreditCard(
            user_id=user_id,
            account_id=new_card.account_id,
            name=new_card.name,
            last_four_digits=new_card.last_four_digits,
            closing_day=new_card.closing_day,
            due_day=new_card.due_day,
            credit_limit=new_card.credit_limit,
        )
        self.session.add(card)
        self.session.commit()
        saved = self.fetch_one(card_id=card.card_id, user_id=user_id)
        assert saved is not None
        return saved

    def fetch_one(self, card_id: int, user_id: int) -> CardEntity | None:
        query = self._cards_of(user_id).where(CreditCard.card_id == card_id)
        card = self.session.execute(query).scalar_one_or_none()
        return self._to_entity(card) if card else None

    def fetch_all(
        self, user_id: int, account_id: int | None, limit: int, offset: int
    ) -> tuple[list[CardEntity], int]:
        query = self._cards_of(user_id)
        if account_id is not None:
            query = query.where(CreditCard.account_id == account_id)
        count_query = select(func.count()).select_from(query.subquery())
        total_count = self.session.execute(count_query).scalar() or 0
        page_query = query.order_by(CreditCard.card_id.asc()).limit(limit).offset(offset)
        cards = self.session.execute(page_query).scalars().all()
        return [self._to_entity(card) for card in cards], total_count

    def update(self, card_id: int, user_id: int, edit_card: PartialUpdateCard) -> CardEntity:
        card = self._get_card_dao(card_id=card_id, user_id=user_id)
        if edit_card.account_id is not None:
            card.account_id = edit_card.account_id
        if edit_card.name is not None:
            card.name = edit_card.name
        if edit_card.clear_last_four_digits:
            card.last_four_digits = None
        elif edit_card.last_four_digits is not None:
            card.last_four_digits = edit_card.last_four_digits
        if edit_card.closing_day is not None:
            card.closing_day = edit_card.closing_day
        if edit_card.due_day is not None:
            card.due_day = edit_card.due_day
        if edit_card.clear_credit_limit:
            card.credit_limit = None
        elif edit_card.credit_limit is not None:
            card.credit_limit = edit_card.credit_limit
        self.session.commit()
        updated = self.fetch_one(card_id=card_id, user_id=user_id)
        assert updated is not None
        return updated

    def delete(self, card_id: int, user_id: int) -> None:
        card = self._get_card_dao(card_id=card_id, user_id=user_id)
        self.session.delete(card)
        self.session.commit()

    def has_invoices(self, card_id: int) -> bool:
        query = select(exists().where(Invoice.card_id == card_id))
        return bool(self.session.execute(query).scalar())

    def account_has_cards(self, account_id: int) -> bool:
        query = select(exists().where(CreditCard.account_id == account_id))
        return bool(self.session.execute(query).scalar())
