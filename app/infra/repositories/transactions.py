import calendar
from collections.abc import Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from uuid import UUID

from sqlalchemy import case, delete, exists, extract, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as SQLAlchemySession

from app.domain.abstractions.repositories import AbstractTransactionRepository
from app.domain.entities.transactions import (
    TransactionChanges,
    TransactionEntity,
    TransactionRow,
)
from app.domain.exceptions.base import BaseDomainException
from app.domain.exceptions.invoices import (
    InvoiceAlreadyPaidException,
    InvoiceCycleConflictException,
)
from app.domain.exceptions.transactions import (
    TransactionAlreadyExistsException,
    TransactionNotFoundException,
)
from app.domain.value_objects.dashboard import CategoryAmount, DashboardValues, MonthlyTotals
from app.domain.value_objects.transactions import (
    PaymentMethod,
    TransactionsFilter,
    TransactionsOrder,
    TransactionStatus,
    TypeOfTransaction,
)
from app.infra.database.orm_category import Category
from app.infra.database.orm_invoice import Invoice
from app.infra.database.orm_transaction import Transaction


class AdapterTransactionRepo(AbstractTransactionRepository):
    def __init__(self, session: SQLAlchemySession) -> None:
        self.session = session

    @staticmethod
    def _to_entity(
        transaction: Transaction, purchase: tuple[Decimal, date] | None = None
    ) -> TransactionEntity:
        return TransactionEntity(
            transaction_id=transaction.transaction_id,
            description=transaction.description,
            amount=transaction.amount,
            type_of_transaction=TypeOfTransaction(transaction.type_of_transaction),
            transaction_status=TransactionStatus(transaction.status),
            registration_date=transaction.registration_date,
            due_date=transaction.due_date,
            user_id=transaction.user_id,
            category_id=transaction.category_id,
            payment_method=(
                PaymentMethod(transaction.payment_method) if transaction.payment_method else None
            ),
            account_id=transaction.account_id,
            card_id=transaction.card_id,
            invoice_id=transaction.invoice_id,
            installment_group_id=transaction.installment_group_id,
            installment_number=transaction.installment_number,
            installment_total=transaction.installment_total,
            purchase_amount=purchase[0] if purchase else None,
            purchase_date=purchase[1] if purchase else None,
        )

    def _to_entities(self, transactions: Sequence[Transaction]) -> list[TransactionEntity]:
        """
        Entities with purchase_amount/purchase_date set on installments: one grouped query
        over the groups present gives each purchase's total and installment 1's date
        """
        group_ids = {t.installment_group_id for t in transactions if t.installment_group_id}
        purchases: dict[UUID, tuple[Decimal, date]] = {}
        if group_ids:
            query = (
                select(
                    Transaction.installment_group_id,
                    func.sum(Transaction.amount),
                    func.min(Transaction.registration_date),
                )
                .where(Transaction.installment_group_id.in_(group_ids))
                .where(Transaction.user_id.in_({t.user_id for t in transactions}))
                .group_by(Transaction.installment_group_id)
            )
            purchases = {
                group_id: (self._to_cents(total), first_date)
                for group_id, total, first_date in self.session.execute(query).all()
            }
        return [
            self._to_entity(
                t, purchases.get(t.installment_group_id) if t.installment_group_id else None
            )
            for t in transactions
        ]

    def _translate_integrity_error(self, exc: IntegrityError) -> TransactionAlreadyExistsException:
        self.session.rollback()
        return TransactionAlreadyExistsException(
            message="Já existe uma despesa com essa descrição e data de vencimento"
        )

    def _commit(self) -> None:
        """
        Commits the session, translating unique constraint violations
        (description_expense_due_date_idx) into a domain exception
        """
        try:
            self.session.commit()
        except IntegrityError as exc:
            raise self._translate_integrity_error(exc) from exc

    def _get_owned(self, transaction_id: int, user_id: int) -> Transaction | None:
        query = select(Transaction).where(
            (Transaction.transaction_id == transaction_id) & (Transaction.user_id == user_id)
        )
        return self.session.execute(statement=query).scalar_one_or_none()

    def fetch_one(self, transaction_id: int, user_id: int) -> TransactionEntity | None:
        transaction = self._get_owned(transaction_id=transaction_id, user_id=user_id)
        return self._to_entities([transaction])[0] if transaction else None

    def fetch_group(self, transaction_id: int, user_id: int) -> list[TransactionEntity]:
        transaction = self._get_owned(transaction_id=transaction_id, user_id=user_id)
        if transaction is None:
            return []
        if transaction.installment_group_id is None:
            return self._to_entities([transaction])
        query = (
            select(Transaction)
            .where(
                (Transaction.installment_group_id == transaction.installment_group_id)
                & (Transaction.user_id == user_id)
            )
            .order_by(Transaction.installment_number.asc(), Transaction.transaction_id.asc())
        )
        return self._to_entities(self.session.execute(query).scalars().all())

    def any_in_paid_invoice(self, transaction_ids: Sequence[int]) -> bool:
        if not transaction_ids:
            return False
        query = select(
            exists()
            .where(Transaction.invoice_id == Invoice.invoice_id)
            .where(Transaction.transaction_id.in_(transaction_ids))
            .where(Invoice.paid_at.is_not(None))
        )
        return bool(self.session.execute(query).scalar())

    def fetch_all(
        self,
        user_id: int,
        filters: TransactionsFilter,
        page: int,
        page_size: int,
    ) -> tuple[list[TransactionEntity], int]:
        query = select(Transaction).where(Transaction.user_id == user_id)
        if filters.month and filters.year:
            last_day = calendar.monthrange(filters.year, filters.month)[1]
            query = query.where(
                Transaction.registration_date >= date(filters.year, filters.month, 1)
            ).where(Transaction.registration_date <= date(filters.year, filters.month, last_day))
        elif filters.year:
            query = query.where(Transaction.registration_date >= date(filters.year, 1, 1)).where(
                Transaction.registration_date <= date(filters.year, 12, 31)
            )
        elif filters.month:
            query = query.where(extract("month", Transaction.registration_date) == filters.month)

        if filters.description:
            query = query.where(Transaction.description.ilike(f"%{filters.description}%"))
        if filters.type_of_transaction and filters.type_of_transaction == TypeOfTransaction.INCOME:
            query = query.where(Transaction.type_of_transaction == TypeOfTransaction.INCOME.value)
        elif (
            filters.type_of_transaction and filters.type_of_transaction == TypeOfTransaction.EXPENSE
        ):
            query = query.where(Transaction.type_of_transaction == TypeOfTransaction.EXPENSE.value)

        if filters.category:
            query = query.join(Category, Transaction.category_id == Category.category_id).where(
                func.lower(Category.name) == filters.category.lower()
            )

        if filters.status_of_transaction:
            query = query.where(Transaction.status == filters.status_of_transaction)

        if filters.account_id is not None:
            query = query.where(Transaction.account_id == filters.account_id)
        if filters.card_id is not None:
            query = query.where(Transaction.card_id == filters.card_id)
        if filters.payment_method is not None:
            query = query.where(Transaction.payment_method == filters.payment_method.value)

        count_query = select(func.count()).select_from(query.subquery())
        total_result = self.session.execute(statement=count_query)
        total_count = total_result.scalar() or 0

        offset = (page - 1) * page_size
        # transaction_id breaks ties, otherwise rows sharing a date could repeat or be skipped
        # across pages
        if filters.order_by == TransactionsOrder.ID:
            query = query.order_by(Transaction.transaction_id.desc())
        else:
            query = query.order_by(
                Transaction.registration_date.desc(), Transaction.transaction_id.desc()
            )
        query = query.limit(page_size).offset(offset)

        result = self.session.execute(statement=query)
        transactions: Sequence[Transaction] = result.scalars().all()
        return self._to_entities(transactions), total_count

    def _invoice_ids_of(self, transaction_ids: Sequence[int], user_id: int) -> set[int]:
        if not transaction_ids:
            return set()
        query = select(Transaction.invoice_id).where(
            Transaction.transaction_id.in_(transaction_ids)
            & (Transaction.user_id == user_id)
            & Transaction.invoice_id.is_not(None)
        )
        return {invoice_id for invoice_id in self.session.execute(query).scalars() if invoice_id}

    def _allocate(self, row: TransactionRow) -> tuple[int | None, date | None]:
        """(invoice_id, due_date) of the row: the invoice's for card rows, else the row's own"""
        if row.invoice is None:
            return None, row.due_date
        cycle = row.invoice.cycle
        query = select(Invoice).where(
            (Invoice.card_id == row.invoice.card_id)
            & (Invoice.reference_year == cycle.reference_year)
            & (Invoice.reference_month == cycle.reference_month)
        )
        invoice = self.session.execute(query).scalar_one_or_none()
        if invoice is None:
            invoice = Invoice(
                card_id=row.invoice.card_id,
                reference_year=cycle.reference_year,
                reference_month=cycle.reference_month,
                closing_date=cycle.closing_date,
                due_date=cycle.due_date,
            )
            self.session.add(invoice)
            self.session.flush()
        if invoice.paid_at is not None:
            raise InvoiceAlreadyPaidException("A compra cairia em uma fatura já paga")
        if row.registration_date > invoice.closing_date:
            raise InvoiceCycleConflictException(
                f"A compra cairia na fatura que vence em {invoice.due_date:%d/%m/%Y}, "
                f"já fechada em {invoice.closing_date:%d/%m/%Y}"
            )
        return invoice.invoice_id, invoice.due_date

    @staticmethod
    def _write(
        transaction: Transaction, row: TransactionRow, invoice_id: int | None, due: date | None
    ) -> None:
        """Order matters: the status and due_date validators read the fields set before them"""
        transaction.description = row.description
        transaction.amount = row.amount
        transaction.type_of_transaction = row.type_of_transaction
        transaction.status = row.status
        transaction.registration_date = row.registration_date  # type: ignore[assignment]
        transaction.due_date = due  # type: ignore[assignment]
        transaction.category_id = row.category_id
        transaction.payment_method = row.payment_method.value if row.payment_method else None
        transaction.account_id = row.account_id
        transaction.card_id = row.card_id
        transaction.invoice_id = invoice_id
        transaction.installment_group_id = row.installment_group_id
        transaction.installment_number = row.installment_number
        transaction.installment_total = row.installment_total

    def _insert(
        self, row: TransactionRow, user_id: int, invoice_id: int | None, due: date | None
    ) -> Transaction:
        transaction = Transaction(  # type: ignore[call-arg]
            description=row.description,
            amount=row.amount,
            type_of_transaction=row.type_of_transaction,
            registration_date=row.registration_date,
            due_date=due,
            user_id=user_id,
            category_id=row.category_id,
            status=row.status,
            invoice_id=invoice_id,
            payment_method=row.payment_method.value if row.payment_method else None,
            account_id=row.account_id,
            card_id=row.card_id,
            installment_group_id=row.installment_group_id,
            installment_number=row.installment_number,
            installment_total=row.installment_total,
        )
        self.session.add(transaction)
        return transaction

    def apply(self, changes: TransactionChanges) -> list[TransactionEntity]:
        user_id = changes.user_id
        try:
            touched_ids = list(changes.delete_ids)
            if changes.update_id is not None:
                touched_ids.append(changes.update_id)
            touched_invoice_ids = self._invoice_ids_of(touched_ids, user_id)

            allocations = [self._allocate(row) for row in changes.rows]

            written: list[Transaction] = []
            pending = list(zip(changes.rows, allocations, strict=True))
            if changes.update_id is not None and pending:
                target = self._get_owned(transaction_id=changes.update_id, user_id=user_id)
                if target is None:
                    raise TransactionNotFoundException(
                        f"Transaction with id {changes.update_id} not found"
                    )
                (row, (invoice_id, due)), pending = pending[0], pending[1:]
                self._write(target, row, invoice_id, due)
                written.append(target)
            for row, (invoice_id, due) in pending:
                written.append(self._insert(row, user_id, invoice_id, due))

            if changes.delete_ids:
                self.session.execute(
                    delete(Transaction)
                    .where(Transaction.transaction_id.in_(changes.delete_ids))
                    .where(Transaction.user_id == user_id)
                )
            self.session.flush()

            if touched_invoice_ids:
                self.session.execute(
                    delete(Invoice)
                    .where(Invoice.invoice_id.in_(touched_invoice_ids))
                    .where(Invoice.paid_at.is_(None))
                    .where(~exists().where(Transaction.invoice_id == Invoice.invoice_id))
                    .execution_options(synchronize_session=False)
                )
        except IntegrityError as exc:
            raise self._translate_integrity_error(exc) from exc
        except BaseDomainException:
            self.session.rollback()
            raise

        self._commit()
        return self._to_entities(written)

    def get_sum_of_transactions_by_interval(
        self,
        user_id: int,
        start_date: date,
        end_date: date,
    ) -> DashboardValues:
        result = self.session.execute(
            select(
                func.sum(
                    case(
                        (
                            Transaction.type_of_transaction == "expense",
                            Transaction.amount,
                        )  # type: ignore
                    )
                ).label("total_expense"),
                func.sum(
                    case(
                        (
                            Transaction.type_of_transaction == "income",
                            Transaction.amount,
                        )  # type: ignore
                    )
                ).label("total_income"),
            ).where(
                (Transaction.user_id == user_id)
                & (Transaction.registration_date >= start_date)
                & (Transaction.registration_date <= end_date)
            )
        ).first()

        total_expense: Decimal = (
            result.total_expense if result and result.total_expense else Decimal(0)
        )
        total_income: Decimal = (
            result.total_income if result and result.total_income else Decimal(0)
        )

        return DashboardValues(
            total_expense=total_expense,
            total_income=total_income,
        )

    @staticmethod
    def _to_cents(value: Decimal | float | None) -> Decimal:
        """Float column sums carry binary noise (1200.4999...), so round them to cents"""
        return Decimal(str(value or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def get_monthly_totals_by_year(self, user_id: int, year: int) -> list[MonthlyTotals]:
        """Totals of the months that have transactions; months without any are left out"""
        month = extract("month", Transaction.registration_date)
        statement = (
            select(
                month.label("month"),
                func.sum(
                    case(
                        (
                            Transaction.type_of_transaction == TypeOfTransaction.INCOME.value,
                            Transaction.amount,
                        )
                    )
                ).label("total_income"),
                func.sum(
                    case(
                        (
                            Transaction.type_of_transaction == TypeOfTransaction.EXPENSE.value,
                            Transaction.amount,
                        )
                    )
                ).label("total_expense"),
            )
            .where(
                (Transaction.user_id == user_id)
                & (Transaction.registration_date >= date(year, 1, 1))
                & (Transaction.registration_date <= date(year, 12, 31))
            )
            .group_by(month)
        )
        return [
            MonthlyTotals(
                month=int(row.month),
                income=self._to_cents(row.total_income),
                expense=self._to_cents(row.total_expense),
            )
            for row in self.session.execute(statement).all()
        ]

    def get_expenses_by_category(
        self, user_id: int, start_date: date, end_date: date
    ) -> list[CategoryAmount]:
        """Expense totals per category; uncategorized expenses come with category None"""
        statement = (
            select(Category.name.label("category"), func.sum(Transaction.amount).label("total"))
            .select_from(Transaction)
            .outerjoin(Category, Transaction.category_id == Category.category_id)
            .where(
                (Transaction.user_id == user_id)
                & (Transaction.type_of_transaction == TypeOfTransaction.EXPENSE.value)
                & (Transaction.registration_date >= start_date)
                & (Transaction.registration_date <= end_date)
            )
            .group_by(Transaction.category_id, Category.name)
        )
        return [
            CategoryAmount(category=row.category, amount=self._to_cents(row.total))
            for row in self.session.execute(statement).all()
        ]
