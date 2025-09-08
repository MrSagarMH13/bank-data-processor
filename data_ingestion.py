#!/usr/bin/env python3
"""
Bank Data Ingestion Pipeline
Reads JSON bank data and stores it in PostgreSQL database
"""

import json
import psycopg2
from psycopg2.extras import RealDictCursor
import logging
from datetime import datetime
from typing import Dict, List, Optional
import os
from decimal import Decimal

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class BankDataIngestion:
    def __init__(self, db_config: Dict[str, str]):
        """
        Initialize the data ingestion pipeline
        
        Args:
            db_config: Database connection configuration
        """
        self.db_config = db_config
        self.connection = None
        
    def connect_db(self):
        """Establish database connection"""
        try:
            self.connection = psycopg2.connect(**self.db_config)
            self.connection.autocommit = False
            logger.info("Database connection established")
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
    
    def close_db(self):
        """Close database connection"""
        if self.connection:
            self.connection.close()
            logger.info("Database connection closed")
    
    def load_json_data(self, file_path: str) -> Dict:
        """Load JSON data from file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                data = json.load(file)
            logger.info(f"Successfully loaded JSON data from {file_path}")
            return data
        except Exception as e:
            logger.error(f"Failed to load JSON data: {e}")
            raise
    
    def insert_bank(self, bank_data: Dict) -> int:
        """Insert bank data and return bank ID"""
        cursor = self.connection.cursor()
        try:
            # Check if bank already exists
            cursor.execute(
                "SELECT id FROM banks WHERE name = %s AND country = %s",
                (bank_data['name'], bank_data['country'])
            )
            existing_bank = cursor.fetchone()
            
            if existing_bank:
                logger.info(f"Bank {bank_data['name']} already exists")
                return existing_bank[0]
            
            # Insert new bank
            cursor.execute(
                """
                INSERT INTO banks (name, country, logo)
                VALUES (%s, %s, %s)
                RETURNING id
                """,
                (bank_data['name'], bank_data['country'], bank_data.get('logo'))
            )
            bank_id = cursor.fetchone()[0]
            logger.info(f"Inserted bank: {bank_data['name']} with ID: {bank_id}")
            return bank_id
        except Exception as e:
            logger.error(f"Failed to insert bank: {e}")
            raise
        finally:
            cursor.close()
    
    def insert_account(self, account_data: Dict, bank_id: int) -> int:
        """Insert account data and return account ID"""
        cursor = self.connection.cursor()
        try:
            # Check if account already exists
            cursor.execute(
                "SELECT id FROM accounts WHERE uid = %s",
                (account_data['uid'],)
            )
            existing_account = cursor.fetchone()
            
            if existing_account:
                logger.info(f"Account {account_data['uid']} already exists")
                return existing_account[0]
            
            # Extract account identifiers
            account_id_data = account_data.get('account_id', {})
            iban = account_id_data.get('iban')
            bban = None
            if 'other' in account_id_data and account_id_data['other']:
                bban = account_id_data['other'].get('identification')
            
            # Extract account servicer info
            servicer = account_data.get('account_servicer', {})
            bic_fi = servicer.get('bic_fi')
            
            # Insert account
            cursor.execute(
                """
                INSERT INTO accounts (
                    uid, bank_id, name, usage, details, product, currency,
                    iban, bban, bic_fi, cash_account_type, identification_hash,
                    credit_limit, psu_status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    account_data['uid'], bank_id, account_data['name'],
                    account_data.get('usage'), account_data.get('details'),
                    account_data.get('product'), account_data['currency'],
                    iban, bban, bic_fi, account_data.get('cash_account_type'),
                    account_data.get('identification_hash'),
                    account_data.get('credit_limit'), account_data.get('psu_status')
                )
            )
            account_id = cursor.fetchone()[0]
            logger.info(f"Inserted account: {account_data['uid']} with ID: {account_id}")
            return account_id
        except Exception as e:
            logger.error(f"Failed to insert account: {e}")
            raise
        finally:
            cursor.close()
    
    def insert_balances(self, balances_data: List[Dict], account_id: int):
        """Insert balance data for an account"""
        cursor = self.connection.cursor()
        try:
            # Clear existing balances for this account
            cursor.execute("DELETE FROM balances WHERE account_id = %s", (account_id,))
            
            for balance_group in balances_data:
                if 'balances' in balance_group:
                    for balance in balance_group['balances']:
                        balance_amount = balance.get('balance_amount', {})
                        
                        # Parse reference date
                        ref_date = None
                        if balance.get('reference_date'):
                            ref_date = datetime.strptime(balance['reference_date'], '%Y-%m-%d').date()
                        
                        # Parse last change datetime
                        last_change = None
                        if balance.get('last_change_date_time'):
                            last_change = datetime.fromisoformat(balance['last_change_date_time'])
                        
                        cursor.execute(
                            """
                            INSERT INTO balances (
                                account_id, balance_name, balance_type, amount, currency,
                                reference_date, last_change_date_time, last_committed_transaction
                            )
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                            """,
                            (
                                account_id, balance.get('name'), balance.get('balance_type'),
                                balance_amount.get('amount'), balance_amount.get('currency'),
                                ref_date, last_change, balance.get('last_committed_transaction')
                            )
                        )
            logger.info(f"Inserted balances for account ID: {account_id}")
        except Exception as e:
            logger.error(f"Failed to insert balances: {e}")
            raise
        finally:
            cursor.close()
    
    def categorize_transaction(self, remittance_info: List[str]) -> int:
        """Categorize transaction based on remittance information"""
        if not remittance_info:
            return 6  # Other category
        
        description = ' '.join(remittance_info).lower()
        
        # Income patterns
        if any(keyword in description for keyword in ['salary', 'wage', 'income', 'from mom']):
            return 1  # Income
        
        # Internal transfer patterns
        if any(keyword in description for keyword in ['transfer', 'internal']):
            return 3  # Internal Transfer
        
        # Investment patterns
        if any(keyword in description for keyword in ['avanza', 'investment', 'stock']):
            return 4  # Investment
        
        # Savings patterns
        if any(keyword in description for keyword in ['savings', 'sparande']):
            return 5  # Savings
        
        # Default to expense for debit transactions, other for credit
        return 2  # Expense (will be adjusted based on credit/debit indicator)
    
    def detect_anomalies(self, transaction: Dict) -> tuple[bool, str]:
        """Detect if transaction is anomalous"""
        amount = transaction.get('transaction_amount', {}).get('amount', 0)
        
        # Check for large transactions (> 10,000 SEK)
        if amount > 10000:
            return True, f"Large transaction: {amount} SEK"
        
        return False, ""
    
    def insert_transactions(self, transactions_data: List[Dict], account_mapping: Dict[str, int]):
        """Insert transaction data"""
        cursor = self.connection.cursor()
        try:
            # Track for duplicate detection
            seen_transactions = set()
            
            for transaction in transactions_data:
                bank_account_id = transaction.get('bank_account_id')
                if bank_account_id not in account_mapping:
                    logger.warning(f"Account {bank_account_id} not found in mapping, skipping transaction")
                    continue
                
                account_id = account_mapping[bank_account_id]
                
                # Create transaction signature for duplicate detection
                tx_signature = (
                    bank_account_id,
                    transaction.get('entry_reference'),
                    transaction.get('transaction_date'),
                    transaction.get('transaction_amount', {}).get('amount')
                )
                
                is_duplicate = tx_signature in seen_transactions
                seen_transactions.add(tx_signature)
                
                # Categorize transaction
                category_id = self.categorize_transaction(transaction.get('remittance_information', []))
                
                # Adjust category based on credit/debit indicator
                credit_debit = transaction.get('credit_debit_indicator')
                if credit_debit == 'CRDT' and category_id == 2:  # Credit transaction defaulted to expense
                    category_id = 6  # Change to Other
                
                # Detect anomalies
                is_anomalous, anomaly_reason = self.detect_anomalies(transaction)
                if is_duplicate:
                    is_anomalous = True
                    anomaly_reason = "Duplicate transaction" + (f"; {anomaly_reason}" if anomaly_reason else "")
                
                # Parse dates
                transaction_date = datetime.strptime(transaction['transaction_date'], '%Y-%m-%d').date()
                booking_date = None
                value_date = None
                
                if transaction.get('booking_date'):
                    booking_date = datetime.strptime(transaction['booking_date'], '%Y-%m-%d').date()
                if transaction.get('value_date'):
                    value_date = datetime.strptime(transaction['value_date'], '%Y-%m-%d').date()
                
                # Insert transaction
                cursor.execute(
                    """
                    INSERT INTO transactions (
                        account_id, bank_account_id, entry_reference, status,
                        transaction_date, booking_date, value_date, amount, currency,
                        credit_debit_indicator, remittance_information, reference_number,
                        merchant_category_code, balance_after_transaction, category_id,
                        is_anomalous, anomaly_reason
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        account_id, bank_account_id, transaction.get('entry_reference'),
                        transaction.get('status'), transaction_date, booking_date, value_date,
                        transaction.get('transaction_amount', {}).get('amount'),
                        transaction.get('transaction_amount', {}).get('currency'),
                        credit_debit, '\n'.join(transaction.get('remittance_information', [])),
                        transaction.get('reference_number'), transaction.get('merchant_category_code'),
                        transaction.get('balance_after_transaction'), category_id,
                        is_anomalous, anomaly_reason if anomaly_reason else None
                    )
                )
                
                transaction_id = cursor.fetchone()[0]
                
                # Insert bank transaction code if present
                bank_tx_code = transaction.get('bank_transaction_code', {})
                if any(bank_tx_code.values()):
                    cursor.execute(
                        """
                        INSERT INTO bank_transaction_codes (transaction_id, code, sub_code, description)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (
                            transaction_id, bank_tx_code.get('code'),
                            bank_tx_code.get('sub_code'), bank_tx_code.get('description')
                        )
                    )
            
            logger.info(f"Inserted {len(transactions_data)} transactions")
        except Exception as e:
            logger.error(f"Failed to insert transactions: {e}")
            raise
        finally:
            cursor.close()
    
    def process_file(self, file_path: str):
        """Process a single JSON file"""
        try:
            # Load JSON data
            data = self.load_json_data(file_path)
            
            # Connect to database
            self.connect_db()
            
            # Insert bank
            bank_id = self.insert_bank(data['bank'])
            
            # Insert accounts and create mapping
            account_mapping = {}  # bank_account_id -> internal_account_id
            
            for account_data in data['accounts']:
                account_id = self.insert_account(account_data, bank_id)
                account_mapping[account_data['uid']] = account_id
                
                # Insert balances
                if 'balances' in account_data:
                    self.insert_balances(account_data['balances'], account_id)
            
            # Insert transactions
            if 'transactions' in data:
                self.insert_transactions(data['transactions'], account_mapping)
            
            # Commit transaction
            self.connection.commit()
            logger.info("Data ingestion completed successfully")
            
        except Exception as e:
            if self.connection:
                self.connection.rollback()
            logger.error(f"Data ingestion failed: {e}")
            raise
        finally:
            self.close_db()

    def process_multiple_files(self, file_paths: List[str]):
        """Process multiple JSON files in batch"""
        successful_files = []
        failed_files = []
        
        for file_path in file_paths:
            try:
                logger.info(f"Processing file: {file_path}")
                self.process_file(file_path)
                successful_files.append(file_path)
                logger.info(f"Successfully processed: {file_path}")
            except Exception as e:
                logger.error(f"Failed to process {file_path}: {e}")
                failed_files.append((file_path, str(e)))
        
        return {
            'successful': successful_files,
            'failed': failed_files,
            'total_processed': len(successful_files),
            'total_failed': len(failed_files)
        }
    
    def process_directory(self, directory_path: str, file_pattern: str = "*.json"):
        """Process all JSON files in a directory"""
        import glob
        
        pattern = os.path.join(directory_path, file_pattern)
        json_files = glob.glob(pattern)
        
        if not json_files:
            logger.warning(f"No JSON files found in {directory_path} matching pattern {file_pattern}")
            return {'successful': [], 'failed': [], 'total_processed': 0, 'total_failed': 0}
        
        logger.info(f"Found {len(json_files)} JSON files to process")
        return self.process_multiple_files(json_files)

def main():
    """Main function to run data ingestion"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Bank Data Ingestion Pipeline')
    parser.add_argument('--file', type=str, help='Single JSON file to process')
    parser.add_argument('--files', nargs='+', help='Multiple JSON files to process')
    parser.add_argument('--directory', type=str, help='Directory containing JSON files')
    parser.add_argument('--pattern', type=str, default='*.json', help='File pattern for directory processing')
    
    args = parser.parse_args()
    
    # Database configuration
    db_config = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': os.getenv('DB_PORT', '5432'),
        'database': os.getenv('DB_NAME', 'bank_data_system'),
        'user': os.getenv('DB_USER', 'postgres'),
        'password': os.getenv('DB_PASSWORD', 'password')
    }
    
    # Create ingestion pipeline
    ingestion = BankDataIngestion(db_config)
    
    try:
        if args.file:
            # Process single file
            ingestion.process_file(args.file)
            print(f"Successfully processed file: {args.file}")
        elif args.files:
            # Process multiple files
            result = ingestion.process_multiple_files(args.files)
            print(f"Batch processing completed:")
            print(f"  Successful: {result['total_processed']} files")
            print(f"  Failed: {result['total_failed']} files")
            if result['failed']:
                print("Failed files:")
                for file_path, error in result['failed']:
                    print(f"  - {file_path}: {error}")
        elif args.directory:
            # Process directory
            result = ingestion.process_directory(args.directory, args.pattern)
            print(f"Directory processing completed:")
            print(f"  Successful: {result['total_processed']} files")
            print(f"  Failed: {result['total_failed']} files")
            if result['failed']:
                print("Failed files:")
                for file_path, error in result['failed']:
                    print(f"  - {file_path}: {error}")
        else:
            # Default: process demo file
            json_file_path = '/Users/mgs/Documents/poc/task/demo-bank-data.json'
            ingestion.process_file(json_file_path)
            print("Data ingestion completed successfully!")
            
    except Exception as e:
        print(f"Data ingestion failed: {e}")
        return 1
    
    return 0

if __name__ == '__main__':
    exit(main())