# src/controllers/vendor_controller.py

from sqlalchemy.orm import Session
from models import Vendor, Supplier, VendorCreditTransaction  # Ensure VendorCreditTransaction is imported
from utils.logger import logging, setup_logging

logger = logging.getLogger(__name__)


class VendorController:
    def __init__(self, session: Session):
        self.session = session

    def add_vendor(self, name, contact_person, phone, email, address, credit_limit, notes, supplier_ids=None):
        """
        Adds a new vendor to the database with optional supplier associations.

        :param name: Name of the vendor.
        :param contact_person: Contact person for the vendor.
        :param phone: Phone number.
        :param email: Email address.
        :param address: Physical address.
        :param credit_limit: Credit limit for the vendor.
        :param notes: Additional notes.
        :param supplier_ids: List of supplier IDs to associate with the vendor.
        :return: The newly created Vendor object.
        """
        try:
            new_vendor = Vendor(
                name=name,
                contact_person=contact_person,
                phone=phone,
                email=email,
                address=address,
                credit_limit=credit_limit,
                current_credit=0.0,  # Initialize current credit to zero
                notes=notes
            )
            if supplier_ids:
                # Fetch suppliers based on provided IDs
                suppliers = self.session.query(Supplier).filter(Supplier.id.in_(supplier_ids)).all()
                new_vendor.suppliers.extend(suppliers)
            self.session.add(new_vendor)
            self.session.commit()
            logger.info(f"Added new vendor: {name}")
            return new_vendor
        except Exception as e:
            self.session.rollback()
            logger.error(f"Error adding vendor: {e}")
            raise e

    def edit_vendor(self, vendor_id, name, contact_person, phone, email, address, credit_limit, notes, supplier_ids=None):
        """
        Edits an existing vendor's details and updates supplier associations.

        :param vendor_id: ID of the vendor to edit.
        :param name: Updated name of the vendor.
        :param contact_person: Updated contact person.
        :param phone: Updated phone number.
        :param email: Updated email address.
        :param address: Updated physical address.
        :param credit_limit: Updated credit limit.
        :param notes: Updated notes.
        :param supplier_ids: List of supplier IDs to associate with the vendor.
        :return: The updated Vendor object or None if not found.
        """
        try:
            vendor = self.session.query(Vendor).filter(Vendor.id == vendor_id).first()
            if vendor:
                vendor.name = name
                vendor.contact_person = contact_person
                vendor.phone = phone
                vendor.email = email
                vendor.address = address
                vendor.credit_limit = credit_limit
                vendor.notes = notes
                if supplier_ids is not None:
                    # Clear existing supplier associations
                    vendor.suppliers.clear()
                    # Fetch and associate new suppliers
                    suppliers = self.session.query(Supplier).filter(Supplier.id.in_(supplier_ids)).all()
                    vendor.suppliers.extend(suppliers)
                self.session.commit()
                logger.info(f"Edited vendor: {name}")
                return vendor
            else:
                logger.warning(f"Vendor with ID {vendor_id} not found.")
                return None
        except Exception as e:
            self.session.rollback()
            logger.error(f"Error editing vendor: {e}")
            raise e

    def delete_vendor(self, vendor_id):
        """
        Deletes a vendor from the database.

        :param vendor_id: ID of the vendor to delete.
        :return: True if deletion was successful, False otherwise.
        """
        try:
            vendor = self.session.query(Vendor).filter(Vendor.id == vendor_id).first()
            if vendor:
                self.session.delete(vendor)
                self.session.commit()
                logger.info(f"Deleted vendor: {vendor.name}")
                return True
            else:
                logger.warning(f"Vendor with ID {vendor_id} not found.")
                return False
        except Exception as e:
            self.session.rollback()
            logger.error(f"Error deleting vendor: {e}")
            raise e

    def get_all_vendors(self):
        """
        Retrieves all vendors from the database.

        :return: List of Vendor objects.
        """
        try:
            vendors = self.session.query(Vendor).all()
            return vendors
        except Exception as e:
            logger.error(f"Error fetching vendors: {e}")
            raise e

    def get_vendor_by_id(self, vendor_id):
        """
        Retrieves a vendor by its ID.

        :param vendor_id: ID of the vendor.
        :return: Vendor object or None if not found.
        """
        try:
            vendor = self.session.query(Vendor).filter(Vendor.id == vendor_id).first()
            return vendor
        except Exception as e:
            logger.error(f"Error fetching vendor by ID: {e}")
            raise e

    def get_all_suppliers(self):
        """
        Retrieves all suppliers from the database.

        :return: List of Supplier objects.
        """
        try:
            suppliers = self.session.query(Supplier).order_by(Supplier.name).all()
            return suppliers
        except Exception as e:
            logger.error(f"Error fetching suppliers: {e}")
            raise e

    def assign_suppliers_to_vendor(self, vendor_id, supplier_ids):
        try:
            # Fetch the vendor by ID
            vendor = self.session.query(Vendor).get(vendor_id)
            if not vendor:
                return False, "Vendor not found"

            # Clear existing suppliers
            vendor.suppliers.clear()

            # Assign new suppliers to the vendor
            for supplier_id in supplier_ids:
                supplier = self.session.query(Supplier).get(supplier_id)
                if supplier:
                    vendor.suppliers.append(supplier)

            # Commit the changes
            self.session.commit()
            return True, "Suppliers assigned successfully"
        except Exception as e:
            self.session.rollback()
            logger.error(f"Error assigning suppliers to vendor: {e}")
            return False, str(e)

    def deduct_credit_from_vendor(self, vendor_id, amount, description=None):
        """
        Deducts credit from a vendor and logs the transaction.

        :param vendor_id: ID of the vendor.
        :param amount: Amount to deduct.
        :param description: Optional description for the transaction.
        :return: Tuple (success: bool, message: str).
        """
        try:
            vendor = self.session.query(Vendor).get(vendor_id)
            if not vendor:
                return False, "Vendor not found."
            
            
            
            # Update vendor's current credit
            vendor.current_credit -= amount
            
            # Create a new transaction with negative amount
            transaction = VendorCreditTransaction(
                vendor_id=vendor_id,
                amount=-amount,  # Negative amount for credit deduction
                description=description or "Credit deducted."
            )
            self.session.add(transaction)
            
            self.session.commit()
            logger.info(f"Vendor ID {vendor_id} credit decreased by PKR {amount}. New credit: PKR {vendor.current_credit}")
            return True, "Credit paid successfully."
        except Exception as e:
            self.session.rollback()
            logger.exception("Error deducting credit from vendor.")
            return False, str(e)

    def add_credit_to_vendor(self, vendor_id, amount, description=None):
        """
        Adds credit to a vendor and logs the transaction.

        :param vendor_id: ID of the vendor.
        :param amount: Amount to add.
        :param description: Optional description for the transaction.
        :return: Tuple (success: bool, message: str).
        """
        try:
            vendor = self.session.query(Vendor).get(vendor_id)
            if not vendor:
                return False, "Vendor not found."
            
            if (vendor.current_credit + amount) > vendor.credit_limit:
                return False, "Amount exceeds credit limit."
            
            # Update vendor's current credit
            vendor.current_credit += amount
            
            # Create a new transaction
            transaction = VendorCreditTransaction(
                vendor_id=vendor_id,
                amount=amount,  # Positive amount for credit addition
                description=description or "Credit added."
            )
            self.session.add(transaction)
            
            self.session.commit()
            logger.info(f"Vendor ID {vendor_id} credit increased by PKR {amount}. New credit: PKR {vendor.current_credit}")
            return True, "Credit received successfully."
        except Exception as e:
            self.session.rollback()
            logger.exception("Error adding credit to vendor.")
            return False, str(e)

    def get_vendor_transactions(self, vendor_id):
        """
        Retrieves all credit transactions for a specific vendor.

        :param vendor_id: ID of the vendor.
        :return: List of VendorCreditTransaction objects.
        """
        try:
            transactions = (
                self.session.query(VendorCreditTransaction)
                .filter(VendorCreditTransaction.vendor_id == vendor_id)
                .order_by(VendorCreditTransaction.transaction_date.desc())
                .all()
            )
            logger.info(f"Fetched {len(transactions)} transactions for Vendor ID {vendor_id}.")
            return transactions
        except Exception as e:
            logger.error(f"Error fetching transactions for Vendor ID {vendor_id}: {e}")
            raise e

    def close(self):
        """Closes the database session."""
        self.session.close()


