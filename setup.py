#!/usr/bin/env python3
"""
Setup script for Bank Data Processing System

This script helps set up the database and initial configuration.
"""

import os
import sys
import subprocess
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import json
from pathlib import Path

def check_postgresql():
    """Check if PostgreSQL is installed and running"""
    try:
        result = subprocess.run(['pg_config', '--version'], 
                              capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✅ PostgreSQL found: {result.stdout.strip()}")
            return True
        else:
            print("❌ PostgreSQL not found")
            return False
    except FileNotFoundError:
        print("❌ PostgreSQL not found in PATH")
        return False

def check_python_version():
    """Check Python version"""
    version = sys.version_info
    if version.major >= 3 and version.minor >= 8:
        print(f"✅ Python {version.major}.{version.minor}.{version.micro}")
        return True
    else:
        print(f"❌ Python {version.major}.{version.minor}.{version.micro} - Requires Python 3.8+")
        return False

def install_requirements():
    """Install Python requirements"""
    requirements_file = Path(__file__).parent / 'requirements.txt'
    if requirements_file.exists():
        print("📦 Installing Python dependencies...")
        try:
            subprocess.run([sys.executable, '-m', 'pip', 'install', '-r', str(requirements_file)], 
                         check=True)
            print("✅ Dependencies installed successfully")
            return True
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to install dependencies: {e}")
            return False
    else:
        print("❌ requirements.txt not found")
        return False

def create_database(db_name='bank_data_system', user='postgres', password=None, host='localhost', port=5432):
    """Create the database if it doesn't exist"""
    try:
        # Connect to PostgreSQL server (not to a specific database)
        conn = psycopg2.connect(
            host=host,
            port=port,
            user=os.getenv('DB_USER', 'mgs'),
            password=os.getenv('DB_PASSWORD', 'root'),
            database='postgres'  # Connect to default postgres database
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        
        with conn.cursor() as cur:
            # Check if database exists
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
            if cur.fetchone():
                print(f"✅ Database '{db_name}' already exists")
            else:
                # Create database
                cur.execute(f'CREATE DATABASE "{db_name}"')
                print(f"✅ Database '{db_name}' created successfully")
        
        conn.close()
        return True
        
    except psycopg2.Error as e:
        print(f"❌ Database creation failed: {e}")
        return False

def setup_schema(db_name='bank_data_system', user='postgres', password=None, host='localhost', port=5432):
    """Set up database schema"""
    schema_file = Path(__file__).parent / 'database_schema.sql'
    if not schema_file.exists():
        print("❌ database_schema.sql not found")
        return False
    
    try:
        conn = psycopg2.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database=db_name
        )
        
        with conn.cursor() as cur:
            # Read and execute schema file
            with open(schema_file, 'r') as f:
                schema_sql = f.read()
            
            cur.execute(schema_sql)
            conn.commit()
            print("✅ Database schema created successfully")
        
        conn.close()
        return True
        
    except psycopg2.Error as e:
        print(f"❌ Schema setup failed: {e}")
        return False
    except Exception as e:
        print(f"❌ Error reading schema file: {e}")
        return False

def create_config_file(db_config):
    """Create a configuration file"""
    config = {
        'database': db_config,
        'flask': {
            'host': '0.0.0.0',
            'port': 5000,
            'debug': True
        },
        'anomaly_detection': {
            'high_amount_threshold': 10000.0,
            'duplicate_time_window_hours': 24,
            'unusual_frequency_threshold': 10,
            'weekend_large_transaction_threshold': 5000.0
        }
    }
    
    config_file = Path(__file__).parent / 'config.json'
    try:
        with open(config_file, 'w') as f:
            json.dump(config, f, indent=2)
        print(f"✅ Configuration file created: {config_file}")
        return True
    except Exception as e:
        print(f"❌ Failed to create config file: {e}")
        return False

def check_data_file():
    """Check if demo data file exists"""
    data_file = Path(__file__).parent / 'task' / 'demo-bank-data.json'
    if data_file.exists():
        print(f"✅ Demo data file found: {data_file}")
        return True
    else:
        print(f"⚠️  Demo data file not found: {data_file}")
        print("   You'll need to provide the JSON data file for ingestion")
        return False

def main():
    """Main setup function"""
    print("🏦 Bank Data Processing System Setup")
    print("=" * 40)
    
    # Check prerequisites
    print("\n📋 Checking prerequisites...")
    checks_passed = 0
    total_checks = 2
    
    if check_python_version():
        checks_passed += 1
    
    if check_postgresql():
        checks_passed += 1
    
    if checks_passed < total_checks:
        print(f"\n❌ {total_checks - checks_passed} prerequisite check(s) failed")
        print("Please install missing dependencies and try again")
        return False
    
    # Install Python dependencies
    print("\n📦 Setting up Python environment...")
    if not install_requirements():
        return False
    
    # Get database configuration
    print("\n🗄️  Database setup...")
    db_config = {
        'host': input("Database host [localhost]: ").strip() or 'localhost',
        'port': int(input("Database port [5432]: ").strip() or '5432'),
        'user': input("Database user [postgres]: ").strip() or 'postgres',
        'database': input("Database name [bank_data_system]: ").strip() or 'bank_data_system'
    }
    
    # Get password
    import getpass
    db_config['password'] = getpass.getpass("Database password: ")
    
    # Create database and schema
    if not create_database(**db_config):
        return False
    
    if not setup_schema(**db_config):
        return False
    
    # Create configuration file
    print("\n⚙️  Creating configuration...")
    if not create_config_file(db_config):
        return False
    
    # Check for demo data
    print("\n📄 Checking demo data...")
    check_data_file()
    
    # Success message
    print("\n🎉 Setup completed successfully!")
    print("\nNext steps:")
    print("1. Run data ingestion: python data_ingestion.py")
    print("2. Start web dashboard: python web_dashboard.py")
    print("3. Access dashboard at: http://localhost:5000")
    
    return True

if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠️  Setup cancelled by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1)