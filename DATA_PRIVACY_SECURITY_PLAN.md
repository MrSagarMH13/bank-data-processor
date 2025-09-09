# Data Privacy and Security Plan

## Executive Summary

This document outlines a comprehensive data privacy and security framework for the bank data system, ensuring compliance with GDPR, PSD2, and other relevant financial regulations while maintaining system functionality and performance.

## Regulatory Compliance Framework

### GDPR (General Data Protection Regulation) Compliance

#### Data Classification
```python
class DataClassification:
    PERSONAL_DATA = [
        'account_holder_name',
        'account_number', 
        'iban',
        'transaction_description',
        'merchant_name'
    ]
    
    SENSITIVE_DATA = [
        'account_balance',
        'transaction_amount',
        'salary_information'
    ]
    
    PSEUDONYMIZED_DATA = [
        'account_uid',  # Hashed account identifier
        'transaction_hash',  # Hashed transaction reference
        'merchant_category_code'
    ]
```

#### Data Subject Rights Implementation
```python
class GDPRComplianceManager:
    def __init__(self, db_connection):
        self.db = db_connection
        self.audit_logger = AuditLogger()
    
    def right_to_access(self, data_subject_id):
        """Article 15: Right of access by the data subject"""
        query = """
        SELECT account_id, account_name, iban, current_balance,
               transaction_date, amount, description, category
        FROM accounts a
        JOIN transactions t ON a.account_id = t.account_id
        WHERE a.data_subject_id = %s
        """
        
        data = self.db.execute(query, (data_subject_id,))
        self.audit_logger.log_access_request(data_subject_id)
        return self.format_personal_data_export(data)
    
    def right_to_rectification(self, data_subject_id, corrections):
        """Article 16: Right to rectification"""
        for field, new_value in corrections.items():
            if field in self.ALLOWED_CORRECTIONS:
                self.update_personal_data(data_subject_id, field, new_value)
                self.audit_logger.log_rectification(data_subject_id, field)
    
    def right_to_erasure(self, data_subject_id, legal_basis):
        """Article 17: Right to erasure ('right to be forgotten')"""
        if self.can_erase_data(legal_basis):
            # Pseudonymize instead of delete for regulatory compliance
            self.pseudonymize_personal_data(data_subject_id)
            self.audit_logger.log_erasure_request(data_subject_id)
        else:
            raise ComplianceException("Cannot erase data due to legal obligations")
    
    def data_portability(self, data_subject_id, format_type='json'):
        """Article 20: Right to data portability"""
        personal_data = self.extract_personal_data(data_subject_id)
        return self.export_data(personal_data, format_type)
```

### PSD2 (Payment Services Directive 2) Compliance

#### Strong Customer Authentication (SCA)
```python
class StrongCustomerAuthentication:
    def __init__(self):
        self.mfa_service = MFAService()
        self.risk_engine = RiskAssessmentEngine()
    
    def authenticate_transaction_access(self, user_id, transaction_data):
        """Implement SCA for transaction data access"""
        risk_score = self.risk_engine.assess_risk(user_id, transaction_data)
        
        if risk_score > 0.7:  # High risk
            return self.mfa_service.require_two_factor_auth(user_id)
        elif risk_score > 0.3:  # Medium risk
            return self.mfa_service.require_sms_verification(user_id)
        else:  # Low risk
            return self.mfa_service.require_password_only(user_id)
    
    def log_access_attempt(self, user_id, success, risk_score):
        """Log all access attempts for regulatory reporting"""
        access_log = {
            'timestamp': datetime.utcnow(),
            'user_id': user_id,
            'success': success,
            'risk_score': risk_score,
            'ip_address': self.get_client_ip(),
            'user_agent': self.get_user_agent()
        }
        self.audit_logger.log_access_attempt(access_log)
```

#### API Security for Third-Party Access
```python
from flask import Flask, request, jsonify
from functools import wraps
import jwt

class PSD2APIGateway:
    def __init__(self):
        self.certificate_validator = CertificateValidator()
        self.consent_manager = ConsentManager()
    
    def validate_psd2_certificate(self, f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            cert = request.headers.get('X-Client-Certificate')
            
            if not self.certificate_validator.is_valid_psd2_cert(cert):
                return jsonify({'error': 'Invalid PSD2 certificate'}), 401
            
            # Extract TPP information from certificate
            tpp_info = self.certificate_validator.extract_tpp_info(cert)
            request.tpp_info = tpp_info
            
            return f(*args, **kwargs)
        return decorated_function
    
    def require_consent(self, scope):
        def decorator(f):
            @wraps(f)
            def decorated_function(*args, **kwargs):
                consent_id = request.headers.get('Consent-ID')
                
                if not self.consent_manager.is_valid_consent(consent_id, scope):
                    return jsonify({'error': 'Invalid or expired consent'}), 403
                
                return f(*args, **kwargs)
            return decorated_function
        return decorator
```

## Data Encryption Strategy

### Encryption at Rest
```python
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
import os

class DataEncryption:
    def __init__(self):
        self.key = self.load_or_generate_key()
        self.cipher_suite = Fernet(self.key)
    
    def encrypt_sensitive_field(self, plaintext):
        """Encrypt sensitive data before database storage"""
        if plaintext is None:
            return None
        
        encrypted_data = self.cipher_suite.encrypt(plaintext.encode())
        return base64.b64encode(encrypted_data).decode()
    
    def decrypt_sensitive_field(self, encrypted_data):
        """Decrypt sensitive data after database retrieval"""
        if encrypted_data is None:
            return None
        
        encrypted_bytes = base64.b64decode(encrypted_data.encode())
        decrypted_data = self.cipher_suite.decrypt(encrypted_bytes)
        return decrypted_data.decode()
    
    def load_or_generate_key(self):
        """Load encryption key from secure key management system"""
        key_path = os.getenv('ENCRYPTION_KEY_PATH')
        if os.path.exists(key_path):
            with open(key_path, 'rb') as key_file:
                return key_file.read()
        else:
            # In production, use AWS KMS, Azure Key Vault, etc.
            key = Fernet.generate_key()
            with open(key_path, 'wb') as key_file:
                key_file.write(key)
            return key
```

### Database Schema with Encryption
```sql
-- Enhanced schema with encryption indicators
CREATE TABLE accounts (
    account_id VARCHAR(50) PRIMARY KEY,
    account_uid VARCHAR(100) UNIQUE NOT NULL, -- Pseudonymized identifier
    account_name_encrypted TEXT, -- Encrypted personal data
    iban_encrypted TEXT, -- Encrypted IBAN
    current_balance_encrypted TEXT, -- Encrypted balance
    currency VARCHAR(3) NOT NULL,
    bank_id INTEGER REFERENCES banks(bank_id),
    data_subject_id VARCHAR(100), -- For GDPR compliance
    consent_status VARCHAR(20) DEFAULT 'active',
    consent_expiry TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE transactions (
    transaction_id VARCHAR(100) PRIMARY KEY,
    account_id VARCHAR(50) REFERENCES accounts(account_id),
    amount_encrypted TEXT, -- Encrypted amount
    currency VARCHAR(3) NOT NULL,
    transaction_date DATE NOT NULL,
    description_encrypted TEXT, -- Encrypted description
    remittance_info_encrypted TEXT, -- Encrypted remittance
    category VARCHAR(50),
    is_anomalous BOOLEAN DEFAULT FALSE,
    risk_score DECIMAL(3,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Audit trail table for compliance
CREATE TABLE audit_log (
    log_id SERIAL PRIMARY KEY,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    user_id VARCHAR(100),
    action VARCHAR(50) NOT NULL,
    resource_type VARCHAR(50),
    resource_id VARCHAR(100),
    ip_address INET,
    user_agent TEXT,
    success BOOLEAN,
    details JSONB
);
```

### Encryption in Transit
```python
# Flask application with TLS configuration
from flask import Flask
from flask_talisman import Talisman

app = Flask(__name__)

# Force HTTPS and security headers
Talisman(app, 
    force_https=True,
    strict_transport_security=True,
    strict_transport_security_max_age=31536000,
    content_security_policy={
        'default-src': "'self'",
        'script-src': "'self' 'unsafe-inline'",
        'style-src': "'self' 'unsafe-inline'"
    }
)

# Database connection with SSL
db_config = {
    'host': 'localhost',
    'port': '5432',
    'database': 'bank_data_system',
    'user': 'postgres',
    'password': 'password',
    'sslmode': 'require',
    'sslcert': '/path/to/client-cert.pem',
    'sslkey': '/path/to/client-key.pem',
    'sslrootcert': '/path/to/ca-cert.pem'
}
```

## Access Control Implementation

### Role-Based Access Control (RBAC)
```python
class AccessControlManager:
    def __init__(self):
        self.roles = {
            'data_analyst': {
                'permissions': ['read_aggregated_data', 'generate_reports'],
                'data_access': ['anonymized_transactions', 'category_statistics']
            },
            'compliance_officer': {
                'permissions': ['read_personal_data', 'audit_access', 'gdpr_requests'],
                'data_access': ['all_data', 'audit_logs']
            },
            'system_admin': {
                'permissions': ['system_config', 'user_management'],
                'data_access': ['system_logs', 'configuration']
            },
            'customer_service': {
                'permissions': ['read_customer_data', 'update_customer_info'],
                'data_access': ['customer_accounts', 'transaction_history']
            }
        }
    
    def check_permission(self, user_role, required_permission):
        return required_permission in self.roles.get(user_role, {}).get('permissions', [])
    
    def check_data_access(self, user_role, data_type):
        allowed_data = self.roles.get(user_role, {}).get('data_access', [])
        return data_type in allowed_data or 'all_data' in allowed_data
```

### Attribute-Based Access Control (ABAC)
```python
class AttributeBasedAccessControl:
    def __init__(self):
        self.policy_engine = PolicyEngine()
    
    def evaluate_access(self, subject, resource, action, environment):
        """Evaluate access based on attributes"""
        policy = {
            'subject': {
                'role': subject.role,
                'department': subject.department,
                'clearance_level': subject.clearance_level
            },
            'resource': {
                'data_classification': resource.classification,
                'owner': resource.owner,
                'sensitivity': resource.sensitivity
            },
            'action': action,
            'environment': {
                'time': environment.current_time,
                'location': environment.ip_location,
                'network': environment.network_zone
            }
        }
        
        return self.policy_engine.evaluate(policy)
```

## Data Anonymization and Pseudonymization

### Pseudonymization Implementation
```python
import hashlib
import hmac
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

class DataPseudonymization:
    def __init__(self, secret_key):
        self.secret_key = secret_key
    
    def pseudonymize_account_id(self, account_id):
        """Create consistent pseudonym for account ID"""
        return hmac.new(
            self.secret_key.encode(),
            account_id.encode(),
            hashlib.sha256
        ).hexdigest()[:16]
    
    def pseudonymize_transaction_id(self, transaction_id, account_id):
        """Create pseudonym that maintains account relationship"""
        combined = f"{transaction_id}:{account_id}"
        return hmac.new(
            self.secret_key.encode(),
            combined.encode(),
            hashlib.sha256
        ).hexdigest()[:20]
    
    def anonymize_amount(self, amount, bucket_size=1000):
        """Anonymize amounts by bucketing"""
        bucket = (amount // bucket_size) * bucket_size
        return f"{bucket}-{bucket + bucket_size - 1}"
```

### K-Anonymity Implementation
```python
class KAnonymityProcessor:
    def __init__(self, k=5):
        self.k = k
    
    def ensure_k_anonymity(self, dataset, quasi_identifiers):
        """Ensure dataset meets k-anonymity requirements"""
        grouped = dataset.groupby(quasi_identifiers)
        
        # Identify groups with less than k records
        small_groups = grouped.filter(lambda x: len(x) < self.k)
        
        if not small_groups.empty:
            # Apply generalization or suppression
            return self.generalize_data(dataset, quasi_identifiers)
        
        return dataset
    
    def generalize_data(self, dataset, quasi_identifiers):
        """Apply data generalization to achieve k-anonymity"""
        # Example: Generalize age ranges, location to city level, etc.
        for column in quasi_identifiers:
            if column == 'transaction_amount':
                dataset[column] = dataset[column].apply(
                    lambda x: self.generalize_amount(x)
                )
        return dataset
```

## Audit and Monitoring

### Comprehensive Audit Logging
```python
class AuditLogger:
    def __init__(self, db_connection):
        self.db = db_connection
        self.logger = logging.getLogger('audit')
    
    def log_data_access(self, user_id, resource_type, resource_id, action):
        """Log all data access events"""
        audit_entry = {
            'timestamp': datetime.utcnow(),
            'user_id': user_id,
            'action': action,
            'resource_type': resource_type,
            'resource_id': resource_id,
            'ip_address': self.get_client_ip(),
            'user_agent': self.get_user_agent(),
            'session_id': self.get_session_id()
        }
        
        self.db.execute(
            "INSERT INTO audit_log (timestamp, user_id, action, resource_type, resource_id, ip_address, user_agent, details) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
            (audit_entry['timestamp'], audit_entry['user_id'], audit_entry['action'], 
             audit_entry['resource_type'], audit_entry['resource_id'], 
             audit_entry['ip_address'], audit_entry['user_agent'], 
             json.dumps(audit_entry))
        )
    
    def log_gdpr_request(self, data_subject_id, request_type, status):
        """Log GDPR-related requests"""
        self.log_data_access(
            'system', 'gdpr_request', data_subject_id, 
            f'gdpr_{request_type}_{status}'
        )
```

### Security Monitoring
```python
class SecurityMonitor:
    def __init__(self):
        self.anomaly_detector = AnomalyDetector()
        self.alert_manager = AlertManager()
    
    def monitor_access_patterns(self, user_id, access_log):
        """Monitor for suspicious access patterns"""
        # Check for unusual access times
        if self.is_unusual_access_time(access_log['timestamp']):
            self.alert_manager.send_alert(
                'unusual_access_time', 
                f'User {user_id} accessed system at unusual time'
            )
        
        # Check for excessive data access
        recent_access_count = self.count_recent_access(user_id, hours=1)
        if recent_access_count > 100:  # Threshold
            self.alert_manager.send_alert(
                'excessive_access', 
                f'User {user_id} made {recent_access_count} requests in last hour'
            )
        
        # Check for geographic anomalies
        if self.is_unusual_location(user_id, access_log['ip_address']):
            self.alert_manager.send_alert(
                'unusual_location', 
                f'User {user_id} accessed from unusual location'
            )
```

## Incident Response Plan

### Data Breach Response
```python
class DataBreachResponse:
    def __init__(self):
        self.notification_service = NotificationService()
        self.forensics_service = ForensicsService()
    
    def handle_data_breach(self, incident_details):
        """Handle data breach according to GDPR requirements"""
        # Step 1: Contain the breach
        self.contain_breach(incident_details)
        
        # Step 2: Assess the risk
        risk_assessment = self.assess_breach_risk(incident_details)
        
        # Step 3: Notify authorities within 72 hours (GDPR requirement)
        if risk_assessment['severity'] >= 'medium':
            self.notify_supervisory_authority(incident_details, risk_assessment)
        
        # Step 4: Notify affected individuals if high risk
        if risk_assessment['severity'] == 'high':
            affected_individuals = self.identify_affected_individuals(incident_details)
            self.notify_data_subjects(affected_individuals, incident_details)
        
        # Step 5: Document the incident
        self.document_incident(incident_details, risk_assessment)
    
    def notify_supervisory_authority(self, incident_details, risk_assessment):
        """Notify data protection authority within 72 hours"""
        notification = {
            'incident_id': incident_details['id'],
            'timestamp': incident_details['timestamp'],
            'description': incident_details['description'],
            'affected_records': incident_details['affected_records'],
            'risk_level': risk_assessment['severity'],
            'mitigation_measures': incident_details['mitigation_measures']
        }
        
        self.notification_service.send_to_dpa(notification)
```

## Compliance Monitoring and Reporting

### Automated Compliance Checks
```python
class ComplianceMonitor:
    def __init__(self):
        self.checks = [
            self.check_data_retention_policy,
            self.check_encryption_compliance,
            self.check_access_control_compliance,
            self.check_audit_log_integrity
        ]
    
    def run_compliance_checks(self):
        """Run all compliance checks and generate report"""
        results = []
        
        for check in self.checks:
            try:
                result = check()
                results.append({
                    'check': check.__name__,
                    'status': 'passed' if result else 'failed',
                    'timestamp': datetime.utcnow()
                })
            except Exception as e:
                results.append({
                    'check': check.__name__,
                    'status': 'error',
                    'error': str(e),
                    'timestamp': datetime.utcnow()
                })
        
        return self.generate_compliance_report(results)
    
    def check_data_retention_policy(self):
        """Verify data retention policy compliance"""
        # Check for data older than retention period
        retention_period = timedelta(days=2555)  # 7 years for financial data
        cutoff_date = datetime.utcnow() - retention_period
        
        old_data_count = self.db.execute(
            "SELECT COUNT(*) FROM transactions WHERE created_at < %s",
            (cutoff_date,)
        ).fetchone()[0]
        
        return old_data_count == 0
```

## Implementation Timeline

### Phase 1: Foundation (Weeks 1-4)
- [ ] Implement data encryption at rest and in transit
- [ ] Set up audit logging infrastructure
- [ ] Implement basic access controls
- [ ] Create data classification framework

### Phase 2: GDPR Compliance (Weeks 5-8)
- [ ] Implement data subject rights management
- [ ] Set up consent management system
- [ ] Implement data pseudonymization
- [ ] Create GDPR request handling workflows

### Phase 3: PSD2 Compliance (Weeks 9-12)
- [ ] Implement Strong Customer Authentication
- [ ] Set up API security for third-party access
- [ ] Implement certificate validation
- [ ] Create regulatory reporting mechanisms

### Phase 4: Advanced Security (Weeks 13-16)
- [ ] Implement anomaly detection for security
- [ ] Set up security monitoring and alerting
- [ ] Create incident response procedures
- [ ] Implement automated compliance checking

## Cost Estimation

### Technology Costs (Annual)
- Encryption key management service: $2,000-5,000
- Security monitoring tools: $10,000-25,000
- Compliance management platform: $15,000-30,000
- Audit logging infrastructure: $5,000-10,000
- Identity and access management: $8,000-15,000

### Personnel Costs (Annual)
- Data Protection Officer: $80,000-120,000
- Security Engineer: $90,000-130,000
- Compliance Specialist: $70,000-100,000
- Security Auditor (part-time): $30,000-50,000

### Total Estimated Cost: $310,000-485,000 annually

## AWS Cloud Security Integration

### AWS Security Services
```python
import boto3
from botocore.exceptions import ClientError

class AWSSecurityManager:
    def __init__(self):
        self.kms_client = boto3.client('kms')
        self.secrets_client = boto3.client('secretsmanager')
        self.iam_client = boto3.client('iam')
        self.cloudtrail_client = boto3.client('cloudtrail')
    
    def encrypt_with_kms(self, plaintext, key_id):
        """Encrypt data using AWS KMS"""
        try:
            response = self.kms_client.encrypt(
                KeyId=key_id,
                Plaintext=plaintext
            )
            return response['CiphertextBlob']
        except ClientError as e:
            raise SecurityException(f"KMS encryption failed: {e}")
    
    def store_secret(self, secret_name, secret_value):
        """Store sensitive data in AWS Secrets Manager"""
        try:
            response = self.secrets_client.create_secret(
                Name=secret_name,
                SecretString=secret_value,
                Description='Bank system sensitive data'
            )
            return response['ARN']
        except ClientError as e:
            raise SecurityException(f"Secret storage failed: {e}")
```

### AWS IAM Policies for Banking System
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::ACCOUNT:role/BankDataProcessorRole"
      },
      "Action": [
        "kms:Encrypt",
        "kms:Decrypt",
        "kms:ReEncrypt*",
        "kms:GenerateDataKey*",
        "kms:DescribeKey"
      ],
      "Resource": "arn:aws:kms:region:ACCOUNT:key/key-id",
      "Condition": {
        "StringEquals": {
          "kms:ViaService": "rds.region.amazonaws.com"
        }
      }
    }
  ]
}
```

## Kubernetes Security Framework

### Pod Security Standards
```yaml
apiVersion: v1
kind: Pod
metadata:
  name: bank-data-processor
  annotations:
    seccomp.security.alpha.kubernetes.io/pod: runtime/default
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: data-processor
    image: bank-system:latest
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
    resources:
      limits:
        memory: "512Mi"
        cpu: "500m"
      requests:
        memory: "256Mi"
        cpu: "250m"
```

### Network Policies for Banking Workloads
```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: bank-data-network-policy
  namespace: banking-system
spec:
  podSelector:
    matchLabels:
      app: bank-data-system
  policyTypes:
  - Ingress
  - Egress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          name: banking-system
    - podSelector:
        matchLabels:
          role: api-gateway
    ports:
    - protocol: TCP
      port: 8080
  egress:
  - to:
    - namespaceSelector:
        matchLabels:
          name: database
    ports:
    - protocol: TCP
      port: 5432
```

### Kubernetes Secrets Management
```python
from kubernetes import client, config
import base64

class K8sSecurityManager:
    def __init__(self):
        config.load_incluster_config()  # For in-cluster usage
        self.v1 = client.CoreV1Api()
    
    def create_tls_secret(self, namespace, secret_name, cert_file, key_file):
        """Create TLS secret for banking system"""
        with open(cert_file, 'rb') as f:
            cert_data = base64.b64encode(f.read()).decode()
        
        with open(key_file, 'rb') as f:
            key_data = base64.b64encode(f.read()).decode()
        
        secret = client.V1Secret(
            metadata=client.V1ObjectMeta(name=secret_name),
            type='kubernetes.io/tls',
            data={
                'tls.crt': cert_data,
                'tls.key': key_data
            }
        )
        
        return self.v1.create_namespaced_secret(
            namespace=namespace,
            body=secret
        )
```

## Cloud-Native Compliance Architecture

### AWS Config Rules for Compliance
```json
{
  "ConfigRuleName": "bank-data-encryption-enabled",
  "Description": "Checks if RDS instances used for banking data are encrypted",
  "Source": {
    "Owner": "AWS",
    "SourceIdentifier": "RDS_STORAGE_ENCRYPTED"
  },
  "Scope": {
    "ComplianceResourceTypes": [
      "AWS::RDS::DBInstance"
    ]
  }
}
```

### Kubernetes Admission Controllers
```yaml
apiVersion: admissionregistration.k8s.io/v1
kind: ValidatingAdmissionWebhook
metadata:
  name: bank-security-validator
webhooks:
- name: security.bank.com
  clientConfig:
    service:
      name: security-validator
      namespace: banking-system
      path: "/validate"
  rules:
  - operations: ["CREATE", "UPDATE"]
    apiGroups: [""]
    apiVersions: ["v1"]
    resources: ["pods"]
  admissionReviewVersions: ["v1", "v1beta1"]
  sideEffects: None
  failurePolicy: Fail
```

## Conclusion

This comprehensive data privacy and security plan provides the framework necessary to ensure regulatory compliance while maintaining system functionality and performance. The integration of AWS security services and Kubernetes security frameworks provides enterprise-grade protection for cloud-native banking systems.

Regular reviews and updates of these policies and procedures will be essential as regulations evolve and the system scales. The cloud-native approach ensures scalability, resilience, and compliance with modern security standards.

The implementation of these security measures will position the bank data system to handle sensitive financial information responsibly while meeting all regulatory requirements for data protection and privacy in cloud environments.