from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ('core', '0022_consentlog'),
    ]

    operations = [
        migrations.AddIndex(
            model_name='trusteddevice',
            index=models.Index(fields=['user', 'token', 'expires_at'], name='idx_trusted_device_lookup'),
        ),
        migrations.AddIndex(
            model_name='loginsession',
            index=models.Index(fields=['user', 'session_key'], name='idx_loginsession_user_session'),
        ),
        migrations.AddIndex(
            model_name='loginsession',
            index=models.Index(fields=['user', '-logged_in_at'], name='idx_loginsession_user_date'),
        ),
        migrations.AddIndex(
            model_name='credentialaccesslog',
            index=models.Index(fields=['user', '-timestamp'], name='idx_accesslog_user_ts'),
        ),
        migrations.AddIndex(
            model_name='consentlog',
            index=models.Index(fields=['user', '-created_at'], name='idx_consentlog_user_date'),
        ),
        migrations.AddIndex(
            model_name='expense',
            index=models.Index(fields=['parent_id', 'installment_number'], name='idx_expense_parent_inst'),
        ),
        migrations.AddIndex(
            model_name='income',
            index=models.Index(fields=['parent_id', 'installment_number'], name='idx_income_parent_inst'),
        ),
        migrations.AddIndex(
            model_name='ratelimitauditlog',
            index=models.Index(fields=['event_type', 'ip_address', '-timestamp'], name='idx_ratelimit_event_ip_ts'),
        ),
    ]
