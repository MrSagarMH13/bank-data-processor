#!/usr/bin/env python3
"""
Web Dashboard for Bank Data Reports
Flask application to display monthly financial reports
"""

from flask import Flask, render_template, request, jsonify, redirect, url_for, send_file, flash
import os
from datetime import datetime, date
from report_generator import MonthlyReportGenerator
import logging
from decimal import Decimal
import json
import csv
import io
from werkzeug.utils import secure_filename
from data_ingestion import BankDataIngestion

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')

# Database configuration
DB_CONFIG = {
    'host': os.getenv('DB_HOST', 'localhost'),
    'port': os.getenv('DB_PORT', '5432'),
    'database': os.getenv('DB_NAME', 'bank_data_system'),
    'user': os.getenv('DB_USER', 'mgs'),
    'password': os.getenv('DB_PASSWORD', 'root')
}

# Custom JSON encoder for Decimal
class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)

app.json_encoder = DecimalEncoder

@app.route('/')
def index():
    """Home page - redirect to dashboard"""
    return redirect(url_for('dashboard'))

@app.route('/dashboard')
def dashboard():
    """Main dashboard page"""
    try:
        generator = MonthlyReportGenerator(DB_CONFIG)
        generator.connect_db()
        accounts = generator.get_accounts()
        available_years = generator.get_available_years()
        generator.close_db()
        
        # Get current month as default
        current_date = datetime.now()
        default_year = current_date.year
        default_month = current_date.month
        
        # If current year is not in available years, use the most recent year
        if available_years and default_year not in available_years:
            default_year = available_years[0]
        
        return render_template('dashboard.html', 
                             accounts=accounts,
                             available_years=available_years,
                             default_year=default_year,
                             default_month=default_month)
    except Exception as e:
        logger.error(f"Dashboard error: {e}")
        return render_template('error.html', error=str(e)), 500

@app.route('/report/<int:account_id>/<int:year>/<int:month>')
def monthly_report(account_id, year, month):
    """Display monthly report for specific account"""
    try:
        generator = MonthlyReportGenerator(DB_CONFIG)
        report = generator.generate_monthly_report(account_id, year, month)
        
        # Get recent transactions for the month
        generator.connect_db()
        recent_transactions = generator.get_recent_transactions(account_id, year, month, 20)
        generator.close_db()
        
        return render_template('monthly_report.html', 
                             report=report,
                             recent_transactions=recent_transactions)
    except Exception as e:
        logger.error(f"Report error: {e}")
        return render_template('error.html', error=str(e)), 500

@app.route('/api/accounts')
def api_accounts():
    """API endpoint to get all accounts"""
    try:
        generator = MonthlyReportGenerator(DB_CONFIG)
        generator.connect_db()
        accounts = generator.get_accounts()
        generator.close_db()
        return jsonify(accounts)
    except Exception as e:
        logger.error(f"API accounts error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/report/<int:account_id>/<int:year>/<int:month>')
def api_monthly_report(account_id, year, month):
    """API endpoint to get monthly report data"""
    try:
        generator = MonthlyReportGenerator(DB_CONFIG)
        report = generator.generate_monthly_report(account_id, year, month)
        
        # Convert to dictionary for JSON serialization
        report_dict = {
            'account_id': report.account_id,
            'account_name': report.account_name,
            'account_uid': report.account_uid,
            'month': report.month.isoformat(),
            'total_income': float(report.total_income),
            'total_expenses': float(report.total_expenses),
            'net_amount': float(report.net_amount),
            'transaction_count': report.transaction_count,
            'category_breakdown': {
                category: {
                    'transaction_count': data['transaction_count'],
                    'income': float(data['income']),
                    'expenses': float(data['expenses']),
                    'net_amount': float(data['net_amount'])
                }
                for category, data in report.category_breakdown.items()
            },
            'anomalous_transactions': report.anomalous_transactions
        }
        
        return jsonify(report_dict)
    except Exception as e:
        logger.error(f"API report error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/api/transactions/<int:account_id>/<int:year>/<int:month>')
def api_transactions(account_id, year, month):
    """API endpoint to get transactions for account and month"""
    try:
        limit = request.args.get('limit', 50, type=int)
        generator = MonthlyReportGenerator(DB_CONFIG)
        generator.connect_db()
        transactions = generator.get_recent_transactions(account_id, year, month, limit)
        generator.close_db()
        return jsonify(transactions)
    except Exception as e:
        logger.error(f"API transactions error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/transactions')
def transactions():
    """Transactions page"""
    try:
        generator = MonthlyReportGenerator(DB_CONFIG)
        generator.connect_db()
        accounts = generator.get_accounts()
        generator.close_db()
        
        return render_template('transactions.html', accounts=accounts)
    except Exception as e:
        logger.error(f"Transactions page error: {e}")
        return render_template('error.html', error=str(e)), 500

@app.route('/analytics')
def analytics():
    """Analytics page"""
    try:
        generator = MonthlyReportGenerator(DB_CONFIG)
        generator.connect_db()
        accounts = generator.get_accounts()
        available_years = generator.get_available_years()
        generator.close_db()
        
        return render_template('analytics.html', 
                             accounts=accounts,
                             available_years=available_years)
    except Exception as e:
        logger.error(f"Analytics page error: {e}")
        return render_template('error.html', error=str(e)), 500

@app.route('/security')
def security():
    """Security page for anomaly detection"""
    try:
        generator = MonthlyReportGenerator(DB_CONFIG)
        generator.connect_db()
        accounts = generator.get_accounts()
        
        # Get anomalous transactions for all accounts
        anomalous_transactions = []
        for account in accounts:
            account_anomalies = generator.get_anomalous_transactions(account['id'], 2024, 9)
            anomalous_transactions.extend(account_anomalies)
        
        generator.close_db()
        
        return render_template('security.html', 
                             accounts=accounts,
                             anomalous_transactions=anomalous_transactions)
    except Exception as e:
        logger.error(f"Security page error: {e}")
        return render_template('error.html', error=str(e)), 500

@app.route('/export/transactions/<int:account_id>/<int:year>/<int:month>')
def export_transactions(account_id, year, month):
    """Export transactions as CSV"""
    try:
        format_type = request.args.get('format', 'csv').lower()
        generator = MonthlyReportGenerator(DB_CONFIG)
        generator.connect_db()
        
        # Get account info
        accounts = generator.get_accounts()
        account = next((acc for acc in accounts if acc['id'] == account_id), None)
        if not account:
            return jsonify({'error': 'Account not found'}), 404
            
        # Get transactions
        transactions = generator.get_recent_transactions(account_id, year, month, limit=10000)
        generator.close_db()
        
        if format_type == 'csv':
            # Create CSV
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write header
            writer.writerow(['Date', 'Amount', 'Currency', 'Type', 'Category', 'Description', 'Anomaly'])
            
            # Write data
            for tx in transactions:
                writer.writerow([
                    tx.get('transaction_date', ''),
                    tx.get('amount', 0),
                    tx.get('currency', ''),
                    tx.get('credit_debit_indicator', ''),
                    tx.get('category', ''),
                    tx.get('description', ''),
                    'Yes' if tx.get('is_anomaly', False) else 'No'
                ])
            
            # Create file response
            output.seek(0)
            filename = f"{account['name']}_{year}_{month:02d}_transactions.csv"
            
            return send_file(
                io.BytesIO(output.getvalue().encode('utf-8')),
                mimetype='text/csv',
                as_attachment=True,
                download_name=filename
            )
        
        elif format_type == 'json':
            # Convert dates to strings for JSON serialization
            json_transactions = []
            for tx in transactions:
                json_tx = dict(tx)
                # Convert date objects to strings
                for key, value in json_tx.items():
                    if hasattr(value, 'isoformat'):
                        json_tx[key] = value.isoformat()
                json_transactions.append(json_tx)
            
            filename = f"{account['name']}_{year}_{month:02d}_transactions.json"
            
            return send_file(
                io.BytesIO(json.dumps(json_transactions, cls=DecimalEncoder, indent=2).encode('utf-8')),
                mimetype='application/json',
                as_attachment=True,
                download_name=filename
            )
        
        else:
            return jsonify({'error': 'Unsupported format'}), 400
            
    except Exception as e:
        logger.error(f"Export error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/export/report/<int:account_id>/<int:year>/<int:month>')
def export_report(account_id, year, month):
    """Export monthly report as CSV or JSON"""
    try:
        format_type = request.args.get('format', 'csv').lower()
        generator = MonthlyReportGenerator(DB_CONFIG)
        report = generator.generate_monthly_report(account_id, year, month)
        
        if format_type == 'csv':
            # Create CSV report
            output = io.StringIO()
            writer = csv.writer(output)
            
            # Write report summary
            writer.writerow(['Report Summary'])
            writer.writerow(['Account', report.account_name])
            writer.writerow(['Period', report.month.strftime('%B %Y')])
            writer.writerow(['Total Income', float(report.total_income)])
            writer.writerow(['Total Expenses', float(report.total_expenses)])
            writer.writerow(['Net Amount', float(report.net_amount)])
            writer.writerow(['Transaction Count', report.transaction_count])
            writer.writerow([])
            
            # Write category breakdown
            writer.writerow(['Category Breakdown'])
            writer.writerow(['Category', 'Income', 'Expenses', 'Net Amount', 'Transaction Count'])
            for category, data in report.category_breakdown.items():
                writer.writerow([
                    category,
                    float(data['income']),
                    float(data['expenses']),
                    float(data['net_amount']),
                    data['transaction_count']
                ])
            
            output.seek(0)
            filename = f"{report.account_name}_{year}_{month:02d}_report.csv"
            
            return send_file(
                io.BytesIO(output.getvalue().encode('utf-8')),
                mimetype='text/csv',
                as_attachment=True,
                download_name=filename
            )
        
        elif format_type == 'json':
            # Convert report to dict for JSON
            report_dict = {
                'account_name': report.account_name,
                'account_uid': report.account_uid,
                'period': report.month.isoformat(),
                'total_income': float(report.total_income),
                'total_expenses': float(report.total_expenses),
                'net_amount': float(report.net_amount),
                'transaction_count': report.transaction_count,
                'category_breakdown': {
                    category: {
                        'income': float(data['income']),
                        'expenses': float(data['expenses']),
                        'net_amount': float(data['net_amount']),
                        'transaction_count': data['transaction_count']
                    }
                    for category, data in report.category_breakdown.items()
                },
                'anomalous_transactions': report.anomalous_transactions
            }
            
            filename = f"{report.account_name}_{year}_{month:02d}_report.json"
            
            return send_file(
                io.BytesIO(json.dumps(report_dict, indent=2).encode('utf-8')),
                mimetype='application/json',
                as_attachment=True,
                download_name=filename
            )
        
        else:
            return jsonify({'error': 'Unsupported format'}), 400
            
    except Exception as e:
        logger.error(f"Export report error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/import', methods=['GET', 'POST'])
def import_data():
    """Import bank data files"""
    if request.method == 'GET':
        return render_template('import.html')
    
    try:
        if 'file' not in request.files:
            flash('No file selected', 'error')
            return redirect(request.url)
        
        file = request.files['file']
        if file.filename == '':
            flash('No file selected', 'error')
            return redirect(request.url)
        
        if file and file.filename.lower().endswith(('.json', '.csv')):
            # Save uploaded file temporarily
            filename = secure_filename(file.filename)
            temp_path = os.path.join('/tmp', filename)
            file.save(temp_path)
            
            try:
                # Process the file using data ingestion
                ingestion = BankDataIngestion(DB_CONFIG)
                ingestion.process_file(temp_path)
                
                # Clean up temp file
                os.remove(temp_path)
                
                flash(f"Successfully imported data from {filename}", 'success')
                    
            except Exception as e:
                # Clean up temp file on error
                if os.path.exists(temp_path):
                    os.remove(temp_path)
                flash(f"Import failed: {str(e)}", 'error')
                
        else:
            flash('Invalid file format. Please upload JSON or CSV files only.', 'error')
            
        return redirect(url_for('import_data'))
        
    except Exception as e:
        logger.error(f"Import error: {e}")
        flash(f"Import error: {str(e)}", 'error')
        return redirect(url_for('import_data'))

@app.template_filter('currency')
def currency_filter(value):
    """Format currency values"""
    if value is None:
        return "0.00"
    return f"{float(value):,.2f}"

@app.template_filter('month_name')
def month_name_filter(date_obj):
    """Get month name from date"""
    if isinstance(date_obj, str):
        date_obj = datetime.fromisoformat(date_obj).date()
    return date_obj.strftime('%B %Y')

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    os.makedirs('templates', exist_ok=True)
    
    # Run the application
    app.run(debug=True, host='0.0.0.0', port=5000)