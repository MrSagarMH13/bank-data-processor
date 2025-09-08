#!/usr/bin/env python3
"""
Monthly Report Generator
Generates monthly financial reports for bank accounts
"""

import psycopg2
from psycopg2.extras import RealDictCursor
import logging
from datetime import datetime, date
from typing import Dict, List, Optional
import os
from dataclasses import dataclass
from decimal import Decimal

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

@dataclass
class MonthlyReportData:
    """Data structure for monthly report"""
    account_id: int
    account_name: str
    account_uid: str
    month: date
    total_income: Decimal
    total_expenses: Decimal
    net_amount: Decimal
    transaction_count: int
    category_breakdown: Dict[str, Dict[str, any]]
    anomalous_transactions: List[Dict]

class MonthlyReportGenerator:
    def __init__(self, db_config: Dict[str, str]):
        """
        Initialize the report generator
        
        Args:
            db_config: Database connection configuration
        """
        self.db_config = db_config
        self.connection = None
    
    def connect_db(self):
        """Establish database connection"""
        try:
            self.connection = psycopg2.connect(**self.db_config)
            logger.info("Database connection established")
        except Exception as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
    
    def close_db(self):
        """Close database connection"""
        if self.connection:
            self.connection.close()
            logger.info("Database connection closed")
    
    def get_accounts(self) -> List[Dict]:
        """Get all accounts from database"""
        cursor = self.connection.cursor(cursor_factory=RealDictCursor)
        try:
            cursor.execute(
                """
                SELECT id, uid, name, currency, details, product
                FROM accounts
                ORDER BY name
                """
            )
            accounts = cursor.fetchall()
            return [dict(account) for account in accounts]
        except Exception as e:
            logger.error(f"Failed to fetch accounts: {e}")
            raise
        finally:
            cursor.close()
    
    def get_available_years(self) -> List[int]:
        """Get available years from transaction data"""
        cursor = self.connection.cursor(cursor_factory=RealDictCursor)
        try:
            cursor.execute(
                """
                SELECT DISTINCT EXTRACT(YEAR FROM transaction_date) as year
                FROM transactions
                ORDER BY year DESC
                """
            )
            results = cursor.fetchall()
            return [int(row['year']) for row in results]
        except Exception as e:
            logger.error(f"Failed to fetch available years: {e}")
            raise
        finally:
            cursor.close()
    
    def get_monthly_summary(self, account_id: int, year: int, month: int) -> Dict:
        """Get monthly summary for a specific account"""
        cursor = self.connection.cursor(cursor_factory=RealDictCursor)
        try:
            cursor.execute(
                """
                SELECT 
                    COUNT(*) as total_transactions,
                    SUM(CASE WHEN credit_debit_indicator = 'CRDT' THEN amount ELSE 0 END) as total_income,
                    SUM(CASE WHEN credit_debit_indicator = 'DBIT' THEN amount ELSE 0 END) as total_expenses,
                    SUM(CASE WHEN credit_debit_indicator = 'CRDT' THEN amount ELSE -amount END) as net_amount
                FROM transactions
                WHERE account_id = %s 
                    AND EXTRACT(YEAR FROM transaction_date) = %s 
                    AND EXTRACT(MONTH FROM transaction_date) = %s
                """,
                (account_id, year, month)
            )
            result = cursor.fetchone()
            return dict(result) if result else {
                'total_transactions': 0,
                'total_income': Decimal('0'),
                'total_expenses': Decimal('0'),
                'net_amount': Decimal('0')
            }
        except Exception as e:
            logger.error(f"Failed to fetch monthly summary: {e}")
            raise
        finally:
            cursor.close()
    
    def get_category_breakdown(self, account_id: int, year: int, month: int) -> Dict[str, Dict]:
        """Get transaction breakdown by category"""
        cursor = self.connection.cursor(cursor_factory=RealDictCursor)
        try:
            cursor.execute(
                """
                SELECT 
                    tc.name as category_name,
                    COUNT(*) as transaction_count,
                    SUM(CASE WHEN t.credit_debit_indicator = 'CRDT' THEN t.amount ELSE 0 END) as income,
                    SUM(CASE WHEN t.credit_debit_indicator = 'DBIT' THEN t.amount ELSE 0 END) as expenses,
                    SUM(CASE WHEN t.credit_debit_indicator = 'CRDT' THEN t.amount ELSE -t.amount END) as net_amount
                FROM transactions t
                JOIN transaction_categories tc ON t.category_id = tc.id
                WHERE t.account_id = %s 
                    AND EXTRACT(YEAR FROM t.transaction_date) = %s 
                    AND EXTRACT(MONTH FROM t.transaction_date) = %s
                GROUP BY tc.name
                ORDER BY net_amount DESC
                """,
                (account_id, year, month)
            )
            results = cursor.fetchall()
            
            breakdown = {}
            for row in results:
                breakdown[row['category_name']] = {
                    'transaction_count': row['transaction_count'],
                    'income': row['income'] or Decimal('0'),
                    'expenses': row['expenses'] or Decimal('0'),
                    'net_amount': row['net_amount'] or Decimal('0')
                }
            
            return breakdown
        except Exception as e:
            logger.error(f"Failed to fetch category breakdown: {e}")
            raise
        finally:
            cursor.close()
    
    def get_anomalous_transactions(self, account_id: int, year: int, month: int) -> List[Dict]:
        """Get anomalous transactions for the month"""
        cursor = self.connection.cursor(cursor_factory=RealDictCursor)
        try:
            cursor.execute(
                """
                SELECT 
                    t.id,
                    t.transaction_date,
                    t.amount,
                    t.currency,
                    t.credit_debit_indicator,
                    t.remittance_information,
                    t.anomaly_reason,
                    tc.name as category_name
                FROM transactions t
                JOIN transaction_categories tc ON t.category_id = tc.id
                WHERE t.account_id = %s 
                    AND t.is_anomalous = TRUE
                    AND EXTRACT(YEAR FROM t.transaction_date) = %s 
                    AND EXTRACT(MONTH FROM t.transaction_date) = %s
                ORDER BY t.transaction_date DESC
                """,
                (account_id, year, month)
            )
            results = cursor.fetchall()
            return [dict(row) for row in results]
        except Exception as e:
            logger.error(f"Failed to fetch anomalous transactions: {e}")
            raise
        finally:
            cursor.close()
    
    def get_recent_transactions(self, account_id: int, year: int, month: int, limit: int = 10) -> List[Dict]:
        """Get recent transactions for the month"""
        cursor = self.connection.cursor(cursor_factory=RealDictCursor)
        try:
            cursor.execute(
                """
                SELECT 
                    t.id,
                    t.transaction_date,
                    t.amount,
                    t.currency,
                    t.credit_debit_indicator,
                    t.remittance_information,
                    t.is_anomalous,
                    tc.name as category_name
                FROM transactions t
                JOIN transaction_categories tc ON t.category_id = tc.id
                WHERE t.account_id = %s 
                    AND EXTRACT(YEAR FROM t.transaction_date) = %s 
                    AND EXTRACT(MONTH FROM t.transaction_date) = %s
                ORDER BY t.transaction_date DESC, t.id DESC
                LIMIT %s
                """,
                (account_id, year, month, limit)
            )
            results = cursor.fetchall()
            return [dict(row) for row in results]
        except Exception as e:
            logger.error(f"Failed to fetch recent transactions: {e}")
            raise
        finally:
            cursor.close()
    
    def generate_monthly_report(self, account_id: int, year: int, month: int) -> MonthlyReportData:
        """Generate complete monthly report for an account"""
        try:
            self.connect_db()
            
            # Get account info
            cursor = self.connection.cursor(cursor_factory=RealDictCursor)
            cursor.execute(
                "SELECT id, uid, name FROM accounts WHERE id = %s",
                (account_id,)
            )
            account = cursor.fetchone()
            cursor.close()
            
            if not account:
                raise ValueError(f"Account with ID {account_id} not found")
            
            # Get monthly summary
            summary = self.get_monthly_summary(account_id, year, month)
            
            # Get category breakdown
            category_breakdown = self.get_category_breakdown(account_id, year, month)
            
            # Get anomalous transactions
            anomalous_transactions = self.get_anomalous_transactions(account_id, year, month)
            
            # Create report data
            report = MonthlyReportData(
                account_id=account['id'],
                account_name=account['name'],
                account_uid=account['uid'],
                month=date(year, month, 1),
                total_income=summary['total_income'],
                total_expenses=summary['total_expenses'],
                net_amount=summary['net_amount'],
                transaction_count=summary['total_transactions'],
                category_breakdown=category_breakdown,
                anomalous_transactions=anomalous_transactions
            )
            
            logger.info(f"Generated monthly report for account {account['name']} ({year}-{month:02d})")
            return report
            
        except Exception as e:
            logger.error(f"Failed to generate monthly report: {e}")
            raise
        finally:
            self.close_db()
    
    def generate_all_accounts_report(self, year: int, month: int) -> List[MonthlyReportData]:
        """Generate monthly reports for all accounts"""
        try:
            self.connect_db()
            accounts = self.get_accounts()
            reports = []
            
            for account in accounts:
                try:
                    report = self.generate_monthly_report(account['id'], year, month)
                    reports.append(report)
                except Exception as e:
                    logger.error(f"Failed to generate report for account {account['name']}: {e}")
                    continue
            
            return reports
            
        except Exception as e:
            logger.error(f"Failed to generate reports for all accounts: {e}")
            raise
        finally:
            self.close_db()
    
    def format_report_text(self, report: MonthlyReportData) -> str:
        """Format report as text"""
        text = f"""
=== MONTHLY REPORT ===
Account: {report.account_name} ({report.account_uid})
Month: {report.month.strftime('%B %Y')}

--- SUMMARY ---
Total Income: {report.total_income:,.2f} SEK
Total Expenses: {report.total_expenses:,.2f} SEK
Net Amount: {report.net_amount:,.2f} SEK
Total Transactions: {report.transaction_count}

--- CATEGORY BREAKDOWN ---
"""
        
        for category, data in report.category_breakdown.items():
            text += f"{category}:\n"
            text += f"  Transactions: {data['transaction_count']}\n"
            text += f"  Income: {data['income']:,.2f} SEK\n"
            text += f"  Expenses: {data['expenses']:,.2f} SEK\n"
            text += f"  Net: {data['net_amount']:,.2f} SEK\n\n"
        
        if report.anomalous_transactions:
            text += "--- ANOMALOUS TRANSACTIONS ---\n"
            for tx in report.anomalous_transactions:
                direction = "Credit" if tx['credit_debit_indicator'] == 'CRDT' else "Debit"
                text += f"{tx['transaction_date']}: {direction} {tx['amount']:,.2f} {tx['currency']}\n"
                text += f"  Description: {tx['remittance_information']}\n"
                text += f"  Reason: {tx['anomaly_reason']}\n\n"
        
        return text

def main():
    """Main function for testing report generation"""
    # Database configuration
    db_config = {
        'host': os.getenv('DB_HOST', 'localhost'),
        'port': os.getenv('DB_PORT', '5432'),
        'database': os.getenv('DB_NAME', 'bank_data_system'),
        'user': os.getenv('DB_USER', 'mgs'),
        'password': os.getenv('DB_PASSWORD', 'root')
    }
    
    # Create report generator
    generator = MonthlyReportGenerator(db_config)
    
    try:
        # Generate report for September 2024
        reports = generator.generate_all_accounts_report(2024, 9)
        
        for report in reports:
            print(generator.format_report_text(report))
            print("=" * 50)
        
        print(f"Generated {len(reports)} reports successfully!")
        
    except Exception as e:
        print(f"Report generation failed: {e}")
        return 1
    
    return 0

if __name__ == '__main__':
    exit(main())