from decimal import Decimal

from sqlalchemy import Select, and_, case, exists, func, or_, select, union_all
from sqlalchemy.orm import Session as SQLAlchemySession

from app.domain.abstractions.repositories import AbstractAccountRepository
from app.domain.entities.accounts import AccountEntity, PartialUpdateAccount, SaveAccount
from app.domain.entities.banks import BankEntity
from app.domain.entities.cards import CardSummary
from app.domain.value_objects.accounts import AccountType
from app.domain.value_objects.transactions import (
    PaymentMethod,
    TransactionStatus,
    TypeOfTransaction,
)
from app.infra.database.orm_account import BankAccount
from app.infra.database.orm_bank import Bank
from app.infra.database.orm_card import CreditCard
from app.infra.database.orm_invoice import Invoice
from app.infra.database.orm_transaction import Transaction
from app.infra.repositories.invoices import _to_cents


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

    def _movements_by_account(self, account_ids: list[int]) -> dict[int, Decimal]:
        """
        One grouped query for the net movement of all the given accounts, counting only
        movements dated on/after each account's initial_balance_date:
        + received cash/pix income, - paid cash/pix expenses (by registration_date),
        - card purchases of paid invoices (by invoice.paid_at, on the card's account)
        """
        if not account_ids:
            return {}
        cash_or_pix = (
            select(
                Transaction.account_id.label("account_id"),
                case(
                    (
                        Transaction.type_of_transaction == TypeOfTransaction.INCOME.value,
                        Transaction.amount,
                    ),
                    else_=-Transaction.amount,
                ).label("signed_amount"),
            )
            .join(BankAccount, BankAccount.account_id == Transaction.account_id)
            .where(
                Transaction.account_id.in_(account_ids),
                Transaction.payment_method.in_([PaymentMethod.CASH.value, PaymentMethod.PIX.value]),
                Transaction.registration_date >= BankAccount.initial_balance_date,
                or_(
                    and_(
                        Transaction.type_of_transaction == TypeOfTransaction.INCOME.value,
                        Transaction.status == TransactionStatus.RECEIVED.value,
                    ),
                    and_(
                        Transaction.type_of_transaction == TypeOfTransaction.EXPENSE.value,
                        Transaction.status == TransactionStatus.ALREADY_PAID.value,
                    ),
                ),
            )
        )
        paid_card_purchases = (
            select(
                CreditCard.account_id.label("account_id"),
                (-Transaction.amount).label("signed_amount"),
            )
            .join(Invoice, Invoice.invoice_id == Transaction.invoice_id)
            .join(CreditCard, CreditCard.card_id == Transaction.card_id)
            .join(BankAccount, BankAccount.account_id == CreditCard.account_id)
            .where(
                CreditCard.account_id.in_(account_ids),
                Transaction.type_of_transaction == TypeOfTransaction.EXPENSE.value,
                Transaction.payment_method == PaymentMethod.CREDIT_CARD.value,
                Transaction.status == TransactionStatus.ALREADY_PAID.value,
                Invoice.paid_at >= BankAccount.initial_balance_date,
            )
        )
        movements = union_all(cash_or_pix, paid_card_purchases).subquery()
        query = select(movements.c.account_id, func.sum(movements.c.signed_amount)).group_by(
            movements.c.account_id
        )
        return {
            account_id: _to_cents(total) for account_id, total in self.session.execute(query).all()
        }

    @staticmethod
    def _to_entity(
        account: BankAccount,
        bank: Bank,
        cards: tuple[CardSummary, ...] = (),
        movements: Decimal = Decimal("0.00"),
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
            current_balance=account.initial_balance + movements,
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
        movements = self._movements_by_account([account.account_id]).get(
            account.account_id, Decimal("0.00")
        )
        return self._to_entity(account=account, bank=bank, cards=cards, movements=movements)

    def fetch_all(self, user_id: int, limit: int, offset: int) -> tuple[list[AccountEntity], int]:
        query = self._accounts_of(user_id)
        count_query = select(func.count()).select_from(query.subquery())
        total_count = self.session.execute(count_query).scalar() or 0
        page_query = query.order_by(BankAccount.account_id.asc()).limit(limit).offset(offset)
        rows = self.session.execute(page_query).all()
        account_ids = [account.account_id for account, _ in rows]
        cards = self._cards_by_account(account_ids)
        movements = self._movements_by_account(account_ids)
        entities = [
            self._to_entity(
                account=account,
                bank=bank,
                cards=cards.get(account.account_id, ()),
                movements=movements.get(account.account_id, Decimal("0.00")),
            )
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

    def has_transactions(self, account_id: int) -> bool:
        query = select(exists().where(Transaction.account_id == account_id))
        return bool(self.session.execute(query).scalar())

    def delete(self, account_id: int, user_id: int) -> None:
        account = self._get_account_dao(account_id=account_id, user_id=user_id)
        self.session.delete(account)
        self.session.commit()
