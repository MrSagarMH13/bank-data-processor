-- Bank Data Processing System Database Schema
-- PostgreSQL Schema for storing bank accounts, transactions, and balances

-- Create database (run separately)
-- CREATE DATABASE bank_data_system;

-- Banks table
CREATE TABLE banks (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    country VARCHAR(2) NOT NULL,
    logo TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Accounts table
CREATE TABLE accounts (
    id SERIAL PRIMARY KEY,
    uid VARCHAR(255) UNIQUE NOT NULL,
    bank_id INTEGER REFERENCES banks(id),
    name VARCHAR(255) NOT NULL,
    usage VARCHAR(255),
    details TEXT,
    product VARCHAR(255),
    currency VARCHAR(3) NOT NULL,
    iban VARCHAR(34),
    bban VARCHAR(50),
    bic_fi VARCHAR(11),
    cash_account_type VARCHAR(10),
    identification_hash VARCHAR(255),
    credit_limit DECIMAL(15,2),
    psu_status VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Balances table
CREATE TABLE balances (
    id SERIAL PRIMARY KEY,
    account_id INTEGER REFERENCES accounts(id) ON DELETE CASCADE,
    balance_name VARCHAR(255) NOT NULL,
    balance_type VARCHAR(10) NOT NULL,
    amount DECIMAL(15,2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    reference_date DATE,
    last_change_date_time TIMESTAMP,
    last_committed_transaction VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Transaction categories table
CREATE TABLE transaction_categories (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert default categories
INSERT INTO transaction_categories (name, description) VALUES
('Income', 'Money received including salary, transfers in'),
('Expense', 'Money spent on goods and services'),
('Internal Transfer', 'Transfers between own accounts'),
('Investment', 'Investment related transactions'),
('Savings', 'Savings related transactions'),
('Other', 'Uncategorized transactions');

-- Transactions table
CREATE TABLE transactions (
    id SERIAL PRIMARY KEY,
    account_id INTEGER REFERENCES accounts(id) ON DELETE CASCADE,
    bank_account_id VARCHAR(255) NOT NULL,
    entry_reference INTEGER,
    status VARCHAR(20) NOT NULL,
    transaction_date DATE NOT NULL,
    booking_date DATE,
    value_date DATE,
    amount DECIMAL(15,2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    credit_debit_indicator VARCHAR(4) NOT NULL, -- CRDT or DBIT
    remittance_information TEXT,
    reference_number VARCHAR(255),
    merchant_category_code VARCHAR(10),
    balance_after_transaction DECIMAL(15,2),
    category_id INTEGER REFERENCES transaction_categories(id),
    is_anomalous BOOLEAN DEFAULT FALSE,
    anomaly_reason TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Bank transaction codes table
CREATE TABLE bank_transaction_codes (
    id SERIAL PRIMARY KEY,
    transaction_id INTEGER REFERENCES transactions(id) ON DELETE CASCADE,
    code VARCHAR(50),
    sub_code VARCHAR(50),
    description TEXT
);

-- Debtor/Creditor information table
CREATE TABLE transaction_parties (
    id SERIAL PRIMARY KEY,
    transaction_id INTEGER REFERENCES transactions(id) ON DELETE CASCADE,
    party_type VARCHAR(10) NOT NULL, -- 'debtor' or 'creditor'
    name VARCHAR(255),
    account_iban VARCHAR(34),
    account_other_id VARCHAR(255)
);

-- Indexes for better performance
CREATE INDEX idx_accounts_uid ON accounts(uid);
CREATE INDEX idx_accounts_bank_id ON accounts(bank_id);
CREATE INDEX idx_transactions_account_id ON transactions(account_id);
CREATE INDEX idx_transactions_date ON transactions(transaction_date);
CREATE INDEX idx_transactions_booking_date ON transactions(booking_date);
CREATE INDEX idx_transactions_category ON transactions(category_id);
CREATE INDEX idx_transactions_anomalous ON transactions(is_anomalous);
CREATE INDEX idx_balances_account_id ON balances(account_id);

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Triggers to automatically update updated_at
CREATE TRIGGER update_banks_updated_at BEFORE UPDATE ON banks
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_accounts_updated_at BEFORE UPDATE ON accounts
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_balances_updated_at BEFORE UPDATE ON balances
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_transactions_updated_at BEFORE UPDATE ON transactions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- View for monthly transaction summaries
CREATE VIEW monthly_transaction_summary AS
SELECT 
    a.id as account_id,
    a.name as account_name,
    a.uid as account_uid,
    DATE_TRUNC('month', t.transaction_date) as month,
    tc.name as category,
    COUNT(*) as transaction_count,
    SUM(CASE WHEN t.credit_debit_indicator = 'CRDT' THEN t.amount ELSE 0 END) as total_income,
    SUM(CASE WHEN t.credit_debit_indicator = 'DBIT' THEN t.amount ELSE 0 END) as total_expenses,
    SUM(CASE WHEN t.credit_debit_indicator = 'CRDT' THEN t.amount ELSE -t.amount END) as net_amount
FROM accounts a
JOIN transactions t ON a.id = t.account_id
JOIN transaction_categories tc ON t.category_id = tc.id
GROUP BY a.id, a.name, a.uid, DATE_TRUNC('month', t.transaction_date), tc.name
ORDER BY month DESC, account_name, category;

-- View for anomalous transactions
CREATE VIEW anomalous_transactions AS
SELECT 
    t.*,
    a.name as account_name,
    a.uid as account_uid,
    tc.name as category_name
FROM transactions t
JOIN accounts a ON t.account_id = a.id
JOIN transaction_categories tc ON t.category_id = tc.id
WHERE t.is_anomalous = TRUE
ORDER BY t.transaction_date DESC;

COMMIT;