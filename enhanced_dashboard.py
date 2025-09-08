#!/usr/bin/env python3
"""
Enhanced Web Dashboard for Bank Data Processing System

Integrates with real bank data and provides a modern, interactive UI
with charts, animations, and comprehensive financial insights.
"""

from flask import Flask, render_template, request, jsonify, flash
from datetime import datetime, timedelta
from typing import Dict, List, Any
import json
import os
from data_loader import get_data_loader

app = Flask(__name__)
app.secret_key = 'enhanced-dashboard-secret-key-change-in-production'

# Initialize data loader
data_loader = get_data_loader()

# Custom template filters
@app.template_filter('currency')
def currency_filter(value):
    """Format currency values"""
    from jinja2 import Undefined
    if value is None or isinstance(value, Undefined):
        return "0.00"
    try:
        return f"{float(value):,.2f}"
    except (ValueError, TypeError):
        return "0.00"

@app.template_filter('month_name')
def month_name_filter(value):
    """Convert month number to name"""
    if isinstance(value, str) and '-' in value:
        year, month = value.split('-')
        month = int(month)
    else:
        month = int(value)
    
    months = [
        'January', 'February', 'March', 'April', 'May', 'June',
        'July', 'August', 'September', 'October', 'November', 'December'
    ]
    return months[month - 1] if 1 <= month <= 12 else 'Unknown'

@app.template_filter('abs')
def abs_filter(value):
    """Return absolute value"""
    return abs(value) if value is not None else 0

@app.template_filter('percentage')
def percentage_filter(value, total):
    """Calculate percentage"""
    if total == 0:
        return 0
    return (value / total) * 100

# Routes
@app.route('/')
def dashboard():
    """Enhanced main dashboard page"""
    accounts = data_loader.get_accounts()
    current_date = datetime.now()
    
    # Calculate summary statistics
    total_balance = sum(acc['current_balance'] for acc in accounts)
    total_accounts = len(accounts)
    
    # Get recent activity across all accounts
    recent_transactions = []
    for account in accounts:
        transactions = data_loader.get_transactions(account['account_id'])
        recent_transactions.extend(transactions[-5:])  # Last 5 per account
    
    # Sort by date and take the most recent
    recent_transactions.sort(key=lambda x: x['transaction_date'], reverse=True)
    recent_transactions = recent_transactions[:10]
    
    # Calculate current month total
    current_month_total = 0
    for account in accounts:
        current_month_transactions = data_loader.get_transactions(
            account['account_id'], 
            current_date.year, 
            current_date.month
        )
        month_income = sum(tx['amount'] for tx in current_month_transactions if tx['credit_debit_indicator'] == 'CRDT')
        month_expenses = sum(tx['amount'] for tx in current_month_transactions if tx['credit_debit_indicator'] == 'DBIT')
        current_month_total += (month_income - month_expenses)
    
    # Calculate monthly trends (last 6 months)
    monthly_trends = []
    for i in range(6):
        month_date = current_date - timedelta(days=30 * i)
        month_total = 0
        
        for account in accounts:
            month_transactions = data_loader.get_transactions(
                account['account_id'], 
                month_date.year, 
                month_date.month
            )
            month_income = sum(tx['amount'] for tx in month_transactions if tx['credit_debit_indicator'] == 'CRDT')
            month_expenses = sum(tx['amount'] for tx in month_transactions if tx['credit_debit_indicator'] == 'DBIT')
            month_total += (month_income - month_expenses)
        
        monthly_trends.append({
            'month': f"{month_date.year}-{month_date.month:02d}",
            'net_amount': month_total
        })
    
    monthly_trends.reverse()  # Oldest to newest
    
    # Generate available years and months for report generation
    available_years = [current_date.year - i for i in range(3)]  # Current year and 2 previous
    available_months = [
        (1, 'January'), (2, 'February'), (3, 'March'), (4, 'April'),
        (5, 'May'), (6, 'June'), (7, 'July'), (8, 'August'),
        (9, 'September'), (10, 'October'), (11, 'November'), (12, 'December')
    ]
    
    return render_template('enhanced_dashboard.html', 
                         accounts=accounts,
                         total_balance=total_balance,
                         total_accounts=total_accounts,
                         recent_transactions=recent_transactions,
                         monthly_trends=monthly_trends,
                         current_month_total=current_month_total,
                         available_years=available_years,
                         available_months=available_months,
                         default_year=current_date.year,
                         default_month=current_date.month)

@app.route('/report/<account_id>/<int:year>/<int:month>')
def monthly_report(account_id, year, month):
    """Enhanced monthly report with charts and insights"""
    report = data_loader.generate_monthly_report(account_id, year, month)
    if not report:
        flash('Account not found', 'error')
        return redirect('/')
    
    # Get all transactions for the month
    transactions = data_loader.get_transactions(account_id, year, month)
    
    # Calculate daily spending pattern
    daily_spending = {}
    for tx in transactions:
        if tx['credit_debit_indicator'] == 'DBIT':  # Only expenses
            try:
                tx_date = datetime.strptime(tx['transaction_date'], '%Y-%m-%d %H:%M:%S')
                day = tx_date.day
                if day not in daily_spending:
                    daily_spending[day] = 0
                daily_spending[day] += tx['amount']
            except:
                continue
    
    # Prepare chart data
    chart_data = {
        'categories': list(report['category_breakdown'].keys()),
        'expenses': [report['category_breakdown'][cat]['expenses'] for cat in report['category_breakdown'].keys()],
        'income': [report['category_breakdown'][cat]['income'] for cat in report['category_breakdown'].keys()],
        'daily_days': list(range(1, 32)),
        'daily_amounts': [daily_spending.get(day, 0) for day in range(1, 32)]
    }
    
    # Calculate insights
    insights = []
    
    # Spending insights
    if report['total_expenses'] > 0:
        top_category = max(report['category_breakdown'].items(), key=lambda x: x[1]['expenses'])
        insights.append(f"Highest spending category: {top_category[0]} ({top_category[1]['expenses']:,.2f} SEK)")
    
    # Income insights
    if report['total_income'] > 0:
        insights.append(f"Total income this month: {report['total_income']:,.2f} SEK")
    
    # Anomaly insights
    if report['anomalous_transactions']:
        insights.append(f"Found {len(report['anomalous_transactions'])} potentially suspicious transactions")
    
    # Net amount insight
    if report['net_amount'] > 0:
        insights.append(f"Positive cash flow: +{report['net_amount']:,.2f} SEK")
    else:
        insights.append(f"Negative cash flow: {report['net_amount']:,.2f} SEK")
    
    return render_template('enhanced_monthly_report.html', 
                         report=report,
                         transactions=transactions[:20],  # Show first 20
                         chart_data=chart_data,
                         insights=insights)

@app.route('/account/<account_id>')
def account_details(account_id):
    """Detailed account view with transaction history"""
    accounts = data_loader.get_accounts()
    account = next((acc for acc in accounts if acc['account_id'] == account_id), None)
    
    if not account:
        flash('Account not found', 'error')
        return redirect('/')
    
    # Get all transactions
    all_transactions = data_loader.get_transactions(account_id)
    
    # Pagination
    page = request.args.get('page', 1, type=int)
    per_page = 50
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    
    transactions = all_transactions[start_idx:end_idx]
    total_pages = (len(all_transactions) + per_page - 1) // per_page
    
    # Calculate statistics
    total_income = sum(tx['amount'] for tx in all_transactions if tx['credit_debit_indicator'] == 'CRDT')
    total_expenses = sum(tx['amount'] for tx in all_transactions if tx['credit_debit_indicator'] == 'DBIT')
    anomalous_count = sum(1 for tx in all_transactions if tx['is_anomalous'])
    
    return render_template('account_details.html',
                         account=account,
                         transactions=transactions,
                         total_transactions=len(all_transactions),
                         total_income=total_income,
                         total_expenses=total_expenses,
                         anomalous_count=anomalous_count,
                         current_page=page,
                         total_pages=total_pages)

@app.route('/analytics')
def analytics():
    """Advanced analytics dashboard"""
    accounts = data_loader.get_accounts()
    
    # Collect all transactions across accounts
    all_transactions = []
    for account in accounts:
        transactions = data_loader.get_transactions(account['account_id'])
        for tx in transactions:
            tx['account_name'] = account['account_name']
        all_transactions.extend(transactions)
    
    # Category analysis
    category_totals = {}
    for tx in all_transactions:
        category = tx['category_name']
        if category not in category_totals:
            category_totals[category] = {'income': 0, 'expenses': 0, 'count': 0}
        
        category_totals[category]['count'] += 1
        if tx['credit_debit_indicator'] == 'CRDT':
            category_totals[category]['income'] += tx['amount']
        else:
            category_totals[category]['expenses'] += tx['amount']
    
    # Monthly analysis (last 12 months)
    monthly_analysis = {}
    current_date = datetime.now()
    
    for i in range(12):
        month_date = current_date - timedelta(days=30 * i)
        month_key = f"{month_date.year}-{month_date.month:02d}"
        monthly_analysis[month_key] = {'income': 0, 'expenses': 0, 'transactions': 0}
        
        for tx in all_transactions:
            try:
                tx_date = datetime.strptime(tx['transaction_date'], '%Y-%m-%d %H:%M:%S')
                if tx_date.year == month_date.year and tx_date.month == month_date.month:
                    monthly_analysis[month_key]['transactions'] += 1
                    if tx['credit_debit_indicator'] == 'CRDT':
                        monthly_analysis[month_key]['income'] += tx['amount']
                    else:
                        monthly_analysis[month_key]['expenses'] += tx['amount']
            except:
                continue
    
    # Anomaly analysis
    anomalous_transactions = [tx for tx in all_transactions if tx['is_anomalous']]
    anomaly_reasons = {}
    for tx in anomalous_transactions:
        reason = tx['anomaly_reason']
        if reason not in anomaly_reasons:
            anomaly_reasons[reason] = 0
        anomaly_reasons[reason] += 1
    
    return render_template('analytics.html',
                         category_totals=category_totals,
                         monthly_analysis=dict(sorted(monthly_analysis.items())),
                         anomaly_reasons=anomaly_reasons,
                         total_transactions=len(all_transactions),
                         total_anomalies=len(anomalous_transactions))

# API Endpoints
@app.route('/api/accounts')
def api_accounts():
    """API endpoint to get all accounts"""
    accounts = data_loader.get_accounts()
    return jsonify(accounts)

@app.route('/api/report/<account_id>/<int:year>/<int:month>')
def api_monthly_report(account_id, year, month):
    """API endpoint to get monthly report data"""
    report = data_loader.generate_monthly_report(account_id, year, month)
    if not report:
        return jsonify({'error': 'Account not found'}), 404
    return jsonify(report)

@app.route('/api/transactions/<account_id>')
def api_transactions(account_id):
    """API endpoint to get transactions for an account"""
    year = request.args.get('year', type=int)
    month = request.args.get('month', type=int)
    limit = request.args.get('limit', 100, type=int)
    
    transactions = data_loader.get_transactions(account_id, year, month)
    return jsonify(transactions[:limit])

@app.route('/api/analytics/categories')
def api_category_analytics():
    """API endpoint for category analytics"""
    accounts = data_loader.get_accounts()
    
    category_data = {}
    for account in accounts:
        transactions = data_loader.get_transactions(account['account_id'])
        for tx in transactions:
            category = tx['category_name']
            if category not in category_data:
                category_data[category] = {'income': 0, 'expenses': 0, 'count': 0}
            
            category_data[category]['count'] += 1
            if tx['credit_debit_indicator'] == 'CRDT':
                category_data[category]['income'] += tx['amount']
            else:
                category_data[category]['expenses'] += tx['amount']
    
    return jsonify(category_data)

@app.route('/api/search')
def api_search():
    """API endpoint to search transactions"""
    query = request.args.get('q', '').lower()
    account_id = request.args.get('account_id')
    
    if not query:
        return jsonify([])
    
    results = []
    accounts = data_loader.get_accounts()
    
    for account in accounts:
        if account_id and account['account_id'] != account_id:
            continue
            
        transactions = data_loader.get_transactions(account['account_id'])
        for tx in transactions:
            if (query in tx['remittance_information'].lower() or 
                query in tx['category_name'].lower() or
                query in str(tx['amount'])):
                
                tx['account_name'] = account['account_name']
                results.append(tx)
    
    # Sort by date (newest first) and limit results
    results.sort(key=lambda x: x['transaction_date'], reverse=True)
    return jsonify(results[:50])

@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500

if __name__ == '__main__':
    print("🏦 Starting Enhanced Bank Data Processing Dashboard")
    print("📊 Using real bank data from demo-bank-data.json")
    print("🌐 Access the dashboard at: http://localhost:5001")
    print("✨ Features: Real data integration, charts, analytics, search")
    
    # Load data on startup
    accounts = data_loader.get_accounts()
    print(f"📈 Loaded {len(accounts)} accounts with real transaction data")
    
    app.run(host='0.0.0.0', port=5001, debug=True)