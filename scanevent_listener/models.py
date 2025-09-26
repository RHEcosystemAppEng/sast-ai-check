from django.db import models
from django.utils import timezone


class ScanEvent(models.Model):
    scan_id = models.IntegerField(unique=True)
    component = models.CharField(max_length=200, blank=True, null=True)
    version = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=50, blank=True, null=True)
    owner = models.CharField(max_length=100, blank=True, null=True)
    scan_type = models.CharField(max_length=50, blank=True, null=True)
    created_at = models.DateTimeField(default=timezone.now)
    processed_at = models.DateTimeField(auto_now=True)
    raw_data = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ['-scan_id']

    def __str__(self):
        return f"Scan {self.scan_id} - {self.component} ({self.state})"


class ScanProgress(models.Model):
    last_scan_id = models.IntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Scan Progress"
        verbose_name_plural = "Scan Progress"

    def __str__(self):
        return f"Last processed scan ID: {self.last_scan_id}"


class FailedScanEvent(models.Model):
    scan_id = models.IntegerField(unique=True)
    error_message = models.TextField()
    retry_count = models.IntegerField(default=0)
    max_retries = models.IntegerField(default=3)
    first_failed_at = models.DateTimeField(default=timezone.now)
    last_retry_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['scan_id']
        verbose_name = "Failed Scan Event"
        verbose_name_plural = "Failed Scan Events"

    def __str__(self):
        return f"Failed Scan {self.scan_id} (retry {self.retry_count}/{self.max_retries})"

    def can_retry(self):
        """Check if this scan can be retried again."""
        return self.retry_count < self.max_retries

    def increment_retry(self):
        """Increment the retry count."""
        self.retry_count += 1
        self.save()

