#!/usr/bin/env python3
"""
Data Loader for Bank Data Processing System

Loads and processes the actual demo-bank-data.json file,
converts it to a format suitable for the web dashboard.
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Any, Optional
from collections import defaultdict

class BankDataLoader:
    def __init__(self, json_file_path: str):
        self.json_file_path = json_file_path
        self.raw_data = None
        self.processed_accounts = []
        self.processed_transactions = {}
        
    def load_json_data(self) -> bool:
        """Load the JSON data from file"""
        try:
            with open(self.json_file_path, 'r', encoding='utf-8') as file:
                self.raw_data = json.load(file)
            print(f"✅ Loaded JSON data with {len(self.raw_data)} records")
            return True
        except FileNotFoundError:
            print(f"❌ File not found: {self.json_file_path}")
            return False
        except json.JSONDecodeError as e:
            print(f"❌ JSON decode error: {e}")
            return False
        except Exception as e:
            print(f"❌ Error loading data: {e}")
            return False
    
    def categorize_transaction(self, remittance_info: str, amount: float, credit_debit: str) -> str:
        """Categorize transactions based on remittance information and patterns"""
        if not remittance_info:
            return 'Other'
        
        remittance_lower = remittance_info.lower()
        
        # Income patterns
        income_keywords = ['salary', 'wage', 'income', 'payment received', 'refund', 'interest', 'dividend']
        if credit_debit == 'CRDT' and any(keyword in remittance_lower for keyword in income_keywords):
            return 'Income'
        
        # Fee patterns
        fee_keywords = ['fee', 'charge', 'commission', 'penalty', 'service charge']
        if any(keyword in remittance_lower for keyword in fee_keywords):
            return 'Fee'
        
        # Transfer patterns
        transfer_keywords = ['transfer', 'överföring', 'internal', 'between accounts']
        if any(keyword in remittance_lower for keyword in transfer_keywords):
            return 'Internal Transfer'
        
        # Investment patterns
        investment_keywords = ['investment', 'stock', 'fund', 'securities', 'trading']
        if any(keyword in remittance_lower for keyword in investment_keywords):
            return 'Investment'
        
        # Shopping/Expense patterns
        expense_keywords = ['purchase', 'payment', 'store', 'shop', 'market', 'restaurant', 'gas', 'fuel']
        if credit_debit == 'DBIT' and any(keyword in remittance_lower for keyword in expense_keywords):
            return 'Expense'
        
        # Default categorization based on credit/debit
        if credit_debit == 'CRDT':
            return 'Income'
        else:
            return 'Expense'
    
    def detect_anomaly(self, transaction: Dict[str, Any]) -> tuple[bool, Optional[str]]:
        """Detect if a transaction is anomalous"""
        amount = abs(transaction['amount'])
        transaction_date = datetime.fromisoformat(transaction['transaction_date'].replace('Z', '+00:00'))
        remittance = transaction.get('remittance_information', '')
        
        # High amount threshold (>50,000 SEK)
        if amount > 50000:
            return True, 'High Amount Transaction'
        
        # Round amounts above 10,000
        if amount >= 10000 and amount % 1000 == 0:
            return True, 'Round Amount'
        
        # Weekend large transactions (>20,000 SEK)
        if transaction_date.weekday() >= 5 and amount > 20000:
            return True, 'Weekend Large Transaction'
        
        # Very late night transactions (after 11 PM or before 5 AM) with high amounts
        if (transaction_date.hour >= 23 or transaction_date.hour <= 5) and amount > 15000:
            return True, 'Late Night Large Transaction'
        
        # Suspicious keywords in remittance
        suspicious_keywords = ['cash', 'atm withdrawal', 'gambling', 'casino']
        if any(keyword in remittance.lower() for keyword in suspicious_keywords) and amount > 5000:
            return True, 'Suspicious Activity'
        
        return False, None
    
    def process_data(self) -> bool:
        """Process the raw JSON data into structured format"""
        if not self.raw_data:
            print("❌ No data to process. Load data first.")
            return False
        
        # Extract accounts and transactions from the JSON structure
        accounts_info = self.raw_data.get('accounts', [])
        transactions_data = self.raw_data.get('transactions', [])
        
        print(f"📊 Found {len(accounts_info)} accounts and {len(transactions_data)} transactions")
        
        # Group transactions by bank account
        accounts_data = defaultdict(list)
        
        for transaction in transactions_data:
            bank_account_id = transaction.get('bank_account_id')
            if bank_account_id:
                accounts_data[bank_account_id].append(transaction)
        
        print(f"📊 Found {len(accounts_data)} unique accounts")
        
        # Create a mapping of account IDs to account info
        account_info_map = {}
        for acc_info in accounts_info:
            # Extract IBAN from account_id structure
            iban = acc_info.get('account_id', {}).get('iban', '')
            if iban:
                # Create a simplified account ID from IBAN
                account_id = iban.replace(' ', '').replace('-', '')
                account_info_map[account_id] = acc_info
        
        # Process each account
        for account_id, transactions in accounts_data.items():
            # Clean account ID for matching
            clean_account_id = account_id.replace(' ', '').replace('-', '')
            
            # Get account info from accounts array or use defaults
            acc_info = None
            for aid, info in account_info_map.items():
                if aid in clean_account_id or clean_account_id in aid:
                    acc_info = info
                    break
            
            if acc_info:
                iban = acc_info.get('account_id', {}).get('iban', account_id)
                account_name = acc_info.get('name', f'Account {account_id}')
                currency = acc_info.get('currency', 'SEK')
            else:
                iban = account_id
                account_name = f'Account {account_id}'
                currency = 'SEK'
            
            # Create account record
            account = {
                'account_id': account_id,
                'account_uid': f'uid-{account_id}',
                'account_name': account_name,
                'current_balance': 0.0,  # Will be calculated
                'currency': currency,
                'iban': iban
            }
            
            # Process transactions for this account
            processed_transactions = []
            running_balance = 0.0
            
            # Sort transactions by date
            sorted_transactions = sorted(transactions, key=lambda x: x.get('value_date', x.get('booking_date', '')))
            
            for i, tx in enumerate(sorted_transactions):
                # Extract transaction data
                tx_amount_data = tx.get('transaction_amount', {})
                amount = float(tx_amount_data.get('amount', 0))
                currency = tx_amount_data.get('currency', 'SEK')
                credit_debit = tx.get('credit_debit_indicator', 'DBIT')
                
                # Calculate running balance
                if credit_debit == 'CRDT':
                    running_balance += amount
                else:
                    running_balance -= amount
                
                # Format transaction date
                tx_date = tx.get('value_date') or tx.get('booking_date', '')
                if tx_date:
                    try:
                        # Parse and format the date
                        parsed_date = datetime.fromisoformat(tx_date.replace('Z', '+00:00'))
                        formatted_date = parsed_date.strftime('%Y-%m-%d %H:%M:%S')
                    except:
                        formatted_date = tx_date
                else:
                    formatted_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                
                # Get remittance information
                remittance_info = ''
                if 'remittance_information' in tx:
                    if isinstance(tx['remittance_information'], list):
                        remittance_info = ' '.join(tx['remittance_information'])
                    else:
                        remittance_info = str(tx['remittance_information'])
                
                # Categorize transaction
                category = self.categorize_transaction(remittance_info, amount, credit_debit)
                
                # Detect anomalies
                transaction_data = {
                    'amount': amount,
                    'transaction_date': formatted_date,
                    'remittance_information': remittance_info
                }
                is_anomalous, anomaly_reason = self.detect_anomaly(transaction_data)
                
                # Create processed transaction
                processed_tx = {
                    'transaction_id': f'TXN_{account_id}_{i+1:04d}',
                    'transaction_date': formatted_date,
                    'amount': amount,
                    'currency': currency,
                    'credit_debit_indicator': credit_debit,
                    'remittance_information': remittance_info,
                    'category_name': category,
                    'is_anomalous': is_anomalous,
                    'anomaly_reason': anomaly_reason,
                    'running_balance': running_balance
                }
                
                processed_transactions.append(processed_tx)
            
            # Update account balance
            account['current_balance'] = running_balance
            
            # Store processed data
            self.processed_accounts.append(account)
            self.processed_transactions[account_id] = processed_transactions
            
            print(f"✅ Processed account {account_id}: {len(processed_transactions)} transactions, balance: {running_balance:.2f} {currency}")
        
        return True
    
    def get_accounts(self) -> List[Dict[str, Any]]:
        """Get all processed accounts"""
        return self.processed_accounts
    
    def get_transactions(self, account_id: str, year: Optional[int] = None, month: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get transactions for a specific account, optionally filtered by year/month"""
        if account_id not in self.processed_transactions:
            return []
        
        transactions = self.processed_transactions[account_id]
        
        if year is None and month is None:
            return transactions
        
        # Filter by year/month
        filtered_transactions = []
        for tx in transactions:
            try:
                tx_date = datetime.strptime(tx['transaction_date'], '%Y-%m-%d %H:%M:%S')
                if year and tx_date.year != year:
                    continue
                if month and tx_date.month != month:
                    continue
                filtered_transactions.append(tx)
            except:
                continue
        
        return filtered_transactions
    
    def generate_monthly_report(self, account_id: str, year: int, month: int) -> Optional[Dict[str, Any]]:
        """Generate a monthly report for an account"""
        account = next((acc for acc in self.processed_accounts if acc['account_id'] == account_id), None)
        if not account:
            return None
        
        transactions = self.get_transactions(account_id, year, month)
        
        if not transactions:
            return {
                'account_id': account['account_id'],
                'account_uid': account['account_uid'],
                'account_name': account['account_name'],
                'month': f"{year}-{month:02d}",
                'total_income': 0,
                'total_expenses': 0,
                'net_amount': 0,
                'transaction_count': 0,
                'category_breakdown': {},
                'anomalous_transactions': []
            }
        
        # Calculate totals
        total_income = sum(tx['amount'] for tx in transactions if tx['credit_debit_indicator'] == 'CRDT')
        total_expenses = sum(tx['amount'] for tx in transactions if tx['credit_debit_indicator'] == 'DBIT')
        net_amount = total_income - total_expenses
        
        # Category breakdown
        category_breakdown = defaultdict(lambda: {
            'income': 0,
            'expenses': 0,
            'net_amount': 0,
            'transaction_count': 0
        })
        
        for tx in transactions:
            category = tx['category_name']
            category_breakdown[category]['transaction_count'] += 1
            
            if tx['credit_debit_indicator'] == 'CRDT':
                category_breakdown[category]['income'] += tx['amount']
            else:
                category_breakdown[category]['expenses'] += tx['amount']
        
        # Calculate net amounts for categories
        for category_data in category_breakdown.values():
            category_data['net_amount'] = category_data['income'] - category_data['expenses']
        
        # Get anomalous transactions
        anomalous_transactions = [tx for tx in transactions if tx['is_anomalous']]
        
        return {
            'account_id': account['account_id'],
            'account_uid': account['account_uid'],
            'account_name': account['account_name'],
            'month': f"{year}-{month:02d}",
            'total_income': total_income,
            'total_expenses': total_expenses,
            'net_amount': net_amount,
            'transaction_count': len(transactions),
            'category_breakdown': dict(category_breakdown),
            'anomalous_transactions': anomalous_transactions
        }
    
    def save_processed_data(self, output_file: str) -> bool:
        """Save processed data to JSON file for caching"""
        try:
            data = {
                'accounts': self.processed_accounts,
                'transactions': self.processed_transactions,
                'processed_at': datetime.now().isoformat()
            }
            
            with open(output_file, 'w', encoding='utf-8') as file:
                json.dump(data, file, indent=2, ensure_ascii=False)
            
            print(f"✅ Saved processed data to {output_file}")
            return True
        except Exception as e:
            print(f"❌ Error saving processed data: {e}")
            return False

# Global data loader instance
_data_loader = None

def get_data_loader() -> BankDataLoader:
    """Get or create the global data loader instance"""
    global _data_loader
    if _data_loader is None:
        json_file_path = os.path.join(os.path.dirname(__file__), 'task', 'demo-bank-data.json')
        _data_loader = BankDataLoader(json_file_path)
        
        # Load and process data
        if _data_loader.load_json_data():
            _data_loader.process_data()
        else:
            print("❌ Failed to load bank data")
    
    return _data_loader

if __name__ == '__main__':
    # Test the data loader
    loader = get_data_loader()
    
    accounts = loader.get_accounts()
    print(f"\n📊 Summary:")
    print(f"Total accounts: {len(accounts)}")
    
    for account in accounts:
        print(f"  - {account['account_name']}: {account['current_balance']:.2f} {account['currency']}")
        
        # Show sample transactions
        transactions = loader.get_transactions(account['account_id'])
        print(f"    Transactions: {len(transactions)}")
        
        if transactions:
            # Show recent transactions
            recent = sorted(transactions, key=lambda x: x['transaction_date'], reverse=True)[:3]
            for tx in recent:
                print(f"      {tx['transaction_date']}: {tx['amount']:.2f} {tx['currency']} - {tx['remittance_information'][:50]}...")
    
    # Save processed data
    output_file = os.path.join(os.path.dirname(__file__), 'processed_bank_data.json')
    loader.save_processed_data(output_file)