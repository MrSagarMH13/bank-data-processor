#!/usr/bin/env python3
"""
Anomaly Detection Module for Bank Transaction Processing

This module implements various anomaly detection algorithms to identify
suspicious or unusual transactions in bank data.
"""

import psycopg2
from psycopg2.extras import RealDictCursor
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import logging
from dataclasses import dataclass

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class AnomalyRule:
    """Represents an anomaly detection rule"""
    name: str
    description: str
    threshold: Optional[float] = None
    enabled: bool = True

class AnomalyDetector:
    """Main class for detecting anomalous transactions"""
    
    def __init__(self, db_config: Dict[str, str]):
        self.db_config = db_config
        self.rules = self._initialize_rules()
    
    def _initialize_rules(self) -> List[AnomalyRule]:
        """Initialize default anomaly detection rules"""
        return [
            AnomalyRule(
                name="high_amount",
                description="Transaction amount exceeds threshold",
                threshold=10000.0,  # 10,000 SEK
                enabled=True
            ),
            AnomalyRule(
                name="duplicate_transaction",
                description="Duplicate transaction detected",
                enabled=True
            ),
            AnomalyRule(
                name="unusual_frequency",
                description="Unusual transaction frequency",
                threshold=10.0,  # More than 10 transactions per hour
                enabled=True
            ),
            AnomalyRule(
                name="round_amount",
                description="Suspiciously round amount",
                enabled=True
            ),
            AnomalyRule(
                name="weekend_large_transaction",
                description="Large transaction on weekend",
                threshold=5000.0,  # 5,000 SEK on weekends
                enabled=True
            )
        ]
    
    def get_db_connection(self):
        """Create database connection"""
        return psycopg2.connect(
            host=self.db_config['host'],
            database=self.db_config['database'],
            user=self.db_config['user'],
            password=self.db_config['password'],
            port=self.db_config.get('port', 5432)
        )
    
    def detect_high_amount_transactions(self, threshold: float = 10000.0) -> List[Dict[str, Any]]:
        """Detect transactions with amounts above threshold"""
        query = """
        SELECT t.*, a.account_name, tc.category_name
        FROM transactions t
        JOIN accounts a ON t.account_id = a.account_id
        LEFT JOIN transaction_categories tc ON t.category_id = tc.category_id
        WHERE ABS(t.amount) > %s
        AND NOT EXISTS (
            SELECT 1 FROM anomalous_transactions at 
            WHERE at.transaction_id = t.transaction_id 
            AND at.anomaly_type = 'high_amount'
        )
        ORDER BY ABS(t.amount) DESC
        """
        
        with self.get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (threshold,))
                return [dict(row) for row in cur.fetchall()]
    
    def detect_duplicate_transactions(self, time_window_hours: int = 24) -> List[Dict[str, Any]]:
        """Detect duplicate transactions within a time window"""
        query = """
        WITH duplicate_groups AS (
            SELECT 
                account_id,
                amount,
                remittance_information,
                COUNT(*) as duplicate_count,
                ARRAY_AGG(transaction_id ORDER BY transaction_date) as transaction_ids,
                ARRAY_AGG(transaction_date ORDER BY transaction_date) as transaction_dates
            FROM transactions
            WHERE transaction_date >= NOW() - INTERVAL '%s hours'
            GROUP BY account_id, amount, remittance_information
            HAVING COUNT(*) > 1
        )
        SELECT 
            t.*,
            a.account_name,
            tc.category_name,
            dg.duplicate_count
        FROM duplicate_groups dg
        JOIN transactions t ON t.transaction_id = ANY(dg.transaction_ids)
        JOIN accounts a ON t.account_id = a.account_id
        LEFT JOIN transaction_categories tc ON t.category_id = tc.category_id
        WHERE NOT EXISTS (
            SELECT 1 FROM anomalous_transactions at 
            WHERE at.transaction_id = t.transaction_id 
            AND at.anomaly_type = 'duplicate_transaction'
        )
        ORDER BY dg.duplicate_count DESC, t.transaction_date DESC
        """
        
        with self.get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (time_window_hours,))
                return [dict(row) for row in cur.fetchall()]
    
    def detect_unusual_frequency(self, threshold: int = 10) -> List[Dict[str, Any]]:
        """Detect accounts with unusual transaction frequency"""
        query = """
        WITH hourly_counts AS (
            SELECT 
                account_id,
                DATE_TRUNC('hour', transaction_date) as hour_bucket,
                COUNT(*) as transactions_per_hour
            FROM transactions
            WHERE transaction_date >= NOW() - INTERVAL '7 days'
            GROUP BY account_id, DATE_TRUNC('hour', transaction_date)
            HAVING COUNT(*) > %s
        )
        SELECT 
            t.*,
            a.account_name,
            tc.category_name,
            hc.transactions_per_hour
        FROM hourly_counts hc
        JOIN transactions t ON t.account_id = hc.account_id 
            AND DATE_TRUNC('hour', t.transaction_date) = hc.hour_bucket
        JOIN accounts a ON t.account_id = a.account_id
        LEFT JOIN transaction_categories tc ON t.category_id = tc.category_id
        WHERE NOT EXISTS (
            SELECT 1 FROM anomalous_transactions at 
            WHERE at.transaction_id = t.transaction_id 
            AND at.anomaly_type = 'unusual_frequency'
        )
        ORDER BY hc.transactions_per_hour DESC, t.transaction_date DESC
        """
        
        with self.get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (threshold,))
                return [dict(row) for row in cur.fetchall()]
    
    def detect_round_amounts(self) -> List[Dict[str, Any]]:
        """Detect transactions with suspiciously round amounts"""
        query = """
        SELECT t.*, a.account_name, tc.category_name
        FROM transactions t
        JOIN accounts a ON t.account_id = a.account_id
        LEFT JOIN transaction_categories tc ON t.category_id = tc.category_id
        WHERE (
            ABS(t.amount) >= 1000 
            AND ABS(t.amount) % 1000 = 0
        ) OR (
            ABS(t.amount) >= 500 
            AND ABS(t.amount) % 500 = 0
            AND ABS(t.amount) >= 5000
        )
        AND NOT EXISTS (
            SELECT 1 FROM anomalous_transactions at 
            WHERE at.transaction_id = t.transaction_id 
            AND at.anomaly_type = 'round_amount'
        )
        ORDER BY ABS(t.amount) DESC
        """
        
        with self.get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query)
                return [dict(row) for row in cur.fetchall()]
    
    def detect_weekend_large_transactions(self, threshold: float = 5000.0) -> List[Dict[str, Any]]:
        """Detect large transactions occurring on weekends"""
        query = """
        SELECT t.*, a.account_name, tc.category_name
        FROM transactions t
        JOIN accounts a ON t.account_id = a.account_id
        LEFT JOIN transaction_categories tc ON t.category_id = tc.category_id
        WHERE ABS(t.amount) > %s
        AND EXTRACT(DOW FROM t.transaction_date) IN (0, 6)  -- Sunday = 0, Saturday = 6
        AND NOT EXISTS (
            SELECT 1 FROM anomalous_transactions at 
            WHERE at.transaction_id = t.transaction_id 
            AND at.anomaly_type = 'weekend_large_transaction'
        )
        ORDER BY ABS(t.amount) DESC
        """
        
        with self.get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, (threshold,))
                return [dict(row) for row in cur.fetchall()]
    
    def flag_anomalous_transaction(self, transaction_id: int, anomaly_type: str, 
                                 confidence_score: float = 1.0, details: str = None):
        """Flag a transaction as anomalous"""
        query = """
        INSERT INTO anomalous_transactions 
        (transaction_id, anomaly_type, confidence_score, details, detected_at)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (transaction_id, anomaly_type) DO UPDATE SET
            confidence_score = EXCLUDED.confidence_score,
            details = EXCLUDED.details,
            detected_at = EXCLUDED.detected_at
        """
        
        with self.get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (
                    transaction_id, anomaly_type, confidence_score, 
                    details, datetime.now()
                ))
                conn.commit()
    
    def run_all_detections(self) -> Dict[str, List[Dict[str, Any]]]:
        """Run all enabled anomaly detection rules"""
        results = {}
        
        for rule in self.rules:
            if not rule.enabled:
                continue
                
            logger.info(f"Running anomaly detection: {rule.name}")
            
            try:
                if rule.name == "high_amount":
                    anomalies = self.detect_high_amount_transactions(rule.threshold)
                elif rule.name == "duplicate_transaction":
                    anomalies = self.detect_duplicate_transactions()
                elif rule.name == "unusual_frequency":
                    anomalies = self.detect_unusual_frequency(int(rule.threshold))
                elif rule.name == "round_amount":
                    anomalies = self.detect_round_amounts()
                elif rule.name == "weekend_large_transaction":
                    anomalies = self.detect_weekend_large_transactions(rule.threshold)
                else:
                    logger.warning(f"Unknown rule: {rule.name}")
                    continue
                
                results[rule.name] = anomalies
                
                # Flag detected anomalies
                for anomaly in anomalies:
                    self.flag_anomalous_transaction(
                        transaction_id=anomaly['transaction_id'],
                        anomaly_type=rule.name,
                        confidence_score=1.0,
                        details=rule.description
                    )
                
                logger.info(f"Detected {len(anomalies)} anomalies for rule: {rule.name}")
                
            except Exception as e:
                logger.error(f"Error running detection {rule.name}: {str(e)}")
                results[rule.name] = []
        
        return results
    
    def get_anomalous_transactions_summary(self) -> Dict[str, Any]:
        """Get summary of all anomalous transactions"""
        query = """
        SELECT 
            at.anomaly_type,
            COUNT(*) as count,
            AVG(at.confidence_score) as avg_confidence,
            MAX(at.detected_at) as last_detected
        FROM anomalous_transactions at
        GROUP BY at.anomaly_type
        ORDER BY count DESC
        """
        
        with self.get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query)
                summary = [dict(row) for row in cur.fetchall()]
        
        # Get total count
        total_query = "SELECT COUNT(*) as total FROM anomalous_transactions"
        with self.get_db_connection() as conn:
            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(total_query)
                total_count = cur.fetchone()['total']
        
        return {
            'total_anomalies': total_count,
            'by_type': summary
        }
    
    def clear_old_anomalies(self, days_old: int = 30):
        """Clear anomaly flags older than specified days"""
        query = """
        DELETE FROM anomalous_transactions 
        WHERE detected_at < NOW() - INTERVAL '%s days'
        """
        
        with self.get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (days_old,))
                deleted_count = cur.rowcount
                conn.commit()
                
        logger.info(f"Cleared {deleted_count} old anomaly records")
        return deleted_count

def main():
    """Main function for running anomaly detection"""
    # Database configuration
    db_config = {
        'host': 'localhost',
        'database': 'bank_data_system',
        'user': 'mgs',
        'password': 'root',
        'port': 5432
    }
    
    # Initialize detector
    detector = AnomalyDetector(db_config)
    
    # Run all detections
    logger.info("Starting anomaly detection process...")
    results = detector.run_all_detections()
    
    # Print summary
    total_anomalies = sum(len(anomalies) for anomalies in results.values())
    logger.info(f"Anomaly detection completed. Total anomalies detected: {total_anomalies}")
    
    for rule_name, anomalies in results.items():
        logger.info(f"  {rule_name}: {len(anomalies)} anomalies")
    
    # Get and print summary
    summary = detector.get_anomalous_transactions_summary()
    logger.info(f"Total anomalous transactions in database: {summary['total_anomalies']}")
    
    return results

if __name__ == "__main__":
    main()