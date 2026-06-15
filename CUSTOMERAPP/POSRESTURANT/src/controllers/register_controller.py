from datetime import datetime
import logging
from sqlalchemy.orm import sessionmaker
from models import RegisterSession  # Assuming RegisterSession model exists
from PyQt5.QtCore import QDateTime

class RegisterController:
    def __init__(self, session):
        self.session = session  # SQLAlchemy session
        self.logger = logging.getLogger(__name__)

    def open_register(self):
        """Open a new register session."""
        try:
            # Check if a register session is already open
            existing_session = self.session.query(RegisterSession).filter_by(status='open').first()
            if existing_session:
                raise ValueError("A register session is already open.")

            # Convert QDateTime to Python date object (only the date portion)
            open_date = QDateTime.currentDateTime().date().toPython()  # Get only the date

            # Create new register session
            new_session = RegisterSession(
                status='open',
                opening_time=open_date,  # Use Python date object for opening time
                opening_cash_in_hand=0.0  # Initial cash in hand
            )
            self.session.add(new_session)
            self.session.commit()

            self.logger.info(f"Register session opened: {new_session.id}")
            return new_session  # Return the newly created session

        except Exception as e:
            self.session.rollback()
            self.logger.exception(f"Error opening register session: {e}")
            raise Exception(f"Error opening register session: {str(e)}")

    def close_register(self, register_id, cash_in_hand):
        """Close the register session and update it with closing time and cash details."""
        try:
            # Retrieve the register session by ID
            register_session = self.session.query(RegisterSession).filter_by(id=register_id, status='open').first()
            if not register_session:
                raise ValueError("No open register session found with the given ID.")

            # Convert QDateTime to Python date object (only the date portion) for closing date
            close_date = QDateTime.currentDateTime().date().toPython()  # Get only the date

            # Update the register session with closing details
            register_session.closing_time = close_date  # Set closing time (only date)
            register_session.cash_after_close = cash_in_hand  # Update cash after close
            register_session.status = 'closed'  # Change status to closed

            self.session.commit()

            self.logger.info(f"Register session closed: {register_session.id}")
            return register_session  # Return the updated session

        except Exception as e:
            self.session.rollback()
            self.logger.exception(f"Error closing register session: {e}")
            raise Exception(f"Error closing register session: {str(e)}")

    def get_register_history(self, start_date, end_date):
        """Fetch the register history within a specific date range."""
        try:
            # Ensure the start_date and end_date are datetime objects for accurate comparison
            if isinstance(start_date, str):
                start_date = datetime.strptime(start_date, "%Y-%m-%d").date()  # Convert string to date
            if isinstance(end_date, str):
                end_date = datetime.strptime(end_date, "%Y-%m-%d").date()  # Convert string to date

            # Query the register sessions based on the opening_time date range
            history = self.session.query(RegisterSession).filter(
                RegisterSession.opening_time >= start_date,
                RegisterSession.opening_time <= end_date
            ).all()

            # Additional filtering for sessions that might have been closed in the given range
            closed_sessions = self.session.query(RegisterSession).filter(
                RegisterSession.closing_time >= start_date,
                RegisterSession.closing_time <= end_date
            ).all()

            # Merge the open and closed sessions results
            history.extend(closed_sessions)

            self.logger.info(f"Register history loaded from {start_date} to {end_date}.")
            return history  # Return the fetched register history

        except Exception as e:
            self.logger.exception(f"Error fetching register history: {e}")
            raise Exception(f"Error fetching register history: {str(e)}")

    def get_register_balance(self, register_id):
        """Fetch the current balance of a specific register session."""
        try:
            register_session = self.session.query(RegisterSession).filter_by(id=register_id).first()
            if not register_session:
                raise ValueError("No register session found with the given ID.")

            # Calculate balance
            opening_balance = register_session.opening_cash_in_hand
            cash_sales = register_session.cash_sales if register_session.cash_sales else 0.0
            credit_sales = register_session.credit_sales if register_session.credit_sales else 0.0
            expenses = register_session.expenses if register_session.expenses else 0.0

            closing_balance = opening_balance + cash_sales - credit_sales - expenses

            self.logger.info(f"Register balance for session {register_id}: {closing_balance}")
            return closing_balance  # Return the calculated balance

        except Exception as e:
            self.logger.exception(f"Error fetching register balance: {e}")
            raise Exception(f"Error fetching register balance: {str(e)}")


