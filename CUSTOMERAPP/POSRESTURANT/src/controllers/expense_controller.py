from datetime import datetime
from models import Expense, ExpenseTypeEnum, RegisterSession, RegisterSessionStatus
from sqlalchemy.exc import SQLAlchemyError

class ExpenseController:
    def __init__(self, session):
        self.session = session

    def add_expense(self, name, amount, remarks, date, expense_type ,user):
        """Add a new expense to the database."""
        try:
            # Normalize and map the expense type
            expense_type_enum = None
            for enum_item in ExpenseTypeEnum:
                if enum_item.value.lower() == expense_type.lower():
                    expense_type_enum = enum_item
                    break
            if not expense_type_enum:
                raise ValueError(f"Invalid expense type: '{expense_type}'")

            # Convert the date string to a Python date object
            date_obj = datetime.strptime(date, "%Y-%m-%d").date()
           
            # Fetch the current open register session
            register_session = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            if not register_session:
                raise Exception("No open register session found.")  # Ensure an open register session exists
            register_id=register_session.id
            # Create a new expense and link it to the register session
            new_expense = Expense(
                name=name,
                amount=amount,
                register_id=register_id,
                remarks=remarks,
                date=date_obj,  # Use the date object
                expense_type=expense_type_enum,
                user=user,  # The user who adds the expense
                register_session=register_session  # Link to the current register session
            )

            # Add and commit the expense
            self.session.add(new_expense)
            self.session.commit()
            return new_expense

        except ValueError as ve:
            # Handle invalid expense type errors
            self.session.rollback()
            error_message = f"Validation error: {str(ve)}"
            print(error_message)  # Log the error
            raise Exception(error_message)

        except SQLAlchemyError as e:
            self.session.rollback()
            error_message = f"Database error occurred: {str(e)}"
            print(error_message)  # Log the detailed error for debugging
            raise Exception("An error occurred while adding the expense. Please try again later.")

    def get_expenses(self):
        """Fetch all expenses from the database."""
        try:
            register_session = self.session.query(RegisterSession).filter_by(status=RegisterSessionStatus.open).first()
            current_register_id =register_session.id
            return self.session.query(Expense).filter_by(register_id=current_register_id).all()
        except SQLAlchemyError as e:
            raise Exception(f"Failed to fetch expenses: {str(e)}")

    def get_expenses_by_date_range(self, start_date, end_date):
        """Fetch expenses within a date range."""
        try:
            # Ensure that both start_date and end_date are datetime.date objects
            if isinstance(start_date, str):
                start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
            if isinstance(end_date, str):
                end_date = datetime.strptime(end_date, "%Y-%m-%d").date()

            # Query to fetch expenses within the date range
            expenses = self.session.query(Expense).filter(Expense.date >= start_date, Expense.date <= end_date).all()
            return expenses
        except SQLAlchemyError as e:
            raise Exception(f"Failed to retrieve expenses for the date range: {str(e)}")

    def get_expenses_with_filters(self, name=None, expense_type=None, start_date=None, end_date=None):
        """Fetch expenses based on filters."""
        try:
            query = self.session.query(Expense)

            if name and name != "All":
                query = query.filter(Expense.name == name)
            if expense_type and expense_type != "All":
                query = query.filter(Expense.expense_type == ExpenseTypeEnum(expense_type))
            if start_date:
                # Convert string to date if necessary
                if isinstance(start_date, str):
                    start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
                query = query.filter(Expense.date >= start_date)
            if end_date:
                # Convert string to date if necessary
                if isinstance(end_date, str):
                    end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
                query = query.filter(Expense.date <= end_date)

            return query.all()
        except SQLAlchemyError as e:
            raise Exception(f"Failed to fetch expenses with filters: {str(e)}")
        except ValueError as ve:
            raise Exception(f"Invalid filter value: {str(ve)}")

    def get_expense_by_id(self, expense_id):
        """Fetch a single expense by its ID."""
        try:
            expense = self.session.query(Expense).filter_by(id=expense_id).first()
            if not expense:
                raise Exception(f"No expense found with ID: {expense_id}")
            return expense
        except SQLAlchemyError as e:
            raise Exception(f"Failed to fetch expense: {str(e)}")

    def edit_expense(self, expense_id, name, amount, remarks, date, expense_type, user):
        """Edit an existing expense."""
        try:
            expense = self.get_expense_by_id(expense_id)
            if not expense:
                raise Exception(f"Expense with ID {expense_id} does not exist.")

            # Normalize and map the expense type
            expense_type_enum = None
            for enum_item in ExpenseTypeEnum:
                if enum_item.value.lower() == expense_type.lower():
                    expense_type_enum = enum_item
                    break
            if not expense_type_enum:
                raise ValueError(f"Invalid expense type: '{expense_type}'")

            # Convert the date string to a Python date object
            date_obj = datetime.strptime(date, "%Y-%m-%d").date()

            # Update expense details
            expense.name = name
            expense.amount = amount
            expense.remarks = remarks
            expense.date = date_obj
            expense.expense_type = expense_type_enum
            expense.user = user

            # Commit the changes
            self.session.commit()
            return expense

        except ValueError as ve:
            self.session.rollback()
            error_message = f"Validation error: {str(ve)}"
            print(error_message)
            raise Exception(error_message)

        except SQLAlchemyError as e:
            self.session.rollback()
            error_message = f"Database error occurred: {str(e)}"
            print(error_message)
            raise Exception("An error occurred while editing the expense. Please try again later.")

    def delete_expense(self, expense_id):
        """Delete an expense by its ID."""
        try:
            expense = self.get_expense_by_id(expense_id)
            if not expense:
                raise Exception(f"Expense with ID {expense_id} does not exist.")

            self.session.delete(expense)
            self.session.commit()
            return True

        except SQLAlchemyError as e:
            self.session.rollback()
            error_message = f"Database error occurred: {str(e)}"
            print(error_message)
            raise Exception("An error occurred while deleting the expense. Please try again later.")


