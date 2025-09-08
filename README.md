# Bank Data Processing and Reporting System

A comprehensive system for processing bank transaction data, generating reports, and detecting anomalous transactions with a web-based dashboard.

## 🏗️ System Architecture

### Components

1. **Database Layer** (`database_schema.sql`)
   - PostgreSQL database with optimized schema
   - Tables for banks, accounts, transactions, categories, and anomalies
   - Indexes and triggers for performance and data integrity

2. **Data Ingestion Pipeline** (`data_ingestion.py`)
   - JSON file processing and validation
   - Bulk data insertion with transaction safety
   - Automatic transaction categorization
   - Real-time anomaly detection during ingestion

3. **Report Generation** (`report_generator.py`)
   - Monthly financial summaries
   - Category-based transaction analysis
   - Income/expense calculations
   - Anomaly highlighting

4. **Web Dashboard** (`web_dashboard.py`)
   - Flask-based web interface
   - Interactive monthly reports
   - Account selection and filtering
   - Responsive design with Bootstrap

5. **Anomaly Detection** (`anomaly_detector.py`)
   - Multiple detection algorithms
   - Configurable rules and thresholds
   - Real-time and batch processing
   - Confidence scoring

## 🚀 Quick Start

### Prerequisites

- Python 3.8+
- PostgreSQL 12+
- pip (Python package manager)

### Installation

1. **Clone or download the project files**
   ```bash
   cd /path/to/project
   ```

2. **Install Python dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up PostgreSQL database**
   ```bash
   # Create database
   createdb bank_data_system
   
   # Run schema setup
   psql -d bank_data_system -f database_schema.sql
   ```

4. **Configure database connection**
   
   Update the database configuration in each Python file:
   ```python
   db_config = {
       'host': 'localhost',
       'database': 'bank_data_system',
       'user': 'mgs',
       'password': 'root',
       'port': 5432
   }
   ```

### Usage

1. **Ingest bank data**
   ```bash
   python data_ingestion.py
   ```
   
   This will:
   - Read the JSON file (`demo-bank-data.json`)
   - Process and categorize transactions
   - Store data in PostgreSQL
   - Run initial anomaly detection

2. **Start the web dashboard**
   ```bash
   python web_dashboard.py
   ```
   
   Access the dashboard at: `http://localhost:5000`

3. **Run anomaly detection**
   ```bash
   python anomaly_detector.py
   ```

4. **Generate reports programmatically**
   ```bash
   python report_generator.py
   ```

## 📊 Features

### Data Processing
- ✅ JSON file ingestion with validation
- ✅ Relational database storage (PostgreSQL)
- ✅ Transaction categorization with rule-based logic
- ✅ Bulk processing with transaction safety
- ✅ Data integrity constraints and validation

### Transaction Categorization
- **Income**: Salary, refunds, interest payments
- **Expense**: General purchases and payments
- **Internal Transfer**: Account-to-account transfers
- **Investment**: Investment-related transactions
- **Fee**: Bank fees and charges
- **Other**: Uncategorized transactions

### Anomaly Detection
- **High Amount Transactions**: Exceeds 10,000 SEK threshold
- **Duplicate Transactions**: Identical transactions within 24 hours
- **Unusual Frequency**: More than 10 transactions per hour
- **Round Amounts**: Suspiciously round transaction amounts
- **Weekend Large Transactions**: Large amounts on weekends (>5,000 SEK)

### Reporting
- Monthly account summaries
- Income vs. expense analysis
- Category-based breakdowns
- Anomalous transaction highlighting
- Transaction count and volume metrics

### Web Dashboard
- Responsive design (mobile-friendly)
- Account selection and filtering
- Interactive monthly reports
- Real-time data visualization
- Anomaly highlighting and details

## 🗄️ Database Schema

### Core Tables

- **banks**: Bank information and metadata
- **accounts**: Account details and balances
- **transactions**: Individual transaction records
- **transaction_categories**: Categorization rules
- **anomalous_transactions**: Flagged suspicious transactions

### Key Features
- Optimized indexes for query performance
- Foreign key constraints for data integrity
- Automatic timestamp updates with triggers
- Views for common queries and reporting

## 🔧 Configuration

### Database Configuration
Update connection settings in each Python file:

```python
db_config = {
    'host': 'localhost',
    'database': 'bank_data_system',
    'user': 'postgres',
    'password': 'password',
    'port': 5432
}
```

### Anomaly Detection Rules
Customize detection thresholds in `anomaly_detector.py`:

```python
rules = [
    AnomalyRule(
        name="high_amount",
        threshold=10000.0,  # Adjust threshold
        enabled=True
    ),
    # Add more rules...
]
```

### Transaction Categories
Modify categorization rules in `data_ingestion.py`:

```python
def categorize_transaction(description):
    description_lower = description.lower()
    
    if any(keyword in description_lower for keyword in ['salary', 'wage']):
        return 'Income'
    # Add more rules...
```

## 📈 Performance Considerations

### Current Implementation
- Optimized for datasets up to 100K transactions
- Indexed database queries for fast retrieval
- Bulk insertion for efficient data loading
- Connection pooling for web requests

### Scaling Recommendations

For **millions of transactions** across **thousands of accounts**:

1. **Database Optimization**
   - Implement table partitioning by date/account
   - Use read replicas for reporting queries
   - Consider columnar storage for analytics
   - Implement database connection pooling

2. **Application Architecture**
   - Microservices architecture with API gateway
   - Asynchronous processing with message queues
   - Caching layer (Redis) for frequent queries
   - Load balancing for web dashboard

3. **Data Processing**
   - Stream processing for real-time ingestion
   - Batch processing for large file imports
   - Distributed computing (Apache Spark)
   - Data pipeline orchestration (Apache Airflow)

4. **Monitoring and Observability**
   - Application performance monitoring
   - Database query optimization
   - Error tracking and alerting
   - Resource utilization monitoring

## 🔒 Security and Privacy

### Current Implementation
- SQL injection prevention with parameterized queries
- Input validation and sanitization
- Error handling without information disclosure

### Enhanced Security Recommendations

1. **Data Encryption**
   - Encrypt sensitive data at rest (AES-256)
   - Use TLS 1.3 for data in transit
   - Implement field-level encryption for PII
   - Secure key management (HSM/KMS)

2. **Access Controls**
   - Role-based access control (RBAC)
   - Multi-factor authentication (MFA)
   - API authentication with JWT tokens
   - Audit logging for all data access

3. **Compliance (GDPR/PSD2)**
   - **Data Minimization**: Store only necessary data
   - **Right to Erasure**: Implement data deletion procedures
   - **Data Portability**: Export functionality for users
   - **Consent Management**: Track and manage user consent
   - **Breach Notification**: Automated alerting system
   - **Privacy by Design**: Default privacy settings

4. **Additional Security Measures**
   - Regular security audits and penetration testing
   - Vulnerability scanning and dependency updates
   - Secure development lifecycle (SDLC)
   - Incident response procedures

## 🧪 Testing

### Manual Testing
1. Verify data ingestion with sample JSON file
2. Check web dashboard functionality
3. Validate anomaly detection results
4. Test report generation accuracy

### Automated Testing (Recommended)
- Unit tests for core functions
- Integration tests for database operations
- End-to-end tests for web dashboard
- Performance tests for large datasets

## 📝 API Documentation

### Web Dashboard Endpoints

- `GET /` - Main dashboard
- `GET /report/<account_id>/<year>/<month>` - Monthly report
- `GET /api/accounts` - List all accounts
- `GET /api/report/<account_id>/<year>/<month>` - Report data (JSON)
- `GET /api/transactions/<account_id>` - Account transactions

## 🐛 Troubleshooting

### Common Issues

1. **Database Connection Error**
   - Verify PostgreSQL is running
   - Check connection parameters
   - Ensure database exists

2. **JSON File Not Found**
   - Verify file path in `data_ingestion.py`
   - Check file permissions

3. **Web Dashboard Not Loading**
   - Check Flask is running on correct port
   - Verify database connection
   - Check browser console for errors

4. **No Data in Reports**
   - Ensure data ingestion completed successfully
   - Check database for transaction records
   - Verify date ranges in queries

## 🤝 Contributing

1. Follow PEP 8 style guidelines
2. Add docstrings to all functions
3. Include error handling
4. Update documentation for new features
5. Test thoroughly before submitting

## 📄 License

This project is for educational and demonstration purposes.

## 📞 Support

For issues and questions:
1. Check the troubleshooting section
2. Review the code documentation
3. Examine log files for error details

---

**Built with**: Python, Flask, PostgreSQL, Bootstrap, Font Awesome

**Last Updated**: January 2025