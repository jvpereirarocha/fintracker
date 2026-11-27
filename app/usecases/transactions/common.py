from datetime import date, datetime
from uuid import uuid4

from app.domain.abstractions.repositories import AbstractAccountRepository, AbstractCardRepository
from app.domain.business_logic.payments import (
    add_months,
    installment_cycle,
    split_installments,
    validate_payment,
)
from app.domain.entities.cards import CardEntity
from app.domain.entities.transactions import InvoiceTarget, SaveTransaction, TransactionRow
from app.domain.exceptions.accounts import AccountNotFoundException
from app.domain.exceptions.cards import CardNotFoundException
from app.domain.value_objects.transactions import (
    PaymentMethod,
    TransactionStatus,
    TypeOfTransaction,
)

PAID_GROUP_MESSAGE = "A compra pertence a uma fatura paga e não pode ser alterada"


def _day(value: datetime | date) -> date:
    """SaveTransaction carries the DTO's datetimes; rows store dates"""
    return value.date() if isinstance(value, datetime) else value


def resolve_links(
    transaction: SaveTransaction,
    user_id: int,
    account_repo: AbstractAccountRepository,
    card_repo: AbstractCardRepository,
) -> CardEntity | None:
    """Validates the payment fields and that the account/card are the user's; returns the card"""
    validate_payment(
        type_of_transaction=TypeOfTransaction(transaction.type_of_transaction),
        payment_method=transaction.payment_method,
        account_id=transaction.account_id,
        card_id=transaction.card_id,
        installments=transaction.installments,
    )
    if transaction.account_id is not None:
        account = account_repo.fetch_one(account_id=transaction.account_id, user_id=user_id)
        if account is None:
            raise AccountNotFoundException(f"Account with id {transaction.account_id} not found")
    if transaction.card_id is None:
        return None
    card = card_repo.fetch_one(card_id=transaction.card_id, user_id=user_id)
    if card is None:
        raise CardNotFoundException(f"Card with id {transaction.card_id} not found")
    return card


def build_rows(
    transaction: SaveTransaction, category_id: int, card: CardEntity | None
) -> tuple[TransactionRow, ...]:
    """
    One row as given for legacy/cash/pix; for a card purchase one row per installment, stored
    not_paid and allocated to its invoice (the client status and due date are ignored)
    """
    registration_date = _day(transaction.registration_date)
    if card is None or transaction.payment_method != PaymentMethod.CREDIT_CARD:
        return (
            TransactionRow(
                description=transaction.description,
                amount=transaction.amount,
                type_of_transaction=TypeOfTransaction(transaction.type_of_transaction),
                status=TransactionStatus(transaction.transaction_status),
                registration_date=registration_date,
                due_date=_day(transaction.due_date) if transaction.due_date else None,
                category_id=category_id,
                payment_method=transaction.payment_method,
                account_id=transaction.account_id,
            ),
        )

    count = transaction.installments
    amounts = split_installments(transaction.amount, count) if count > 1 else [transaction.amount]
    group_id = uuid4() if count > 1 else None
    # cycles first: they reject dates past year 9999, and each installment's registration date
    # is never after its invoice's due date, so add_months below cannot overflow
    cycles = [
        installment_cycle(registration_date, card.closing_day, card.due_day, number)
        for number in range(1, count + 1)
    ]
    return tuple(
        TransactionRow(
            description=transaction.description,
            amount=amount,
            type_of_transaction=TypeOfTransaction.EXPENSE,
            status=TransactionStatus.NOT_PAID,
            registration_date=add_months(registration_date, number - 1),
            due_date=None,
            category_id=category_id,
            payment_method=PaymentMethod.CREDIT_CARD,
            card_id=card.card_id,
            invoice=InvoiceTarget(card_id=card.card_id, cycle=cycle),
            installment_group_id=group_id,
            installment_number=number if count > 1 else None,
            installment_total=count if count > 1 else None,
        )
        for number, (amount, cycle) in enumerate(zip(amounts, cycles, strict=True), start=1)
    )
