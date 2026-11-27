from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session as SQLAlchemySession

from app.domain.abstractions.repositories import AbstractAccountRepository
from app.domain.entities.accounts import AccountEntity, PartialUpdateAccount, SaveAccount
from app.domain.entities.banks import BankEntity
from app.domain.entities.cards import CardSummary
from app.domain.value_objects.accounts import AccountType
from app.infra.database.orm_account import BankAccount
from app.infra.database.orm_bank import Bank
from app.infra.database.orm_card import CreditCard


class AdapterAccountRepo(AbstractAccountRepository):
    """Every query is scoped by user_id: another user's account behaves as missing"""

    def __init__(self, session: SQLAlchemySession) -> None:
        self.session = session

    @staticmethod
    def _accounts_of(user_id: int) -> Select[tuple[BankAccount, Bank]]:
        return (
            select(BankAccount, Bank)
            .join(Bank, Bank.bank_id == BankAccount.bank_id)
            .where(BankAccount.user_id == user_id)
        )

    def _cards_by_account(self, account_ids: list[int]) -> dict[int, tuple[CardSummary, ...]]:
        """One query for the cards of all the given accounts"""
        if not account_ids:
            return {}
        query = (
            select(CreditCard)
            .where(CreditCard.account_id.in_(account_ids))
            .order_by(CreditCard.card_id.asc())
        )
        grouped: dict[int, list[CardSummary]] = {}
        for card in self.session.execute(query).scalars().all():
            grouped.setdefault(card.account_id, []).append(
                CardSummary(
                    card_id=card.card_id, name=card.name, last_four_digits=card.last_four_digits
                )
            )
        return {account_id: tuple(cards) for account_id, cards in grouped.items()}

    @staticmethod
    def _to_entity(
        account: BankAccount, bank: Bank, cards: tuple[CardSummary, ...] = ()
    ) -> AccountEntity:
        return AccountEntity(
            account_id=account.account_id,
            user_id=account.user_id,
            bank=BankEntity(
                bank_id=bank.bank_id,
                code=bank.code,
                ispb=bank.ispb,
                name=bank.name,
                full_name=bank.full_name,
            ),
            account_type=AccountType(account.account_type),
            nickname=account.nickname,
            initial_balance=account.initial_balance,
            initial_balance_date=account.initial_balance_date,
            # stage 1: no transaction is linked to an account yet
            current_balance=account.initial_balance,
            cards=cards,
        )

    def _get_account_dao(self, account_id: int, user_id: int) -> BankAccount:
        """It doesn't check if the account exists; the use case does"""
        query = select(BankAccount).where(
            (BankAccount.account_id == account_id) & (BankAccount.user_id == user_id)
        )
        return self.session.execute(query).scalar_one()

    def save(self, new_account: SaveAccount, user_id: int) -> AccountEntity:
        account = BankAccount(
            user_id=user_id,
            bank_id=new_account.bank_id,
            account_type=new_account.account_type.value,
            nickname=new_account.nickname,
            initial_balance=new_account.initial_balance,
            initial_balance_date=new_account.initial_balance_date,
        )
        self.session.add(account)
        self.session.commit()
        self.session.refresh(account)
        saved = self.fetch_one(account_id=account.account_id, user_id=user_id)
        assert saved is not None
        return saved

    def fetch_one(self, account_id: int, user_id: int) -> AccountEntity | None:
        query = self._accounts_of(user_id).where(BankAccount.account_id == account_id)
        row = self.session.execute(query).one_or_none()
        if not row:
            return None
        account, bank = row
        cards = self._cards_by_account([account.account_id]).get(account.account_id, ())
        return self._to_entity(account=account, bank=bank, cards=cards)

    def fetch_all(self, user_id: int, limit: int, offset: int) -> tuple[list[AccountEntity], int]:
        query = self._accounts_of(user_id)
        count_query = select(func.count()).select_from(query.subquery())
        total_count = self.session.execute(count_query).scalar() or 0
        page_query = query.order_by(BankAccount.account_id.asc()).limit(limit).offset(offset)
        rows = self.session.execute(page_query).all()
        cards = self._cards_by_account([account.account_id for account, _ in rows])
        entities = [
            self._to_entity(account=account, bank=bank, cards=cards.get(account.account_id, ()))
            for account, bank in rows
        ]
        return entities, total_count

    def update(
        self, account_id: int, user_id: int, edit_account: PartialUpdateAccount
    ) -> AccountEntity:
        account = self._get_account_dao(account_id=account_id, user_id=user_id)
        if edit_account.bank_id is not None:
            account.bank_id = edit_account.bank_id
        if edit_account.account_type is not None:
            account.account_type = edit_account.account_type.value
        if edit_account.clear_nickname:
            account.nickname = None
        elif edit_account.nickname is not None:
            account.nickname = edit_account.nickname
        if edit_account.initial_balance is not None:
            account.initial_balance = edit_account.initial_balance
        if edit_account.initial_balance_date is not None:
            account.initial_balance_date = edit_account.initial_balance_date
        self.session.commit()
        updated = self.fetch_one(account_id=account_id, user_id=user_id)
        assert updated is not None
        return updated

    def delete(self, account_id: int, user_id: int) -> None:
        account = self._get_account_dao(account_id=account_id, user_id=user_id)
        self.session.delete(account)
        self.session.commit()
